import re
import uuid
import logging
from urllib.parse import urlparse
from datetime import datetime, date, timedelta, timezone
from typing import List, Dict, Any, Optional

from backend.database.db import get_connection
from backend.database.supabase_client import get_supabase_client
from backend.database.auth_context import get_effective_user_id
from backend.database import course_tracker_db, settings_db

try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))

logger = logging.getLogger("taskflow.courses")

_SB_READY_CACHE: Dict[str, bool] = {}

TIMESTAMP_RE = re.compile(r"^(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)$")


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


def validate_timestamp(ts: str) -> str:
    clean = (ts or "").strip()
    if not clean:
        raise ValueError("Timestamp cannot be empty (use MM:SS or HH:MM:SS)")
    m = TIMESTAMP_RE.match(clean)
    if not m:
        raise ValueError(f"Invalid timestamp '{clean}'. Use MM:SS (e.g. 05:30) or HH:MM:SS (e.g. 01:15:30).")
    if m.group(1) is not None and int(m.group(2)) >= 60:
        raise ValueError(f"Invalid minutes in timestamp '{clean}'.")
    return clean


def validate_url(url: str) -> str:
    clean = (url or "").strip()
    if not clean:
        return ""
    parsed = urlparse(clean)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid URL '{clean}'. Must start with http:// or https://")
    return clean


def _sb_ready(table_name: str) -> bool:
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


def init_courses_tables():
    course_tracker_db.init_course_tables()
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS courses (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        name TEXT NOT NULL,
        instructor TEXT DEFAULT '',
        platform TEXT DEFAULT 'YouTube',
        description TEXT DEFAULT '',
        course_url TEXT DEFAULT '',
        thumbnail_url TEXT DEFAULT '',
        total_lectures INTEGER NOT NULL DEFAULT 0,
        avg_lecture_minutes INTEGER NOT NULL DEFAULT 75,
        start_date TEXT,
        target_date TEXT,
        priority TEXT NOT NULL DEFAULT 'High',
        status TEXT NOT NULL DEFAULT 'In Progress',
        last_lecture_id TEXT,
        last_watched_timestamp TEXT DEFAULT '',
        last_accessed_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    cur.execute("PRAGMA table_info(course_lectures)")
    lec_cols = {r[1] for r in cur.fetchall()}
    extra_cols = [
        ("course_id", "TEXT"),
        ("video_url", "TEXT DEFAULT ''"),
        ("start_timestamp", "TEXT DEFAULT ''"),
        ("end_timestamp", "TEXT DEFAULT ''"),
        ("total_duration_minutes", "INTEGER NOT NULL DEFAULT 75"),
        ("estimated_minutes", "INTEGER NOT NULL DEFAULT 75"),
        ("scheduled_start_time", "TEXT DEFAULT ''"),
        ("scheduled_end_time", "TEXT DEFAULT ''"),
        ("attachments", "TEXT DEFAULT ''"),
        ("difficulty", "TEXT DEFAULT 'Medium'"),
        ("last_watched_timestamp", "TEXT DEFAULT ''"),
        ("last_accessed_at", "TEXT"),
        ("sort_order", "INTEGER NOT NULL DEFAULT 0"),
    ]
    for cname, ctype in extra_cols:
        if cname not in lec_cols:
            cur.execute(f"ALTER TABLE course_lectures ADD COLUMN {cname} {ctype}")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS lecture_timestamps (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        lecture_id TEXT NOT NULL,
        title TEXT NOT NULL,
        start_time TEXT NOT NULL,
        notes TEXT DEFAULT '',
        sort_order INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS course_schedule (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        course_id TEXT NOT NULL,
        lecture_id TEXT,
        activity_type TEXT NOT NULL DEFAULT 'Lecture',
        title TEXT NOT NULL,
        scheduled_date TEXT NOT NULL,
        start_time TEXT DEFAULT '06:00',
        end_time TEXT DEFAULT '08:30',
        duration_minutes INTEGER NOT NULL DEFAULT 75,
        completed INTEGER NOT NULL DEFAULT 0,
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS course_notes (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        course_id TEXT NOT NULL,
        lecture_id TEXT,
        title TEXT NOT NULL,
        content TEXT DEFAULT '',
        key_concepts TEXT DEFAULT '',
        coding_exercises TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS course_revisions (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        course_id TEXT NOT NULL,
        lecture_id TEXT,
        revision_date TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending',
        notes TEXT DEFAULT '',
        important_timestamps TEXT DEFAULT '',
        key_concepts TEXT DEFAULT '',
        coding_exercises TEXT DEFAULT '',
        completed_at TEXT,
        created_at TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS course_learning_history (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        course_id TEXT NOT NULL,
        lecture_id TEXT,
        event_type TEXT NOT NULL DEFAULT 'lecture_accessed',
        duration_minutes INTEGER NOT NULL DEFAULT 0,
        watched_timestamp TEXT DEFAULT '',
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """)

    conn.commit()
    conn.close()


def seed_default_webdev_course(user_id: Optional[str] = None) -> None:
    """Ensures the user's Web Development course (80 lectures: 1-34 completed, 35-80 pending) exists without overwriting."""
    uid = get_effective_user_id(user_id)
    course_tracker_db.seed_course_lectures(uid)

    now_iso = ist_now_iso()
    if _sb_ready("courses"):
        sb = get_supabase_client()
        existing = sb.table("courses").select("id").eq("user_id", uid).eq("name", "Web Development").limit(1).execute().data or []
        if not existing:
            cobj = {
                "id": str(uuid.uuid4()),
                "user_id": uid,
                "name": "Web Development",
                "instructor": "",
                "platform": "YouTube",
                "description": "72-lecture full-stack Web Development course",
                "course_url": "",
                "thumbnail_url": "",
                "total_lectures": 72,
                "avg_lecture_minutes": 75,
                "start_date": "2026-11-01",
                "target_date": "2026-12-09",
                "priority": "High",
                "status": "In Progress",
                "created_at": now_iso,
                "updated_at": now_iso,
            }
            res = sb.table("courses").insert(cobj).execute()
            cid = res.data[0]["id"] if res.data else cobj["id"]
        else:
            cid = existing[0]["id"]

        if _sb_ready("course_lectures"):
            try:
                sb.table("course_lectures").update({"course_id": cid}).eq("user_id", uid).is_("course_id", "null").execute()
            except Exception:
                pass
        return

    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM courses WHERE user_id = ? AND lower(name) = 'web development'", (uid,))
    row = cur.fetchone()
    if row:
        cid = row[0]
    else:
        cid = str(uuid.uuid4())
        cur.execute("""
        INSERT INTO courses (
            id, user_id, name, instructor, platform, description, course_url, thumbnail_url,
            total_lectures, avg_lecture_minutes, start_date, target_date, priority, status,
            created_at, updated_at
        ) VALUES (?, ?, ?, '', 'YouTube', '72-lecture full-stack Web Development course', '', '', 72, 75, '2026-11-01', '2026-12-09', 'High', 'In Progress', ?, ?)
        """, (cid, uid, "Web Development", now_iso, now_iso))

    cur.execute("UPDATE course_lectures SET course_id = ? WHERE user_id = ? AND (course_id IS NULL OR course_id = '')", (cid, uid))
    conn.commit()
    conn.close()


def _get_all_lectures_raw(uid: str) -> List[Dict[str, Any]]:
    if _sb_ready("course_lectures"):
        sb = get_supabase_client()
        return sb.table("course_lectures").select("*").eq("user_id", uid).order("lecture_number").execute().data or []
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM course_lectures WHERE user_id = ? ORDER BY sort_order ASC, lecture_number ASC", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_courses(status_filter: Optional[str] = None, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    seed_default_webdev_course(uid)

    if _sb_ready("courses"):
        sb = get_supabase_client()
        q = sb.table("courses").select("*").eq("user_id", uid)
        if status_filter and status_filter.lower() != "all":
            q = q.eq("status", status_filter)
        courses = q.order("created_at").execute().data or []
    else:
        init_courses_tables()
        conn = get_connection()
        cur = conn.cursor()
        if status_filter and status_filter.lower() != "all":
            cur.execute("SELECT * FROM courses WHERE user_id = ? AND status = ? ORDER BY created_at ASC", (uid, status_filter))
        else:
            cur.execute("SELECT * FROM courses WHERE user_id = ? ORDER BY created_at ASC", (uid,))
        courses = [dict(r) for r in cur.fetchall()]
        conn.close()

    all_lecs = _get_all_lectures_raw(uid)
    by_course: Dict[str, List[Dict[str, Any]]] = {}
    for l in all_lecs:
        cid = l.get("course_id") or ""
        by_course.setdefault(cid, []).append(l)

    today_str = ist_today().isoformat()
    for c in courses:
        lecs = by_course.get(c["id"], [])
        tot = len(lecs) if lecs else int(c.get("total_lectures") or 0)
        comp = sum(1 for l in lecs if l.get("status") == "Completed")
        rem = max(0, tot - comp)
        pct = round((comp / tot) * 100, 1) if tot > 0 else 0.0
        overdue = sum(1 for l in lecs if l.get("status") != "Completed" and l.get("planned_date") and l["planned_date"][:10] < today_str)
        upcoming = sum(1 for l in lecs if l.get("status") != "Completed" and l.get("planned_date") and l["planned_date"][:10] >= today_str)
        rem_mins = sum(int(l.get("estimated_minutes") or c.get("avg_lecture_minutes") or 75) for l in lecs if l.get("status") != "Completed")
        if not lecs and rem > 0:
            rem_mins = rem * int(c.get("avg_lecture_minutes") or 75)

        c["total_lectures"] = tot
        c["completed_lectures"] = comp
        c["remaining_lectures"] = rem
        c["completion_pct"] = pct
        c["overdue_lectures"] = overdue
        c["upcoming_lectures"] = upcoming
        c["estimated_remaining_hours"] = round(rem_mins / 60.0, 1)

    return courses


def create_course(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    cid = str(uuid.uuid4())
    clean_name = data["name"].strip()
    existing_same = [c for c in get_courses(user_id=uid) if (c.get("name") or "").strip().lower() == clean_name.lower()]
    if existing_same:
        raise ValueError(f"Course '{clean_name}' already exists in your account.")

    clean_url = validate_url(data.get("course_url") or "")
    clean_thumb = validate_url(data.get("thumbnail_url") or "")
    init_count = max(0, min(500, int(data.get("total_lectures") or 0)))
    init_done = max(0, min(init_count, int(data.get("completed_lectures") or 0)))

    obj = {
        "id": cid,
        "user_id": uid,
        "name": clean_name,
        "instructor": (data.get("instructor") or "").strip(),
        "platform": (data.get("platform") or "YouTube").strip(),
        "description": (data.get("description") or "").strip(),
        "course_url": clean_url,
        "thumbnail_url": clean_thumb,
        "total_lectures": init_count,
        "avg_lecture_minutes": max(5, int(data.get("avg_lecture_minutes") or 60)),
        "start_date": (data.get("start_date") or ist_today().isoformat())[:10],
        "target_date": (data.get("target_date") or "")[:10] or None,
        "priority": data.get("priority") or "High",
        "status": data.get("status") or "In Progress",
        "created_at": now_iso,
        "updated_at": now_iso,
    }

    if _sb_ready("courses"):
        sb = get_supabase_client()
        res = sb.table("courses").insert(obj).execute()
        created = res.data[0] if res.data else obj
    else:
        init_courses_tables()
        conn = get_connection()
        cur = conn.cursor()
        cols = list(obj.keys())
        cur.execute(f"INSERT INTO courses ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", tuple(obj[c] for c in cols))
        conn.commit()
        conn.close()
        created = obj

    # Create initial numbered lectures if total_lectures > 0
    if init_count > 0:
        for num in range(1, init_count + 1):
            create_lecture(created["id"], {
                "lecture_number": num,
                "title": f"Lecture {num}",
                "status": "Completed" if num <= init_done else "Pending",
                "total_duration_minutes": obj["avg_lecture_minutes"],
                "estimated_minutes": obj["avg_lecture_minutes"],
            }, user_id=uid)

    return next((c for c in get_courses(user_id=uid) if c["id"] == created["id"]), created)


def update_course(course_id: str, data: Dict[str, Any], user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    allowed = {"name", "instructor", "platform", "description", "course_url", "thumbnail_url", "avg_lecture_minutes", "start_date", "target_date", "priority", "status"}
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return None
    if "course_url" in updates:
        updates["course_url"] = validate_url(updates["course_url"] or "")
    if "thumbnail_url" in updates:
        updates["thumbnail_url"] = validate_url(updates["thumbnail_url"] or "")
    updates["updated_at"] = ist_now_iso()

    if _sb_ready("courses"):
        sb = get_supabase_client()
        existing = sb.table("courses").select("id").eq("id", course_id).eq("user_id", uid).limit(1).execute().data
        if not existing:
            return None
        sb.table("courses").update(updates).eq("id", course_id).eq("user_id", uid).execute()
    else:
        init_courses_tables()
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id FROM courses WHERE id = ? AND user_id = ?", (course_id, uid))
        if not cur.fetchone():
            conn.close()
            return None
        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        cur.execute(f"UPDATE courses SET {set_clause} WHERE id = ? AND user_id = ?", (*updates.values(), course_id, uid))
        conn.commit()
        conn.close()

    return next((c for c in get_courses(user_id=uid) if c["id"] == course_id), None)


def delete_course(course_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    if _sb_ready("courses"):
        sb = get_supabase_client()
        res = sb.table("courses").delete().eq("id", course_id).eq("user_id", uid).execute()
        return bool(res.data)

    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM course_lectures WHERE course_id = ? AND user_id = ?", (course_id, uid))
    cur.execute("DELETE FROM course_schedule WHERE course_id = ? AND user_id = ?", (course_id, uid))
    cur.execute("DELETE FROM course_notes WHERE course_id = ? AND user_id = ?", (course_id, uid))
    cur.execute("DELETE FROM course_revisions WHERE course_id = ? AND user_id = ?", (course_id, uid))
    cur.execute("DELETE FROM course_learning_history WHERE course_id = ? AND user_id = ?", (course_id, uid))
    cur.execute("DELETE FROM courses WHERE id = ? AND user_id = ?", (course_id, uid))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def get_lecture_timestamps(lecture_id: Optional[str] = None, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    if _sb_ready("lecture_timestamps"):
        sb = get_supabase_client()
        q = sb.table("lecture_timestamps").select("*").eq("user_id", uid)
        if lecture_id:
            q = q.eq("lecture_id", lecture_id)
        return q.order("sort_order").order("start_time").execute().data or []

    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    if lecture_id:
        cur.execute("SELECT * FROM lecture_timestamps WHERE user_id = ? AND lecture_id = ? ORDER BY sort_order ASC, start_time ASC", (uid, lecture_id))
    else:
        cur.execute("SELECT * FROM lecture_timestamps WHERE user_id = ? ORDER BY sort_order ASC, start_time ASC", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_course_lectures(course_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    seed_default_webdev_course(uid)
    lecs = [l for l in _get_all_lectures_raw(uid) if l.get("course_id") == course_id]
    lecs.sort(key=lambda x: (int(x.get("sort_order") or 0), int(x.get("lecture_number") or 0)))

    all_ts = get_lecture_timestamps(user_id=uid)
    ts_by_lec: Dict[str, List[Dict[str, Any]]] = {}
    for t in all_ts:
        ts_by_lec.setdefault(t["lecture_id"], []).append(t)

    for l in lecs:
        l["timestamps"] = ts_by_lec.get(l["id"], [])
    return lecs


def create_lecture(course_id: str, data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    existing = _get_all_lectures_raw(uid)
    course_lecs = [l for l in existing if l.get("course_id") == course_id]
    next_num = int(data.get("lecture_number") or (max([int(l.get("lecture_number") or 0) for l in course_lecs], default=0) + 1))

    # Lookup course name
    cname = "Course"
    for c in get_courses(user_id=uid):
        if c["id"] == course_id:
            cname = c["name"]
            break

    start_ts = validate_timestamp(data["start_timestamp"]) if data.get("start_timestamp") else ""
    end_ts = validate_timestamp(data["end_timestamp"]) if data.get("end_timestamp") else ""
    clean_vurl = validate_url(data.get("video_url") or "")

    obj = {
        "id": str(uuid.uuid4()),
        "user_id": uid,
        "course_id": course_id,
        "course_name": cname,
        "lecture_number": next_num,
        "title": (data.get("title") or f"Lecture {next_num}").strip(),
        "video_url": clean_vurl,
        "start_timestamp": start_ts,
        "end_timestamp": end_ts,
        "total_duration_minutes": int(data.get("total_duration_minutes") or 75),
        "estimated_minutes": int(data.get("estimated_minutes") or 75),
        "planned_date": (data.get("planned_date") or "")[:10] or None,
        "scheduled_start_time": (data.get("scheduled_start_time") or "")[:5],
        "scheduled_end_time": (data.get("scheduled_end_time") or "")[:5],
        "status": data.get("status") or "Pending",
        "actual_duration_minutes": int(data.get("actual_duration_minutes") or 0),
        "coding_practice_done": int(data.get("coding_practice_done") or 0),
        "notes": (data.get("notes") or "").strip(),
        "attachments": (data.get("attachments") or "").strip(),
        "difficulty": data.get("difficulty") or "Medium",
        "last_watched_timestamp": "",
        "sort_order": next_num,
        "completed_at": now_iso if data.get("status") == "Completed" else None,
        "created_at": now_iso,
        "updated_at": now_iso,
    }

    if _sb_ready("course_lectures"):
        sb = get_supabase_client()
        res = sb.table("course_lectures").insert(obj).execute()
        created = res.data[0] if res.data else obj
    else:
        init_courses_tables()
        conn = get_connection()
        cur = conn.cursor()
        cols = list(obj.keys())
        cur.execute(f"INSERT INTO course_lectures ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", tuple(obj[c] for c in cols))
        conn.commit()
        conn.close()
        created = obj

    created["timestamps"] = []
    return created


def update_lecture_full(lecture_id: str, data: Dict[str, Any], user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    allowed = {
        "lecture_number", "title", "video_url", "start_timestamp", "end_timestamp",
        "total_duration_minutes", "estimated_minutes", "planned_date",
        "scheduled_start_time", "scheduled_end_time", "status",
        "actual_duration_minutes", "coding_practice_done", "notes",
        "attachments", "difficulty", "last_watched_timestamp", "sort_order"
    }
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return None
    if updates.get("start_timestamp"):
        updates["start_timestamp"] = validate_timestamp(updates["start_timestamp"])
    if updates.get("end_timestamp"):
        updates["end_timestamp"] = validate_timestamp(updates["end_timestamp"])
    if updates.get("last_watched_timestamp"):
        updates["last_watched_timestamp"] = validate_timestamp(updates["last_watched_timestamp"])
    if "video_url" in updates:
        updates["video_url"] = validate_url(updates["video_url"] or "")

    updates["updated_at"] = now_iso
    if "status" in updates:
        updates["completed_at"] = now_iso if updates["status"] == "Completed" else None

    if _sb_ready("course_lectures"):
        sb = get_supabase_client()
        existing = sb.table("course_lectures").select("*").eq("id", lecture_id).eq("user_id", uid).limit(1).execute().data
        if not existing:
            return None
        res = sb.table("course_lectures").update(updates).eq("id", lecture_id).eq("user_id", uid).execute()
        updated = res.data[0] if res.data else {**existing[0], **updates}
    else:
        init_courses_tables()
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

    if updates.get("status") == "Completed" and updated.get("course_id"):
        _log_history(uid, updated["course_id"], lecture_id, "lecture_completed", int(updated.get("actual_duration_minutes") or updated.get("total_duration_minutes") or 60), updated.get("last_watched_timestamp") or "", updated.get("title") or "")

    updated["timestamps"] = get_lecture_timestamps(lecture_id, user_id=uid)
    return updated


def delete_lecture(lecture_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    if _sb_ready("course_lectures"):
        sb = get_supabase_client()
        res = sb.table("course_lectures").delete().eq("id", lecture_id).eq("user_id", uid).execute()
        return bool(res.data)
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM lecture_timestamps WHERE lecture_id = ? AND user_id = ?", (lecture_id, uid))
    cur.execute("DELETE FROM course_lectures WHERE id = ? AND user_id = ?", (lecture_id, uid))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def add_timestamp(lecture_id: str, title: str, start_time: str, notes: str = "", user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    clean_ts = validate_timestamp(start_time)
    now_iso = ist_now_iso()
    existing = get_lecture_timestamps(lecture_id, user_id=uid)
    obj = {
        "id": str(uuid.uuid4()),
        "user_id": uid,
        "lecture_id": lecture_id,
        "title": title.strip(),
        "start_time": clean_ts,
        "notes": (notes or "").strip(),
        "sort_order": len(existing) + 1,
        "created_at": now_iso,
    }
    if _sb_ready("lecture_timestamps"):
        sb = get_supabase_client()
        res = sb.table("lecture_timestamps").insert(obj).execute()
        return res.data[0] if res.data else obj
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cols = list(obj.keys())
    cur.execute(f"INSERT INTO lecture_timestamps ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", tuple(obj[c] for c in cols))
    conn.commit()
    conn.close()
    return obj


def delete_timestamp(ts_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    if _sb_ready("lecture_timestamps"):
        sb = get_supabase_client()
        res = sb.table("lecture_timestamps").delete().eq("id", ts_id).eq("user_id", uid).execute()
        return bool(res.data)
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM lecture_timestamps WHERE id = ? AND user_id = ?", (ts_id, uid))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def record_lecture_access(lecture_id: str, watched_timestamp: Optional[str] = None, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    clean_ts = validate_timestamp(watched_timestamp) if watched_timestamp else None

    lecs = [l for l in _get_all_lectures_raw(uid) if l["id"] == lecture_id]
    if not lecs:
        return None
    lec = lecs[0]
    cid = lec.get("course_id")

    lec_patch: Dict[str, Any] = {"last_accessed_at": now_iso}
    if clean_ts is not None:
        lec_patch["last_watched_timestamp"] = clean_ts

    if _sb_ready("course_lectures"):
        sb = get_supabase_client()
        sb.table("course_lectures").update(lec_patch).eq("id", lecture_id).eq("user_id", uid).execute()
        if cid:
            c_patch = {"last_lecture_id": lecture_id, "last_accessed_at": now_iso, "updated_at": now_iso}
            if clean_ts is not None:
                c_patch["last_watched_timestamp"] = clean_ts
            sb.table("courses").update(c_patch).eq("id", cid).eq("user_id", uid).execute()
    else:
        init_courses_tables()
        conn = get_connection()
        cur = conn.cursor()
        set_clause = ", ".join(f"{k} = ?" for k in lec_patch.keys())
        cur.execute(f"UPDATE course_lectures SET {set_clause} WHERE id = ? AND user_id = ?", (*lec_patch.values(), lecture_id, uid))
        if cid:
            if clean_ts is not None:
                cur.execute("UPDATE courses SET last_lecture_id = ?, last_watched_timestamp = ?, last_accessed_at = ?, updated_at = ? WHERE id = ? AND user_id = ?", (lecture_id, clean_ts, now_iso, now_iso, cid, uid))
            else:
                cur.execute("UPDATE courses SET last_lecture_id = ?, last_accessed_at = ?, updated_at = ? WHERE id = ? AND user_id = ?", (lecture_id, now_iso, now_iso, cid, uid))
        conn.commit()
        conn.close()

    if cid:
        _log_history(uid, cid, lecture_id, "lecture_resumed", 0, clean_ts or lec.get("last_watched_timestamp") or "", lec.get("title") or "")
    return update_lecture_full(lecture_id, {"last_watched_timestamp": clean_ts} if clean_ts else {"notes": lec.get("notes", "")}, user_id=uid)


def _log_history(uid: str, course_id: str, lecture_id: Optional[str], event_type: str, duration_minutes: int, watched_ts: str, notes: str) -> None:
    obj = {
        "id": str(uuid.uuid4()),
        "user_id": uid,
        "course_id": course_id,
        "lecture_id": lecture_id,
        "event_type": event_type,
        "duration_minutes": duration_minutes,
        "watched_timestamp": watched_ts,
        "notes": notes,
        "created_at": ist_now_iso(),
    }
    if _sb_ready("course_learning_history"):
        try:
            get_supabase_client().table("course_learning_history").insert(obj).execute()
            return
        except Exception:
            pass
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cols = list(obj.keys())
    cur.execute(f"INSERT INTO course_learning_history ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", tuple(obj[c] for c in cols))
    conn.commit()
    conn.close()


def get_learning_history(limit: int = 30, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    if _sb_ready("course_learning_history"):
        sb = get_supabase_client()
        return sb.table("course_learning_history").select("*").eq("user_id", uid).order("created_at", desc=True).limit(limit).execute().data or []
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM course_learning_history WHERE user_id = ? ORDER BY created_at DESC LIMIT ?", (uid, limit))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


# --- SCHEDULE, REVISIONS, NOTES ---

def get_course_schedule(course_id: Optional[str] = None, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    if _sb_ready("course_schedule"):
        sb = get_supabase_client()
        q = sb.table("course_schedule").select("*").eq("user_id", uid)
        if course_id:
            q = q.eq("course_id", course_id)
        return q.order("scheduled_date").order("start_time").execute().data or []
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    if course_id:
        cur.execute("SELECT * FROM course_schedule WHERE user_id = ? AND course_id = ? ORDER BY scheduled_date ASC, start_time ASC", (uid, course_id))
    else:
        cur.execute("SELECT * FROM course_schedule WHERE user_id = ? ORDER BY scheduled_date ASC, start_time ASC", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def schedule_course_item(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    sdate = data["scheduled_date"][:10]
    lec_id = data.get("lecture_id") or None
    existing = get_course_schedule(user_id=uid)
    if lec_id:
        for e in existing:
            if e.get("lecture_id") == lec_id and (e.get("scheduled_date") or "")[:10] == sdate:
                raise ValueError("This lecture is already scheduled on this date.")

    obj = {
        "id": str(uuid.uuid4()),
        "user_id": uid,
        "course_id": data["course_id"],
        "lecture_id": lec_id,
        "activity_type": data.get("activity_type") or "Lecture",
        "title": data["title"].strip(),
        "scheduled_date": sdate,
        "start_time": (data.get("start_time") or "06:00")[:5],
        "end_time": (data.get("end_time") or "07:30")[:5],
        "duration_minutes": int(data.get("duration_minutes") or 75),
        "completed": 0,
        "notes": (data.get("notes") or "").strip(),
        "created_at": ist_now_iso(),
    }

    if _sb_ready("course_schedule"):
        res = get_supabase_client().table("course_schedule").insert(obj).execute()
        created = res.data[0] if res.data else obj
    else:
        init_courses_tables()
        conn = get_connection()
        cur = conn.cursor()
        cols = list(obj.keys())
        cur.execute(f"INSERT INTO course_schedule ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", tuple(obj[c] for c in cols))
        conn.commit()
        conn.close()
        created = obj

    if lec_id:
        update_lecture_full(lec_id, {"planned_date": sdate, "scheduled_start_time": obj["start_time"], "scheduled_end_time": obj["end_time"]}, user_id=uid)

    day_total_mins = sum(int(e.get("duration_minutes") or 60) for e in existing if (e.get("scheduled_date") or "")[:10] == sdate) + obj["duration_minutes"]
    warning = f"Scheduled {round(day_total_mins/60, 1)}h on {sdate}, exceeding 4h daily course limit." if day_total_mins > 240 else None
    return {"item": created, "day_total_minutes": day_total_mins, "workload_warning": warning}


def reschedule_schedule_item(sched_id: str, new_date: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    nd = new_date[:10]
    if _sb_ready("course_schedule"):
        sb = get_supabase_client()
        res = sb.table("course_schedule").update({"scheduled_date": nd}).eq("id", sched_id).eq("user_id", uid).execute()
        updated = res.data[0] if res.data else None
    else:
        init_courses_tables()
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("UPDATE course_schedule SET scheduled_date = ? WHERE id = ? AND user_id = ?", (nd, sched_id, uid))
        conn.commit()
        cur.execute("SELECT * FROM course_schedule WHERE id = ? AND user_id = ?", (sched_id, uid))
        r = cur.fetchone()
        updated = dict(r) if r else None
        conn.close()
    if updated and updated.get("lecture_id"):
        update_lecture_full(updated["lecture_id"], {"planned_date": nd}, user_id=uid)
    return updated


def delete_schedule_item(sched_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    if _sb_ready("course_schedule"):
        res = get_supabase_client().table("course_schedule").delete().eq("id", sched_id).eq("user_id", uid).execute()
        return bool(res.data)
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM course_schedule WHERE id = ? AND user_id = ?", (sched_id, uid))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def get_course_revisions(course_id: Optional[str] = None, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    if _sb_ready("course_revisions"):
        q = get_supabase_client().table("course_revisions").select("*").eq("user_id", uid)
        if course_id:
            q = q.eq("course_id", course_id)
        return q.order("revision_date").execute().data or []
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    if course_id:
        cur.execute("SELECT * FROM course_revisions WHERE user_id = ? AND course_id = ? ORDER BY revision_date ASC", (uid, course_id))
    else:
        cur.execute("SELECT * FROM course_revisions WHERE user_id = ? ORDER BY revision_date ASC", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def create_course_revision(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    obj = {
        "id": str(uuid.uuid4()),
        "user_id": uid,
        "course_id": data["course_id"],
        "lecture_id": data.get("lecture_id") or None,
        "revision_date": data["revision_date"][:10],
        "status": "Pending",
        "notes": (data.get("notes") or "").strip(),
        "important_timestamps": (data.get("important_timestamps") or "").strip(),
        "key_concepts": (data.get("key_concepts") or "").strip(),
        "coding_exercises": (data.get("coding_exercises") or "").strip(),
        "completed_at": None,
        "created_at": ist_now_iso(),
    }
    if _sb_ready("course_revisions"):
        res = get_supabase_client().table("course_revisions").insert(obj).execute()
        return res.data[0] if res.data else obj
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cols = list(obj.keys())
    cur.execute(f"INSERT INTO course_revisions ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", tuple(obj[c] for c in cols))
    conn.commit()
    conn.close()
    return obj


def toggle_course_revision(rev_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    revs = [r for r in get_course_revisions(user_id=uid) if r["id"] == rev_id]
    if not revs:
        return None
    new_status = "Pending" if revs[0].get("status") == "Completed" else "Completed"
    comp_at = now_iso if new_status == "Completed" else None
    if _sb_ready("course_revisions"):
        res = get_supabase_client().table("course_revisions").update({"status": new_status, "completed_at": comp_at}).eq("id", rev_id).eq("user_id", uid).execute()
        return res.data[0] if res.data else {**revs[0], "status": new_status, "completed_at": comp_at}
    init_courses_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE course_revisions SET status = ?, completed_at = ? WHERE id = ? AND user_id = ?", (new_status, comp_at, rev_id, uid))
    conn.commit()
    cur.execute("SELECT * FROM course_revisions WHERE id = ?", (rev_id,))
    row = dict(cur.fetchone())
    conn.close()
    return row


def get_courses_dashboard(status_filter: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    all_courses = get_courses(user_id=uid)
    filtered_courses = [c for c in all_courses if not status_filter or status_filter.lower() == "all" or (c.get("status") or "").lower() == status_filter.lower()]
    all_lecs = _get_all_lectures_raw(uid)
    today = ist_today()
    today_str = today.isoformat()
    week_ago = (today - timedelta(days=7)).isoformat()

    total_lecs = sum(c.get("total_lectures", 0) for c in all_courses)
    comp_lecs = sum(c.get("completed_lectures", 0) for c in all_courses)
    rem_lecs = max(0, total_lecs - comp_lecs)

    total_mins = sum(int(l.get("actual_duration_minutes") or 0) for l in all_lecs if l.get("status") == "Completed")
    weekly_mins = sum(
        int(l.get("actual_duration_minutes") or 0)
        for l in all_lecs
        if l.get("status") == "Completed" and (l.get("completed_at") or "")[:10] >= week_ago
    )

    upcoming_lecs = sum(c.get("upcoming_lectures", 0) for c in all_courses)
    overdue_lecs = sum(c.get("overdue_lectures", 0) for c in all_courses)

    # Continue Learning: most recently accessed course/lecture, or first pending lecture
    continue_learning = None
    accessed_courses = sorted([c for c in all_courses if c.get("last_lecture_id")], key=lambda x: x.get("last_accessed_at") or "", reverse=True)
    if accessed_courses:
        lc = accessed_courses[0]
        lec = next((l for l in all_lecs if l["id"] == lc["last_lecture_id"]), None)
        if lec:
            continue_learning = {
                "course_id": lc["id"],
                "course_name": lc["name"],
                "lecture_id": lec["id"],
                "lecture_number": lec["lecture_number"],
                "lecture_title": lec["title"],
                "last_watched_timestamp": lc.get("last_watched_timestamp") or lec.get("last_watched_timestamp") or "",
                "total_duration_minutes": lec.get("total_duration_minutes", 75),
                "status": lec.get("status", "Pending"),
                "video_url": lec.get("video_url", ""),
            }
    if not continue_learning and all_courses:
        first_c = all_courses[0]
        first_pending = next((l for l in all_lecs if l.get("course_id") == first_c["id"] and l.get("status") != "Completed"), None)
        if first_pending:
            continue_learning = {
                "course_id": first_c["id"],
                "course_name": first_c["name"],
                "lecture_id": first_pending["id"],
                "lecture_number": first_pending["lecture_number"],
                "lecture_title": first_pending["title"],
                "last_watched_timestamp": first_pending.get("last_watched_timestamp") or "",
                "total_duration_minutes": first_pending.get("total_duration_minutes", 75),
                "status": first_pending.get("status", "Pending"),
                "video_url": first_pending.get("video_url", ""),
            }

    recently_completed = sorted(
        [l for l in all_lecs if l.get("status") == "Completed" and l.get("completed_at")],
        key=lambda x: x.get("completed_at") or "",
        reverse=True,
    )[:8]

    return {
        "today_date": today_str,
        "total_courses": len(all_courses),
        "active_courses": sum(1 for c in all_courses if c.get("status") == "In Progress"),
        "completed_courses": sum(1 for c in all_courses if c.get("status") == "Completed"),
        "total_lectures": total_lecs,
        "completed_lectures": comp_lecs,
        "remaining_lectures": rem_lecs,
        "total_learning_hours": round(total_mins / 60.0, 1),
        "weekly_learning_hours": round(weekly_mins / 60.0, 1),
        "upcoming_lectures": upcoming_lecs,
        "overdue_lectures": overdue_lecs,
        "overall_completion_pct": round((comp_lecs / total_lecs) * 100, 1) if total_lecs > 0 else 0.0,
        "continue_learning": continue_learning,
        "recently_completed": recently_completed,
        "courses": filtered_courses,
        "revisions": get_course_revisions(user_id=uid),
        "history": get_learning_history(limit=25, user_id=uid),
    }
