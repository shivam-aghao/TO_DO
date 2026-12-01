import json
import uuid
import logging
from datetime import datetime, date, timedelta, timezone
from typing import List, Dict, Any, Optional

from backend.database.db import get_connection
from backend.database.supabase_client import get_supabase_client
from backend.database.auth_context import get_effective_user_id
from backend.database import settings_db

try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))

logger = logging.getLogger("taskflow.course_tracker")

COURSE_NAME = "Web Development"
TARGET_COMPLETION_DATE = "2026-12-09"

WEBDEV_TITLES_35_TO_72 = [
    "Backend 1 (Node.js)",
    "Backend 2 (Node + Express)",
    "Backend 3 (EJS)",
    "Miscellaneous",
    "Backend 4 (REST)",
    "Starting with SQL",
    "SQL (Part 2)",
    "Backend 5 (Node with SQL)",
    "Installation of MongoDB",
    "MongoDB (Part 1)",
    "MongoDB (Part 2)",
    "MongoDB with Express",
    "Project - Phase 1 (Part a)",
    "Project - Phase 1 (Part b)",
    "Backend 6 (Middlewares)",
    "Backend 7 (Errors)",
    "Project - Phase 2 (Part a)",
    "Database Relationships",
    "Project - Phase 2 (Part a)",
    "Project - Phase 2 (Part b)",
    "Project - Phase 2 (Part c)",
    "Project - Phase 2 (Part d)",
    "Project - Phase 2 (Part e)",
    "Project - Phase 3 (Part a)",
    "Project - Phase 3 (Part b)",
    "Project - Phase 3 (Part c)",
    "Project - Phase 3 (Part d)",
    "React (Part 1)",
    "React (Part 2)",
    "React (Part 3)",
    "React (Part 4)",
    "Miscellaneous",
    "React (Part 5)",
    "React (Part 6)",
    "React (Major-Project)",
    "Tailwind",
    "Supplement: Redux & Redux Toolkit",
    "Certificate of Completion",
]

INITIAL_LECTURE_SCHEDULE = [
    ("2026-12-02", 5),
    ("2026-12-03", 5),
    ("2026-12-04", 5),
    ("2026-12-05", 5),
    ("2026-12-06", 5),
    ("2026-12-07", 4),
    ("2026-12-08", 5),
    ("2026-12-09", 4),
]

DEFAULT_DAILY_TIMETABLE = [
    {"id": "slot_1", "start": "05:45", "end": "06:00", "activity": "Wake up", "category": "Routine", "protected": True},
    {"id": "slot_2", "start": "06:00", "end": "08:30", "activity": "Web Development lectures", "category": "WebDev", "protected": False},
    {"id": "slot_3", "start": "08:30", "end": "09:00", "activity": "Breakfast", "category": "Routine", "protected": True},
    {"id": "slot_4", "start": "09:00", "end": "10:30", "activity": "Semester exam preparation", "category": "Exam", "protected": False},
    {"id": "slot_5", "start": "10:30", "end": "11:00", "activity": "Get ready", "category": "Routine", "protected": True},
    {"id": "slot_6", "start": "11:00", "end": "18:00", "activity": "College", "category": "College", "protected": True},
    {"id": "slot_7", "start": "18:00", "end": "18:45", "activity": "Exercise / break", "category": "Health", "protected": True},
    {"id": "slot_8", "start": "18:45", "end": "20:00", "activity": "Web Development lectures", "category": "WebDev", "protected": False},
    {"id": "slot_9", "start": "20:00", "end": "20:45", "activity": "Dinner", "category": "Routine", "protected": True},
    {"id": "slot_10", "start": "20:45", "end": "21:45", "activity": "Exam revision and question practice", "category": "Revision", "protected": False},
    {"id": "slot_11", "start": "21:45", "end": "22:15", "activity": "Coding practice or notes", "category": "Practice", "protected": False},
    {"id": "slot_12", "start": "22:30", "end": "05:45", "activity": "Sleep", "category": "Sleep", "protected": True},
]

_SB_READY_CACHE: Dict[str, bool] = {}


def ist_today() -> date:
    try:
        return datetime.now(IST_TZ).date()
    except Exception:
        return (datetime.utcnow() + timedelta(hours=5, minutes=30)).date()


def ist_now_iso() -> str:
    try:
        return datetime.now(IST_TZ).isoformat()
    except Exception:
        return (datetime.utcnow() + timedelta(hours=5, minutes=30)).isoformat()


def _sb_ready(table_name: str = "course_lectures") -> bool:
    if table_name in _SB_READY_CACHE:
        return _SB_READY_CACHE[table_name]
    sb = get_supabase_client()
    if not sb:
        return False
    try:
        sb.table(table_name).select("id").limit(1).execute()
        _SB_READY_CACHE[table_name] = True
        return True
    except Exception:
        _SB_READY_CACHE[table_name] = False
        return False


def init_course_tables():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS course_lectures (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        course_name TEXT NOT NULL DEFAULT 'Web Development Course',
        lecture_number INTEGER NOT NULL,
        title TEXT NOT NULL,
        planned_date TEXT,
        status TEXT NOT NULL DEFAULT 'Pending',
        actual_duration_minutes INTEGER NOT NULL DEFAULT 0,
        coding_practice_done INTEGER NOT NULL DEFAULT 0,
        notes TEXT DEFAULT '',
        completed_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)
    conn.commit()
    conn.close()


def _build_initial_72_lectures(uid: str) -> List[Dict[str, Any]]:
    now_iso = ist_now_iso()
    date_queue: List[str] = []
    for d_str, cnt in INITIAL_LECTURE_SCHEDULE:
        date_queue.extend([d_str] * cnt)

    rows: List[Dict[str, Any]] = []
    for num in range(1, 73):
        is_done = num <= 34
        pdate = None if is_done else (date_queue[num - 35] if (num - 35) < len(date_queue) else TARGET_COMPLETION_DATE)
        title = f"Lecture {num}" if num <= 34 else WEBDEV_TITLES_35_TO_72[num - 35]
        rows.append({
            "id": str(uuid.uuid4()),
            "user_id": uid,
            "course_name": COURSE_NAME,
            "lecture_number": num,
            "title": title,
            "planned_date": pdate,
            "status": "Completed" if is_done else "Pending",
            "actual_duration_minutes": 75 if is_done else 0,
            "coding_practice_done": 1 if is_done else 0,
            "notes": "",
            "completed_at": now_iso if is_done else None,
            "created_at": now_iso,
            "updated_at": now_iso,
        })
    return rows


def _reconcile_existing_webdev_72(uid: str) -> None:
    """Safely reconciles untouched placeholder Lecture 35..80 rows to the 72-lecture curriculum without overwriting edits."""
    if _sb_ready("course_lectures"):
        sb = get_supabase_client()
        rows = sb.table("course_lectures").select("id, lecture_number, title, status, notes, course_name").eq("user_id", uid).execute().data or []
        for r in rows:
            num = int(r.get("lecture_number") or 0)
            cname = (r.get("course_name") or "").lower()
            if "web development" not in cname:
                continue
            if num > 72 and r.get("title") == f"Lecture {num}" and r.get("status") == "Pending" and not (r.get("notes") or ""):
                sb.table("course_lectures").delete().eq("id", r["id"]).eq("user_id", uid).execute()
            elif 35 <= num <= 72 and r.get("title") == f"Lecture {num}":
                sb.table("course_lectures").update({"title": WEBDEV_TITLES_35_TO_72[num - 35]}).eq("id", r["id"]).eq("user_id", uid).execute()
        return

    init_course_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, lecture_number, title, status, notes, course_name FROM course_lectures WHERE user_id = ?", (uid,))
    for r in cur.fetchall():
        num = int(r["lecture_number"] or 0)
        cname = (r["course_name"] or "").lower()
        if "web development" not in cname:
            continue
        if num > 72 and r["title"] == f"Lecture {num}" and r["status"] == "Pending" and not (r["notes"] or ""):
            cur.execute("DELETE FROM course_lectures WHERE id = ? AND user_id = ?", (r["id"], uid))
        elif 35 <= num <= 72 and r["title"] == f"Lecture {num}":
            cur.execute("UPDATE course_lectures SET title = ? WHERE id = ? AND user_id = ?", (WEBDEV_TITLES_35_TO_72[num - 35], r["id"], uid))
    conn.commit()
    conn.close()


def seed_course_lectures(user_id: Optional[str] = None) -> None:
    """Idempotently seeds 72 Web Development lectures (1-34 Completed, 35-72 Pending) if none exist for user."""
    uid = get_effective_user_id(user_id)
    if _sb_ready("course_lectures"):
        sb = get_supabase_client()
        existing = sb.table("course_lectures").select("id").eq("user_id", uid).limit(1).execute().data or []
        if existing:
            _reconcile_existing_webdev_72(uid)
            return
        rows = _build_initial_72_lectures(uid)
        try:
            sb.table("course_lectures").upsert(rows, on_conflict="user_id,course_name,lecture_number").execute()
            return
        except Exception as exc:
            logger.warning(f"Supabase lecture seed failed, falling back to SQLite: {exc}")

    init_course_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM course_lectures WHERE user_id = ?", (uid,))
    if cur.fetchone()[0] > 0:
        conn.close()
        _reconcile_existing_webdev_72(uid)
        return

    rows = _build_initial_72_lectures(uid)
    for r in rows:
        cur.execute("""
        INSERT INTO course_lectures (
            id, user_id, course_name, lecture_number, title, planned_date, status,
            actual_duration_minutes, coding_practice_done, notes, completed_at, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            r["id"], r["user_id"], r["course_name"], r["lecture_number"], r["title"], r["planned_date"],
            r["status"], r["actual_duration_minutes"], r["coding_practice_done"], r["notes"],
            r["completed_at"], r["created_at"], r["updated_at"]
        ))
    conn.commit()
    conn.close()


def get_lectures(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    seed_course_lectures(uid)
    if _sb_ready("course_lectures"):
        sb = get_supabase_client()
        rows = sb.table("course_lectures").select("*").eq("user_id", uid).order("lecture_number").execute().data or []
        return rows

    init_course_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM course_lectures WHERE user_id = ? ORDER BY lecture_number ASC", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def update_lecture(lecture_id: str, data: Dict[str, Any], user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    allowed = {"title", "planned_date", "status", "actual_duration_minutes", "coding_practice_done", "notes"}
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return None
    updates["updated_at"] = now_iso
    if "status" in updates:
        updates["completed_at"] = now_iso if updates["status"] == "Completed" else None

    if _sb_ready("course_lectures"):
        sb = get_supabase_client()
        existing = sb.table("course_lectures").select("*").eq("id", lecture_id).eq("user_id", uid).limit(1).execute().data
        if not existing:
            return None
        res = sb.table("course_lectures").update(updates).eq("id", lecture_id).eq("user_id", uid).execute()
        return res.data[0] if res.data else {**existing[0], **updates}

    init_course_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM course_lectures WHERE id = ? AND user_id = ?", (lecture_id, uid))
    row = cur.fetchone()
    if not row:
        conn.close()
        return None
    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    cur.execute(f"UPDATE course_lectures SET {set_clause} WHERE id = ? AND user_id = ?", (*updates.values(), lecture_id, uid))
    conn.commit()
    cur.execute("SELECT * FROM course_lectures WHERE id = ?", (lecture_id,))
    updated = dict(cur.fetchone())
    conn.close()
    return updated


def reschedule_incomplete_lectures(daily_target: int = 7, start_date: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
    """Redistributes all incomplete lectures evenly starting from start_date (default: today)."""
    uid = get_effective_user_id(user_id)
    lectures = get_lectures(uid)
    pending = [l for l in lectures if l.get("status") != "Completed"]
    if not pending:
        return {"rescheduled_count": 0}

    base = ist_today()
    if start_date:
        try:
            base = datetime.strptime(start_date[:10], "%Y-%m-%d").date()
        except Exception:
            pass

    target_per_day = max(1, min(15, int(daily_target or 7)))
    updated_count = 0
    for idx, lec in enumerate(pending):
        day_offset = idx // target_per_day
        new_date = (base + timedelta(days=day_offset)).isoformat()
        if lec.get("planned_date") != new_date:
            update_lecture(lec["id"], {"planned_date": new_date}, user_id=uid)
            updated_count += 1
    return {"rescheduled_count": updated_count, "start_date": base.isoformat(), "daily_target": target_per_day}


def get_course_overview(user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    lectures = get_lectures(uid)
    today = ist_today()
    today_str = today.isoformat()

    total = len(lectures)
    completed = [l for l in lectures if l.get("status") == "Completed"]
    pending = [l for l in lectures if l.get("status") != "Completed"]
    comp_count = len(completed)
    rem_count = len(pending)
    pct = round((comp_count / total) * 100, 1) if total > 0 else 0.0

    today_lectures = [l for l in lectures if (l.get("planned_date") or "")[:10] == today_str]
    today_pending = [l for l in today_lectures if l.get("status") != "Completed"]
    overdue = [l for l in pending if l.get("planned_date") and l["planned_date"][:10] < today_str]

    target_dt = datetime.strptime(TARGET_COMPLETION_DATE, "%Y-%m-%d").date()
    days_remaining = max(1, (target_dt - today).days + 1)
    required_daily_rate = round(rem_count / days_remaining, 1) if rem_count > 0 else 0.0

    on_schedule = len(overdue) == 0
    if rem_count == 0:
        schedule_msg = "All 80 Web Development lectures completed!"
    elif overdue:
        schedule_msg = (
            f"{len(overdue)} missed lecture(s) from earlier dates. "
            f"Suggested pace: {required_daily_rate} lectures/day to finish by 9 Dec 2026."
        )
    else:
        schedule_msg = f"On schedule to complete all 80 lectures by 9 Dec 2026 ({required_daily_rate}/day avg needed)."

    # Group daily plan summary
    by_date: Dict[str, Dict[str, Any]] = {}
    for l in lectures:
        pd = (l.get("planned_date") or "")[:10]
        if not pd:
            continue
        entry = by_date.setdefault(pd, {"date": pd, "target": 0, "completed": 0, "pending": 0})
        entry["target"] += 1
        if l.get("status") == "Completed":
            entry["completed"] += 1
        else:
            entry["pending"] += 1

    daily_plan = sorted(by_date.values(), key=lambda x: x["date"])

    return {
        "course_name": COURSE_NAME,
        "total_lectures": total,
        "completed_lectures": comp_count,
        "remaining_lectures": rem_count,
        "completion_pct": pct,
        "target_completion_date": TARGET_COMPLETION_DATE,
        "estimated_remaining_hours_min": round(rem_count * 1.0, 1),
        "estimated_remaining_hours_max": round(rem_count * 1.5, 1),
        "today_date": today_str,
        "today_target_count": len(today_lectures),
        "today_completed_count": len(today_lectures) - len(today_pending),
        "today_lectures": today_lectures,
        "overdue_count": len(overdue),
        "overdue_lectures": overdue,
        "on_schedule": on_schedule,
        "required_daily_rate": required_daily_rate,
        "schedule_status_text": schedule_msg,
        "daily_plan": daily_plan,
        "lectures": lectures,
    }


def _hhmm_to_minutes(hhmm: str) -> int:
    try:
        parts = hhmm.strip().split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return 0


def _analyze_timetable_workload(slots: List[Dict[str, Any]]) -> Dict[str, Any]:
    study_cats = {"webdev", "exam", "revision", "practice", "study"}
    study_minutes = 0
    sleep_minutes = 435  # default 7h15m
    warnings: List[str] = []

    for s in slots:
        st = _hhmm_to_minutes(s.get("start", "00:00"))
        en = _hhmm_to_minutes(s.get("end", "00:00"))
        dur = (en - st) if en >= st else ((24 * 60 - st) + en)
        cat = (s.get("category") or "").strip().lower()
        act = (s.get("activity") or "").strip().lower()
        if cat == "sleep" or "sleep" in act:
            sleep_minutes = dur
            if st > 23 * 60 or st < 4 * 60:
                warnings.append("Sleep starts past 11:00 PM — protect your sleep schedule.")
            if dur < 390:
                warnings.append(f"Sleep duration is only {round(dur/60, 1)}h (< 6.5h recommended).")
        elif cat in study_cats:
            study_minutes += dur

    if study_minutes > 540:
        warnings.append(f"Scheduled study workload is {round(study_minutes/60, 1)}h/day (> 9h). Risk of burnout!")

    return {
        "total_study_hours": round(study_minutes / 60.0, 2),
        "sleep_hours": round(sleep_minutes / 60.0, 2),
        "warnings": warnings,
    }


def get_daily_timetable(user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    prefs = settings_db.get_preferences(uid) or {}
    saved = prefs.get("daily_timetable")
    slots = saved if isinstance(saved, list) and len(saved) > 0 else DEFAULT_DAILY_TIMETABLE
    return {
        "slots": slots,
        **_analyze_timetable_workload(slots),
    }


def save_daily_timetable(slots: List[Dict[str, Any]], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    clean_slots = []
    for i, s in enumerate(slots):
        clean_slots.append({
            "id": str(s.get("id") or f"slot_{i+1}"),
            "start": str(s.get("start") or "06:00")[:5],
            "end": str(s.get("end") or "07:00")[:5],
            "activity": str(s.get("activity") or "Study block").strip(),
            "category": str(s.get("category") or "Study").strip(),
            "protected": bool(s.get("protected", False)),
        })
    settings_db.save_preferences({"daily_timetable": clean_slots}, user_id=uid)
    return {
        "slots": clean_slots,
        **_analyze_timetable_workload(clean_slots),
    }
