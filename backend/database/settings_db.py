import json
from datetime import datetime
from typing import Dict, Any
from backend.database.db import get_connection
from backend.config import settings

DEFAULT_PREFERENCES: Dict[str, Any] = {
    "profile": {
        "full_name": settings.USER_NAME or "Shivam",
        "email": settings.USER_EMAIL or "shivamaghao0426@gmail.com",
        "bio": "Building consistency & mastering software engineering.",
        "avatar_url": "",
        "created_at": "2026-10-01"
    },
    "appearance": {
        "theme": "dark",          # dark | light | system
        "accent": "#6C63FF",      # #6C63FF | #00C9A7 | #3B82F6 | #F43F5E | #F59E0B
        "layout_density": "comfortable",  # comfortable | compact
        "font_size": "medium"     # small | medium | large
    },
    "notifications": {
        "task_reminders": True,
        "deadline_alerts": True,
        "study_reminders": True,
        "habit_reminders": True,
        "goal_notifications": True,
        "email_notifications": False,
        "browser_push": False
    },
    "productivity": {
        "default_priority": "Medium",
        "default_view": "all",
        "week_start": "Monday",
        "daily_task_target": settings.DAILY_TARGET_TASKS,
        "daily_study_target_hours": 4,
        "pomodoro_focus_min": 25,
        "short_break_min": 5,
        "long_break_min": 15,
        "auto_start_break": False
    }
}


def init_settings_table():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_preferences (
        user_id TEXT PRIMARY KEY,
        preferences_json TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)
    conn.commit()
    conn.close()


def get_preferences(user_id: str = None) -> Dict[str, Any]:
    init_settings_table()
    uid = user_id or settings.DEFAULT_USER_ID
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT preferences_json, updated_at FROM user_preferences WHERE user_id = ?", (uid,))
    row = cur.fetchone()
    conn.close()

    if row:
        try:
            saved = json.loads(row["preferences_json"])
            # Deep merge with defaults so new keys always exist
            merged = {}
            for sec, def_vals in DEFAULT_PREFERENCES.items():
                merged[sec] = {**def_vals, **(saved.get(sec) or {})}
            merged["updated_at"] = row["updated_at"]
            return merged
        except Exception:
            pass

    return {**DEFAULT_PREFERENCES, "updated_at": datetime.now().isoformat()}


def save_preferences(data: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    init_settings_table()
    uid = user_id or settings.DEFAULT_USER_ID
    current = get_preferences(uid)

    for sec in ["profile", "appearance", "notifications", "productivity"]:
        if sec in data and isinstance(data[sec], dict):
            current[sec] = {**current.get(sec, DEFAULT_PREFERENCES[sec]), **data[sec]}

    # Sync runtime settings
    if current["profile"].get("full_name"):
        settings.USER_NAME = current["profile"]["full_name"]
    if current["profile"].get("email"):
        settings.USER_EMAIL = current["profile"]["email"]
    if current["productivity"].get("daily_task_target"):
        settings.DAILY_TARGET_TASKS = int(current["productivity"]["daily_task_target"])

    now_str = datetime.now().isoformat()
    payload = {k: current[k] for k in ["profile", "appearance", "notifications", "productivity"]}

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO user_preferences (user_id, preferences_json, updated_at)
    VALUES (?, ?, ?)
    ON CONFLICT(user_id) DO UPDATE SET
        preferences_json = excluded.preferences_json,
        updated_at = excluded.updated_at
    """, (uid, json.dumps(payload), now_str))
    conn.commit()
    conn.close()
    return {**payload, "updated_at": now_str}


def reset_preferences(user_id: str = None) -> Dict[str, Any]:
    init_settings_table()
    uid = user_id or settings.DEFAULT_USER_ID
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM user_preferences WHERE user_id = ?", (uid,))
    conn.commit()
    conn.close()
    return get_preferences(uid)
