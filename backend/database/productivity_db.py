import uuid
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
from backend.database.db import get_connection, get_tasks as db_get_tasks
from backend.database.supabase_client import get_supabase_client
from backend.database.auth_context import get_effective_user_id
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

def _user_today_date(uid: str) -> date:
    try:
        from backend.database import daily_review_db
        cfg = daily_review_db.get_notification_settings(uid)
        return daily_review_db._now_in_tz(cfg.get("timezone") or "Asia/Kolkata").date()
    except Exception:
        return date.today()


def _compute_habit_stats(habits: List[Dict[str, Any]], logs_by_habit: Dict[str, set], today: Optional[date] = None) -> List[Dict[str, Any]]:
    today = today or date.today()
    today_str = today.isoformat()
    start_of_week = today - timedelta(days=today.weekday())
    week_dates = [(start_of_week + timedelta(days=i)).isoformat() for i in range(7)]

    for h in habits:
        done_dates = logs_by_habit.get(h["id"], set())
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
        h["completion_rate"] = min(round((done_this_week / max(int(h.get("target_per_week") or 7), 1)) * 100), 100)
    return habits


def get_habits() -> List[Dict[str, Any]]:
    uid = get_effective_user_id()
    user_today = _user_today_date(uid)
    client = get_supabase_client()
    if client:
        try:
            h_res = client.table("habits").select("*").eq("user_id", uid).order("created_at").execute()
            habits = h_res.data or []
            habit_ids = [h["id"] for h in habits]
            logs_by_habit: Dict[str, set] = {}
            if habit_ids:
                l_res = client.table("habit_logs").select("habit_id, log_date, completed").in_("habit_id", habit_ids).eq("completed", True).execute()
                for r in (l_res.data or []):
                    d = (r.get("log_date") or "")[:10]
                    if d:
                        logs_by_habit.setdefault(r["habit_id"], set()).add(d)
            return _compute_habit_stats(habits, logs_by_habit, today=user_today)
        except Exception:
            pass

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM habits WHERE user_id = ? OR (user_id IS NULL AND ? = ?) ORDER BY created_at ASC", (uid, uid, settings.DEFAULT_USER_ID))
    habits = [dict(r) for r in cur.fetchall()]
    logs_by_habit = {}
    for h in habits:
        cur.execute("SELECT log_date FROM habit_logs WHERE habit_id = ? AND completed = 1 ORDER BY log_date DESC", (h["id"],))
        logs_by_habit[h["id"]] = set(r[0] for r in cur.fetchall())
    conn.close()
    return _compute_habit_stats(habits, logs_by_habit, today=user_today)


def create_habit(data: Dict[str, Any]) -> Dict[str, Any]:
    hid = str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    habit = {
        "id": hid,
        "user_id": get_effective_user_id(),
        "title": data["title"].strip(),
        "category": data.get("category") or "Personal",
        "target_per_week": int(data.get("target_per_week") or 7),
        "icon": data.get("icon") or "fa-check-double",
        "color": data.get("color") or "#6C63FF",
        "created_at": now_str,
    }
    client = get_supabase_client()
    if client:
        client.table("habits").insert(habit).execute()
        return next((h for h in get_habits() if h["id"] == hid), habit)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO habits (id, user_id, title, category, target_per_week, icon, color, created_at)
    VALUES (:id, :user_id, :title, :category, :target_per_week, :icon, :color, :created_at)
    """, habit)
    conn.commit()
    conn.close()
    return next((h for h in get_habits() if h["id"] == hid), {})


def toggle_habit_log(habit_id: str, log_date: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id()
    ldate = log_date or _user_today_date(uid).isoformat()
    client = get_supabase_client()
    if client:
        existing = client.table("habit_logs").select("id, completed").eq("habit_id", habit_id).eq("log_date", ldate).limit(1).execute()
        if existing.data:
            row = existing.data[0]
            new_val = not bool(row.get("completed"))
            client.table("habit_logs").update({"completed": new_val}).eq("id", row["id"]).execute()
        else:
            client.table("habit_logs").insert({
                "id": str(uuid.uuid4()),
                "habit_id": habit_id,
                "log_date": ldate,
                "completed": True,
                "created_at": datetime.now().isoformat()
            }).execute()
        return next((h for h in get_habits() if h["id"] == habit_id), {})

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
    client = get_supabase_client()
    if client:
        client.table("habit_logs").delete().eq("habit_id", habit_id).execute()
        res = client.table("habits").delete().eq("id", habit_id).eq("user_id", get_effective_user_id()).execute()
        return bool(res.data)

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
    client = get_supabase_client()
    if client:
        try:
            q = client.table("notes").select("*").eq("user_id", get_effective_user_id()).order("is_pinned", desc=True).order("updated_at", desc=True)
            if category and category.lower() != "all":
                q = q.eq("category", category)
            rows = q.execute().data or []
            if search and search.strip():
                s = search.strip().lower()
                rows = [r for r in rows if s in (r.get("title") or "").lower() or s in (r.get("content") or "").lower()]
            return rows
        except Exception:
            pass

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
    note = {
        "id": nid,
        "user_id": get_effective_user_id(),
        "title": data["title"].strip(),
        "content": data.get("content") or "",
        "category": data.get("category") or "General",
        "is_pinned": bool(data.get("is_pinned")),
        "created_at": now_str,
        "updated_at": now_str,
    }
    client = get_supabase_client()
    if client:
        res = client.table("notes").insert(note).execute()
        return res.data[0] if res.data else note

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO notes (id, user_id, title, content, category, is_pinned, created_at, updated_at)
    VALUES (:id, :user_id, :title, :content, :category, :is_pinned, :created_at, :updated_at)
    """, {**note, "is_pinned": 1 if note["is_pinned"] else 0})
    conn.commit()
    cur.execute("SELECT * FROM notes WHERE id = ?", (nid,))
    res = dict(cur.fetchone())
    conn.close()
    return res


def update_note(note_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        existing_res = client.table("notes").select("*").eq("id", note_id).limit(1).execute()
        if not existing_res.data:
            return None
        ex = existing_res.data[0]
        upd = {
            "title": data.get("title", ex["title"]).strip(),
            "content": data.get("content", ex.get("content", "")),
            "category": data.get("category", ex.get("category", "General")),
            "is_pinned": bool(data["is_pinned"]) if "is_pinned" in data else bool(ex.get("is_pinned")),
            "updated_at": datetime.now().isoformat(),
        }
        res = client.table("notes").update(upd).eq("id", note_id).execute()
        return res.data[0] if res.data else {**ex, **upd}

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
    client = get_supabase_client()
    if client:
        res = client.table("notes").delete().eq("id", note_id).eq("user_id", get_effective_user_id()).execute()
        return bool(res.data)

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
    client = get_supabase_client()
    if client:
        try:
            q = client.table("user_goals").select("*").eq("user_id", get_effective_user_id()).order("completed").order("created_at", desc=True)
            if timeframe and timeframe.lower() != "all":
                q = q.eq("timeframe", timeframe)
            rows = q.execute().data or []
            for g in rows:
                t = float(g.get("target_value") or 100)
                c = float(g.get("current_value") or 0)
                g["percentage"] = min(round((c / max(t, 1)) * 100, 1), 100.0)
            return rows
        except Exception:
            pass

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
    comp = curr_val >= target_val
    goal = {
        "id": gid,
        "user_id": get_effective_user_id(),
        "title": data["title"].strip(),
        "timeframe": data.get("timeframe") or "Weekly",
        "category": data.get("category") or "Personal",
        "target_value": target_val,
        "current_value": curr_val,
        "unit": data.get("unit") or "%",
        "deadline": data.get("deadline") or None,
        "completed": comp,
        "created_at": now_str,
        "updated_at": now_str,
    }
    client = get_supabase_client()
    if client:
        client.table("user_goals").insert(goal).execute()
        return next((g for g in get_goals() if g["id"] == gid), goal)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO user_goals (id, user_id, title, timeframe, category, target_value, current_value, unit, deadline, completed, created_at, updated_at)
    VALUES (:id, :user_id, :title, :timeframe, :category, :target_value, :current_value, :unit, :deadline, :completed, :created_at, :updated_at)
    """, {**goal, "completed": 1 if comp else 0})
    conn.commit()
    conn.close()
    return next((g for g in get_goals() if g["id"] == gid), {})


def update_goal(goal_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        existing_res = client.table("user_goals").select("*").eq("id", goal_id).limit(1).execute()
        if not existing_res.data:
            return None
        ex = existing_res.data[0]
        target_val = float(data.get("target_value", ex["target_value"]))
        curr_val = float(data.get("current_value", ex["current_value"]))
        comp = bool(data["completed"]) if "completed" in data else (curr_val >= target_val)
        if comp and curr_val < target_val and "completed" in data:
            curr_val = target_val
        upd = {
            "title": data.get("title", ex["title"]).strip(),
            "timeframe": data.get("timeframe", ex.get("timeframe", "Weekly")),
            "category": data.get("category", ex.get("category", "Personal")),
            "target_value": target_val,
            "current_value": curr_val,
            "unit": data.get("unit", ex.get("unit", "%")),
            "deadline": data.get("deadline", ex.get("deadline")),
            "completed": comp,
            "updated_at": datetime.now().isoformat(),
        }
        client.table("user_goals").update(upd).eq("id", goal_id).execute()
        return next((g for g in get_goals() if g["id"] == goal_id), None)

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
    client = get_supabase_client()
    if client:
        res = client.table("user_goals").delete().eq("id", goal_id).eq("user_id", get_effective_user_id()).execute()
        return bool(res.data)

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

    # 2. Upcoming Semester Exams (7 days, 3 days, 1 day, and exam day)
    try:
        from backend.database import exam_db
        for ex in exam_db.get_subjects():
            d_left = ex.get("days_left")
            if d_left is None or d_left < 0 or d_left > 7:
                continue
            if d_left == 0:
                title = f"Exam TODAY: {ex['subject_name']}"
            elif d_left == 1:
                title = f"Exam Tomorrow: {ex['subject_name']}"
            else:
                title = f"Exam in {d_left} Days: {ex['subject_name']}"
            notifs.append({
                "id": f"exam-{ex['id']}-{d_left}",
                "type": "exam",
                "title": title,
                "subtitle": f"{ex['exam_date']} at {ex.get('exam_time', '10:00')} • Readiness: {ex.get('readiness_pct', 0)}%",
                "link": "exams.html"
            })
    except Exception:
        pass

    # 3. Streak Reminder (if enabled and no qualifying activity today)
    try:
        from backend.services import streak_service
        st = streak_service.calculate_streaks()
        if st.get("settings", {}).get("reminder_enabled") and not st.get("is_active_today"):
            notifs.append({
                "id": f"streak-reminder-{st.get('today_date', today_str)}",
                "type": "streak",
                "title": "Keep Your Streak Alive!",
                "subtitle": f"Complete a qualifying activity today (Current streak: {st.get('current_streak', 0)}d)",
                "link": "streaks.html"
            })
    except Exception:
        pass

    # 4. Goals due soon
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
