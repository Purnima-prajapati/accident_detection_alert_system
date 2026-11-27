import cv2
import numpy as np
from ultralytics import YOLO
import time
from datetime import datetime
from collections import deque
import os
import requests
import subprocess
import folium
import json
import threading

try:
    import torch
except ImportError:
    torch = None

from database import log_accident, get_all_settings, update_accident


class AccidentDetector:
    def __init__(self, model_path="best.pt", confidence_threshold=None):
        print("Loading YOLO model...")
        self.model = YOLO(model_path)

        # Fast inference configuration. CUDA is used automatically when available;
        # CPU systems use a smaller input size for noticeably faster processing.
        self.device = 0 if torch is not None and torch.cuda.is_available() else "cpu"
        self.use_half = self.device != "cpu"
        self.inference_size = 320 if self.use_half else 256
        self.inference_width = self.inference_size
        self.inference_height = 192 if self.inference_size == 320 else 160

        if torch is not None and self.device == "cpu":
            # Keep enough CPU threads for inference without overwhelming Streamlit.
            cpu_threads = max(1, min(8, os.cpu_count() or 4))
            torch.set_num_threads(cpu_threads)

        try:
            # Fuse Conv + BatchNorm layers to reduce inference overhead.
            self.model.fuse()
        except Exception:
            pass

        print(f"Model loaded on {self.device} (imgsz={self.inference_size}).")

        settings = get_all_settings()
        self.confidence_threshold       = confidence_threshold or float(settings.get("confidence_threshold", 0.5))
        self.min_consecutive_detections = int(settings.get("min_consecutive_detections", 3))
        self.alert_cooldown_frames      = int(settings.get("alert_cooldown", 5)) * 30
        self.clip_before_seconds        = int(settings.get("clip_before_seconds", 5))
        self.clip_after_seconds         = int(settings.get("clip_after_seconds", 5))
        self.frame_skip                 = int(settings.get("frame_skip", 3))

        self.detection_history  = deque(maxlen=10)
        self.accident_frames    = 0
        self.last_alert_frame   = -99999
        self.accident_confirmed = False
        self.accident_count     = 0
        self.frame_buffer       = deque(maxlen=300)
        self.recording_after    = False
        self.frames_after       = 0
        self.accident_frame_num = 0
        self._last_detections   = []
        self._bbox_smooth       = {}
        self._db_accident_id    = None   # tracks DB row for approval update

        # Telegram bots
        self.telegram_bots = []
        t1 = settings.get("telegram_bot_1_token", "")
        c1 = settings.get("telegram_chat_id_1", "")
        t2 = settings.get("telegram_bot_2_token", "")
        c2 = settings.get("telegram_chat_id_2", "")
        if t1 and c1:
            self.telegram_bots.append({"api_key": t1, "chat_id": c1})
        if t2 and c2:
            self.telegram_bots.append({"api_key": t2, "chat_id": c2})

        # per-bot approve message tracking: api_key -> {chat_id, message_id}
        self.approve_message_ids = {}
        self.update_offsets      = [0] * len(self.telegram_bots)

        self.video_lat = float(settings.get("location_lat", 19.1197))
        self.video_lon = float(settings.get("location_lon", 72.8468))

        os.makedirs("accident_logs",        exist_ok=True)
        os.makedirs("accident_screenshots", exist_ok=True)
        os.makedirs("accident_clips",       exist_ok=True)

    # ─────────────────────────────────────────────────────────────────────────
    # Telegram helpers
    # ─────────────────────────────────────────────────────────────────────────
    def _api(self, api_key, method, data=None, files=None, timeout=30):
        url = f"https://api.telegram.org/bot{api_key}/{method}"
        try:
            r = requests.post(url, data=data, files=files, timeout=timeout)
            return r.json()
        except Exception as e:
            print(f"Telegram API error ({method}): {e}")
            return None

    def _send_text(self, api_key, chat_id, text, reply_markup=None, parse_mode="HTML"):
        data = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode}
        if reply_markup:
            data["reply_markup"] = json.dumps(reply_markup)
        return self._api(api_key, "sendMessage", data=data)

    def _send_video(self, api_key, chat_id, video_path, caption=""):
        """Send video so Telegram streams it inline (not as file attachment)."""
        if not os.path.exists(video_path):
            return None
        data = {
            "chat_id": chat_id,
            "caption": caption,
            "parse_mode": "HTML",
            "supports_streaming": "true",
        }
        with open(video_path, "rb") as f:
            return self._api(api_key, "sendVideo", data=data,
                             files={"video": ("clip.mp4", f, "video/mp4")}, timeout=120)

    def _send_document(self, api_key, chat_id, doc_path, caption=""):
        if not os.path.exists(doc_path):
            return None
        data = {"chat_id": chat_id, "caption": caption}
        with open(doc_path, "rb") as f:
            return self._api(api_key, "sendDocument", data=data,
                             files={"document": f}, timeout=60)

    def _edit_reply_markup(self, api_key, chat_id, message_id, reply_markup):
        data = {"chat_id": chat_id, "message_id": message_id,
                "reply_markup": json.dumps(reply_markup)}
        return self._api(api_key, "editMessageReplyMarkup", data=data)

    def _answer_callback(self, api_key, callback_query_id, text=""):
        data = {"callback_query_id": callback_query_id, "text": text}
        return self._api(api_key, "answerCallbackQuery", data=data)

    # ─────────────────────────────────────────────────────────────────────────
    # Re-encode clip so Telegram can stream it (H.264 + AAC in mp4 container)
    # ─────────────────────────────────────────────────────────────────────────
    def _reencode_for_telegram(self, src_path):
        """Use ffmpeg to produce a Telegram-compatible streamable mp4."""
        dst_path = src_path.replace(".mp4", "_tg.mp4")
        cmd = [
            "ffmpeg", "-y", "-i", src_path,
            "-vcodec", "libx264", "-preset", "veryfast", "-crf", "28",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",   # moov atom at front → instant streaming
            "-an",                        # no audio (CCTV clips have none)
            dst_path
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, timeout=120)
            if result.returncode == 0 and os.path.exists(dst_path):
                return dst_path
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        # ffmpeg not available or failed — return original
        return src_path

    # ─────────────────────────────────────────────────────────────────────────
    # Detection
    # ─────────────────────────────────────────────────────────────────────────
    def detect_frame(self, frame):
        small = cv2.resize(
            frame,
            (self.inference_width, self.inference_height),
            interpolation=cv2.INTER_AREA,
        )
        results = self.model.predict(
            source=small,
            conf=self.confidence_threshold,
            verbose=False,
            imgsz=self.inference_size,
            device=self.device,
            half=self.use_half,
            max_det=10,
        )[0]

        accident_detected = False
        detections        = []
        sx = frame.shape[1] / self.inference_width
        sy = frame.shape[0] / self.inference_height

        raw_boxes = {}
        for box in results.boxes:
            confidence = float(box.conf[0])
            class_id   = int(box.cls[0])
            class_name = results.names[class_id]
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            x1, x2 = int(x1 * sx), int(x2 * sx)
            y1, y2 = int(y1 * sy), int(y2 * sy)
            if class_name not in raw_boxes or confidence > raw_boxes[class_name][4]:
                raw_boxes[class_name] = (x1, y1, x2, y2, confidence)

        for class_name, (x1, y1, x2, y2, confidence) in raw_boxes.items():
            if class_name in self._bbox_smooth:
                px1, py1, px2, py2 = self._bbox_smooth[class_name]
                a  = 0.4
                x1 = int(a * x1 + (1-a) * px1)
                y1 = int(a * y1 + (1-a) * py1)
                x2 = int(a * x2 + (1-a) * px2)
                y2 = int(a * y2 + (1-a) * py2)
            self._bbox_smooth[class_name] = (x1, y1, x2, y2)

            detections.append({"class": class_name, "confidence": confidence,
                                "bbox": (x1, y1, x2, y2)})
            is_accident = "accident" in class_name.lower()
            if is_accident:
                accident_detected = True

            color     = (124, 106, 245) if is_accident else (167, 139, 250)
            thickness = 2
            lw = max(3, (x2-x1)//7)
            lh = max(3, (y2-y1)//7)
            corners = [
                ((x1,y1),(x1+lw,y1)), ((x1,y1),(x1,y1+lh)),
                ((x2,y1),(x2-lw,y1)), ((x2,y1),(x2,y1+lh)),
                ((x1,y2),(x1+lw,y2)), ((x1,y2),(x1,y2-lh)),
                ((x2,y2),(x2-lw,y2)), ((x2,y2),(x2,y2-lh)),
            ]
            for pt1, pt2 in corners:
                cv2.line(frame, pt1, pt2, color, thickness)

            label  = f"{class_name}  {int(confidence*100)}%"
            lsz, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            pad    = 5
            cv2.rectangle(frame, (x1, y1-lsz[1]-pad*2), (x1+lsz[0]+pad*2, y1), color, -1)
            cv2.putText(frame, label, (x1+pad, y1-pad),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (13, 12, 20), 1, cv2.LINE_AA)

        gone = [k for k in self._bbox_smooth if k not in raw_boxes]
        for k in gone:
            del self._bbox_smooth[k]

        return frame, accident_detected, detections

    def apply_temporal_filtering(self, current_detection):
        self.detection_history.append(current_detection)
        if current_detection:
            self.accident_frames += 1
        else:
            self.accident_frames = max(0, self.accident_frames - 1)
        return self.accident_frames >= self.min_consecutive_detections

    def trigger_alert(self, frame, detections, frame_number, fps, fw, fh):
        if frame_number - self.last_alert_frame < self.alert_cooldown_frames:
            return
        self.last_alert_frame   = frame_number
        self.accident_count    += 1
        self.accident_frame_num = frame_number
        self._last_detections   = detections
        self._db_accident_id    = None

        ts               = datetime.now().strftime("%Y%m%d_%H%M%S")
        screenshot_path  = f"accident_screenshots/accident_{ts}.jpg"
        cv2.imwrite(screenshot_path, frame)

        self.recording_after      = True
        self.frames_after         = 0
        self.temp_clip_frames     = []
        self.temp_clip_timestamp  = ts
        self.temp_clip_fps        = fps
        self.temp_clip_width      = fw
        self.temp_clip_height     = fh
        self.temp_screenshot_path = screenshot_path

        with open("accident_logs/accident_log.txt", "a") as f:
            f.write(f"\n{'='*50}\nACCIDENT #{self.accident_count}: {datetime.now()}  Frame:{frame_number}\n")
        print(f"[ALERT] Accident #{self.accident_count} at frame {frame_number}")

    # ─────────────────────────────────────────────────────────────────────────
    # Main loop
    # ─────────────────────────────────────────────────────────────────────────
    def process_video(self, video_path, max_frames=None, progress_callback=None):
        import queue as _queue

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(f"Cannot open: {video_path}")
            return

        fps          = int(cap.get(cv2.CAP_PROP_FPS)) or 30
        frame_width  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        self.alert_cooldown_frames = int(
            int(get_all_settings().get("alert_cooldown", 5)) * fps
        )
        self.frame_buffer = deque(maxlen=int(fps * self.clip_before_seconds))
        frame_count       = 0

        # Warm up once so the first real frame is not unusually slow.
        warmup = np.zeros(
            (self.inference_height, self.inference_width, 3), dtype="uint8"
        )
        self.model.predict(
            source=warmup,
            verbose=False,
            imgsz=self.inference_size,
            device=self.device,
            half=self.use_half,
            max_det=10,
        )

        # The reader skips decoding frames that will not be analysed. It only
        # emits occasional progress events instead of queueing every skipped frame.
        read_q = _queue.Queue(maxsize=8)
        sentinel = object()
        progress_step = max(30, total_frames // 100) if total_frames > 0 else 30

        def _reader():
            fc = 0
            while True:
                if not cap.grab():
                    break
                fc += 1
                if max_frames and fc > max_frames:
                    break

                should_decode = (fc % self.frame_skip == 0) or self.recording_after
                if should_decode:
                    ret, frm = cap.retrieve()
                    if not ret:
                        break
                    read_q.put((fc, frm))
                elif total_frames > 0 and fc % progress_step == 0:
                    read_q.put((fc, None))

            read_q.put(sentinel)

        threading.Thread(target=_reader, daemon=True).start()

        last_progress_percent = -1
        while True:
            item = read_q.get()
            if item is sentinel:
                break

            frame_count, frame = item

            if progress_callback and total_frames > 0:
                progress_percent = min(100, int(frame_count * 100 / total_frames))
                if progress_percent > last_progress_percent:
                    progress_callback(frame_count / total_frames)
                    last_progress_percent = progress_percent

            if frame is None:
                continue

            self.frame_buffer.append(frame)

            if self.recording_after:
                self.temp_clip_frames.append(frame)
                self.frames_after += 1
                if self.frames_after >= int(fps * self.clip_after_seconds):
                    # Stop full-frame decoding before the slower file/network work.
                    self.recording_after = False
                    self.save_complete_clip()

            # During clip recording every frame is decoded, but inference still
            # follows frame_skip so detection remains fast.
            if frame_count % self.frame_skip != 0:
                continue

            annotated_frame, accident_detected, detections = self.detect_frame(frame)
            confirmed = self.apply_temporal_filtering(accident_detected)

            if confirmed and not self.accident_confirmed:
                self.trigger_alert(annotated_frame, detections, frame_count,
                                   fps, frame_width, frame_height)
                self.accident_confirmed = True
            elif not accident_detected:
                self.accident_confirmed = False

        cap.release()
        if self.recording_after and self.temp_clip_frames:
            self.recording_after = False
            self.save_complete_clip()

        if progress_callback and total_frames > 0 and last_progress_percent < 100:
            progress_callback(1.0)

        print(f"Done. {self.accident_count} accident(s) detected.")

    # ─────────────────────────────────────────────────────────────────────────
    # Save clip + map + DB + Telegram
    # ─────────────────────────────────────────────────────────────────────────
    def save_complete_clip(self):
        ts        = self.temp_clip_timestamp
        raw_path  = f"accident_clips/accident_clip_{ts}_raw.mp4"
        clip_path = f"accident_clips/accident_clip_{ts}.mp4"

        all_frames = list(self.frame_buffer) + self.temp_clip_frames
        if all_frames:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            out    = cv2.VideoWriter(raw_path, fourcc, self.temp_clip_fps,
                                     (self.temp_clip_width, self.temp_clip_height))
            for frm in all_frames:
                out.write(frm)
            out.release()
            # H.264 re-encoding is only needed when Telegram is configured.
            # Skipping it for local-only runs saves significant processing time.
            if self.telegram_bots:
                final_clip = self._reencode_for_telegram(raw_path)
                if final_clip != raw_path:
                    clip_path = final_clip
                else:
                    os.replace(raw_path, clip_path)
            else:
                os.replace(raw_path, clip_path)
        else:
            clip_path = raw_path  # fallback

        # Remove raw file if re-encode succeeded
        if os.path.exists(raw_path) and raw_path != clip_path:
            try:
                os.remove(raw_path)
            except Exception:
                pass

        hospitals = self.get_nearby_hospitals(self.video_lat, self.video_lon)
        map_path  = f"accident_clips/accident_map_{ts}.html"
        self.create_hospital_map(self.video_lat, self.video_lon, hospitals, map_path)

        max_conf = max((d["confidence"] for d in self._last_detections), default=0.0)
        log_accident(
            timestamp       = ts,
            frame_number    = self.accident_frame_num,
            confidence      = max_conf,
            screenshot_path = self.temp_screenshot_path,
            clip_path       = clip_path,
            map_path        = map_path,
            lat             = self.video_lat,
            lon             = self.video_lon,
        )

        if not self.telegram_bots:
            return

        # ── Send alert to every bot ──────────────────────────────────────────
        conf_pct = int(max_conf * 100)
        caption  = (
            f"<b>Accident Detected</b>\n"
            f"Time: {ts[:4]}-{ts[4:6]}-{ts[6:8]}  {ts[9:11]}:{ts[11:13]}:{ts[13:15]}\n"
            f"Confidence: {conf_pct}%\n"
            f"Frame: {self.accident_frame_num}"
        )

        # First send notification text
        for bot in self.telegram_bots:
            self._send_text(bot["api_key"], bot["chat_id"],
                            f"<b>ACCIDENT DETECTED</b> — Confidence {conf_pct}%\nReview clip below.")

        # Send the video clip (playable inline)
        for bot in self.telegram_bots:
            self._send_video(bot["api_key"], bot["chat_id"], clip_path, caption)

        # Send hospital map as document
        for bot in self.telegram_bots:
            self._send_document(bot["api_key"], bot["chat_id"], map_path,
                                caption="Nearby hospitals map")

        # Send APPROVE button — store message_id per bot for later disabling
        keyboard = {"inline_keyboard": [[{
            "text": "✅  APPROVE ALERT",
            "callback_data": f"approve_{ts}"   # unique per accident
        }]]}
        self.approve_message_ids = {}
        for bot in self.telegram_bots:
            resp = self._send_text(bot["api_key"], bot["chat_id"],
                                   "Tap to approve this alert.",
                                   reply_markup=keyboard)
            if resp and resp.get("ok"):
                mid = resp["result"]["message_id"]
                self.approve_message_ids[bot["api_key"]] = {
                    "chat_id": bot["chat_id"],
                    "message_id": mid,
                    "api_key": bot["api_key"],
                }

        # Do not pause video processing for up to ten minutes while waiting
        # for a Telegram approval. Approval continues safely in the background.
        threading.Thread(
            target=self.listen_for_approval, args=(ts,), daemon=True
        ).start()

    # ─────────────────────────────────────────────────────────────────────────
    # Approval listener — robust cross-bot disable
    # ─────────────────────────────────────────────────────────────────────────
    def listen_for_approval(self, accident_ts):
        """Wait up to 10 min for any operator to tap APPROVE.
        When approved:
          1. Answer the callback so Telegram removes the spinner
          2. Edit ALL bots' approve buttons to disabled/greyed state
          3. Notify the other bot(s) who didn't approve
          4. Update the DB record
        """
        approved         = False
        timeout          = time.time() + 600   # 10 min
        callback_data    = f"approve_{accident_ts}"
        # get fresh offsets so we don't replay old callbacks
        offsets = {}
        for bot in self.telegram_bots:
            try:
                url = f"https://api.telegram.org/bot{bot['api_key']}/getUpdates"
                r   = requests.get(url, params={"offset": -1}, timeout=5).json()
                last = r["result"][-1]["update_id"] if r.get("result") else 0
                offsets[bot["api_key"]] = last
            except Exception:
                offsets[bot["api_key"]] = 0

        while time.time() < timeout and not approved:
            for bot in self.telegram_bots:
                ak = bot["api_key"]
                try:
                    url = f"https://api.telegram.org/bot{ak}/getUpdates"
                    r   = requests.get(url, params={"offset": offsets[ak] + 1,
                                                    "timeout": 2}, timeout=8).json()
                except Exception:
                    continue

                for upd in r.get("result", []):
                    offsets[ak] = upd["update_id"]
                    cq = upd.get("callback_query")
                    if not cq:
                        continue
                    if cq.get("data") != callback_data:
                        continue
                    if approved:
                        # Someone else already approved — answer with notice
                        self._answer_callback(ak, cq["id"], "Already approved by another operator.")
                        continue

                    approved      = True
                    approver_name = (cq.get("from") or {}).get("first_name", "An operator")
                    approver_chat = cq["message"]["chat"]["id"]

                    # 1. Answer callback → removes Telegram loading spinner
                    self._answer_callback(ak, cq["id"], "Alert approved!")

                    # 2. Disable ALL approve buttons across all bots
                    disabled_kb = {"inline_keyboard": [[{
                        "text": f"✅  Approved by {approver_name}",
                        "callback_data": "noop"
                    }]]}
                    for info in self.approve_message_ids.values():
                        self._edit_reply_markup(
                            info["api_key"], info["chat_id"],
                            info["message_id"], disabled_kb
                        )

                    # 3. Notify other bots
                    for other in self.telegram_bots:
                        if str(other["chat_id"]) != str(approver_chat):
                            self._send_text(
                                other["api_key"], other["chat_id"],
                                f"<b>Alert approved</b> by {approver_name}."
                            )

                    # 4. Update DB
                    from database import get_all_accidents
                    for acc in get_all_accidents():
                        if acc["timestamp"] == accident_ts:
                            update_accident(acc["id"], approved=1,
                                            approved_by=approver_name)
                            break

                    print(f"[Telegram] Approved by {approver_name}")
                    return

            time.sleep(1)

        if not approved:
            print("[Telegram] Approval timeout — no response received.")

    # ─────────────────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────────────────
    def get_nearby_hospitals(self, lat, lon, radius=5000):
        query = f'[out:json];node["amenity"="hospital"](around:{radius},{lat},{lon});out;'
        try:
            r = requests.get("https://overpass-api.de/api/interpreter",
                             params={"data": query}, timeout=10)
            return [{"name": el.get("tags", {}).get("name", "Unnamed Hospital"),
                     "lat": el["lat"], "lon": el["lon"]}
                    for el in r.json().get("elements", [])]
        except Exception:
            return []

    def create_hospital_map(self, lat, lon, hospitals, map_path):
        m = folium.Map(location=[lat, lon], zoom_start=13)
        folium.Marker([lat, lon], popup="Accident Location",
                      icon=folium.Icon(color="red", icon="warning")).add_to(m)
        for h in hospitals:
            folium.Marker([h["lat"], h["lon"]], popup=h["name"],
                          icon=folium.Icon(color="green", icon="plus-sign")).add_to(m)
        m.save(map_path)