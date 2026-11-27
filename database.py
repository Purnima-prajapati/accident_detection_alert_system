import sqlite3
import hashlib
import os
from datetime import datetime

DB_PATH = "accidents.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()

    # Accidents table
    c.execute("""
        CREATE TABLE IF NOT EXISTS accidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            frame_number INTEGER,
            confidence REAL,
            screenshot_path TEXT,
            clip_path TEXT,
            map_path TEXT,
            latitude REAL,
            longitude REAL,
            approved INTEGER DEFAULT 0,
            approved_by TEXT,
            notes TEXT,
            deleted INTEGER DEFAULT 0
        )
    """)

    # Operators/Admins table
    c.execute("""
        CREATE TABLE IF NOT EXISTS operators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'operator',
            full_name TEXT,
            email TEXT,
            telegram_chat_id TEXT,
            active INTEGER DEFAULT 1,
            created_at TEXT NOT NULL,
            last_login TEXT
        )
    """)

    # Activity log table
    c.execute("""
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            operator_id INTEGER,
            action TEXT NOT NULL,
            target_table TEXT,
            target_id INTEGER,
            details TEXT,
            timestamp TEXT NOT NULL,
            FOREIGN KEY (operator_id) REFERENCES operators(id)
        )
    """)

    # System settings table
    c.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_by TEXT,
            updated_at TEXT
        )
    """)

    # Insert default admin if no operators exist
    existing = c.execute("SELECT COUNT(*) FROM operators").fetchone()[0]
    if existing == 0:
        default_pw = _hash_password("admin123")
        c.execute("""
            INSERT INTO operators (username, password_hash, role, full_name, email, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("admin", default_pw, "admin", "System Administrator", "admin@system.local",
              datetime.now().isoformat()))

    # Insert default settings
    defaults = {
        "confidence_threshold": "0.5",
        "alert_cooldown": "5",
        "clip_before_seconds": "5",
        "clip_after_seconds": "5",
        "min_consecutive_detections": "3",
        "telegram_bot_1_token": "",
        "telegram_chat_id_1": "",
        "telegram_bot_2_token": "",
        "telegram_chat_id_2": "",
        "location_lat": "19.1197",
        "location_lon": "72.8468",
        "frame_skip": "3",
    }
    for k, v in defaults.items():
        c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    conn.commit()
    conn.close()


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


# ─── Accident CRUD ────────────────────────────────────────────────────────────

def log_accident(timestamp, frame_number, confidence, screenshot_path,
                 clip_path, map_path, lat, lon):
    conn = get_conn()
    conn.execute("""
        INSERT INTO accidents
        (timestamp, frame_number, confidence, screenshot_path, clip_path, map_path, latitude, longitude)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (timestamp, frame_number, confidence, screenshot_path, clip_path, map_path, lat, lon))
    conn.commit()
    conn.close()


def get_all_accidents(include_deleted=False):
    conn = get_conn()
    query = "SELECT * FROM accidents"
    if not include_deleted:
        query += " WHERE deleted = 0"
    query += " ORDER BY timestamp DESC"
    rows = conn.execute(query).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_accident_by_id(accident_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM accidents WHERE id = ?", (accident_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_accident(accident_id, notes=None, approved=None, approved_by=None):
    conn = get_conn()
    fields, vals = [], []
    if notes is not None:
        fields.append("notes = ?"); vals.append(notes)
    if approved is not None:
        fields.append("approved = ?"); vals.append(approved)
        fields.append("approved_by = ?"); vals.append(approved_by)
    if fields:
        vals.append(accident_id)
        conn.execute(f"UPDATE accidents SET {', '.join(fields)} WHERE id = ?", vals)
        conn.commit()
    conn.close()


def soft_delete_accident(accident_id, operator_username):
    conn = get_conn()
    conn.execute("UPDATE accidents SET deleted = 1 WHERE id = ?", (accident_id,))
    conn.commit()
    conn.close()
    log_activity(operator_username, "delete_accident", "accidents", accident_id,
                 f"Soft-deleted accident #{accident_id}")


def hard_delete_accident(accident_id, operator_username):
    conn = get_conn()
    conn.execute("DELETE FROM accidents WHERE id = ?", (accident_id,))
    conn.commit()
    conn.close()
    log_activity(operator_username, "hard_delete_accident", "accidents", accident_id,
                 f"Permanently deleted accident #{accident_id}")


def restore_accident(accident_id, operator_username):
    conn = get_conn()
    conn.execute("UPDATE accidents SET deleted = 0 WHERE id = ?", (accident_id,))
    conn.commit()
    conn.close()
    log_activity(operator_username, "restore_accident", "accidents", accident_id,
                 f"Restored accident #{accident_id}")


# ─── Operator CRUD ────────────────────────────────────────────────────────────

def authenticate_operator(username, password):
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM operators WHERE username = ? AND active = 1", (username,)
    ).fetchone()
    conn.close()
    if row and row["password_hash"] == _hash_password(password):
        conn = get_conn()
        conn.execute("UPDATE operators SET last_login = ? WHERE id = ?",
                     (datetime.now().isoformat(), row["id"]))
        conn.commit()
        conn.close()
        return dict(row)
    return None


def get_all_operators():
    conn = get_conn()
    rows = conn.execute("SELECT id, username, role, full_name, email, telegram_chat_id, active, created_at, last_login FROM operators ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_operator(username, password, role, full_name, email, telegram_chat_id, created_by):
    conn = get_conn()
    try:
        conn.execute("""
            INSERT INTO operators (username, password_hash, role, full_name, email, telegram_chat_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (username, _hash_password(password), role, full_name, email, telegram_chat_id,
              datetime.now().isoformat()))
        conn.commit()
        log_activity(created_by, "add_operator", "operators", None,
                     f"Added operator '{username}' with role '{role}'")
        return True, "Operator added successfully."
    except sqlite3.IntegrityError:
        return False, "Username already exists."
    finally:
        conn.close()


def update_operator(op_id, full_name, email, role, telegram_chat_id, active, updated_by):
    conn = get_conn()
    conn.execute("""
        UPDATE operators SET full_name=?, email=?, role=?, telegram_chat_id=?, active=?
        WHERE id=?
    """, (full_name, email, role, telegram_chat_id, active, op_id))
    conn.commit()
    conn.close()
    log_activity(updated_by, "update_operator", "operators", op_id,
                 f"Updated operator #{op_id}")


def change_password(op_id, new_password, changed_by):
    conn = get_conn()
    conn.execute("UPDATE operators SET password_hash=? WHERE id=?",
                 (_hash_password(new_password), op_id))
    conn.commit()
    conn.close()
    log_activity(changed_by, "change_password", "operators", op_id,
                 f"Password changed for operator #{op_id}")


def delete_operator(op_id, deleted_by):
    conn = get_conn()
    row = conn.execute("SELECT username FROM operators WHERE id=?", (op_id,)).fetchone()
    conn.execute("DELETE FROM operators WHERE id=?", (op_id,))
    conn.commit()
    conn.close()
    if row:
        log_activity(deleted_by, "delete_operator", "operators", op_id,
                     f"Deleted operator '{row['username']}'")


# ─── Settings ─────────────────────────────────────────────────────────────────

def get_all_settings():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def get_setting(key):
    conn = get_conn()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else None


def update_setting(key, value, updated_by):
    conn = get_conn()
    conn.execute("""
        INSERT INTO settings (key, value, updated_by, updated_at) VALUES (?, ?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_by=excluded.updated_by, updated_at=excluded.updated_at
    """, (key, value, updated_by, datetime.now().isoformat()))
    conn.commit()
    conn.close()


# ─── Activity Log ─────────────────────────────────────────────────────────────

def log_activity(operator_username, action, target_table=None, target_id=None, details=None):
    conn = get_conn()
    op = conn.execute("SELECT id FROM operators WHERE username=?", (operator_username,)).fetchone()
    op_id = op["id"] if op else None
    conn.execute("""
        INSERT INTO activity_log (operator_id, action, target_table, target_id, details, timestamp)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (op_id, action, target_table, target_id, details, datetime.now().isoformat()))
    conn.commit()
    conn.close()


def get_activity_log(limit=100):
    conn = get_conn()
    rows = conn.execute("""
        SELECT al.*, o.username FROM activity_log al
        LEFT JOIN operators o ON al.operator_id = o.id
        ORDER BY al.timestamp DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stats():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM accidents WHERE deleted=0").fetchone()[0]
    approved = conn.execute("SELECT COUNT(*) FROM accidents WHERE approved=1 AND deleted=0").fetchone()[0]
    today = conn.execute(
        "SELECT COUNT(*) FROM accidents WHERE date(timestamp)=date('now') AND deleted=0"
    ).fetchone()[0]
    deleted = conn.execute("SELECT COUNT(*) FROM accidents WHERE deleted=1").fetchone()[0]
    operators = conn.execute("SELECT COUNT(*) FROM operators WHERE active=1").fetchone()[0]
    conn.close()
    return {
        "total": total, "approved": approved,
        "today": today, "deleted": deleted, "operators": operators
    }
