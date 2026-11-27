#  Accident Detection System
### MSc Computer Science Project

A full-stack accident detection application powered by YOLOv8, with automated Telegram alerts, hospital mapping, SQLite logging, and a multi-user admin panel.

---

##  Project Structure

```
accident_detection_app/
├── app.py              ← Main Streamlit application (run this)
├── detector.py         ← YOLOv8 detection engine
├── database.py         ← SQLite database (accidents + operators + settings)
├── requirements.txt    ← Python dependencies
├── best.pt             ← ⚠ Place your YOLO model here
├── accidents.db        ← Auto-created on first run
├── accident_logs/      ← Text logs (auto-created)
├── accident_screenshots/ ← JPEG screenshots (auto-created)
└── accident_clips/     ← MP4 clips + hospital maps (auto-created)
```

---

##  Setup & Installation

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Place your model
Copy your trained `best.pt` file into the `accident_detection_app/` folder.

### 3. Run the app
```bash
streamlit run app.py
```

The app opens at **http://localhost:8501**

---

##  Default Login

| Username | Password | Role  |
|----------|----------|-------|
| admin    | admin123 | Admin |

>  **Change the default password immediately** via Admin Panel → Change Password.

---

## 👥 User Roles

| Feature                        |   Operator    |   Admin    |
|--------------------------------|---------------|------------|
| Run detection on videos        | Allowed       | Allowed    |
| View dashboard & charts        | Allowed       | Allowed    |
| View accident logs             | Allowed       | Allowed    |
| Approve / add notes            | Allowed       | Allowed    |
| Archive (soft delete) records  | Allowed       | Allowed    |
| Permanently delete records     | Denied        | Allowed    |
| Restore archived records       | Allowed       | Allowed    |
| Manage operators               | Denied        | Allowed    |
| Change system settings         | Denied        | Allowed    |
| View activity log              | Denied        | Allowed    |

---

##  Database Tables

### `accidents`
Stores every detected accident with timestamp, frame, confidence, file paths, approval status, and soft-delete flag.

### `operators`
Stores all user accounts with hashed passwords (SHA-256), roles, Telegram chat IDs, and login history.

### `settings`
Key-value store for all configurable parameters (confidence, cooldown, clip duration, Telegram tokens, GPS coordinates).

### `activity_log`
Audit trail of every action performed by every operator (login, detection runs, approvals, deletions, setting changes).

---

##  Telegram Setup

1. Create a bot via @BotFather and get your token
2. Start a chat with your bot and get the chat ID
3. Go to **Admin Panel → System Settings** and enter the tokens + chat IDs
4. Settings are saved to the database — no need to edit code

---

##  Configurable Settings (via Admin Panel)

- Confidence threshold (default: 0.5)
- Alert cooldown in seconds (default: 5)
- Minimum consecutive detections (default: 3)
- Clip: seconds before accident (default: 5)
- Clip: seconds after accident (default: 5)
- GPS location for hospital map
- Telegram bot tokens and chat IDs

---

##  Tech Stack

| Component       | Technology         |
|----------------|--------------------|
| UI             | Streamlit          |
| Detection      | YOLOv8 (Ultralytics)|
| Computer vision| OpenCV             |
| Database       | SQLite3 (built-in) |
| Maps           | Folium + OpenStreetMap |
| Alerts         | Telegram Bot API   |
| Language       | Python 3.10+       |

---

## 🎓 MSc Project Notes

- All accident records are soft-deleted by default (archived, not destroyed) — recoverable
- Full audit trail via the Activity Log tab
- Passwords are SHA-256 hashed — never stored in plain text
- Settings are stored in the database, not hardcoded — fully configurable via UI
- The system auto-creates the default admin account and all folders on first run
