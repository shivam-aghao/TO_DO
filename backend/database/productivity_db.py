import uuid
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
from backend.database.db import get_connection
from backend.config import settings


def init_productivity_tables():
    """Creates Habits, Habit Logs, Notes, and Goals tables in SQLite."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS habits (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        title TEXT NOT NULL,
        category TEXT DEFAULT 'Personal',
        target_per_week INTEGER DEFAULT 7,
        icon TEXT DEFAULT 'fa-check-double',
        color TEXT DEFAULT '#6C63FF',
        created_at TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS habit_logs (
        id TEXT PRIMARY KEY,
        habit_id TEXT NOT NULL,
        log_date TEXT NOT NULL,
        completed INTEGER DEFAULT 1,
        created_at TEXT NOT NULL,
        UNIQUE(habit_id, log_date)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS notes (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        title TEXT NOT NULL,
        content TEXT DEFAULT '',
        category TEXT DEFAULT 'General',
        is_pinned INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_goals (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        title TEXT NOT NULL,
        timeframe TEXT DEFAULT 'Weekly',
        category TEXT DEFAULT 'Personal',
        target_value REAL DEFAULT 100,
        current_value REAL DEFAULT 0,
        unit TEXT DEFAULT '%',
        deadline TEXT,
        completed INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    conn.commit()
    conn.close()


# ==============================================================================
# HABIT TRACKER CRUD & STREAK CALCULATIONS
# ==============================================================================

def get_habits() -> List[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM habits ORDER BY created_at ASC")
    habits = [dict(r) for r in cur.fetchall()]

    today = date.today()
    today_str = today.isoformat()
    start_of_week = today - timedelta(days=today.weekday())
    week_dates = [(start_of_week + timedelta(days=i)).isoformat() for i in range(7)]

    for h in habits:
        cur.execute("SELECT log_date FROM habit_logs WHERE habit_id = ? AND completed = 1 ORDER BY log_date DESC", (h["id"],))
        done_dates = set(r[0] for r in cur.fetchall())

        # Current streak
        streak = 0
        curr = today if today_str in done_dates else (today - timedelta(days=1) if (today - timedelta(days=1)).isoformat() in done_dates else None)
        if curr:
            while curr.isoformat() in done_dates:
                streak += 1
                curr -= timedelta(days=1)

        week_status = [{"date": d, "done": d in done_dates} for d in week_dates]
        done_this_week = sum(1 for w in week_status if w["done"])

        h["completed_today"] = today_str in done_dates
        h["streak"] = streak
        h["week_status"] = week_status
        h["completion_rate"] = min(round((done_this_week / max(h["target_per_week"], 1)) * 100), 100)

    conn.close()
    return habits


def create_habit(data: Dict[str, Any]) -> Dict[str, Any]:
    hid = str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO habits (id, user_id, title, category, target_per_week, icon, color, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        hid, settings.DEFAULT_USER_ID, data["title"].strip(),
        data.get("category") or "Personal",
        int(data.get("target_per_week") or 7),
        data.get("icon") or "fa-check-double",
        data.get("color") or "#6C63FF",
        now_str
    ))
    conn.commit()
    conn.close()
    return next((h for h in get_habits() if h["id"] == hid), {})


def toggle_habit_log(habit_id: str, log_date: Optional[str] = None) -> Dict[str, Any]:
    ldate = log_date or date.today().isoformat()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, completed FROM habit_logs WHERE habit_id = ? AND log_date = ?", (habit_id, ldate))
    row = cur.fetchone()
    if row:
        new_val = 0 if row["completed"] == 1 else 1
        cur.execute("UPDATE habit_logs SET completed = ? WHERE id = ?", (new_val, row["id"]))
    else:
        cur.execute("""
        INSERT INTO habit_logs (id, habit_id, log_date, completed, created_at)
        VALUES (?, ?, ?, 1, ?)
        """, (str(uuid.uuid4()), habit_id, ldate, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    return next((h for h in get_habits() if h["id"] == habit_id), {})


def delete_habit(habit_id: str) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM habit_logs WHERE habit_id = ?", (habit_id,))
    cur.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


# ==============================================================================
# NOTES MANAGEMENT CRUD
# ==============================================================================

def get_notes(search: Optional[str] = None, category: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    query = "SELECT * FROM notes WHERE 1=1"
    params = []
    if search and search.strip():
        query += " AND (title LIKE ? OR content LIKE ?)"
        s = f"%{search.strip()}%"
        params.extend([s, s])
    if category and category.lower() != "all":
        query += " AND category = ?"
        params.append(category)
    query += " ORDER BY is_pinned DESC, updated_at DESC"
    cur.execute(query, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def create_note(data: Dict[str, Any]) -> Dict[str, Any]:
    nid = str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO notes (id, user_id, title, content, category, is_pinned, created_at, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        nid, settings.DEFAULT_USER_ID, data["title"].strip(),
        data.get("content") or "", data.get("category") or "General",
        1 if data.get("is_pinned") else 0, now_str, now_str
    ))
    conn.commit()
    cur.execute("SELECT * FROM notes WHERE id = ?", (nid,))
    res = dict(cur.fetchone())
    conn.close()
    return res


def update_note(note_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM notes WHERE id = ?", (note_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return None
    ex = dict(row)
    now_str = datetime.now().isoformat()
    cur.execute("""
    UPDATE notes SET title = ?, content = ?, category = ?, is_pinned = ?, updated_at = ?
    WHERE id = ?
    """, (
        data.get("title", ex["title"]).strip(),
        data.get("content", ex["content"]),
        data.get("category", ex["category"]),
        int(data["is_pinned"]) if "is_pinned" in data else ex["is_pinned"],
        now_str, note_id
    ))
    conn.commit()
    cur.execute("SELECT * FROM notes WHERE id = ?", (note_id,))
    res = dict(cur.fetchone())
    conn.close()
    return res


def delete_note(note_id: str) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


# ==============================================================================
# GOALS MANAGEMENT CRUD
# ==============================================================================

def get_goals(timeframe: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    query = "SELECT * FROM user_goals WHERE 1=1"
    params = []
    if timeframe and timeframe.lower() != "all":
        query += " AND timeframe = ?"
        params.append(timeframe)
    query += " ORDER BY completed ASC, created_at DESC"
    cur.execute(query, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    for g in rows:
        t = float(g.get("target_value") or 100)
        c = float(g.get("current_value") or 0)
        g["percentage"] = min(round((c / max(t, 1)) * 100, 1), 100.0)
    return rows


def create_goal(data: Dict[str, Any]) -> Dict[str, Any]:
    gid = str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    target_val = float(data.get("target_value") or 100)
    curr_val = float(data.get("current_value") or 0)
    comp = 1 if curr_val >= target_val else 0
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO user_goals (id, user_id, title, timeframe, category, target_value, current_value, unit, deadline, completed, created_at, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        gid, settings.DEFAULT_USER_ID, data["title"].strip(),
        data.get("timeframe") or "Weekly", data.get("category") or "Personal",
        target_val, curr_val, data.get("unit") or "%",
        data.get("deadline") or None, comp, now_str, now_str
    ))
    conn.commit()
    conn.close()
    return next((g for g in get_goals() if g["id"] == gid), {})


def update_goal(goal_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM user_goals WHERE id = ?", (goal_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return None
    ex = dict(row)
    target_val = float(data.get("target_value", ex["target_value"]))
    curr_val = float(data.get("current_value", ex["current_value"]))
    comp = int(data["completed"]) if "completed" in data else (1 if curr_val >= target_val else 0)
    if comp == 1 and curr_val < target_val and "completed" in data:
        curr_val = target_val
    now_str = datetime.now().isoformat()
    cur.execute("""
    UPDATE user_goals SET title = ?, timeframe = ?, category = ?, target_value = ?, current_value = ?, unit = ?, deadline = ?, completed = ?, updated_at = ?
    WHERE id = ?
    """, (
        data.get("title", ex["title"]).strip(),
        data.get("timeframe", ex["timeframe"]),
        data.get("category", ex["category"]),
        target_val, curr_val, data.get("unit", ex["unit"]),
        data.get("deadline", ex["deadline"]),
        comp, now_str, goal_id
    ))
    conn.commit()
    conn.close()
    return next((g for g in get_goals() if g["id"] == goal_id), None)


def delete_goal(goal_id: str) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM user_goals WHERE id = ?", (goal_id,))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


# ==============================================================================
# LIVE IN-APP NOTIFICATIONS GENERATOR
# ==============================================================================

def get_live_notifications() -> List[Dict[str, Any]]:
    """Aggregates real upcoming deadlines, pending tasks, upcoming exams, and incomplete habits."""
    today = date.today()
    today_str = today.isoformat()
    soon_str = (today + timedelta(days=3)).isoformat()
    notifs = []

    conn = get_connection()
    cur = conn.cursor()

    # 1. Overdue or Today's High/Urgent Tasks
    cur.execute("""
    SELECT id, title, due_date, priority FROM tasks
    WHERE completed = 0 AND (due_date <= ? OR task_date = ?)
    ORDER BY due_date ASC LIMIT 5
    """, (today_str, today_str))
    for r in cur.fetchall():
        notifs.append({
            "id": f"task-{r['id']}",
            "type": "task",
            "title": f"Task Due: {r['title']}",
            "subtitle": f"Priority: {r['priority']} • Date: {r['due_date'] or today_str}",
            "link": "tasks.html"
        })

    # 2. Upcoming Semester Exams within 3 days
    try:
        cur.execute("""
        SELECT id, subject_name, exam_date FROM exam_subjects
        WHERE exam_date >= ? AND exam_date <= ?
        ORDER BY exam_date ASC LIMIT 3
        """, (today_str, soon_str))
        for r in cur.fetchall():
            notifs.append({
                "id": f"exam-{r['id']}",
                "type": "exam",
                "title": f"Upcoming Exam: {r['subject_name']}",
                "subtitle": f"Scheduled on {r['exam_date']}",
                "link": "exams.html"
            })
    except Exception:
        pass

    # 3. Goals due soon
    cur.execute("""
    SELECT id, title, deadline FROM user_goals
    WHERE completed = 0 AND deadline IS NOT NULL AND deadline <= ?
    ORDER BY deadline ASC LIMIT 3
    """, (soon_str,))
    for r in cur.fetchall():
        notifs.append({
            "id": f"goal-{r['id']}",
            "type": "goal",
            "title": f"Goal Deadline: {r['title']}",
            "subtitle": f"Due by {r['deadline']}",
            "link": "goals.html"
        })

    conn.close()
    return notifs
