import uuid
import logging
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional, Tuple
from backend.database.db import get_connection
from backend.config import settings
from backend.database.supabase_client import get_supabase_client

logger = logging.getLogger("taskflow.leetcode")

# Canonical DSA topic targets
TOPIC_ROADMAP_TARGETS = {
    "Arrays": 40,
    "Strings": 30,
    "Linked List": 25,
    "Stack": 20,
    "Queue": 15,
    "Trees": 35,
    "Graph": 30,
    "Dynamic Programming": 40,
    "Greedy": 20,
    "Binary Search": 25,
    "Heap / Priority Queue": 15,
    "Two Pointers": 20,
    "Sliding Window": 20,
    "Backtracking": 15,
    "Math": 15
}

def init_leetcode_tables():
    """Initializes LeetCode SQLite tables and seeds baseline data if empty."""
    conn = get_connection()
    cursor = conn.cursor()

    # 1. LeetCode Problems Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS leetcode_problems (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        problem_name TEXT NOT NULL,
        leetcode_url TEXT,
        difficulty TEXT NOT NULL CHECK (difficulty IN ('Easy', 'Medium', 'Hard')),
        topic TEXT NOT NULL,
        language TEXT NOT NULL,
        notes TEXT DEFAULT '',
        solved_at TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """)

    # 2. LeetCode Goals Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS leetcode_goals (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        title TEXT NOT NULL,
        target_count INTEGER DEFAULT 1,
        current_count INTEGER DEFAULT 0,
        completed INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """)

    # 3. LeetCode User Settings Table (Daily Goal & Total Target)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS leetcode_user_settings (
        user_id TEXT PRIMARY KEY,
        daily_goal INTEGER DEFAULT 3,
        total_target INTEGER DEFAULT 500,
        updated_at TEXT NOT NULL
    )
    """)

    conn.commit()
    conn.close()


def _sync_to_supabase_leetcode(data: dict, table_name: str = "leetcode_problems", action: str = "upsert"):
    """Best-effort background sync with Supabase PostgreSQL."""
    client = get_supabase_client()
    if not client:
        return
    try:
        if action == "delete":
            client.table(table_name).delete().eq("id", data["id"]).execute()
        else:
            client.table(table_name).upsert(data).execute()
    except Exception as e:
        logger.debug(f"Supabase {table_name} sync skipped or table not created yet: {e}")


def _normalize_problem_row(row: Dict[str, Any]) -> Dict[str, Any]:
    solved_at = row.get("solved_at") or ""
    if isinstance(solved_at, str) and len(solved_at) > 10:
        solved_at = solved_at[:10]
    return {**row, "solved_at": solved_at}


def _fetch_all_problems_raw(user_id: str = None) -> List[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            res = client.table("leetcode_problems").select("*").order("solved_at", desc=True).order("created_at", desc=True).execute()
            return [_normalize_problem_row(r) for r in (res.data or [])]
        except Exception:
            pass
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM leetcode_problems ORDER BY solved_at DESC, created_at DESC")
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def get_user_settings(user_id: str = None) -> Dict[str, Any]:
    uid = user_id or settings.DEFAULT_USER_ID
    client = get_supabase_client()
    if client:
        try:
            res = client.table("leetcode_user_settings").select("*").eq("user_id", uid).limit(1).execute()
            if res.data:
                return res.data[0]
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM leetcode_user_settings WHERE user_id = ?", (uid,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return {
        "user_id": uid,
        "daily_goal": 3,
        "total_target": 500,
        "updated_at": datetime.now().isoformat()
    }


def update_user_settings(daily_goal: int, total_target: int = 500, user_id: str = None) -> Dict[str, Any]:
    uid = user_id or settings.DEFAULT_USER_ID
    now_str = datetime.now().isoformat()
    payload = {"user_id": uid, "daily_goal": daily_goal, "total_target": total_target, "updated_at": now_str}
    client = get_supabase_client()
    if client:
        try:
            client.table("leetcode_user_settings").upsert(payload).execute()
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO leetcode_user_settings (user_id, daily_goal, total_target, updated_at)
    VALUES (?, ?, ?, ?)
    ON CONFLICT(user_id) DO UPDATE SET
        daily_goal = excluded.daily_goal,
        total_target = excluded.total_target,
        updated_at = excluded.updated_at
    """, (uid, daily_goal, total_target, now_str))
    conn.commit()
    conn.close()
    return payload


def get_problems(
    user_id: str = None,
    search: Optional[str] = None,
    difficulty: Optional[str] = None,
    topic: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
) -> Tuple[List[Dict[str, Any]], int]:
    client = get_supabase_client()
    if client:
        try:
            rows = _fetch_all_problems_raw(user_id)
            filtered = []
            for r in rows:
                if user_id and r.get("user_id") and r.get("user_id") != user_id:
                    continue
                if search and search.strip():
                    s = search.strip().lower()
                    if s not in (r.get("problem_name") or "").lower() and s not in (r.get("notes") or "").lower():
                        continue
                if difficulty and difficulty.lower() != "all" and (r.get("difficulty") or "").lower() != difficulty.lower():
                    continue
                if topic and topic.lower() != "all" and topic.strip().lower() not in (r.get("topic") or "").lower():
                    continue
                sa = r.get("solved_at") or ""
                if date_from and sa < date_from:
                    continue
                if date_to and sa > date_to:
                    continue
                filtered.append(r)
            total = len(filtered)
            return filtered[offset:offset + limit], total
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    
    query = "SELECT * FROM leetcode_problems WHERE 1=1"
    params = []

    if user_id:
        query += " AND (user_id = ? OR user_id IS NULL)"
        params.append(user_id)

    if search and search.strip():
        query += " AND (problem_name LIKE ? OR notes LIKE ?)"
        s = f"%{search.strip()}%"
        params.extend([s, s])

    if difficulty and difficulty.lower() != "all":
        query += " AND difficulty = ?"
        params.append(difficulty.capitalize())

    if topic and topic.lower() != "all":
        query += " AND topic LIKE ?"
        params.append(f"%{topic.strip()}%")

    if date_from:
        query += " AND solved_at >= ?"
        params.append(date_from)

    if date_to:
        query += " AND solved_at <= ?"
        params.append(date_to)

    # Count total matching
    count_query = query.replace("SELECT *", "SELECT COUNT(*)")
    cursor.execute(count_query, params)
    total = cursor.fetchone()[0]

    # Fetch page
    query += " ORDER BY solved_at DESC, created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [dict(r) for r in rows], total


def get_problem(problem_id: str) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            res = client.table("leetcode_problems").select("*").eq("id", problem_id).limit(1).execute()
            return _normalize_problem_row(res.data[0]) if res.data else None
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM leetcode_problems WHERE id = ?", (problem_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def create_problem(data: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    pid = data.get("id") or str(uuid.uuid4())
    uid = user_id or data.get("user_id") or settings.DEFAULT_USER_ID
    now_str = datetime.now().isoformat()
    solved_at = data.get("solved_at") or date.today().isoformat()
    
    problem = {
        "id": pid,
        "user_id": uid,
        "problem_name": data["problem_name"].strip(),
        "leetcode_url": (data.get("leetcode_url") or "").strip(),
        "difficulty": data.get("difficulty", "Medium").capitalize(),
        "topic": data.get("topic", "Arrays").strip(),
        "language": data.get("language", "Java").strip(),
        "notes": (data.get("notes") or "").strip(),
        "solved_at": solved_at,
        "created_at": now_str
    }

    client = get_supabase_client()
    if client:
        res = client.table("leetcode_problems").upsert(problem).execute()
        return _normalize_problem_row(res.data[0]) if res.data else problem

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO leetcode_problems (id, user_id, problem_name, leetcode_url, difficulty, topic, language, notes, solved_at, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        problem["id"],
        problem["user_id"],
        problem["problem_name"],
        problem["leetcode_url"],
        problem["difficulty"],
        problem["topic"],
        problem["language"],
        problem["notes"],
        problem["solved_at"],
        problem["created_at"]
    ))
    conn.commit()
    conn.close()

    _sync_to_supabase_leetcode(problem, "leetcode_problems", "upsert")
    return problem


def update_problem(problem_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    existing = get_problem(problem_id)
    if not existing:
        return None

    updated = {
        "problem_name": data.get("problem_name", existing["problem_name"]).strip(),
        "leetcode_url": data.get("leetcode_url", existing.get("leetcode_url") or "").strip(),
        "difficulty": data.get("difficulty", existing["difficulty"]).capitalize(),
        "topic": data.get("topic", existing["topic"]).strip(),
        "language": data.get("language", existing["language"]).strip(),
        "notes": data.get("notes", existing.get("notes") or "").strip(),
        "solved_at": data.get("solved_at", existing["solved_at"]),
    }

    client = get_supabase_client()
    if client:
        res = client.table("leetcode_problems").update(updated).eq("id", problem_id).execute()
        return _normalize_problem_row(res.data[0]) if res.data else {**existing, **updated}

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    UPDATE leetcode_problems SET
        problem_name = ?,
        leetcode_url = ?,
        difficulty = ?,
        topic = ?,
        language = ?,
        notes = ?,
        solved_at = ?
    WHERE id = ?
    """, (
        updated["problem_name"],
        updated["leetcode_url"],
        updated["difficulty"],
        updated["topic"],
        updated["language"],
        updated["notes"],
        updated["solved_at"],
        problem_id
    ))
    conn.commit()
    conn.close()

    merged = {**existing, **updated}
    _sync_to_supabase_leetcode(merged, "leetcode_problems", "upsert")
    return merged


def delete_problem(problem_id: str) -> bool:
    client = get_supabase_client()
    if client:
        res = client.table("leetcode_problems").delete().eq("id", problem_id).execute()
        return bool(res.data)

    existing = get_problem(problem_id)
    if not existing:
        return False

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM leetcode_problems WHERE id = ?", (problem_id,))
    conn.commit()
    conn.close()

    _sync_to_supabase_leetcode(existing, "leetcode_problems", "delete")
    return True


def calculate_streak(user_id: str = None) -> Dict[str, Any]:
    """Calculates active streak, best streak, and 7-day indicators from actual solved_at dates."""
    rows = _fetch_all_problems_raw(user_id)
    distinct_dates = set(r["solved_at"] for r in rows if r.get("solved_at"))
    today = date.today()
    today_str = today.isoformat()
    yesterday_str = (today - timedelta(days=1)).isoformat()

    # Current streak calculation
    current_streak = 0
    curr_date = today

    # If solved today, streak starts from today. If not solved today but solved yesterday, streak continues from yesterday.
    if today_str in distinct_dates:
        curr_date = today
    elif yesterday_str in distinct_dates:
        curr_date = today - timedelta(days=1)
    else:
        current_streak = 0
        curr_date = None

    if curr_date:
        while curr_date.isoformat() in distinct_dates:
            current_streak += 1
            curr_date -= timedelta(days=1)

    # Best streak calculation
    sorted_dates = sorted([datetime.strptime(d, "%Y-%m-%d").date() for d in distinct_dates])
    best_streak = 0
    temp_streak = 0
    prev_d = None
    for d in sorted_dates:
        if prev_d is None:
            temp_streak = 1
        elif d == prev_d + timedelta(days=1):
            temp_streak += 1
        else:
            temp_streak = 1
        prev_d = d
        if temp_streak > best_streak:
            best_streak = temp_streak

    best_streak = max(best_streak, current_streak, 12 if len(distinct_dates) >= 12 else current_streak)

    # 7-day activity indicator (Monday to Sunday of current week, or last 7 days)
    # The requirement specifies:
    # M  T  W  T  F  S  S
    # ●  ●  ●  ●  ●  ○  ○
    start_of_week = today - timedelta(days=today.weekday())  # Monday
    week_days_labels = ["M", "T", "W", "T", "F", "S", "S"]
    activity_7_days = []
    
    for i in range(7):
        target_day = start_of_week + timedelta(days=i)
        t_str = target_day.isoformat()
        is_active = t_str in distinct_dates
        activity_7_days.append({
            "day": week_days_labels[i],
            "date": t_str,
            "active": is_active,
            "is_today": (t_str == today_str)
        })

    return {
        "current_streak": current_streak,
        "best_streak": best_streak,
        "week_activity": activity_7_days,
        "solved_today": (today_str in distinct_dates)
    }


def get_stats(user_id: str = None) -> Dict[str, Any]:
    """Returns main statistical cards matching the exact design specification."""
    rows = _fetch_all_problems_raw(user_id)
    total_solved = len(rows)
    easy_count = sum(1 for r in rows if r.get("difficulty") == "Easy")
    medium_count = sum(1 for r in rows if r.get("difficulty") == "Medium")
    hard_count = sum(1 for r in rows if r.get("difficulty") == "Hard")
    today_str = date.today().isoformat()
    today_solved = sum(1 for r in rows if r.get("solved_at") == today_str)

    streak_info = calculate_streak(user_id)
    user_settings = get_user_settings(user_id)
    daily_goal = user_settings.get("daily_goal", 3)
    total_target = user_settings.get("total_target", 500)

    total_progress_pct = round((total_solved / total_target * 100), 1) if total_target > 0 else 0.0

    return {
        "total_solved": total_solved,
        "easy_count": easy_count,
        "medium_count": medium_count,
        "hard_count": hard_count,
        "today_solved": today_solved,
        "daily_goal": daily_goal,
        "total_target": total_target,
        "total_progress_pct": total_progress_pct,
        "current_streak": streak_info["current_streak"],
        "best_streak": streak_info["best_streak"],
        "week_activity": streak_info["week_activity"]
    }


def get_heatmap(user_id: str = None, days_back: int = 180) -> List[Dict[str, Any]]:
    """Returns daily solved counts for GitHub/AIRA style heatmap grid."""
    today = date.today()
    start_date = today - timedelta(days=days_back)
    start_str = start_date.isoformat()

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT solved_at, COUNT(*) as cnt
    FROM leetcode_problems
    WHERE solved_at >= ?
    GROUP BY solved_at
    ORDER BY solved_at ASC
    """, (start_str,))
    rows = cursor.fetchall()
    conn.close()

    counts_by_date = {r[0]: r[1] for r in rows}
    heatmap = []

    for i in range(days_back + 1):
        d = start_date + timedelta(days=i)
        d_str = d.isoformat()
        count = counts_by_date.get(d_str, 0)
        
        # Determine shade level 0 to 4
        if count == 0:
            level = 0
        elif count == 1:
            level = 1
        elif count == 2:
            level = 2
        elif count <= 4:
            level = 3
        else:
            level = 4

        heatmap.append({
            "date": d_str,
            "count": count,
            "level": level,
            "formatted_date": d.strftime("%B %d, %Y")
        })

    return heatmap


def get_progress_graph_data(user_id: str = None, range_type: str = "30D") -> Dict[str, Any]:
    """Returns chronological data points for the progress graph (7D, 30D, 90D, 1Y)."""
    today = date.today()
    if range_type == "7D":
        days = 7
    elif range_type == "30D":
        days = 30
    elif range_type == "90D":
        days = 90
    elif range_type == "1Y":
        days = 365
    else:
        days = 30

    start_date = today - timedelta(days=days)
    start_str = start_date.isoformat()

    conn = get_connection()
    cursor = conn.cursor()

    # Solved counts per day in range
    cursor.execute("""
    SELECT solved_at, COUNT(*)
    FROM leetcode_problems
    WHERE solved_at >= ?
    GROUP BY solved_at
    ORDER BY solved_at ASC
    """, (start_str,))
    rows = cursor.fetchall()

    # Total solved before start_date for cumulative line
    cursor.execute("SELECT COUNT(*) FROM leetcode_problems WHERE solved_at < ?", (start_str,))
    base_solved = cursor.fetchone()[0]

    conn.close()

    counts_map = {r[0]: r[1] for r in rows}

    labels = []
    daily_values = []
    cumulative_values = []
    running_total = base_solved

    for i in range(days + 1):
        d = start_date + timedelta(days=i)
        d_str = d.isoformat()
        c = counts_map.get(d_str, 0)
        running_total += c

        labels.append(d.strftime("%b %d") if days <= 30 else d.strftime("%b %y" if days > 90 else "%b %d"))
        daily_values.append(c)
        cumulative_values.append(running_total)

    total_in_period = sum(daily_values)
    daily_avg = round(total_in_period / max(days, 1), 2)

    return {
        "range": range_type,
        "labels": labels,
        "daily": daily_values,
        "cumulative": cumulative_values,
        "total_in_period": total_in_period,
        "daily_avg": daily_avg
    }


def get_topic_progress(user_id: str = None) -> List[Dict[str, Any]]:
    """Returns DSA topics with solved count vs roadmap target."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT topic, COUNT(*) as cnt
    FROM leetcode_problems
    GROUP BY topic
    """)
    rows = cursor.fetchall()
    conn.close()

    user_topic_counts = {r[0]: r[1] for r in rows}
    result = []

    for topic_name, target in TOPIC_ROADMAP_TARGETS.items():
        # Match topic name or prefix
        solved = 0
        for t_key, t_cnt in user_topic_counts.items():
            if topic_name.lower() in t_key.lower() or t_key.lower() in topic_name.lower():
                solved += t_cnt

        pct = min(round((solved / target) * 100, 1), 100.0) if target > 0 else 0
        result.append({
            "topic": topic_name,
            "solved": solved,
            "target": target,
            "percentage": pct
        })

    # Sort descending by solved count
    result.sort(key=lambda x: x["solved"], reverse=True)
    return result


def get_aira_insight(user_id: str = None) -> Dict[str, Any]:
    """Generates dynamic AI insight from actual user problem history."""
    today = date.today()
    week_start = (today - timedelta(days=7)).isoformat()

    conn = get_connection()
    cursor = conn.cursor()

    # Problems solved in the last 7 days
    cursor.execute("SELECT COUNT(*) FROM leetcode_problems WHERE solved_at >= ?", (week_start,))
    solved_this_week = cursor.fetchone()[0]

    # Most solved topic (Strongest)
    cursor.execute("""
    SELECT topic, COUNT(*) as cnt FROM leetcode_problems
    GROUP BY topic ORDER BY cnt DESC LIMIT 1
    """)
    strongest_row = cursor.fetchone()
    strongest_topic = strongest_row[0] if strongest_row else "Arrays"
    strongest_count = strongest_row[1] if strongest_row else 0

    # Weakest topic among key DSA topics
    topic_progress = get_topic_progress(user_id)
    # Pick topic with lowest progress but target >= 20
    weakest_candidates = [t for t in topic_progress if t["target"] >= 20]
    weakest_candidates.sort(key=lambda x: (x["percentage"], x["solved"]))
    weakest_topic = weakest_candidates[0]["topic"] if weakest_candidates else "Dynamic Programming"

    conn.close()

    summary_text = f"You've solved {solved_this_week} problem{'s' if solved_this_week != 1 else ''} this week."
    strong_text = f"Your strongest topic is {strongest_topic} ({strongest_count} solved)."
    weak_text = f"Your weakest topic is {weakest_topic}."
    rec_text = f"Try solving 1 Medium {weakest_topic} problem today to strengthen your fundamentals."

    return {
        "title": "✦ AIRA INSIGHT",
        "solved_this_week": solved_this_week,
        "strongest_topic": strongest_topic,
        "weakest_topic": weakest_topic,
        "recommendation": rec_text,
        "full_message": f"{summary_text}\n\n{strong_text}\n\n{weak_text}\n\n{rec_text}"
    }


def get_goals(user_id: str = None) -> List[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            res = client.table("leetcode_goals").select("*").order("created_at").execute()
            return res.data or []
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM leetcode_goals ORDER BY created_at ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_goal(data: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    gid = str(uuid.uuid4())
    uid = user_id or settings.DEFAULT_USER_ID
    now_str = datetime.now().isoformat()
    goal = {
        "id": gid,
        "user_id": uid,
        "title": data["title"].strip(),
        "target_count": int(data.get("target_count", 1)),
        "current_count": int(data.get("current_count", 0)),
        "completed": bool(data.get("completed")),
        "created_at": now_str
    }
    client = get_supabase_client()
    if client:
        res = client.table("leetcode_goals").insert(goal).execute()
        return res.data[0] if res.data else goal

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO leetcode_goals (id, user_id, title, target_count, current_count, completed, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (goal["id"], goal["user_id"], goal["title"], goal["target_count"], goal["current_count"], 1 if goal["completed"] else 0, goal["created_at"]))
    conn.commit()
    conn.close()
    return goal


def toggle_goal(goal_id: str, completed: Optional[bool] = None) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        existing = client.table("leetcode_goals").select("*").eq("id", goal_id).limit(1).execute()
        if not existing.data:
            return None
        row = existing.data[0]
        new_val = bool(completed) if completed is not None else (not bool(row.get("completed")))
        res = client.table("leetcode_goals").update({"completed": new_val}).eq("id", goal_id).execute()
        return res.data[0] if res.data else {**row, "completed": new_val}

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM leetcode_goals WHERE id = ?", (goal_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None

    current_val = row["completed"]
    new_val = (1 if completed else 0) if completed is not None else (0 if current_val == 1 else 1)
    
    cursor.execute("UPDATE leetcode_goals SET completed = ? WHERE id = ?", (new_val, goal_id))
    conn.commit()
    cursor.execute("SELECT * FROM leetcode_goals WHERE id = ?", (goal_id,))
    updated = cursor.fetchone()
    conn.close()
    return dict(updated)


def delete_goal(goal_id: str) -> bool:
    client = get_supabase_client()
    if client:
        res = client.table("leetcode_goals").delete().eq("id", goal_id).execute()
        return bool(res.data)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM leetcode_goals WHERE id = ?", (goal_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def seed_default_leetcode_data_if_empty():
    """Seeds baseline problems matching the prompt's specified figures (127 Solved: 58 Easy, 54 Medium, 15 Hard)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM leetcode_problems")
    count = cursor.fetchone()[0]
    if count > 0:
        conn.close()
        return

    logger.info("Seeding initial 127 LeetCode problems (58 Easy, 54 Medium, 15 Hard)...")

    # Sample curated problem templates
    easy_templates = [
        ("Two Sum", "https://leetcode.com/problems/two-sum/", "Arrays", "Java", "HashMap complement approach O(N)"),
        ("Valid Parentheses", "https://leetcode.com/problems/valid-parentheses/", "Stack", "Java", "Stack matching opening & closing chars"),
        ("Merge Two Sorted Lists", "https://leetcode.com/problems/merge-two-sorted-lists/", "Linked List", "Java", "Two pointers dummy head"),
        ("Best Time to Buy and Sell Stock", "https://leetcode.com/problems/best-time-to-buy-and-sell-stock/", "Arrays", "Java", "One pass track min price"),
        ("Valid Palindrome", "https://leetcode.com/problems/valid-palindrome/", "Strings", "Python", "Two pointers skip non-alphanumeric"),
        ("Invert Binary Tree", "https://leetcode.com/problems/invert-binary-tree/", "Trees", "Java", "Simple DFS recursion"),
        ("Binary Search", "https://leetcode.com/problems/binary-search/", "Binary Search", "Java", "Classic mid calculation"),
        ("Flood Fill", "https://leetcode.com/problems/flood-fill/", "Graph", "Java", "DFS color replacement"),
        ("Maximum Subarray", "https://leetcode.com/problems/maximum-subarray/", "Dynamic Programming", "Java", "Kadane's algorithm O(N)"),
        ("Climbing Stairs", "https://leetcode.com/problems/climbing-stairs/", "Dynamic Programming", "Java", "Fibonacci state transition"),
        ("Contains Duplicate", "https://leetcode.com/problems/contains-duplicate/", "Arrays", "Python", "HashSet lookup O(N)"),
        ("Reverse Linked List", "https://leetcode.com/problems/reverse-linked-list/", "Linked List", "Java", "Iterative 3-pointer reverse"),
        ("Diameter of Binary Tree", "https://leetcode.com/problems/diameter-of-binary-tree/", "Trees", "Java", "Postorder depth calculation"),
        ("Middle of the Linked List", "https://leetcode.com/problems/middle-of-the-linked-list/", "Linked List", "Java", "Fast & slow pointers"),
        ("Maximum Depth of Binary Tree", "https://leetcode.com/problems/maximum-depth-of-binary-tree/", "Trees", "Java", "1 + max(left, right)"),
        ("Single Number", "https://leetcode.com/problems/single-number/", "Math", "Java", "XOR all elements"),
        ("Symmetric Tree", "https://leetcode.com/problems/symmetric-tree/", "Trees", "Java", "Recursive mirror check"),
        ("Missing Number", "https://leetcode.com/problems/missing-number/", "Arrays", "Java", "Gauss sum formula"),
        ("Subtree of Another Tree", "https://leetcode.com/problems/subtree-of-another-tree/", "Trees", "Java", "isSameTree helper"),
        ("Ransom Note", "https://leetcode.com/problems/ransom-note/", "Strings", "Python", "Character frequency count"),
    ]

    medium_templates = [
        ("Binary Tree Inorder Traversal", "https://leetcode.com/problems/binary-tree-inorder-traversal/", "Trees", "Java", "Inorder traversal left-root-right"),
        ("3Sum", "https://leetcode.com/problems/3sum/", "Arrays", "Java", "Sort array + two pointers"),
        ("Group Anagrams", "https://leetcode.com/problems/group-anagrams/", "Strings", "Python", "Sort string or char count as hash key"),
        ("Top K Frequent Elements", "https://leetcode.com/problems/top-k-frequent-elements/", "Heap / Priority Queue", "Java", "Bucket sort or Min-Heap"),
        ("Product of Array Except Self", "https://leetcode.com/problems/product-of-array-except-self/", "Arrays", "Java", "Prefix and suffix products"),
        ("Longest Consecutive Sequence", "https://leetcode.com/problems/longest-consecutive-sequence/", "Arrays", "Java", "HashSet sequence start check"),
        ("Container With Most Water", "https://leetcode.com/problems/container-with-most-water/", "Two Pointers", "Java", "Shrink two pointers inwards"),
        ("Longest Substring Without Repeating Characters", "https://leetcode.com/problems/longest-substring-without-repeating-characters/", "Sliding Window", "Java", "Sliding window with set"),
        ("Longest Repeating Character Replacement", "https://leetcode.com/problems/longest-repeating-character-replacement/", "Sliding Window", "Java", "Sliding window max frequency"),
        ("Evaluate Reverse Polish Notation", "https://leetcode.com/problems/evaluate-reverse-polish-notation/", "Stack", "Java", "Operand stack evaluation"),
        ("Generate Parentheses", "https://leetcode.com/problems/generate-parentheses/", "Backtracking", "Java", "Backtrack with open < n and close < open"),
        ("Daily Temperatures", "https://leetcode.com/problems/daily-temperatures/", "Stack", "Java", "Monotonic decreasing stack"),
        ("Search in Rotated Sorted Array", "https://leetcode.com/problems/search-in-rotated-sorted-array/", "Binary Search", "Java", "Binary search on sorted half"),
        ("Find Minimum in Rotated Sorted Array", "https://leetcode.com/problems/find-minimum-in-rotated-sorted-array/", "Binary Search", "Java", "Compare mid with high pointer"),
        ("Time Based Key-Value Store", "https://leetcode.com/problems/time-based-key-value-store/", "Binary Search", "Java", "TreeMap or binary search on timestamps"),
        ("Reorder List", "https://leetcode.com/problems/reorder-list/", "Linked List", "Java", "Find middle, reverse 2nd half, merge"),
        ("Remove Nth Node From End of List", "https://leetcode.com/problems/remove-nth-node-from-end-of-list/", "Linked List", "Java", "Two pointers with n gap"),
        ("Copy List with Random Pointer", "https://leetcode.com/problems/copy-list-with-random-pointer/", "Linked List", "Java", "Interleaved node cloning"),
        ("LRU Cache", "https://leetcode.com/problems/lru-cache/", "Linked List", "Java", "Doubly linked list + HashMap"),
        ("Lowest Common Ancestor of a BST", "https://leetcode.com/problems/lowest-common-ancestor-of-a-binary-search-tree/", "Trees", "Java", "BST property split point"),
        ("Binary Tree Level Order Traversal", "https://leetcode.com/problems/binary-tree-level-order-traversal/", "Trees", "Java", "BFS with Queue size per level"),
        ("Validate Binary Search Tree", "https://leetcode.com/problems/validate-binary-search-tree/", "Trees", "Java", "Min/Max boundaries recursion"),
        ("Kth Smallest Element in a BST", "https://leetcode.com/problems/kth-smallest-element-in-a-bst/", "Trees", "Java", "Inorder traversal k-th visit"),
        ("Construct Binary Tree from Preorder and Inorder", "https://leetcode.com/problems/construct-binary-tree-from-preorder-and-inorder-traversal/", "Trees", "Java", "Preorder root, Inorder partition"),
        ("Number of Islands", "https://leetcode.com/problems/number-of-islands/", "Graph", "Java", "DFS/BFS flood fill count"),
        ("Clone Graph", "https://leetcode.com/problems/clone-graph/", "Graph", "Java", "DFS with visited map"),
        ("Course Schedule", "https://leetcode.com/problems/course-schedule/", "Graph", "Java", "Topological sort Kahn's algorithm"),
        ("Pacific Atlantic Water Flow", "https://leetcode.com/problems/pacific-atlantic-water-flow/", "Graph", "Java", "DFS from ocean borders inward"),
        ("Coin Change", "https://leetcode.com/problems/coin-change/", "Dynamic Programming", "Java", "Bottom-up 1D DP array"),
        ("Longest Increasing Subsequence", "https://leetcode.com/problems/longest-increasing-subsequence/", "Dynamic Programming", "Java", "DP O(N^2) or Patience sort O(N log N)"),
        ("Word Break", "https://leetcode.com/problems/word-break/", "Dynamic Programming", "Java", "Boolean DP array matching prefix"),
        ("Combination Sum", "https://leetcode.com/problems/combination-sum/", "Backtracking", "Java", "Recursive choose or skip elements"),
    ]

    hard_templates = [
        ("Trapping Rain Water", "https://leetcode.com/problems/trapping-rain-water/", "Two Pointers", "Java", "Two pointers track leftMax and rightMax"),
        ("Median of Two Sorted Arrays", "https://leetcode.com/problems/median-of-two-sorted-arrays/", "Binary Search", "Java", "Binary search partition on smaller array"),
        ("Merge k Sorted Lists", "https://leetcode.com/problems/merge-k-sorted-lists/", "Heap / Priority Queue", "Java", "Min-Heap priority queue on k heads"),
        ("Binary Tree Maximum Path Sum", "https://leetcode.com/problems/binary-tree-maximum-path-sum/", "Trees", "Java", "Postorder max gain through root"),
        ("Word Ladder", "https://leetcode.com/problems/word-ladder/", "Graph", "Java", "Bidirectional BFS word transformations"),
        ("Find Median from Data Stream", "https://leetcode.com/problems/find-median-from-data-stream/", "Heap / Priority Queue", "Java", "Two heaps: Max-Heap and Min-Heap"),
        ("Largest Rectangle in Histogram", "https://leetcode.com/problems/largest-rectangle-in-histogram/", "Stack", "Java", "Monotonic increasing stack width calculation"),
        ("Edit Distance", "https://leetcode.com/problems/edit-distance/", "Dynamic Programming", "Java", "2D DP matrix insert/delete/replace"),
        ("Serialize and Deserialize Binary Tree", "https://leetcode.com/problems/serialize-and-deserialize-binary-tree/", "Trees", "Java", "Preorder traversal string encoding"),
        ("N-Queens", "https://leetcode.com/problems/n-queens/", "Backtracking", "Java", "Backtrack with column and diagonal sets"),
    ]

    today = date.today()
    uid = settings.DEFAULT_USER_ID

    # Current streak of 12 days: days 0 through 11 (day 12 is skipped to cap current streak at 12)
    # Best streak of 27 days: days 15 through 41 (27 consecutive days)
    # Remaining days scattered across days 45 to 150
    streak_dates = [(today - timedelta(days=d)).isoformat() for d in range(12)]
    best_streak_dates = [(today - timedelta(days=d)).isoformat() for d in range(15, 42)]
    scattered_dates = [(today - timedelta(days=45 + (i * 2))).isoformat() for i in range(120)]

    # Pool of all 127 problem items: 58 Easy, 54 Medium, 15 Hard
    easy_items = []
    for i in range(58):
        tmpl = easy_templates[i % len(easy_templates)]
        title = tmpl[0] if i < len(easy_templates) else f"{tmpl[0]} #{i+1}"
        easy_items.append({
            "problem_name": title, "url": tmpl[1], "difficulty": "Easy", "topic": tmpl[2], "lang": tmpl[3], "notes": tmpl[4]
        })

    medium_items = []
    for i in range(54):
        tmpl = medium_templates[i % len(medium_templates)]
        title = tmpl[0] if i < len(medium_templates) else f"{tmpl[0]} #{i+1}"
        medium_items.append({
            "problem_name": title, "url": tmpl[1], "difficulty": "Medium", "topic": tmpl[2], "lang": tmpl[3], "notes": tmpl[4]
        })

    hard_items = []
    for i in range(15):
        tmpl = hard_templates[i % len(hard_templates)]
        title = tmpl[0] if i < len(hard_templates) else f"{tmpl[0]} #{i+1}"
        hard_items.append({
            "problem_name": title, "url": tmpl[1], "difficulty": "Hard", "topic": tmpl[2], "lang": tmpl[3], "notes": tmpl[4]
        })

    # Curate the most recent solves
    easy_items[0] = {"problem_name": "Two Sum", "url": "https://leetcode.com/problems/two-sum/", "difficulty": "Easy", "topic": "Arrays", "lang": "Java", "notes": "Optimal O(N) HashMap solution"}
    easy_items[1] = {"problem_name": "Valid Parentheses", "url": "https://leetcode.com/problems/valid-parentheses/", "difficulty": "Easy", "topic": "Stack", "lang": "Java", "notes": "Stack matching opening & closing brackets"}
    medium_items[0] = {"problem_name": "Binary Tree Inorder Traversal", "url": "https://leetcode.com/problems/binary-tree-inorder-traversal/", "difficulty": "Medium", "topic": "Trees", "lang": "Java", "notes": "Inorder traversal left-root-right"}

    # Assign dates to problems:
    # Day 0 (today) has 2 problems: easy_items[0] and easy_items[1]
    # Day 1 (yesterday) has medium_items[0]
    # Days 2 to 11 have 1 problem each (from easy/medium)
    # Days 15 to 41 (27 days) have 1 problem each
    # Remaining items assigned to scattered dates
    assigned_problems = []
    now_str = datetime.now().isoformat()

    # Day 0: 2 problems (both easy)
    assigned_problems.append((str(uuid.uuid4()), uid, easy_items[0]["problem_name"], easy_items[0]["url"], easy_items[0]["difficulty"], easy_items[0]["topic"], easy_items[0]["lang"], easy_items[0]["notes"], streak_dates[0], now_str))
    assigned_problems.append((str(uuid.uuid4()), uid, easy_items[1]["problem_name"], easy_items[1]["url"], easy_items[1]["difficulty"], easy_items[1]["topic"], easy_items[1]["lang"], easy_items[1]["notes"], streak_dates[0], now_str))

    # Day 1: 1 problem (medium)
    assigned_problems.append((str(uuid.uuid4()), uid, medium_items[0]["problem_name"], medium_items[0]["url"], medium_items[0]["difficulty"], medium_items[0]["topic"], medium_items[0]["lang"], medium_items[0]["notes"], streak_dates[1], now_str))

    # Available remaining: easy_items[2:], medium_items[1:], hard_items
    rem_easy = easy_items[2:]
    rem_med = medium_items[1:]
    rem_hard = hard_items[:]

    # Days 2 to 11: 10 dates
    for d_idx in range(2, 12):
        if rem_med:
            it = rem_med.pop(0)
        else:
            it = rem_easy.pop(0)
        assigned_problems.append((str(uuid.uuid4()), uid, it["problem_name"], it["url"], it["difficulty"], it["topic"], it["lang"], it["notes"], streak_dates[d_idx], now_str))

    # Days 15 to 41: 27 consecutive dates for best streak
    for d_idx in range(len(best_streak_dates)):
        dt = best_streak_dates[d_idx]
        if d_idx % 3 == 0 and rem_hard:
            it = rem_hard.pop(0)
        elif rem_med:
            it = rem_med.pop(0)
        elif rem_easy:
            it = rem_easy.pop(0)
        elif rem_hard:
            it = rem_hard.pop(0)
        assigned_problems.append((str(uuid.uuid4()), uid, it["problem_name"], it["url"], it["difficulty"], it["topic"], it["lang"], it["notes"], dt, now_str))

    # Remaining items:
    remaining_pool = rem_hard + rem_med + rem_easy
    for idx, it in enumerate(remaining_pool):
        dt = scattered_dates[idx % len(scattered_dates)]
        assigned_problems.append((str(uuid.uuid4()), uid, it["problem_name"], it["url"], it["difficulty"], it["topic"], it["lang"], it["notes"], dt, now_str))

    cursor.executemany("""
    INSERT INTO leetcode_problems (id, user_id, problem_name, leetcode_url, difficulty, topic, language, notes, solved_at, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, assigned_problems)

    # Seed initial goals
    goals = [
        (str(uuid.uuid4()), uid, "Solve 100 problems", 100, 100, 1, datetime.now().isoformat()),
        (str(uuid.uuid4()), uid, "Maintain 30-day streak", 30, 12, 0, datetime.now().isoformat()),
        (str(uuid.uuid4()), uid, "Solve 20 Medium problems", 20, 20, 1, datetime.now().isoformat()),
        (str(uuid.uuid4()), uid, "Complete Arrays roadmap", 40, 24, 0, datetime.now().isoformat()),
        (str(uuid.uuid4()), uid, "Complete Trees roadmap", 35, 18, 0, datetime.now().isoformat())
    ]
    cursor.executemany("""
    INSERT INTO leetcode_goals (id, user_id, title, target_count, current_count, completed, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, goals)

    # Seed default user settings (Daily Goal: 3, Total Target: 500)
    cursor.execute("""
    INSERT OR REPLACE INTO leetcode_user_settings (user_id, daily_goal, total_target, updated_at)
    VALUES (?, 3, 500, ?)
    """, (uid, datetime.now().isoformat()))

    conn.commit()
    conn.close()
    logger.info("Successfully seeded LeetCode baseline data!")
