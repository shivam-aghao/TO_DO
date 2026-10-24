import sqlite3
import uuid
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path
from backend.config import settings
from backend.database.supabase_client import get_supabase_client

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
    conn.close()

# Initialize upon import
init_db()

def _sync_to_supabase_task(task_data: dict, action: str = "upsert"):
    """Best-effort background sync to Supabase PostgreSQL."""
    client = get_supabase_client()
    if not client:
        return
    try:
        if action == "upsert":
            payload = {
                "id": task_data.get("id"),
                "title": task_data.get("title"),
                "description": task_data.get("description", ""),
                "task_date": task_data.get("task_date") or task_data.get("due_date"),
                "due_date": task_data.get("due_date") or task_data.get("task_date"),
                "start_time": task_data.get("start_time"),
                "end_time": task_data.get("end_time"),
                "priority": (task_data.get("priority") or "Medium").capitalize(),
                "category": task_data.get("category", "Personal"),
                "status": task_data.get("status", "pending"),
                "completed": bool(task_data.get("completed", False)),
                "completed_at": task_data.get("completed_at"),
                "is_focus": bool(task_data.get("is_focus", False)),
                "is_recurring": bool(task_data.get("is_recurring", False)),
                "recurrence_rule": task_data.get("recurrence_rule"),
                "notes": task_data.get("notes", "")
            }
            client.table("tasks").upsert(payload).execute()
        elif action == "delete":
            client.table("tasks").delete().eq("id", task_data.get("id")).execute()
    except Exception:
        # Fallback to minimal schema if extra columns aren't in Supabase yet
        try:
            if action == "upsert":
                fallback = {
                    "id": task_data.get("id"),
                    "title": task_data.get("title"),
                    "description": task_data.get("description", ""),
                    "due_date": task_data.get("task_date") or task_data.get("due_date"),
                    "priority": (task_data.get("priority") or "medium").lower(),
                    "status": task_data.get("status", "pending"),
                    "completed_at": task_data.get("completed_at")
                }
                client.table("tasks").upsert(fallback).execute()
        except Exception:
            pass

# --- Task Operations ---

def get_tasks(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    task_date: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = "time"
) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    
    query = "SELECT * FROM tasks WHERE 1=1"
    params = []

    if status:
        if status == "pending":
            query += " AND completed = 0"
        elif status == "completed":
            query += " AND completed = 1"
        elif status == "overdue":
            today_str = date.today().isoformat()
            query += " AND completed = 0 AND task_date < ?"
            params.append(today_str)
        elif status == "today":
            today_str = date.today().isoformat()
            query += " AND task_date = ?"
            params.append(today_str)
        elif status == "upcoming":
            today_str = date.today().isoformat()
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
    rows = cursor.fetchall()
    conn.close()

    return [dict(r) for r in rows]

def get_task_by_id(task_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def create_task(data: Dict[str, Any]) -> Dict[str, Any]:
    task_id = data.get("id") or str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    task_date = data.get("task_date") or date.today().isoformat()
    completed = 1 if data.get("completed") else 0
    completed_at = now_str if completed else None

    task = {
        "id": task_id,
        "title": data.get("title", "Untitled Task").strip(),
        "description": data.get("description", ""),
        "task_date": task_date,
        "due_date": data.get("due_date") or task_date,
        "start_time": data.get("start_time") or None,
        "end_time": data.get("end_time") or None,
        "priority": (data.get("priority") or "Medium").capitalize(),
        "category": data.get("category") or "Personal",
        "status": "completed" if completed else (data.get("status") or "pending"),
        "completed": completed,
        "completed_at": completed_at,
        "is_focus": 1 if data.get("is_focus") else 0,
        "is_recurring": 1 if data.get("is_recurring") else 0,
        "recurrence_rule": data.get("recurrence_rule"),
        "notes": data.get("notes", ""),
        "position": data.get("position", 0),
        "created_at": data.get("created_at") or now_str,
        "updated_at": now_str
    }

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO tasks (
        id, title, description, task_date, due_date, start_time, end_time,
        priority, category, status, completed, completed_at, is_focus,
        is_recurring, recurrence_rule, notes, position, created_at, updated_at
    ) VALUES (
        :id, :title, :description, :task_date, :due_date, :start_time, :end_time,
        :priority, :category, :status, :completed, :completed_at, :is_focus,
        :is_recurring, :recurrence_rule, :notes, :position, :created_at, :updated_at
    )
    """, task)
    conn.commit()
    conn.close()

    _sync_to_supabase_task(task, "upsert")
    return task

def update_task(task_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    existing = get_task_by_id(task_id)
    if not existing:
        return None

    now_str = datetime.now().isoformat()
    updates["updated_at"] = now_str

    if "completed" in updates and updates["completed"] is not None:
        is_comp = 1 if updates["completed"] else 0
        updates["completed"] = is_comp
        updates["status"] = "completed" if is_comp else "pending"
        updates["completed_at"] = now_str if is_comp else None

    if "is_focus" in updates and updates["is_focus"] is not None:
        updates["is_focus"] = 1 if updates["is_focus"] else 0

    if "priority" in updates and updates["priority"]:
        updates["priority"] = updates["priority"].capitalize()

    conn = get_connection()
    cursor = conn.cursor()

    set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
    params = list(updates.values()) + [task_id]

    cursor.execute(f"UPDATE tasks SET {set_clause} WHERE id = ?", params)
    conn.commit()
    conn.close()

    updated = get_task_by_id(task_id)
    if updated:
        _sync_to_supabase_task(updated, "upsert")
    return updated

def delete_task(task_id: str) -> bool:
    existing = get_task_by_id(task_id)
    if not existing:
        return False
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()

    _sync_to_supabase_task(existing, "delete")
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
        "is_default": 0,
        "created_at": now_str
    }
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO categories (id, name, icon, color, is_default, created_at) VALUES (:id, :name, :icon, :color, :is_default, :created_at)",
        cat
    )
    conn.commit()
    conn.close()
    return cat

def delete_category(cat_id: str) -> bool:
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
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subjects ORDER BY name ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_subject_by_id(sub_id: str) -> Optional[Dict[str, Any]]:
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
        "name": data.get("name", "New Subject").strip(),
        "icon": data.get("icon", "book"),
        "color": data.get("color", "#6366f1"),
        "description": data.get("description", ""),
        "target_weekly_hours": float(data.get("target_weekly_hours", 8.0)),
        "created_at": now_str,
        "updated_at": now_str
    }
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO subjects (id, name, icon, color, description, target_weekly_hours, created_at, updated_at)
    VALUES (:id, :name, :icon, :color, :description, :target_weekly_hours, :created_at, :updated_at)
    """, subject)
    conn.commit()
    conn.close()
    return subject

def update_subject(sub_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    existing = get_subject_by_id(sub_id)
    if not existing:
        return None
    data["updated_at"] = datetime.now().isoformat()
    
    conn = get_connection()
    cursor = conn.cursor()
    set_clause = ", ".join([f"{k} = ?" for k in data.keys()])
    params = list(data.values()) + [sub_id]
    cursor.execute(f"UPDATE subjects SET {set_clause} WHERE id = ?", params)
    conn.commit()
    conn.close()
    return get_subject_by_id(sub_id)

def delete_subject(sub_id: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM subjects WHERE id = ?", (sub_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0

# 2. Study Sessions
def get_study_sessions(subject_id: Optional[str] = None, date_str: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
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
        "user_id": data.get("user_id"),
        "subject_id": data.get("subject_id"),
        "task_id": data.get("task_id"),
        "start_time": start_time,
        "end_time": end_time,
        "duration_minutes": duration,
        "session_type": data.get("session_type", "pomodoro"),
        "notes": data.get("notes", ""),
        "completed": 1 if data.get("completed", True) else 0,
        "created_at": now_str
    }
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO study_sessions (id, user_id, subject_id, task_id, start_time, end_time, duration_minutes, session_type, notes, completed, created_at)
    VALUES (:id, :user_id, :subject_id, :task_id, :start_time, :end_time, :duration_minutes, :session_type, :notes, :completed, :created_at)
    """, session)
    conn.commit()
    conn.close()

    # If linked to a task, optionally update task completion if requested
    if session["task_id"] and data.get("mark_task_completed"):
        toggle_complete(session["task_id"])

    return get_study_session_by_id(sess_id) or session

def delete_study_session(session_id: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM study_sessions WHERE id = ?", (session_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0

# 3. Study Goals
def get_study_goals(subject_id: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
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
        "user_id": data.get("user_id"),
        "subject_id": data.get("subject_id"),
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
    
    # Auto-complete status if target reached
    if "current_value" in data and data["current_value"] is not None:
        target = data.get("target_value") or existing.get("target_value", 100.0)
        if float(data["current_value"]) >= float(target):
            data["status"] = "completed"

    conn = get_connection()
    cursor = conn.cursor()
    set_clause = ", ".join([f"{k} = ?" for k in data.keys()])
    params = list(data.values()) + [goal_id]
    cursor.execute(f"UPDATE study_goals SET {set_clause} WHERE id = ?", params)
    conn.commit()
    conn.close()
    return get_study_goal_by_id(goal_id)

def delete_study_goal(goal_id: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM study_goals WHERE id = ?", (goal_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0
