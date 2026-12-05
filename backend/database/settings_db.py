import json
from datetime import datetime
from typing import Dict, Any
from backend.database.db import get_connection
from backend.database.supabase_client import get_supabase_client
from backend.database.auth_context import get_effective_user_id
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


def _merge_preferences(saved: Dict[str, Any], updated_at: str) -> Dict[str, Any]:
    merged = {}
    for sec, def_vals in DEFAULT_PREFERENCES.items():
        merged[sec] = {**def_vals, **(saved.get(sec) or {})}
    if isinstance(saved.get("mdm_subject_links"), dict):
        merged["mdm_subject_links"] = dict(saved["mdm_subject_links"])
    else:
        merged["mdm_subject_links"] = {}
    if isinstance(saved.get("daily_timetable"), list):
        merged["daily_timetable"] = list(saved["daily_timetable"])
    if isinstance(saved.get("practical_checklist"), dict):
        merged["practical_checklist"] = dict(saved["practical_checklist"])
    if isinstance(saved.get("revision_intervals"), list):
        merged["revision_intervals"] = list(saved["revision_intervals"])
    if isinstance(saved.get("course_syllabus_links"), list):
        merged["course_syllabus_links"] = list(saved["course_syllabus_links"])
    if isinstance(saved.get("task_meta"), dict):
        merged["task_meta"] = dict(saved["task_meta"])
    if isinstance(saved.get("sem5_exam_meta"), dict):
        merged["sem5_exam_meta"] = dict(saved["sem5_exam_meta"])
    if isinstance(saved.get("sem5_seed_version"), str):
        merged["sem5_seed_version"] = saved["sem5_seed_version"]
    if isinstance(saved.get("daily_notification_settings"), dict):
        merged["daily_notification_settings"] = dict(saved["daily_notification_settings"])
    merged["updated_at"] = updated_at
    return merged


def get_preferences(user_id: str = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    client = get_supabase_client()
    if client:
        try:
            res = client.table("user_preferences").select("preferences_json, updated_at").eq("user_id", uid).limit(1).execute()
            if res.data:
                row = res.data[0]
                saved = row.get("preferences_json") or {}
                if isinstance(saved, str):
                    saved = json.loads(saved)
                return _merge_preferences(saved, row.get("updated_at") or datetime.now().isoformat())
        except Exception:
            pass

    init_settings_table()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT preferences_json, updated_at FROM user_preferences WHERE user_id = ?", (uid,))
    row = cur.fetchone()
    conn.close()

    if row:
        try:
            saved = json.loads(row["preferences_json"])
            return _merge_preferences(saved, row["updated_at"])
        except Exception:
            pass

    return {**DEFAULT_PREFERENCES, "updated_at": datetime.now().isoformat()}


def save_preferences(data: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    current = get_preferences(uid)

    for sec in ["profile", "appearance", "notifications", "productivity"]:
        if sec in data and isinstance(data[sec], dict):
            current[sec] = {**current.get(sec, DEFAULT_PREFERENCES[sec]), **data[sec]}

    if "mdm_subject_links" in data and isinstance(data["mdm_subject_links"], dict):
        current["mdm_subject_links"] = dict(data["mdm_subject_links"])
    if "daily_timetable" in data and isinstance(data["daily_timetable"], list):
        current["daily_timetable"] = list(data["daily_timetable"])
    if "practical_checklist" in data and isinstance(data["practical_checklist"], dict):
        current["practical_checklist"] = dict(data["practical_checklist"])
    if "revision_intervals" in data and isinstance(data["revision_intervals"], list):
        current["revision_intervals"] = list(data["revision_intervals"])
    if "course_syllabus_links" in data and isinstance(data["course_syllabus_links"], list):
        current["course_syllabus_links"] = list(data["course_syllabus_links"])
    if "task_meta" in data and isinstance(data["task_meta"], dict):
        current["task_meta"] = dict(data["task_meta"])
    if "sem5_exam_meta" in data and isinstance(data["sem5_exam_meta"], dict):
        current["sem5_exam_meta"] = dict(data["sem5_exam_meta"])
    if "sem5_seed_version" in data and isinstance(data["sem5_seed_version"], str):
        current["sem5_seed_version"] = data["sem5_seed_version"]
    if "daily_notification_settings" in data and isinstance(data["daily_notification_settings"], dict):
        current["daily_notification_settings"] = dict(data["daily_notification_settings"])

    # Sync runtime settings
    if current["profile"].get("full_name"):
        settings.USER_NAME = current["profile"]["full_name"]
    if current["profile"].get("email"):
        settings.USER_EMAIL = current["profile"]["email"]
    if current["productivity"].get("daily_task_target"):
        settings.DAILY_TARGET_TASKS = int(current["productivity"]["daily_task_target"])

    now_str = datetime.now().isoformat()
    payload = {k: current[k] for k in ["profile", "appearance", "notifications", "productivity"]}
    if isinstance(current.get("mdm_subject_links"), dict):
        payload["mdm_subject_links"] = current["mdm_subject_links"]
    if isinstance(current.get("daily_timetable"), list):
        payload["daily_timetable"] = current["daily_timetable"]
    if isinstance(current.get("practical_checklist"), dict):
        payload["practical_checklist"] = current["practical_checklist"]
    if isinstance(current.get("revision_intervals"), list):
        payload["revision_intervals"] = current["revision_intervals"]
    if isinstance(current.get("course_syllabus_links"), list):
        payload["course_syllabus_links"] = current["course_syllabus_links"]
    if isinstance(current.get("task_meta"), dict):
        payload["task_meta"] = current["task_meta"]
    if isinstance(current.get("sem5_exam_meta"), dict):
        payload["sem5_exam_meta"] = current["sem5_exam_meta"]
    if isinstance(current.get("sem5_seed_version"), str):
        payload["sem5_seed_version"] = current["sem5_seed_version"]
    if isinstance(current.get("daily_notification_settings"), dict):
        payload["daily_notification_settings"] = current["daily_notification_settings"]

    client = get_supabase_client()
    if client:
        try:
            client.table("user_preferences").upsert({
                "user_id": uid,
                "preferences_json": payload,
                "updated_at": now_str
            }).execute()
        except Exception:
            pass

    init_settings_table()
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
    uid = get_effective_user_id(user_id)
    client = get_supabase_client()
    if client:
        try:
            client.table("user_preferences").delete().eq("user_id", uid).execute()
        except Exception:
            pass

    init_settings_table()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM user_preferences WHERE user_id = ?", (uid,))
    conn.commit()
    conn.close()
    return get_preferences(uid)
