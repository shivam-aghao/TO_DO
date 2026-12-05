import uuid
import logging
from datetime import datetime, date, timedelta, timezone
from typing import Any, Dict, List, Optional

from backend.database.db import get_connection
from backend.database.supabase_client import get_supabase_client
from backend.database.auth_context import get_effective_user_id
from backend.database import db, exam_db, productivity_db, study_planner_db, courses_db

try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None

logger = logging.getLogger("taskflow.daily_review")

_SB_READY_CACHE: Dict[str, bool] = {}
_SB_NOTIF_EXTENDED: Optional[bool] = None


def _get_tz(tz_name: str = "Asia/Kolkata"):
    if ZoneInfo is not None:
        try:
            return ZoneInfo(tz_name or "Asia/Kolkata")
        except Exception:
            pass
    return timezone(timedelta(hours=5, minutes=30))


def _now_in_tz(tz_name: str = "Asia/Kolkata") -> datetime:
    return datetime.now(_get_tz(tz_name))


def _sb_ready(table_name: str) -> bool:
    global _SB_NOTIF_EXTENDED
    if table_name in _SB_READY_CACHE:
        return _SB_READY_CACHE[table_name]
    sb = get_supabase_client()
    if not sb:
        return False
    if table_name == "notifications":
        try:
            sb.table("notifications").select("id, notif_key, action_url").limit(1).execute()
            _SB_NOTIF_EXTENDED = True
            _SB_READY_CACHE[table_name] = True
            return True
        except Exception:
            try:
                sb.table("notifications").select("id, title, message, type, is_read, link").limit(1).execute()
                _SB_NOTIF_EXTENDED = False
                _SB_READY_CACHE[table_name] = True
                return True
            except Exception:
                _SB_READY_CACHE[table_name] = False
                return False
    try:
        cols = "user_id" if table_name == "user_notification_settings" else "id"
        sb.table(table_name).select(cols).limit(1).execute()
        _SB_READY_CACHE[table_name] = True
        return True
    except Exception:
        _SB_READY_CACHE[table_name] = False
        return False


def init_daily_tables():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS daily_plans (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        plan_date TEXT NOT NULL,
        title TEXT DEFAULT 'Today''s Plan',
        status TEXT NOT NULL DEFAULT 'Active',
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS daily_plan_tasks (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        daily_plan_id TEXT NOT NULL,
        source_task_id TEXT,
        title TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'Personal',
        priority TEXT NOT NULL DEFAULT 'Medium',
        estimated_minutes INTEGER NOT NULL DEFAULT 30,
        actual_minutes INTEGER NOT NULL DEFAULT 0,
        start_time TEXT DEFAULT '',
        deadline TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'Pending',
        skip_reason TEXT DEFAULT '',
        postpone_count INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS daily_reviews (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        review_date TEXT NOT NULL,
        completed_summary TEXT DEFAULT '',
        pending_summary TEXT DEFAULT '',
        biggest_achievement TEXT DEFAULT '',
        tomorrow_first_priority TEXT DEFAULT '',
        actual_study_hours REAL NOT NULL DEFAULT 0.0,
        total_planned_tasks INTEGER NOT NULL DEFAULT 0,
        completed_tasks INTEGER NOT NULL DEFAULT 0,
        completion_pct REAL NOT NULL DEFAULT 0.0,
        extra_completed_activities TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE(user_id, review_date)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_notification_settings (
        user_id TEXT PRIMARY KEY,
        morning_planning_enabled INTEGER NOT NULL DEFAULT 1,
        morning_planning_time TEXT NOT NULL DEFAULT '07:00',
        evening_review_enabled INTEGER NOT NULL DEFAULT 1,
        evening_review_time TEXT NOT NULL DEFAULT '21:30',
        task_deadline_reminders INTEGER NOT NULL DEFAULT 1,
        exam_reminders INTEGER NOT NULL DEFAULT 1,
        course_lecture_reminders INTEGER NOT NULL DEFAULT 1,
        revision_reminders INTEGER NOT NULL DEFAULT 1,
        browser_push_enabled INTEGER NOT NULL DEFAULT 0,
        timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
        updated_at TEXT NOT NULL
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS notifications (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        notif_key TEXT DEFAULT '',
        kind TEXT NOT NULL DEFAULT 'info',
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        action_url TEXT DEFAULT 'dashboard.html',
        is_read INTEGER NOT NULL DEFAULT 0,
        scheduled_for TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """)
    conn.commit()
    conn.close()


# --- NOTIFICATION SETTINGS ---

DEFAULT_NOTIF_SETTINGS = {
    "morning_planning_enabled": True,
    "morning_planning_time": "07:00",
    "evening_review_enabled": True,
    "evening_review_time": "21:30",
    "study_reminder_time": "08:30",
    "revision_reminder_time": "18:00",
    "exam_reminder_days": 3,
    "upcoming_session_lead_minutes": 30,
    "task_deadline_reminders": True,
    "exam_reminders": True,
    "course_lecture_reminders": True,
    "revision_reminders": True,
    "browser_push_enabled": False,
    "timezone": "Asia/Kolkata",
}


def get_notification_settings(user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    if _sb_ready("user_notification_settings"):
        res = get_supabase_client().table("user_notification_settings").select("*").eq("user_id", uid).limit(1).execute().data
        if res:
            return {**DEFAULT_NOTIF_SETTINGS, **res[0]}
        return {"user_id": uid, **DEFAULT_NOTIF_SETTINGS}

    try:
        from backend.database import settings_db
        prefs = settings_db.get_preferences(user_id=uid)
        if isinstance(prefs, dict) and isinstance(prefs.get("daily_notification_settings"), dict) and prefs["daily_notification_settings"]:
            return {"user_id": uid, **DEFAULT_NOTIF_SETTINGS, **prefs["daily_notification_settings"]}
    except Exception:
        pass

    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM user_notification_settings WHERE user_id = ?", (uid,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return {"user_id": uid, **DEFAULT_NOTIF_SETTINGS}
    d = dict(row)
    for k in ("morning_planning_enabled", "evening_review_enabled", "task_deadline_reminders", "exam_reminders", "course_lecture_reminders", "revision_reminders", "browser_push_enabled"):
        d[k] = bool(d.get(k))
    return {**DEFAULT_NOTIF_SETTINGS, **d}


def save_notification_settings(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    cur_cfg = get_notification_settings(uid)
    now_iso = _now_in_tz(data.get("timezone") or cur_cfg["timezone"]).isoformat()

    merged = {
        "user_id": uid,
        "morning_planning_enabled": bool(data.get("morning_planning_enabled", cur_cfg["morning_planning_enabled"])),
        "morning_planning_time": str(data.get("morning_planning_time", cur_cfg["morning_planning_time"]))[:5],
        "evening_review_enabled": bool(data.get("evening_review_enabled", cur_cfg["evening_review_enabled"])),
        "evening_review_time": str(data.get("evening_review_time", cur_cfg["evening_review_time"]))[:5],
        "study_reminder_time": str(data.get("study_reminder_time", cur_cfg["study_reminder_time"]))[:5],
        "revision_reminder_time": str(data.get("revision_reminder_time", cur_cfg["revision_reminder_time"]))[:5],
        "exam_reminder_days": int(data.get("exam_reminder_days", cur_cfg["exam_reminder_days"])),
        "upcoming_session_lead_minutes": int(data.get("upcoming_session_lead_minutes", cur_cfg["upcoming_session_lead_minutes"])),
        "task_deadline_reminders": bool(data.get("task_deadline_reminders", cur_cfg["task_deadline_reminders"])),
        "exam_reminders": bool(data.get("exam_reminders", cur_cfg["exam_reminders"])),
        "course_lecture_reminders": bool(data.get("course_lecture_reminders", cur_cfg["course_lecture_reminders"])),
        "revision_reminders": bool(data.get("revision_reminders", cur_cfg["revision_reminders"])),
        "browser_push_enabled": bool(data.get("browser_push_enabled", cur_cfg["browser_push_enabled"])),
        "timezone": str(data.get("timezone") or cur_cfg["timezone"] or "Asia/Kolkata"),
        "updated_at": now_iso,
    }

    if _sb_ready("user_notification_settings"):
        get_supabase_client().table("user_notification_settings").upsert(merged, on_conflict="user_id").execute()
        return merged

    try:
        from backend.database import settings_db
        settings_db.save_preferences({"daily_notification_settings": merged}, user_id=uid)
    except Exception:
        pass

    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO user_notification_settings (
        user_id, morning_planning_enabled, morning_planning_time,
        evening_review_enabled, evening_review_time, task_deadline_reminders,
        exam_reminders, course_lecture_reminders, revision_reminders,
        browser_push_enabled, timezone, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(user_id) DO UPDATE SET
        morning_planning_enabled=excluded.morning_planning_enabled,
        morning_planning_time=excluded.morning_planning_time,
        evening_review_enabled=excluded.evening_review_enabled,
        evening_review_time=excluded.evening_review_time,
        task_deadline_reminders=excluded.task_deadline_reminders,
        exam_reminders=excluded.exam_reminders,
        course_lecture_reminders=excluded.course_lecture_reminders,
        revision_reminders=excluded.revision_reminders,
        browser_push_enabled=excluded.browser_push_enabled,
        timezone=excluded.timezone,
        updated_at=excluded.updated_at
    """, (
        uid,
        1 if merged["morning_planning_enabled"] else 0,
        merged["morning_planning_time"],
        1 if merged["evening_review_enabled"] else 0,
        merged["evening_review_time"],
        1 if merged["task_deadline_reminders"] else 0,
        1 if merged["exam_reminders"] else 0,
        1 if merged["course_lecture_reminders"] else 0,
        1 if merged["revision_reminders"] else 0,
        1 if merged["browser_push_enabled"] else 0,
        merged["timezone"],
        now_iso,
    ))
    conn.commit()
    conn.close()
    return merged


# --- DAILY PLANS & PLAN TASKS ---

def _get_or_create_daily_plan(uid: str, plan_date: str) -> Dict[str, Any]:
    now_iso = _now_in_tz().isoformat()
    if _sb_ready("daily_plans"):
        sb = get_supabase_client()
        ex = sb.table("daily_plans").select("*").eq("user_id", uid).eq("plan_date", plan_date).limit(1).execute().data
        if ex:
            return ex[0]
        obj = {"id": str(uuid.uuid4()), "user_id": uid, "plan_date": plan_date, "title": f"Daily Plan ({plan_date})", "status": "Active", "notes": "", "created_at": now_iso, "updated_at": now_iso}
        res = sb.table("daily_plans").insert(obj).execute()
        return res.data[0] if res.data else obj

    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM daily_plans WHERE user_id = ? AND plan_date = ?", (uid, plan_date))
    row = cur.fetchone()
    if row:
        conn.close()
        return dict(row)
    pid = str(uuid.uuid4())
    cur.execute("INSERT INTO daily_plans (id, user_id, plan_date, title, status, notes, created_at, updated_at) VALUES (?, ?, ?, ?, 'Active', '', ?, ?)", (pid, uid, plan_date, f"Daily Plan ({plan_date})", now_iso, now_iso))
    conn.commit()
    cur.execute("SELECT * FROM daily_plans WHERE id = ?", (pid,))
    plan = dict(cur.fetchone())
    conn.close()
    return plan


def get_plan_tasks_for_date(plan_date: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    if _sb_ready("daily_plans") and _sb_ready("daily_plan_tasks"):
        sb = get_supabase_client()
        pl = sb.table("daily_plans").select("id").eq("user_id", uid).eq("plan_date", plan_date).limit(1).execute().data
        if not pl:
            return []
        return sb.table("daily_plan_tasks").select("*").eq("user_id", uid).eq("daily_plan_id", pl[0]["id"]).order("start_time").order("created_at").execute().data or []

    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    SELECT t.* FROM daily_plan_tasks t
    JOIN daily_plans p ON t.daily_plan_id = p.id
    WHERE p.user_id = ? AND p.plan_date = ?
    ORDER BY t.start_time ASC, t.created_at ASC
    """, (uid, plan_date))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def set_daily_plan(plan_date: str, tasks_data: List[Dict[str, Any]], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    plan = _get_or_create_daily_plan(uid, plan_date)
    now_iso = _now_in_tz().isoformat()
    created_items: List[Dict[str, Any]] = []

    for item in tasks_data:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        obj = {
            "id": str(uuid.uuid4()),
            "user_id": uid,
            "daily_plan_id": plan["id"],
            "source_task_id": item.get("source_task_id") or None,
            "title": title,
            "category": item.get("category") or "Personal",
            "priority": item.get("priority") or "Medium",
            "estimated_minutes": max(5, int(item.get("estimated_minutes") or 30)),
            "actual_minutes": int(item.get("actual_minutes") or 0),
            "start_time": (item.get("start_time") or "")[:5],
            "deadline": (item.get("deadline") or plan_date)[:10],
            "status": item.get("status") or "Pending",
            "skip_reason": "",
            "postpone_count": 0,
            "created_at": now_iso,
            "updated_at": now_iso,
        }
        if _sb_ready("daily_plan_tasks"):
            res = get_supabase_client().table("daily_plan_tasks").insert(obj).execute()
            created_items.append(res.data[0] if res.data else obj)
        else:
            init_daily_tables()
            conn = get_connection()
            cur = conn.cursor()
            cols = list(obj.keys())
            cur.execute(f"INSERT INTO daily_plan_tasks ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", tuple(obj[c] for c in cols))
            conn.commit()
            conn.close()
            created_items.append(obj)

    return {"plan": plan, "added_tasks": created_items, "all_tasks": get_plan_tasks_for_date(plan_date, user_id=uid)}


def update_plan_task(task_id: str, data: Dict[str, Any], user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    now_iso = _now_in_tz().isoformat()
    allowed = {"title", "category", "priority", "estimated_minutes", "actual_minutes", "start_time", "deadline", "status", "skip_reason", "postpone_count"}
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates and not data.get("postpone_to_date"):
        return None
    updates["updated_at"] = now_iso

    if _sb_ready("daily_plan_tasks"):
        sb = get_supabase_client()
        ex = sb.table("daily_plan_tasks").select("*").eq("id", task_id).eq("user_id", uid).limit(1).execute().data
        if not ex:
            return None
        if data.get("postpone_to_date"):
            new_plan = _get_or_create_daily_plan(uid, data["postpone_to_date"][:10])
            updates["daily_plan_id"] = new_plan["id"]
            updates["deadline"] = data["postpone_to_date"][:10]
            updates["postpone_count"] = int(ex[0].get("postpone_count") or 0) + 1
            updates["status"] = "Pending"
        res = sb.table("daily_plan_tasks").update(updates).eq("id", task_id).eq("user_id", uid).execute()
        return res.data[0] if res.data else {**ex[0], **updates}

    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM daily_plan_tasks WHERE id = ? AND user_id = ?", (task_id, uid))
    row = cur.fetchone()
    if not row:
        conn.close()
        return None
    ex = dict(row)
    if data.get("postpone_to_date"):
        new_plan = _get_or_create_daily_plan(uid, data["postpone_to_date"][:10])
        updates["daily_plan_id"] = new_plan["id"]
        updates["deadline"] = data["postpone_to_date"][:10]
        updates["postpone_count"] = int(ex.get("postpone_count") or 0) + 1
        updates["status"] = "Pending"
    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    cur.execute(f"UPDATE daily_plan_tasks SET {set_clause} WHERE id = ? AND user_id = ?", (*updates.values(), task_id, uid))
    conn.commit()
    cur.execute("SELECT * FROM daily_plan_tasks WHERE id = ?", (task_id,))
    updated = dict(cur.fetchone())
    conn.close()
    return updated


def delete_plan_task(task_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    if _sb_ready("daily_plan_tasks"):
        res = get_supabase_client().table("daily_plan_tasks").delete().eq("id", task_id).eq("user_id", uid).execute()
        return bool(res.data)
    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM daily_plan_tasks WHERE id = ? AND user_id = ?", (task_id, uid))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def get_todays_focus(plan_date: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    cfg = get_notification_settings(uid)
    today_str = (plan_date or _now_in_tz(cfg["timezone"]).date().isoformat())[:10]
    tasks = get_plan_tasks_for_date(today_str, user_id=uid)

    total = len(tasks)
    completed = sum(1 for t in tasks if t.get("status") == "Completed")
    in_progress = sum(1 for t in tasks if t.get("status") == "In Progress")
    pending = sum(1 for t in tasks if t.get("status") in ("Pending", "Partially Completed"))
    overdue_core = [t for t in db.get_tasks() if not t.get("completed") and t.get("task_date") and str(t["task_date"])[:10] < today_str]
    est_mins = sum(int(t.get("estimated_minutes") or 0) for t in tasks)
    act_mins = sum(int(t.get("actual_minutes") or 0) for t in tasks)
    pct = round((completed / total) * 100, 1) if total > 0 else 0.0

    return {
        "date": today_str,
        "total_planned": total,
        "completed": completed,
        "pending": pending,
        "in_progress": in_progress,
        "overdue": len(overdue_core),
        "estimated_minutes": est_mins,
        "actual_minutes": act_mins,
        "completion_pct": pct,
        "tasks": tasks,
    }


def get_morning_plan_context(plan_date: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    cfg = get_notification_settings(uid)
    today_str = (plan_date or _now_in_tz(cfg["timezone"]).date().isoformat())[:10]

    all_tasks = db.get_tasks()
    today_tasks = [t for t in all_tasks if (t.get("task_date") or "")[:10] == today_str]
    overdue_tasks = [t for t in all_tasks if not t.get("completed") and t.get("task_date") and str(t["task_date"])[:10] < today_str]
    exams = [e for e in exam_db.get_subjects() if (e.get("days_left") or 0) >= 0]
    revs = study_planner_db.get_revisions_grouped(user_id=uid)
    pending_revs = (revs.get("overdue") or []) + (revs.get("today") or [])

    user_courses = courses_db.get_courses(user_id=uid)
    user_lecs = courses_db._get_all_lectures_raw(uid)
    pending_lecs = [l for l in user_lecs if l.get("status") != "Completed"]
    habits = productivity_db.get_habits()
    goals = productivity_db.get_goals()

    # Smart non-overlapping suggestions (never auto-added!)
    existing_times = {t.get("start_time") for t in get_plan_tasks_for_date(today_str, user_id=uid) if t.get("start_time")}
    candidate_slots = ["06:30", "09:00", "16:00", "18:45", "20:45", "21:30"]
    free_slots = [s for s in candidate_slots if s not in existing_times]

    suggestions: List[Dict[str, Any]] = []
    for ot in overdue_tasks[:2]:
        suggestions.append({
            "title": f"Catch up: {ot['title']}",
            "category": ot.get("category") or "Personal",
            "priority": "Urgent",
            "estimated_minutes": 30,
            "start_time": free_slots.pop(0) if free_slots else "",
            "reason": f"Overdue from {ot.get('task_date')}",
        })
    if exams:
        nx = exams[0]
        suggestions.append({
            "title": f"Exam Prep: {nx.get('linked_syllabus_subject') or nx['subject_name']}",
            "category": "Exam",
            "priority": "Urgent" if (nx.get("days_left") or 99) <= 5 else "High",
            "estimated_minutes": 60,
            "start_time": free_slots.pop(0) if free_slots else "",
            "reason": f"Exam in {nx.get('days_left')} days ({nx.get('exam_date')})",
        })
    for rv in pending_revs[:2]:
        suggestions.append({
            "title": f"Revise: {rv.get('chapter_title')} ({rv.get('subject_name')})",
            "category": "Exam",
            "priority": "High",
            "estimated_minutes": 30,
            "start_time": free_slots.pop(0) if free_slots else "",
            "reason": f"{rv.get('label')} due {rv.get('due_date')}",
        })
    for lc in pending_lecs[:2]:
        suggestions.append({
            "title": f"Course #{lc.get('lecture_number')}: {lc.get('title')}",
            "category": "Web Development" if "web" in (lc.get("course_name") or "").lower() else "Coding",
            "priority": "High",
            "estimated_minutes": int(lc.get("estimated_minutes") or 60),
            "start_time": free_slots.pop(0) if free_slots else "",
            "reason": f"{lc.get('course_name') or 'Course'} pending lecture",
        })

    return {
        "today_date": today_str,
        "todays_focus": get_todays_focus(today_str, user_id=uid),
        "existing_tasks_today": today_tasks,
        "overdue_tasks": overdue_tasks[:10],
        "upcoming_exams": exams[:5],
        "pending_lectures": pending_lecs[:10],
        "pending_revisions": pending_revs[:10],
        "habits": habits,
        "goals": goals,
        "smart_suggestions": suggestions,
        "courses_count": len(user_courses),
    }


# --- EVENING DAILY REVIEW & TOMORROW PLANNING ---

def save_daily_review(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    cfg = get_notification_settings(uid)
    rdate = (data.get("review_date") or _now_in_tz(cfg["timezone"]).date().isoformat())[:10]
    focus = get_todays_focus(rdate, user_id=uid)
    now_iso = _now_in_tz(cfg["timezone"]).isoformat()

    total = focus["total_planned"]
    comp = focus["completed"]
    pct = round((comp / total) * 100, 1) if total > 0 else 0.0

    obj = {
        "id": str(uuid.uuid4()),
        "user_id": uid,
        "review_date": rdate,
        "completed_summary": (data.get("completed_summary") or "").strip(),
        "pending_summary": (data.get("pending_summary") or "").strip(),
        "biggest_achievement": (data.get("biggest_achievement") or "").strip(),
        "tomorrow_first_priority": (data.get("tomorrow_first_priority") or "").strip(),
        "actual_study_hours": float(data.get("actual_study_hours") or 0.0),
        "total_planned_tasks": total,
        "completed_tasks": comp,
        "completion_pct": pct,
        "extra_completed_activities": (data.get("extra_completed_activities") or "").strip(),
        "created_at": now_iso,
        "updated_at": now_iso,
    }

    if _sb_ready("daily_reviews"):
        res = get_supabase_client().table("daily_reviews").upsert(obj, on_conflict="user_id,review_date").execute()
        return res.data[0] if res.data else obj

    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM daily_reviews WHERE user_id = ? AND review_date = ?", (uid, rdate))
    ex_row = cur.fetchone()
    if ex_row:
        obj["id"] = ex_row[0]
        cur.execute("""
        UPDATE daily_reviews SET
            completed_summary=?, pending_summary=?, biggest_achievement=?,
            tomorrow_first_priority=?, actual_study_hours=?, total_planned_tasks=?,
            completed_tasks=?, completion_pct=?, extra_completed_activities=?, updated_at=?
        WHERE id = ? AND user_id = ?
        """, (
            obj["completed_summary"], obj["pending_summary"], obj["biggest_achievement"],
            obj["tomorrow_first_priority"], obj["actual_study_hours"], total, comp, pct,
            obj["extra_completed_activities"], now_iso, obj["id"], uid
        ))
    else:
        cur.execute("""
        INSERT INTO daily_reviews (
            id, user_id, review_date, completed_summary, pending_summary,
            biggest_achievement, tomorrow_first_priority, actual_study_hours,
            total_planned_tasks, completed_tasks, completion_pct,
            extra_completed_activities, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            obj["id"], uid, rdate, obj["completed_summary"], obj["pending_summary"],
            obj["biggest_achievement"], obj["tomorrow_first_priority"], obj["actual_study_hours"],
            total, comp, pct, obj["extra_completed_activities"], now_iso, now_iso
        ))
    conn.commit()
    conn.close()
    return obj


def get_daily_reviews(limit: int = 30, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    if _sb_ready("daily_reviews"):
        return get_supabase_client().table("daily_reviews").select("*").eq("user_id", uid).order("review_date", desc=True).limit(limit).execute().data or []
    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM daily_reviews WHERE user_id = ? ORDER BY review_date DESC LIMIT ?", (uid, limit))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_tomorrow_plan_preview(from_date: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    cfg = get_notification_settings(uid)
    today_dt = datetime.strptime((from_date or _now_in_tz(cfg["timezone"]).date().isoformat())[:10], "%Y-%m-%d").date()
    today_str = today_dt.isoformat()
    tomorrow_str = (today_dt + timedelta(days=1)).isoformat()

    today_tasks = get_plan_tasks_for_date(today_str, user_id=uid)
    unfinished = [t for t in today_tasks if t.get("status") != "Completed"]
    tomorrow_existing = get_plan_tasks_for_date(tomorrow_str, user_id=uid)
    tomorrow_core = [t for t in db.get_tasks() if (t.get("task_date") or "")[:10] == tomorrow_str]

    return {
        "today_date": today_str,
        "tomorrow_date": tomorrow_str,
        "unfinished_tasks": unfinished,
        "tomorrow_existing_tasks": tomorrow_existing + tomorrow_core,
    }


def move_tasks_to_tomorrow(task_ids: List[str], tomorrow_date: str, user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    moved = 0
    for tid in task_ids:
        res = update_plan_task(tid, {"postpone_to_date": tomorrow_date}, user_id=uid)
        if res:
            moved += 1
    return {"moved_count": moved, "tomorrow_date": tomorrow_date}


# --- PERSISTENT NOTIFICATIONS ---

def _normalize_sb_notif(row: Dict[str, Any]) -> Dict[str, Any]:
    raw_link = row.get("action_url") or row.get("link") or "dashboard.html"
    notif_key = row.get("notif_key") or ""
    kind = row.get("kind") or ""
    clean_link = raw_link
    if "#nk=" in raw_link:
        parts = raw_link.split("#nk=", 1)
        clean_link = parts[0] or "dashboard.html"
        frag = parts[1]
        if "&k=" in frag:
            nk_part, k_part = frag.split("&k=", 1)
            if not notif_key:
                notif_key = nk_part
            if not kind:
                kind = k_part
        elif not notif_key:
            notif_key = frag
    return {
        **row,
        "notif_key": notif_key,
        "kind": kind or row.get("type") or "info",
        "action_url": clean_link,
        "link": clean_link,
        "is_read": bool(row.get("is_read")),
    }


def _ensure_notif_by_key(uid: str, notif_key: str, kind: str, title: str, message: str, action_url: str, scheduled_for: str) -> None:
    now_iso = _now_in_tz().isoformat()
    if _sb_ready("notifications"):
        sb = get_supabase_client()
        if _SB_NOTIF_EXTENDED:
            ex = sb.table("notifications").select("id").eq("user_id", uid).eq("notif_key", notif_key).limit(1).execute().data
            if ex:
                return
            sb.table("notifications").insert({
                "id": str(uuid.uuid4()),
                "user_id": uid,
                "notif_key": notif_key,
                "kind": kind,
                "title": title,
                "message": message,
                "action_url": action_url,
                "is_read": False,
                "scheduled_for": scheduled_for,
                "created_at": now_iso,
            }).execute()
        else:
            tagged_link = f"{action_url}#nk={notif_key}&k={kind}"
            supa_type = "info" if kind in ("weekly_review", "info", "missed_activity") else "reminder"
            existing_rows = sb.table("notifications").select("id, link, title").eq("user_id", uid).order("created_at", desc=True).limit(80).execute().data or []
            if any((f"#nk={notif_key}" in (r.get("link") or "")) for r in existing_rows):
                return
            try:
                sb.table("notifications").insert({
                    "id": str(uuid.uuid4()),
                    "user_id": uid,
                    "type": supa_type,
                    "title": title,
                    "message": message,
                    "link": tagged_link,
                    "is_read": False,
                    "created_at": now_iso,
                }).execute()
            except Exception as exc:
                logger.warning(f"Supabase notification insert skipped: {exc}")
        return

    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM notifications WHERE user_id = ? AND notif_key = ?", (uid, notif_key))
    if not cur.fetchone():
        cur.execute("""
        INSERT INTO notifications (id, user_id, notif_key, kind, title, message, action_url, is_read, scheduled_for, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
        """, (str(uuid.uuid4()), uid, notif_key, kind, title, message, action_url, scheduled_for, now_iso))
        conn.commit()
    conn.close()


def generate_and_list_notifications(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    try:
        from backend.database.semester_v_seed import ensure_semester_v_plan
        ensure_semester_v_plan(user_id=uid)
    except Exception:
        pass
    cfg = get_notification_settings(uid)
    now_dt = _now_in_tz(cfg["timezone"])
    today_str = now_dt.date().isoformat()
    now_hhmm = now_dt.strftime("%H:%M")

    if cfg.get("morning_planning_enabled") and now_hhmm >= (cfg.get("morning_planning_time") or "07:00"):
        _ensure_notif_by_key(
            uid,
            f"morning_{today_str}",
            "morning_plan",
            "Good Morning! 🌅 What do you want to accomplish today?",
            "Open Daily Planning to set today's tasks, lectures & revisions.",
            "dashboard.html#daily-planning",
            f"{today_str} {cfg.get('morning_planning_time')}",
        )

    if cfg.get("evening_review_enabled") and now_hhmm >= (cfg.get("evening_review_time") or "21:30"):
        _ensure_notif_by_key(
            uid,
            f"evening_{today_str}",
            "evening_review",
            "🌙 Your day is almost over! What did you accomplish today?",
            "Open Daily Review to confirm progress and plan tomorrow.",
            "dashboard.html#daily-review",
            f"{today_str} {cfg.get('evening_review_time')}",
        )

    exam_window = int(cfg.get("exam_reminder_days") if cfg.get("exam_reminder_days") is not None else 3)
    if cfg.get("exam_reminders"):
        for ex in exam_db.get_subjects():
            dl = ex.get("days_left")
            if dl is not None and 0 <= dl <= exam_window:
                tlabel = ex.get("exam_time_label") or ex.get("exam_time") or ""
                _ensure_notif_by_key(
                    uid,
                    f"exam_{ex['id']}_{today_str}",
                    "exam_alert",
                    f"Exam Reminder: {ex['subject_code'] or ex['subject_name']} ({'Today' if dl == 0 else f'in {dl}d'})",
                    f"On {ex['exam_date']} {tlabel} • Readiness: {ex.get('readiness_pct', 0)}%.",
                    "exams.html",
                    f"{ex['exam_date']} {ex.get('exam_time') or '11:00'}",
                )

    all_tasks = db.get_tasks()
    # Today's study tasks & upcoming sessions
    lead_mins = int(cfg.get("upcoming_session_lead_minutes") or 30)
    study_rem_time = cfg.get("study_reminder_time") or "08:30"
    today_study = [
        t for t in all_tasks
        if not t.get("completed") and (t.get("task_date") or "")[:10] == today_str
        and (t.get("task_type") in ("study", "revision", "exam") or (t.get("plan_key") or "").startswith("sem5_"))
    ]
    if today_study and now_hhmm >= study_rem_time:
        _ensure_notif_by_key(
            uid,
            f"sem5_study_{today_str}",
            "study_target_today",
            f"Today's Study Targets ({len(today_study)} pending)",
            f"Next up: {today_study[0].get('title', 'Study Session')}",
            "tasks.html",
            f"{today_str} {study_rem_time}",
        )

    # Upcoming timed sessions starting within lead window
    now_mins = now_dt.hour * 60 + now_dt.minute
    for t in today_study:
        st = (t.get("start_time") or "")[:5]
        if ":" in st:
            try:
                sh, sm = [int(x) for x in st.split(":")]
                delta_m = (sh * 60 + sm) - now_mins
                if 0 <= delta_m <= lead_mins:
                    _ensure_notif_by_key(
                        uid,
                        f"upcoming_sess_{t['id']}_{today_str}",
                        "upcoming_study_session",
                        f"Upcoming Study Session at {st}: {t.get('title', '')}",
                        f"Subject: {t.get('subject') or t.get('category') or 'Study'} • {t.get('estimated_minutes') or 60} min",
                        "calendar.html",
                        f"{today_str} {st}",
                    )
            except Exception:
                pass

    # Task due today & Unfinished / Overdue task alerts
    if cfg.get("task_deadline_reminders", True):
        due_today = [t for t in all_tasks if not t.get("completed") and (t.get("task_date") or "")[:10] == today_str]
        overdue = [t for t in all_tasks if not t.get("completed") and t.get("task_date") and str(t["task_date"])[:10] < today_str]
        if due_today:
            _ensure_notif_by_key(
                uid,
                f"tasks_due_{today_str}",
                "task_due_today",
                f"{len(due_today)} unfinished task(s) today",
                f"Next: {due_today[0].get('title', 'Pending task')}",
                "tasks.html",
                today_str,
            )
        if overdue:
            _ensure_notif_by_key(
                uid,
                f"tasks_overdue_{today_str}",
                "overdue_task",
                f"{len(overdue)} overdue / unfinished task(s)",
                f"Reschedule or complete: {overdue[0].get('title', 'Overdue task')}",
                "tasks.html",
                today_str,
            )

    # Upcoming lecture scheduled today
    if cfg.get("course_lecture_reminders", True):
        today_lecs = [
            s for s in courses_db.get_course_schedule(user_id=uid)
            if (s.get("scheduled_date") or "")[:10] == today_str and not s.get("completed")
        ]
        if today_lecs:
            _ensure_notif_by_key(
                uid,
                f"lecture_today_{today_str}",
                "upcoming_lecture",
                f"{len(today_lecs)} course lecture(s) scheduled today",
                f"Next lecture: {today_lecs[0].get('title', 'Course lecture')}",
                "courses.html",
                today_str,
            )

    # Revision deadlines (Semester V revision tasks + spaced revisions)
    if cfg.get("revision_reminders", True):
        rev_rem_time = cfg.get("revision_reminder_time") or "18:00"
        sem_revs_due = [
            t for t in all_tasks
            if not t.get("completed")
            and (t.get("task_type") or "") == "revision"
            and (t.get("task_date") or "")[:10] <= today_str
        ]
        revs = study_planner_db.get_revisions_grouped(user_id=uid)
        due_revs = (revs.get("overdue") or []) + (revs.get("today") or [])
        if (sem_revs_due or due_revs) and (now_hhmm >= rev_rem_time or any((r.get("task_date") or "")[:10] < today_str for r in sem_revs_due)):
            first_label = sem_revs_due[0].get("title") if sem_revs_due else f"{due_revs[0].get('subject_name', '')}: {due_revs[0].get('chapter_title', '')}"
            total_rev_cnt = len(sem_revs_due) + len(due_revs)
            _ensure_notif_by_key(
                uid,
                f"rev_due_{today_str}",
                "revision_due",
                f"{total_rev_cnt} revision deadline(s) due",
                first_label,
                "tasks.html",
                f"{today_str} {rev_rem_time}",
            )

    today_plans = [p for p in study_planner_db.get_study_plans(user_id=uid) if (p.get("planned_date") or "")[:10] == today_str and not p.get("completed")]
    if today_plans:
        _ensure_notif_by_key(
            uid,
            f"study_sess_{today_str}",
            "scheduled_study_session",
            f"{len(today_plans)} study session(s) planned today",
            f"{today_plans[0].get('subject_name', '')}: {today_plans[0].get('chapter_title', '')}",
            "study.html",
            today_str,
        )

    yesterday_str = (now_dt.date() - timedelta(days=1)).isoformat()
    y_unfinished = [t for t in get_plan_tasks_for_date(yesterday_str, user_id=uid) if t.get("status") != "Completed"]
    if y_unfinished:
        _ensure_notif_by_key(
            uid,
            f"missed_act_{today_str}",
            "missed_activity",
            f"{len(y_unfinished)} missed item(s) from yesterday",
            f"Review or reschedule '{y_unfinished[0].get('title', '')}' in My Day.",
            "my-day.html",
            today_str,
        )

    # Weekly review available notification (week-keyed deduplication)
    iso_year, iso_week, _ = now_dt.isocalendar()
    if now_dt.weekday() in (5, 6, 0):
        _ensure_notif_by_key(
            uid,
            f"weekly_rev_{iso_year}_W{iso_week:02d}",
            "weekly_review",
            "Weekly Productivity Review Available",
            "Review this week's tasks, study hours, lectures, and habits.",
            "weekly-review.html",
            today_str,
        )

    if _sb_ready("notifications"):
        rows = get_supabase_client().table("notifications").select("*").eq("user_id", uid).order("created_at", desc=True).limit(30).execute().data or []
        return [_normalize_sb_notif(r) for r in rows]

    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 30", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    for r in rows:
        r["is_read"] = bool(r.get("is_read"))
    return rows


def mark_all_notifications_read(user_id: Optional[str] = None) -> int:
    uid = get_effective_user_id(user_id)
    if _sb_ready("notifications"):
        res = get_supabase_client().table("notifications").update({"is_read": True}).eq("user_id", uid).eq("is_read", False).execute()
        return len(res.data or [])
    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0", (uid,))
    cnt = cur.rowcount
    conn.commit()
    conn.close()
    return cnt


def mark_notification_read(notif_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    if _sb_ready("notifications"):
        res = get_supabase_client().table("notifications").update({"is_read": True}).eq("id", notif_id).eq("user_id", uid).execute()
        return bool(res.data)
    init_daily_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?", (notif_id, uid))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def get_daily_analytics(user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    reviews = get_daily_reviews(limit=14, user_id=uid)
    today_focus = get_todays_focus(user_id=uid)
    courses_dash = courses_db.get_courses_dashboard(user_id=uid)
    exams_ov = exam_db.get_exam_overview()

    all_plan_tasks = get_plan_tasks_for_date(today_focus["date"], user_id=uid)
    frequently_postponed = sorted(
        [t for t in all_plan_tasks if (t.get("postpone_count") or 0) > 0],
        key=lambda x: x.get("postpone_count", 0),
        reverse=True,
    )[:5]

    most_productive = sorted(reviews, key=lambda r: r.get("completion_pct", 0), reverse=True)[:3]
    return {
        "today_focus": today_focus,
        "daily_reviews": reviews,
        "most_productive_days": [{"date": r["review_date"], "completion_pct": r["completion_pct"]} for r in most_productive],
        "frequently_postponed": frequently_postponed,
        "course_progress_pct": courses_dash.get("overall_completion_pct", 0.0),
        "exam_readiness_pct": exams_ov.get("overall_readiness", 0.0),
    }
