import sqlite3
import uuid
import json
import re
from datetime import datetime, date, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))
from typing import List, Dict, Any, Optional
from pathlib import Path
from backend.config import settings
from backend.database.supabase_client import get_supabase_client
from backend.database.auth_context import get_effective_user_id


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

DB_FILE = settings.DATA_DIR / "taskflow.db"

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_FILE))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Tasks Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        title TEXT NOT NULL,
        description TEXT DEFAULT '',
        task_date TEXT NOT NULL,
        due_date TEXT,
        start_time TEXT,
        end_time TEXT,
        priority TEXT DEFAULT 'Medium',
        category TEXT DEFAULT 'Personal',
        status TEXT DEFAULT 'pending',
        completed INTEGER DEFAULT 0,
        completed_at TEXT,
        is_focus INTEGER DEFAULT 0,
        is_recurring INTEGER DEFAULT 0,
        recurrence_rule TEXT,
        notes TEXT DEFAULT '',
        position INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    # 2. Categories Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS categories (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        icon TEXT DEFAULT 'folder',
        color TEXT DEFAULT '#3b82f6',
        is_default INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """)

    # 3. Daily Productivity
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS daily_productivity (
        id TEXT PRIMARY KEY,
        log_date TEXT NOT NULL UNIQUE,
        total_tasks INTEGER DEFAULT 0,
        completed_tasks INTEGER DEFAULT 0,
        completion_rate REAL DEFAULT 0.0,
        productivity_score REAL DEFAULT 0.0,
        streak_count INTEGER DEFAULT 0,
        notes TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    # 4. Subjects Table (Study Mode)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS subjects (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        icon TEXT DEFAULT 'book',
        color TEXT DEFAULT '#6366f1',
        description TEXT DEFAULT '',
        target_weekly_hours REAL DEFAULT 8.0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    # 5. Study Sessions Table (Study Mode)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS study_sessions (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        subject_id TEXT,
        task_id TEXT,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        duration_minutes INTEGER NOT NULL,
        session_type TEXT DEFAULT 'pomodoro',
        notes TEXT DEFAULT '',
        completed INTEGER DEFAULT 1,
        created_at TEXT NOT NULL
    )
    """)

    # 6. Study Goals Table (Study Mode)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS study_goals (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        subject_id TEXT,
        title TEXT NOT NULL,
        description TEXT DEFAULT '',
        target_value REAL NOT NULL DEFAULT 100.0,
        current_value REAL NOT NULL DEFAULT 0.0,
        unit TEXT DEFAULT 'Chapters',
        deadline TEXT,
        status TEXT DEFAULT 'in_progress',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    # Default categories
    cursor.execute("SELECT COUNT(*) FROM categories")
    if cursor.fetchone()[0] == 0:
        defaults = [
            ("Study", "book-open", "#8b5cf6", 1),
            ("Coding", "code", "#3b82f6", 1),
            ("College", "graduation-cap", "#ec4899", 1),
            ("Project", "briefcase", "#10b981", 1),
            ("Gym", "dumbbell", "#f59e0b", 1),
            ("Personal", "user", "#6366f1", 1),
            ("Other", "tag", "#64748b", 1),
        ]
        now_str = datetime.now().isoformat()
        for name, icon, color, is_def in defaults:
            cursor.execute(
                "INSERT OR IGNORE INTO categories (id, name, icon, color, is_default, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), name, icon, color, is_def, now_str)
            )

    # Default subjects (Study Mode)
    cursor.execute("SELECT COUNT(*) FROM subjects")
    if cursor.fetchone()[0] == 0:
        default_subjects = [
            ("Java", "code", "#f59e0b", "Core Java, Collections, Multithreading & Spring Boot", 8.0),
            ("DSA", "network-wired", "#ef4444", "Data Structures & Algorithms in Java / C++", 10.0),
            ("Operating Systems", "microchip", "#3b82f6", "Processes, Memory Management & Synchronization", 6.0),
            ("DBMS", "database", "#10b981", "Relational Models, SQL, Normalization & Indexing", 6.0),
            ("Computer Networks", "wifi", "#8b5cf6", "OSI model, TCP/IP, Routing & Protocols", 5.0),
            ("Automata", "diagram-project", "#ec4899", "Theory of Computation, DFA, NFA, Turing Machines", 5.0),
            ("Web Development", "globe", "#0ea5e9", "Full-stack development with Next.js, FastAPI & CSS", 8.0),
            ("Mathematics", "calculator", "#14b8a6", "Discrete math, Linear algebra & Probability", 6.0),
            ("College Projects", "folder-tree", "#6366f1", "Capstone & Semester Software Engineering Projects", 6.0)
        ]
        now_str = datetime.now().isoformat()
        for name, icon, color, desc, target_h in default_subjects:
            cursor.execute(
                "INSERT OR IGNORE INTO subjects (id, name, icon, color, description, target_weekly_hours, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), name, icon, color, desc, target_h, now_str, now_str)
            )

    conn.commit()
    for tbl in ("tasks", "subjects", "daily_productivity"):
        try:
            cursor.execute(f"ALTER TABLE {tbl} ADD COLUMN user_id TEXT")
            conn.commit()
        except Exception:
            pass
    for col_def in (
        "subject TEXT DEFAULT ''",
        "unit_number TEXT DEFAULT ''",
        "estimated_minutes INTEGER",
        "task_type TEXT DEFAULT 'personal'",
        "task_status TEXT DEFAULT 'Pending'",
        "checklist TEXT DEFAULT '[]'",
        "plan_key TEXT DEFAULT ''",
    ):
        try:
            cursor.execute(f"ALTER TABLE tasks ADD COLUMN {col_def}")
            conn.commit()
        except Exception:
            pass
    try:
        cursor.execute("UPDATE tasks SET user_id = ? WHERE user_id IS NULL", (settings.DEFAULT_USER_ID,))
        conn.commit()
    except Exception:
        pass
    conn.close()

# Initialize upon import
init_db()

_PRIO_TO_SUPA = {
    "urgent": "p1", "p1": "p1",
    "high": "p2", "p2": "p2",
    "medium": "p3", "p3": "p3",
    "low": "p4", "p4": "p4",
}

_SUPA_TO_PRIO = {
    "p1": "Urgent",
    "p2": "High",
    "p3": "Medium",
    "p4": "Low",
    "urgent": "Urgent",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
}

_META_RE = re.compile(r"\n?<!--AIRA_META:(\{.*\})-->$", re.DOTALL)


def _compute_end_time(start_time: Optional[str], estimated_minutes: Optional[int]) -> Optional[str]:
    if not start_time or not estimated_minutes:
        return None
    try:
        parts = str(start_time).strip()[:5].split(":")
        h, m = int(parts[0]), int(parts[1])
        total = min(23 * 60 + 59, h * 60 + m + int(estimated_minutes))
        return f"{total // 60:02d}:{total % 60:02d}"
    except Exception:
        return None


def _compute_duration_minutes(start_time: Optional[str], end_time: Optional[str]) -> Optional[int]:
    if not start_time or not end_time:
        return None
    try:
        sh, sm = [int(x) for x in str(start_time).strip()[:5].split(":")]
        eh, em = [int(x) for x in str(end_time).strip()[:5].split(":")]
        diff = (eh * 60 + em) - (sh * 60 + sm)
        return diff if diff > 0 else None
    except Exception:
        return None


def _normalize_checklist(raw: Any) -> List[Dict[str, Any]]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return []
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            out.append({"text": item.strip(), "done": False})
        elif isinstance(item, dict) and str(item.get("text") or "").strip():
            out.append({"text": str(item.get("text")).strip(), "done": bool(item.get("done"))})
    return out


def _normalize_task_status(task_data: Dict[str, Any]) -> tuple[bool, str, str]:
    """Returns (completed_bool, app_status_lower, display_task_status)."""
    ts = str(task_data.get("task_status") or "").strip()
    st = str(task_data.get("status") or "").strip().lower()
    comp_flag = task_data.get("completed")
    if ts.lower() == "completed" or st in ("completed", "done") or comp_flag is True or comp_flag == 1:
        return True, "completed", "Completed"
    if ts.lower() == "in progress" or st == "in_progress":
        return False, "in_progress", "In Progress"
    if st == "archived":
        return False, "archived", "Pending"
    return False, "pending", "Pending"


def _pack_description(clean_desc: str, meta: Dict[str, Any]) -> str:
    clean = _META_RE.sub("", clean_desc or "").rstrip()
    compact_meta = {k: v for k, v in meta.items() if v not in (None, "", [], False)}
    if not compact_meta:
        return clean
    payload = json.dumps(compact_meta, ensure_ascii=False, separators=(",", ":"))
    return f"{clean}\n<!--AIRA_META:{payload}-->" if clean else f"<!--AIRA_META:{payload}-->"


def _unpack_description(raw_desc: Optional[str]) -> tuple[str, Dict[str, Any]]:
    if not raw_desc:
        return "", {}
    m = _META_RE.search(raw_desc)
    if not m:
        return raw_desc, {}
    clean = raw_desc[:m.start()].rstrip()
    try:
        meta = json.loads(m.group(1))
        return clean, meta if isinstance(meta, dict) else {}
    except Exception:
        return clean, {}


def _to_supabase_task(task_data: Dict[str, Any]) -> Dict[str, Any]:
    raw_prio = (task_data.get("priority") or "medium").lower()
    supa_prio = _PRIO_TO_SUPA.get(raw_prio, "p3")
    is_comp, app_status, task_status = _normalize_task_status(task_data)
    supa_status = "completed" if is_comp else ("archived" if app_status == "archived" else "todo")
    due_time = task_data.get("start_time") or None
    if due_time and len(due_time) == 5:
        due_time = f"{due_time}:00"
    meta = {
        "end_time": task_data.get("end_time") or None,
        "estimated_minutes": task_data.get("estimated_minutes"),
        "category": task_data.get("category") or "Personal",
        "subject": task_data.get("subject") or "",
        "unit_number": task_data.get("unit_number") or "",
        "task_type": task_data.get("task_type") or "personal",
        "task_status": task_status,
        "notes": task_data.get("notes") or "",
        "checklist": _normalize_checklist(task_data.get("checklist")),
        "is_focus": bool(task_data.get("is_focus")),
        "plan_key": task_data.get("plan_key") or "",
    }
    packed_desc = _pack_description(task_data.get("description") or "", meta)
    return {
        "id": task_data.get("id"),
        "user_id": get_effective_user_id(task_data.get("user_id")),
        "title": task_data.get("title", "Untitled Task").strip(),
        "description": packed_desc,
        "due_date": task_data.get("task_date") or task_data.get("due_date") or ist_today().isoformat(),
        "due_time": due_time,
        "priority": supa_prio,
        "status": supa_status,
        "recurrence_rule": task_data.get("recurrence_rule"),
        "position": int(task_data.get("position") or 0),
        "completed_at": task_data.get("completed_at"),
    }


def _from_supabase_task(row: Dict[str, Any], local_meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    clean_desc, embedded_meta = _unpack_description(row.get("description") or "")
    meta = {**(local_meta or {}), **embedded_meta}
    supa_status = (row.get("status") or "todo").lower()
    is_comp = supa_status in ("completed", "done") or bool(row.get("completed"))
    task_status = "Completed" if is_comp else (meta.get("task_status") or ("In Progress" if row.get("task_status") == "In Progress" else "Pending"))
    if not is_comp and task_status not in ("Pending", "In Progress"):
        task_status = "Pending"
    app_status = "completed" if is_comp else ("archived" if supa_status == "archived" else ("in_progress" if task_status == "In Progress" else "pending"))
    raw_prio = (row.get("priority") or "p3").lower()
    app_prio = _SUPA_TO_PRIO.get(raw_prio, "Medium")
    due_date = row.get("task_date") or row.get("due_date") or ist_today().isoformat()
    if isinstance(due_date, str) and len(due_date) > 10:
        due_date = due_date[:10]
    due_time = row.get("start_time") or row.get("due_time")
    if isinstance(due_time, str) and len(due_time) >= 5:
        due_time = due_time[:5]
    end_time = row.get("end_time") or meta.get("end_time")
    if isinstance(end_time, str) and len(end_time) >= 5:
        end_time = end_time[:5]
    est_mins = row.get("estimated_minutes") if row.get("estimated_minutes") is not None else meta.get("estimated_minutes")
    if est_mins is None and due_time and end_time:
        est_mins = _compute_duration_minutes(due_time, end_time)
    if est_mins is not None:
        try:
            est_mins = int(est_mins)
        except Exception:
            est_mins = None
    checklist = _normalize_checklist(row.get("checklist") if row.get("checklist") is not None else meta.get("checklist"))
    return {
        "id": row.get("id"),
        "user_id": row.get("user_id"),
        "title": row.get("title") or "",
        "description": clean_desc,
        "task_date": due_date,
        "due_date": due_date,
        "start_time": due_time or meta.get("start_time"),
        "end_time": end_time or _compute_end_time(due_time, est_mins),
        "estimated_minutes": est_mins,
        "priority": app_prio,
        "category": row.get("category") or meta.get("category") or "Personal",
        "subject": row.get("subject") or meta.get("subject") or "",
        "unit_number": row.get("unit_number") or meta.get("unit_number") or "",
        "task_type": row.get("task_type") or meta.get("task_type") or "personal",
        "task_status": task_status,
        "status": app_status,
        "completed": is_comp,
        "completed_at": row.get("completed_at"),
        "is_focus": bool(row.get("is_focus") if "is_focus" in row else meta.get("is_focus", False)),
        "is_recurring": bool(row.get("is_recurring") or row.get("recurrence_rule")),
        "recurrence_rule": row.get("recurrence_rule"),
        "notes": row.get("notes") if "notes" in row else (meta.get("notes") or ""),
        "checklist": checklist,
        "plan_key": row.get("plan_key") or meta.get("plan_key") or "",
        "position": row.get("position") or 0,
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _cache_task_sqlite(task: Dict[str, Any]):
    try:
        uid = get_effective_user_id(task.get("user_id"))
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT OR REPLACE INTO tasks (
            id, user_id, title, description, task_date, due_date, start_time, end_time,
            priority, category, status, completed, completed_at, is_focus,
            is_recurring, recurrence_rule, notes, position, created_at, updated_at,
            subject, unit_number, estimated_minutes, task_type, task_status, checklist, plan_key
        ) VALUES (
            :id, :user_id, :title, :description, :task_date, :due_date, :start_time, :end_time,
            :priority, :category, :status, :completed, :completed_at, :is_focus,
            :is_recurring, :recurrence_rule, :notes, :position, :created_at, :updated_at,
            :subject, :unit_number, :estimated_minutes, :task_type, :task_status, :checklist, :plan_key
        )
        """, {
            **task,
            "user_id": uid,
            "completed": 1 if task.get("completed") else 0,
            "is_focus": 1 if task.get("is_focus") else 0,
            "is_recurring": 1 if task.get("is_recurring") else 0,
            "subject": task.get("subject") or "",
            "unit_number": task.get("unit_number") or "",
            "estimated_minutes": task.get("estimated_minutes"),
            "task_type": task.get("task_type") or "personal",
            "task_status": task.get("task_status") or ("Completed" if task.get("completed") else "Pending"),
            "checklist": json.dumps(_normalize_checklist(task.get("checklist"))),
            "plan_key": task.get("plan_key") or "",
        })
        conn.commit()
        conn.close()
    except Exception:
        pass

def _get_sqlite_task_meta_map() -> Dict[str, Dict[str, Any]]:
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, start_time, end_time, category, is_focus, notes FROM tasks")
        rows = cursor.fetchall()
        conn.close()
        return {r["id"]: dict(r) for r in rows}
    except Exception:
        return {}

def _sync_to_supabase_task(task_data: dict, action: str = "upsert"):
    """Sync task changes to Supabase PostgreSQL."""
    client = get_supabase_client()
    if not client:
        return
    try:
        if action == "upsert":
            client.table("tasks").upsert(_to_supabase_task(task_data)).execute()
        elif action == "delete":
            client.table("tasks").delete().eq("id", task_data.get("id")).execute()
    except Exception:
        pass

def _filter_and_sort_tasks(
    items: List[Dict[str, Any]],
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    task_date: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = "time",
    subject: Optional[str] = None,
    task_type: Optional[str] = None,
) -> List[Dict[str, Any]]:
    today_str = ist_today().isoformat()
    filtered = []
    for t in items:
        comp = bool(t.get("completed"))
        t_date = t.get("task_date") or today_str
        if status:
            if status == "pending" and comp:
                continue
            elif status == "in_progress" and (comp or (t.get("task_status") or "").lower() != "in progress"):
                continue
            elif status == "completed" and not comp:
                continue
            elif status == "overdue" and (comp or t_date >= today_str):
                continue
            elif status == "today" and t_date != today_str:
                continue
            elif status == "upcoming" and t_date <= today_str:
                continue
            elif status not in ("all", "pending", "in_progress", "completed", "overdue", "today", "upcoming") and t.get("status") != status:
                continue
        if priority and priority.lower() != "all" and (t.get("priority") or "").lower() != priority.lower():
            continue
        if category and category.lower() != "all" and (t.get("category") or "").lower() != category.lower():
            continue
        if subject and subject.lower() != "all" and (t.get("subject") or "").lower() != subject.lower():
            continue
        if task_type and task_type.lower() != "all" and (t.get("task_type") or "personal").lower() != task_type.lower():
            continue
        if task_date and t_date != task_date:
            continue
        if search:
            q = search.lower()
            hay = f"{t.get('title', '')} {t.get('description', '')} {t.get('notes', '')} {t.get('subject', '')} {t.get('unit_number', '')}".lower()
            if q not in hay:
                continue
        filtered.append(t)

    prio_rank = {"urgent": 1, "high": 2, "medium": 3, "low": 4}
    if sort_by == "priority":
        filtered.sort(key=lambda t: (prio_rank.get((t.get("priority") or "").lower(), 5), t.get("task_date") or "", t.get("start_time") or "23:59"))
    elif sort_by == "created":
        filtered.sort(key=lambda t: t.get("created_at") or "", reverse=True)
    elif sort_by == "status":
        filtered.sort(key=lambda t: (1 if t.get("completed") else 0, t.get("task_date") or ""))
    else:
        filtered.sort(key=lambda t: (t.get("task_date") or "", t.get("start_time") or "23:59", t.get("created_at") or ""))
    return filtered

# --- Task Operations ---

def get_tasks(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    task_date: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = "time",
    subject: Optional[str] = None,
    task_type: Optional[str] = None,
) -> List[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            uid = get_effective_user_id()
            res = client.table("tasks").select("*").eq("user_id", uid).execute()
            meta_map = _get_sqlite_task_meta_map()
            tasks = [_from_supabase_task(r, meta_map.get(r.get("id"))) for r in (res.data or [])]
            return _filter_and_sort_tasks(tasks, status, priority, category, task_date, search, sort_by, subject=subject, task_type=task_type)
        except Exception:
            pass

    uid = get_effective_user_id()
    conn = get_connection()
    cursor = conn.cursor()
    
    query = "SELECT * FROM tasks WHERE (user_id = ? OR (user_id IS NULL AND ? = ?))"
    params = [uid, uid, settings.DEFAULT_USER_ID]

    if status:
        if status == "pending":
            query += " AND completed = 0"
        elif status == "completed":
            query += " AND completed = 1"
        elif status == "overdue":
            today_str = ist_today().isoformat()
            query += " AND completed = 0 AND task_date < ?"
            params.append(today_str)
        elif status == "today":
            today_str = ist_today().isoformat()
            query += " AND task_date = ?"
            params.append(today_str)
        elif status == "upcoming":
            today_str = ist_today().isoformat()
            query += " AND task_date > ?"
            params.append(today_str)
        elif status != "all":
            query += " AND status = ?"
            params.append(status)

    if priority and priority.lower() != "all":
        query += " AND LOWER(priority) = LOWER(?)"
        params.append(priority)

    if category and category.lower() != "all":
        query += " AND LOWER(category) = LOWER(?)"
        params.append(category)

    if task_date:
        query += " AND task_date = ?"
        params.append(task_date)

    if search:
        query += " AND (title LIKE ? OR description LIKE ? OR notes LIKE ?)"
        wildcard = f"%{search}%"
        params.extend([wildcard, wildcard, wildcard])

    if sort_by == "priority":
        query += """ ORDER BY 
            CASE LOWER(priority)
                WHEN 'urgent' THEN 1
                WHEN 'high' THEN 2
                WHEN 'medium' THEN 3
                WHEN 'low' THEN 4
                ELSE 5
            END ASC, task_date ASC, start_time ASC"""
    elif sort_by == "created":
        query += " ORDER BY created_at DESC"
    elif sort_by == "status":
        query += " ORDER BY completed ASC, task_date ASC"
    else:
        query += " ORDER BY task_date ASC, CASE WHEN start_time IS NULL OR start_time = '' THEN '23:59' ELSE start_time END ASC, created_at ASC"

    cursor.execute(query, params)
    rows = []
    for r in cursor.fetchall():
        d = dict(r)
        d["checklist"] = _normalize_checklist(d.get("checklist"))
        d["completed"] = bool(d.get("completed"))
        d["is_focus"] = bool(d.get("is_focus"))
        d["is_recurring"] = bool(d.get("is_recurring"))
        d["task_status"] = "Completed" if d["completed"] else (d.get("task_status") or "Pending")
        rows.append(d)
    conn.close()

    return _filter_and_sort_tasks(rows, status, priority, category, task_date, search, sort_by, subject=subject, task_type=task_type)

def get_task_by_id(task_id: str) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            uid = get_effective_user_id()
            res = client.table("tasks").select("*").eq("id", task_id).eq("user_id", uid).limit(1).execute()
            if res.data:
                meta = _get_sqlite_task_meta_map().get(task_id)
                return _from_supabase_task(res.data[0], meta)
            return None
        except Exception:
            pass

    uid = get_effective_user_id()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ? AND (user_id = ? OR (user_id IS NULL AND ? = ?))", (task_id, uid, uid, settings.DEFAULT_USER_ID))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    d["checklist"] = _normalize_checklist(d.get("checklist"))
    d["completed"] = bool(d.get("completed"))
    d["is_focus"] = bool(d.get("is_focus"))
    d["is_recurring"] = bool(d.get("is_recurring"))
    d["task_status"] = "Completed" if d["completed"] else (d.get("task_status") or "Pending")
    return d

def create_task(data: Dict[str, Any]) -> Dict[str, Any]:
    task_id = data.get("id") or str(uuid.uuid4())
    now_str = ist_now_iso()
    task_date = (data.get("task_date") or data.get("due_date") or ist_today().isoformat())[:10]
    completed, app_status, task_status = _normalize_task_status(data)
    completed_at = now_str if completed else None
    start_time = data.get("start_time") or None
    if start_time and len(start_time) >= 5:
        start_time = start_time[:5]
    est_mins = data.get("estimated_minutes")
    if est_mins is not None:
        est_mins = int(est_mins)
    end_time = data.get("end_time") or _compute_end_time(start_time, est_mins)
    if end_time and len(end_time) >= 5:
        end_time = end_time[:5]
    if est_mins is None and start_time and end_time:
        est_mins = _compute_duration_minutes(start_time, end_time)

    subject = (data.get("subject") or "").strip()
    category = (data.get("category") or (subject if subject else "Personal")).strip()
    task_type = (data.get("task_type") or ("study" if subject else "personal")).strip().lower()

    task = {
        "id": task_id,
        "user_id": get_effective_user_id(data.get("user_id")),
        "title": data.get("title", "Untitled Task").strip(),
        "description": _META_RE.sub("", data.get("description") or "").rstrip(),
        "task_date": task_date,
        "due_date": task_date,
        "start_time": start_time,
        "end_time": end_time,
        "estimated_minutes": est_mins,
        "priority": (data.get("priority") or "Medium").capitalize(),
        "category": category,
        "subject": subject,
        "unit_number": (data.get("unit_number") or "").strip(),
        "task_type": task_type,
        "task_status": task_status,
        "status": app_status,
        "completed": completed,
        "completed_at": completed_at,
        "is_focus": bool(data.get("is_focus")),
        "is_recurring": bool(data.get("is_recurring")),
        "recurrence_rule": data.get("recurrence_rule"),
        "notes": data.get("notes") or "",
        "checklist": _normalize_checklist(data.get("checklist")),
        "plan_key": (data.get("plan_key") or "").strip(),
        "position": data.get("position", 0),
        "created_at": data.get("created_at") or now_str,
        "updated_at": now_str
    }

    client = get_supabase_client()
    if client:
        res = client.table("tasks").upsert(_to_supabase_task(task)).execute()
        _cache_task_sqlite(task)
        if res.data:
            return _from_supabase_task(res.data[0], task)
        return task

    _cache_task_sqlite(task)
    return task

def update_task(task_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    existing = get_task_by_id(task_id)
    if not existing:
        return None

    now_str = ist_now_iso()
    cleaned_updates = dict(updates)
    if "description" in cleaned_updates and cleaned_updates["description"] is not None:
        cleaned_updates["description"] = _META_RE.sub("", str(cleaned_updates["description"])).rstrip()
    merged = {**existing, **cleaned_updates, "updated_at": now_str}

    # Synchronize completed <-> task_status <-> status cleanly (never auto-completes)
    if "task_status" in cleaned_updates and cleaned_updates["task_status"] is not None:
        ts = str(cleaned_updates["task_status"]).strip()
        if ts.lower() == "completed":
            merged["completed"] = True
            merged["status"] = "completed"
            merged["task_status"] = "Completed"
            merged["completed_at"] = existing.get("completed_at") or now_str
        elif ts.lower() == "in progress":
            merged["completed"] = False
            merged["status"] = "in_progress"
            merged["task_status"] = "In Progress"
            merged["completed_at"] = None
        else:
            merged["completed"] = False
            merged["status"] = "pending"
            merged["task_status"] = "Pending"
            merged["completed_at"] = None
    elif "completed" in cleaned_updates and cleaned_updates["completed"] is not None:
        is_comp = bool(cleaned_updates["completed"])
        merged["completed"] = is_comp
        merged["status"] = "completed" if is_comp else "pending"
        merged["task_status"] = "Completed" if is_comp else "Pending"
        merged["completed_at"] = (existing.get("completed_at") or now_str) if is_comp else None

    if "is_focus" in cleaned_updates and cleaned_updates["is_focus"] is not None:
        merged["is_focus"] = bool(cleaned_updates["is_focus"])

    if "priority" in cleaned_updates and cleaned_updates["priority"]:
        merged["priority"] = str(cleaned_updates["priority"]).capitalize()

    if "task_date" in cleaned_updates and cleaned_updates["task_date"]:
        merged["task_date"] = str(cleaned_updates["task_date"])[:10]
        merged["due_date"] = merged["task_date"]

    if "start_time" in cleaned_updates:
        st = cleaned_updates["start_time"]
        merged["start_time"] = st[:5] if st else None

    if "estimated_minutes" in cleaned_updates and cleaned_updates["estimated_minutes"] is not None:
        merged["estimated_minutes"] = int(cleaned_updates["estimated_minutes"])
        if merged.get("start_time") and "end_time" not in cleaned_updates:
            merged["end_time"] = _compute_end_time(merged["start_time"], merged["estimated_minutes"])
    elif "start_time" in cleaned_updates and merged.get("start_time") and merged.get("estimated_minutes") and "end_time" not in cleaned_updates:
        merged["end_time"] = _compute_end_time(merged["start_time"], merged["estimated_minutes"])

    if "checklist" in cleaned_updates and cleaned_updates["checklist"] is not None:
        merged["checklist"] = _normalize_checklist(cleaned_updates["checklist"])

    client = get_supabase_client()
    if client:
        res = client.table("tasks").upsert(_to_supabase_task(merged)).execute()
        _cache_task_sqlite(merged)
        if res.data:
            return _from_supabase_task(res.data[0], merged)
        return merged

    _cache_task_sqlite(merged)
    return merged

def delete_task(task_id: str) -> bool:
    client = get_supabase_client()
    if client:
        uid = get_effective_user_id()
        res = client.table("tasks").delete().eq("id", task_id).eq("user_id", uid).execute()
        deleted = bool(res.data)
        try:
            conn = get_connection()
            conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            conn.commit()
            conn.close()
        except Exception:
            pass
        return deleted

    existing = get_task_by_id(task_id)
    if not existing:
        return False
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return True

def toggle_complete(task_id: str) -> Optional[Dict[str, Any]]:
    task = get_task_by_id(task_id)
    if not task:
        return None
    new_completed = 0 if task.get("completed") else 1
    return update_task(task_id, {"completed": new_completed})

def toggle_focus(task_id: str) -> Optional[Dict[str, Any]]:
    task = get_task_by_id(task_id)
    if not task:
        return None
    new_focus = 0 if task.get("is_focus") else 1
    return update_task(task_id, {"is_focus": new_focus})

# --- Category Operations ---

def get_categories() -> List[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            res = client.table("categories").select("*").order("is_default", desc=True).order("name").execute()
            if res.data is not None:
                return res.data
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM categories ORDER BY is_default DESC, name ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def create_category(name: str, icon: str = "folder", color: str = "#3b82f6") -> Dict[str, Any]:
    cat_id = str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    cat = {
        "id": cat_id,
        "name": name.strip(),
        "icon": icon,
        "color": color,
        "is_default": False,
        "created_at": now_str
    }
    client = get_supabase_client()
    if client:
        res = client.table("categories").upsert(cat, on_conflict="name").execute()
        if res.data:
            return res.data[0]
        return cat

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO categories (id, name, icon, color, is_default, created_at) VALUES (:id, :name, :icon, :color, :is_default, :created_at)",
        {**cat, "is_default": 0}
    )
    conn.commit()
    conn.close()
    return cat

def delete_category(cat_id: str) -> bool:
    client = get_supabase_client()
    if client:
        res = client.table("categories").delete().eq("id", cat_id).eq("is_default", False).execute()
        return bool(res.data)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM categories WHERE id = ? AND is_default = 0", (cat_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0

# --- STUDY MODE OPERATIONS ---

# 1. Subjects
def get_subjects() -> List[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            res = client.table("subjects").select("*").eq("user_id", get_effective_user_id()).order("name").execute()
            if res.data is not None:
                return res.data
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subjects ORDER BY name ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_subject_by_id(sub_id: str) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            res = client.table("subjects").select("*").eq("id", sub_id).eq("user_id", get_effective_user_id()).limit(1).execute()
            return res.data[0] if res.data else None
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subjects WHERE id = ?", (sub_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def create_subject(data: Dict[str, Any]) -> Dict[str, Any]:
    sub_id = str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    subject = {
        "id": sub_id,
        "user_id": get_effective_user_id(data.get("user_id")),
        "name": data.get("name", "New Subject").strip(),
        "icon": data.get("icon", "book"),
        "color": data.get("color", "#6366f1"),
        "description": data.get("description", ""),
        "target_weekly_hours": float(data.get("target_weekly_hours", 8.0)),
        "created_at": now_str,
        "updated_at": now_str
    }
    client = get_supabase_client()
    if client:
        res = client.table("subjects").upsert(subject, on_conflict="name").execute()
        if res.data:
            return res.data[0]
        return subject

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO subjects (id, name, icon, color, description, target_weekly_hours, created_at, updated_at)
    VALUES (:id, :name, :icon, :color, :description, :target_weekly_hours, :created_at, :updated_at)
    """, {k: v for k, v in subject.items() if k != "user_id"})
    conn.commit()
    conn.close()
    return subject


def ensure_study_subject(name: str, color: str = "#8B5CF6", target_weekly_hours: float = 8.0) -> Optional[Dict[str, Any]]:
    """Idempotently ensures a subject exists in Study Mode's subjects list for the current user."""
    clean = (name or "").strip()
    if not clean:
        return None
    existing = get_subjects()
    for s in existing:
        if (s.get("name") or "").strip().lower() == clean.lower():
            return s
    try:
        return create_subject({
            "name": clean,
            "icon": "book",
            "color": color or "#8B5CF6",
            "description": "Linked semester exam subject",
            "target_weekly_hours": target_weekly_hours,
        })
    except Exception:
        return None

def update_subject(sub_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    existing = get_subject_by_id(sub_id)
    if not existing:
        return None
    data["updated_at"] = datetime.now().isoformat()

    client = get_supabase_client()
    if client:
        res = client.table("subjects").update(data).eq("id", sub_id).eq("user_id", get_effective_user_id()).execute()
        return res.data[0] if res.data else get_subject_by_id(sub_id)

    conn = get_connection()
    cursor = conn.cursor()
    set_clause = ", ".join([f"{k} = ?" for k in data.keys()])
    params = list(data.values()) + [sub_id]
    cursor.execute(f"UPDATE subjects SET {set_clause} WHERE id = ?", params)
    conn.commit()
    conn.close()
    return get_subject_by_id(sub_id)

def delete_subject(sub_id: str) -> bool:
    client = get_supabase_client()
    if client:
        res = client.table("subjects").delete().eq("id", sub_id).eq("user_id", get_effective_user_id()).execute()
        return bool(res.data)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM subjects WHERE id = ?", (sub_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0

def _enrich_study_session(row: Dict[str, Any], subjects_map: Dict[str, Dict[str, Any]], tasks_map: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    sub = subjects_map.get(row.get("subject_id") or "") or {}
    tsk = tasks_map.get(row.get("task_id") or "") or {}
    return {
        **row,
        "subject_name": row.get("subject_name") or sub.get("name"),
        "subject_color": row.get("subject_color") or sub.get("color"),
        "subject_icon": row.get("subject_icon") or sub.get("icon"),
        "task_title": row.get("task_title") or tsk.get("title"),
    }

# 2. Study Sessions
def get_study_sessions(subject_id: Optional[str] = None, date_str: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            q = client.table("study_sessions").select("*").eq("user_id", get_effective_user_id()).order("start_time", desc=True).limit(limit)
            if subject_id:
                q = q.eq("subject_id", subject_id)
            res = q.execute()
            rows = res.data or []
            if date_str:
                rows = [r for r in rows if (r.get("start_time") or "")[:10] == date_str]
            subjects_map = {s["id"]: s for s in get_subjects()}
            tasks_map = {t["id"]: t for t in get_tasks()}
            return [_enrich_study_session(r, subjects_map, tasks_map) for r in rows]
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    query = """
    SELECT s.*, sub.name as subject_name, sub.color as subject_color, sub.icon as subject_icon, t.title as task_title
    FROM study_sessions s
    LEFT JOIN subjects sub ON s.subject_id = sub.id
    LEFT JOIN tasks t ON s.task_id = t.id
    WHERE 1=1
    """
    params = []
    if subject_id:
        query += " AND s.subject_id = ?"
        params.append(subject_id)
    if date_str:
        query += " AND date(s.start_time) = ?"
        params.append(date_str)
        
    query += " ORDER BY s.start_time DESC LIMIT ?"
    params.append(limit)
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_study_session_by_id(session_id: str) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            res = client.table("study_sessions").select("*").eq("id", session_id).eq("user_id", get_effective_user_id()).limit(1).execute()
            if not res.data:
                return None
            subjects_map = {s["id"]: s for s in get_subjects()}
            tasks_map = {t["id"]: t for t in get_tasks()}
            return _enrich_study_session(res.data[0], subjects_map, tasks_map)
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT s.*, sub.name as subject_name, sub.color as subject_color, sub.icon as subject_icon, t.title as task_title
    FROM study_sessions s
    LEFT JOIN subjects sub ON s.subject_id = sub.id
    LEFT JOIN tasks t ON s.task_id = t.id
    WHERE s.id = ?
    """, (session_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def create_study_session(data: Dict[str, Any]) -> Dict[str, Any]:
    sess_id = str(uuid.uuid4())
    now = datetime.now()
    now_str = now.isoformat()
    duration = int(data.get("duration_minutes", 25))
    
    start_time = data.get("start_time") or (now - timedelta(minutes=duration)).isoformat()
    end_time = data.get("end_time") or now_str

    session = {
        "id": sess_id,
        "user_id": get_effective_user_id(data.get("user_id")),
        "subject_id": data.get("subject_id") or None,
        "task_id": data.get("task_id") or None,
        "start_time": start_time,
        "end_time": end_time,
        "duration_minutes": duration,
        "session_type": data.get("session_type", "pomodoro"),
        "notes": data.get("notes", ""),
        "completed": bool(data.get("completed", True)),
        "created_at": now_str
    }

    client = get_supabase_client()
    if client:
        client.table("study_sessions").insert(session).execute()
        if session["task_id"] and data.get("mark_task_completed"):
            toggle_complete(session["task_id"])
        return get_study_session_by_id(sess_id) or session

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO study_sessions (id, user_id, subject_id, task_id, start_time, end_time, duration_minutes, session_type, notes, completed, created_at)
    VALUES (:id, :user_id, :subject_id, :task_id, :start_time, :end_time, :duration_minutes, :session_type, :notes, :completed, :created_at)
    """, {**session, "completed": 1 if session["completed"] else 0})
    conn.commit()
    conn.close()

    if session["task_id"] and data.get("mark_task_completed"):
        toggle_complete(session["task_id"])

    return get_study_session_by_id(sess_id) or session

def delete_study_session(session_id: str) -> bool:
    client = get_supabase_client()
    if client:
        res = client.table("study_sessions").delete().eq("id", session_id).eq("user_id", get_effective_user_id()).execute()
        return bool(res.data)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM study_sessions WHERE id = ?", (session_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0

def _enrich_study_goal(row: Dict[str, Any], subjects_map: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    sub = subjects_map.get(row.get("subject_id") or "") or {}
    target = float(row.get("target_value") or 100.0)
    current = float(row.get("current_value") or 0.0)
    return {
        **row,
        "subject_name": row.get("subject_name") or sub.get("name"),
        "subject_color": row.get("subject_color") or sub.get("color"),
        "progress_percentage": round(min(100.0, (current / target * 100.0)), 1) if target > 0 else 0.0
    }

# 3. Study Goals
def get_study_goals(subject_id: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            q = client.table("study_goals").select("*").eq("user_id", get_effective_user_id()).order("created_at", desc=True)
            if subject_id:
                q = q.eq("subject_id", subject_id)
            if status and status != "all":
                q = q.eq("status", status)
            res = q.execute()
            subjects_map = {s["id"]: s for s in get_subjects()}
            return [_enrich_study_goal(r, subjects_map) for r in (res.data or [])]
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    query = """
    SELECT g.*, sub.name as subject_name, sub.color as subject_color
    FROM study_goals g
    LEFT JOIN subjects sub ON g.subject_id = sub.id
    WHERE 1=1
    """
    params = []
    if subject_id:
        query += " AND g.subject_id = ?"
        params.append(subject_id)
    if status and status != "all":
        query += " AND g.status = ?"
        params.append(status)
    query += " ORDER BY g.created_at DESC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    result = []
    for r in rows:
        d = dict(r)
        target = d.get("target_value", 100.0) or 100.0
        current = d.get("current_value", 0.0) or 0.0
        d["progress_percentage"] = round(min(100.0, (current / target * 100.0)), 1) if target > 0 else 0.0
        result.append(d)
    return result

def get_study_goal_by_id(goal_id: str) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            res = client.table("study_goals").select("*").eq("id", goal_id).eq("user_id", get_effective_user_id()).limit(1).execute()
            if not res.data:
                return None
            subjects_map = {s["id"]: s for s in get_subjects()}
            return _enrich_study_goal(res.data[0], subjects_map)
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT g.*, sub.name as subject_name, sub.color as subject_color
    FROM study_goals g
    LEFT JOIN subjects sub ON g.subject_id = sub.id
    WHERE g.id = ?
    """, (goal_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    target = d.get("target_value", 100.0) or 100.0
    current = d.get("current_value", 0.0) or 0.0
    d["progress_percentage"] = round(min(100.0, (current / target * 100.0)), 1) if target > 0 else 0.0
    return d

def create_study_goal(data: Dict[str, Any]) -> Dict[str, Any]:
    goal_id = str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    goal = {
        "id": goal_id,
        "user_id": get_effective_user_id(data.get("user_id")),
        "subject_id": data.get("subject_id") or None,
        "title": data.get("title", "New Goal").strip(),
        "description": data.get("description", ""),
        "target_value": float(data.get("target_value", 100.0)),
        "current_value": float(data.get("current_value", 0.0)),
        "unit": data.get("unit", "Chapters"),
        "deadline": data.get("deadline"),
        "status": data.get("status", "in_progress"),
        "created_at": now_str,
        "updated_at": now_str
    }
    client = get_supabase_client()
    if client:
        client.table("study_goals").insert(goal).execute()
        return get_study_goal_by_id(goal_id) or goal

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO study_goals (id, user_id, subject_id, title, description, target_value, current_value, unit, deadline, status, created_at, updated_at)
    VALUES (:id, :user_id, :subject_id, :title, :description, :target_value, :current_value, :unit, :deadline, :status, :created_at, :updated_at)
    """, goal)
    conn.commit()
    conn.close()
    return get_study_goal_by_id(goal_id) or goal

def update_study_goal(goal_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    existing = get_study_goal_by_id(goal_id)
    if not existing:
        return None
    data["updated_at"] = datetime.now().isoformat()
    
    if "current_value" in data and data["current_value"] is not None:
        target = data.get("target_value") or existing.get("target_value", 100.0)
        if float(data["current_value"]) >= float(target):
            data["status"] = "completed"

    client = get_supabase_client()
    if client:
        client.table("study_goals").update(data).eq("id", goal_id).eq("user_id", get_effective_user_id()).execute()
        return get_study_goal_by_id(goal_id)

    conn = get_connection()
    cursor = conn.cursor()
    set_clause = ", ".join([f"{k} = ?" for k in data.keys()])
    params = list(data.values()) + [goal_id]
    cursor.execute(f"UPDATE study_goals SET {set_clause} WHERE id = ?", params)
    conn.commit()
    conn.close()
    return get_study_goal_by_id(goal_id)

def delete_study_goal(goal_id: str) -> bool:
    client = get_supabase_client()
    if client:
        res = client.table("study_goals").delete().eq("id", goal_id).eq("user_id", get_effective_user_id()).execute()
        return bool(res.data)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM study_goals WHERE id = ?", (goal_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0
