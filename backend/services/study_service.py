from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Set
from backend.database import db
from backend.services.streak_service import calculate_streaks as calculate_task_streaks
from backend.config import settings

def format_minutes_to_hm(minutes: int) -> str:
    """Formats 265 minutes to '4h 25m' or '45m'."""
    if minutes <= 0:
        return "0m"
    h = minutes // 60
    m = minutes % 60
    if h > 0 and m > 0:
        return f"{h}h {m}m"
    elif h > 0:
        return f"{h}h"
    else:
        return f"{m}m"

def calculate_study_streak(min_minutes_per_day: int = None) -> Dict[str, Any]:
    """
    Computes accurate date-based study streak:
    A day counts if at least min_minutes_per_day (default 30m) is completed.
    """
    if min_minutes_per_day is None:
        min_minutes_per_day = settings.STUDY_MIN_MINUTES_FOR_STREAK

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT date(start_time) as study_date, SUM(duration_minutes) as total_min
        FROM study_sessions
        WHERE completed = 1
        GROUP BY date(start_time)
        HAVING total_min >= ?
        ORDER BY study_date ASC
    """, (min_minutes_per_day,))
    rows = cursor.fetchall()
    conn.close()

    active_dates: Set[date] = set()
    for r in rows:
        try:
            d = datetime.strptime(r["study_date"], "%Y-%m-%d").date()
            active_dates.add(d)
        except Exception:
            continue

    total_active_days = len(active_dates)

    if not active_dates:
        return {
            "current_streak": 0,
            "best_streak": 0,
            "total_active_days": 0,
            "is_active_today": False,
            "min_minutes_required": min_minutes_per_day
        }

    sorted_dates = sorted(list(active_dates))
    today = date.today()
    yesterday = today - timedelta(days=1)

    # Best streak calculation
    best_streak = 0
    running_streak = 0
    prev_date = None

    for d in sorted_dates:
        if prev_date is None:
            running_streak = 1
        else:
            if d == prev_date + timedelta(days=1):
                running_streak += 1
            elif d == prev_date:
                pass
            else:
                running_streak = 1
        if running_streak > best_streak:
            best_streak = running_streak
        prev_date = d

    # Current streak calculation
    is_active_today = today in active_dates
    is_active_yesterday = yesterday in active_dates

    current_streak = 0
    if is_active_today:
        check_date = today
        while check_date in active_dates:
            current_streak += 1
            check_date -= timedelta(days=1)
    elif is_active_yesterday:
        check_date = yesterday
        while check_date in active_dates:
            current_streak += 1
            check_date -= timedelta(days=1)
    else:
        current_streak = 0

    return {
        "current_streak": current_streak,
        "best_streak": max(best_streak, current_streak),
        "total_active_days": total_active_days,
        "is_active_today": is_active_today,
        "min_minutes_required": min_minutes_per_day
    }

def get_study_today_stats() -> Dict[str, Any]:
    today_str = date.today().isoformat()
    conn = db.get_connection()
    cursor = conn.cursor()

    # Study sessions today
    cursor.execute("""
        SELECT 
            COUNT(*) as session_count,
            COALESCE(SUM(duration_minutes), 0) as total_min,
            COALESCE(SUM(CASE WHEN session_type = 'pomodoro' THEN duration_minutes ELSE 0 END), 0) as focus_min
        FROM study_sessions
        WHERE date(start_time) = ? AND completed = 1
    """, (today_str,))
    study_row = cursor.fetchone()

    total_min = study_row["total_min"] or 0
    focus_min = study_row["focus_min"] or 0
    session_count = study_row["session_count"] or 0

    # Tasks completed today
    cursor.execute("SELECT COUNT(*) FROM tasks WHERE task_date = ? AND completed = 1", (today_str,))
    tasks_completed = cursor.fetchone()[0] or 0

    conn.close()

    streak_data = calculate_study_streak()
    avg_session_min = round(total_min / session_count, 1) if session_count > 0 else 0.0

    target_daily_min = int((settings.WEEKLY_STUDY_TARGET_HOURS / 7.0) * 60)
    progress_pct = round(min(100.0, (total_min / target_daily_min * 100.0)), 1) if target_daily_min > 0 else 0.0

    return {
        "date": today_str,
        "formatted_date": date.today().strftime("%A, %B %d, %Y"),
        "today_minutes": total_min,
        "today_study_formatted": format_minutes_to_hm(total_min),
        "focus_time_minutes": focus_min,
        "focus_time_formatted": format_minutes_to_hm(focus_min),
        "sessions_completed": session_count,
        "tasks_completed": tasks_completed,
        "avg_session_duration_minutes": avg_session_min,
        "current_streak": streak_data["current_streak"],
        "best_streak": streak_data["best_streak"],
        "target_daily_formatted": format_minutes_to_hm(target_daily_min),
        "today_progress_percent": progress_pct
    }

def get_study_weekly_stats() -> Dict[str, Any]:
    today = date.today()
    # Monday of this week
    start_of_week = today - timedelta(days=today.weekday())
    end_of_week = start_of_week + timedelta(days=6)

    start_str = start_of_week.isoformat()
    end_str = end_of_week.isoformat()

    conn = db.get_connection()
    cursor = conn.cursor()

    # Total study time this week
    cursor.execute("""
        SELECT COALESCE(SUM(duration_minutes), 0)
        FROM study_sessions
        WHERE date(start_time) BETWEEN ? AND ? AND completed = 1
    """, (start_str, end_str))
    this_week_min = cursor.fetchone()[0] or 0

    # Total study time last week
    last_week_start = start_of_week - timedelta(days=7)
    last_week_end = start_of_week - timedelta(days=1)
    cursor.execute("""
        SELECT COALESCE(SUM(duration_minutes), 0)
        FROM study_sessions
        WHERE date(start_time) BETWEEN ? AND ? AND completed = 1
    """, (last_week_start.isoformat(), last_week_end.isoformat()))
    last_week_min = cursor.fetchone()[0] or 0

    # Subject-wise progress this week
    subjects = db.get_subjects()
    cursor.execute("""
        SELECT subject_id, COALESCE(SUM(duration_minutes), 0) as sub_min
        FROM study_sessions
        WHERE date(start_time) BETWEEN ? AND ? AND completed = 1 AND subject_id IS NOT NULL
        GROUP BY subject_id
    """, (start_str, end_str))
    sub_map = {r["subject_id"]: r["sub_min"] for r in cursor.fetchall()}

    conn.close()

    subject_progress_list = []
    for s in subjects:
        done_min = sub_map.get(s["id"], 0)
        target_hours = float(s.get("target_weekly_hours", 8.0))
        target_min = int(target_hours * 60)
        pct = round(min(100.0, (done_min / target_min * 100.0)), 1) if target_min > 0 else 0.0
        rem_min = max(0, target_min - done_min)

        subject_progress_list.append({
            "subject_id": s["id"],
            "name": s["name"],
            "icon": s.get("icon", "book"),
            "color": s.get("color", "#6366f1"),
            "description": s.get("description", ""),
            "this_week_minutes": done_min,
            "this_week_formatted": format_minutes_to_hm(done_min),
            "target_hours": target_hours,
            "target_formatted": f"{int(target_hours)}h" if target_hours.is_integer() else f"{target_hours}h",
            "remaining_minutes": rem_min,
            "remaining_formatted": format_minutes_to_hm(rem_min),
            "progress_percentage": pct
        })

    # Sort by this_week_minutes desc
    subject_progress_list.sort(key=lambda x: x["this_week_minutes"], reverse=True)

    target_week_hours = settings.WEEKLY_STUDY_TARGET_HOURS
    target_week_min = int(target_week_hours * 60)
    weekly_pct = round(min(100.0, (this_week_min / target_week_min * 100.0)), 1) if target_week_min > 0 else 0.0
    rem_week_min = max(0, target_week_min - this_week_min)

    # Percentage change compared to last week
    if last_week_min > 0:
        pct_change = round(((this_week_min - last_week_min) / last_week_min * 100.0), 1)
    else:
        pct_change = 100.0 if this_week_min > 0 else 0.0

    return {
        "start_of_week": start_str,
        "end_of_week": end_str,
        "this_week_minutes": this_week_min,
        "this_week_formatted": format_minutes_to_hm(this_week_min),
        "target_hours": target_week_hours,
        "target_formatted": f"{int(target_week_hours)}h",
        "progress_percentage": weekly_pct,
        "remaining_minutes": rem_week_min,
        "remaining_formatted": format_minutes_to_hm(rem_week_min),
        "last_week_minutes": last_week_min,
        "last_week_formatted": format_minutes_to_hm(last_week_min),
        "pct_change_from_last_week": pct_change,
        "subject_progress": subject_progress_list
    }

def get_study_monthly_stats() -> Dict[str, Any]:
    today = date.today()
    start_of_month = date(today.year, today.month, 1)
    start_str = start_of_month.isoformat()
    end_str = today.isoformat()

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT 
            COUNT(*) as session_count,
            COALESCE(SUM(duration_minutes), 0) as total_min
        FROM study_sessions
        WHERE date(start_time) BETWEEN ? AND ? AND completed = 1
    """, (start_str, end_str))
    row = cursor.fetchone()
    total_min = row["total_min"] or 0
    sess_count = row["session_count"] or 0
    conn.close()

    days_passed = max(1, today.day)
    avg_daily_min = round(total_min / days_passed, 1)

    return {
        "month_name": today.strftime("%B %Y"),
        "total_minutes": total_min,
        "total_formatted": format_minutes_to_hm(total_min),
        "sessions_count": sess_count,
        "avg_daily_minutes": avg_daily_min,
        "avg_daily_formatted": format_minutes_to_hm(int(avg_daily_min))
    }

def get_study_analytics() -> Dict[str, Any]:
    today = date.today()
    start_of_week = today - timedelta(days=today.weekday())

    conn = db.get_connection()
    cursor = conn.cursor()

    # 1. Daily Study Hours for this week (Mon-Sun)
    daily_chart = []
    days_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for i in range(7):
        curr_d = start_of_week + timedelta(days=i)
        d_str = curr_d.isoformat()
        cursor.execute("""
            SELECT COALESCE(SUM(duration_minutes), 0)
            FROM study_sessions
            WHERE date(start_time) = ? AND completed = 1
        """, (d_str,))
        d_min = cursor.fetchone()[0] or 0
        daily_chart.append({
            "day": days_labels[i],
            "date": d_str,
            "minutes": d_min,
            "hours": round(d_min / 60.0, 2),
            "formatted": format_minutes_to_hm(d_min)
        })

    # 2. Subject Distribution (All time or last 30 days)
    cursor.execute("""
        SELECT s.name, s.color, COALESCE(SUM(sess.duration_minutes), 0) as sub_min
        FROM study_sessions sess
        JOIN subjects s ON sess.subject_id = s.id
        WHERE sess.completed = 1
        GROUP BY s.id
        ORDER BY sub_min DESC
    """)
    rows = cursor.fetchall()
    total_study_all = sum(r["sub_min"] for r in rows) or 1
    distribution = []
    for r in rows:
        m = r["sub_min"]
        pct = round((m / total_study_all * 100.0), 1)
        distribution.append({
            "subject": r["name"],
            "color": r["color"],
            "minutes": m,
            "formatted": format_minutes_to_hm(m),
            "percentage": pct
        })

    conn.close()

    weekly_data = get_study_weekly_stats()

    return {
        "daily_chart": daily_chart,
        "distribution": distribution,
        "this_week_formatted": weekly_data["this_week_formatted"],
        "last_week_formatted": weekly_data["last_week_formatted"],
        "pct_change": weekly_data["pct_change_from_last_week"]
    }

def get_study_heatmap_matrix(days: int = 365) -> Dict[str, Any]:
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)

    conn = db.get_connection()
    cursor = conn.cursor()

    # Get study minutes and session counts per day
    cursor.execute("""
        SELECT 
            date(start_time) as study_date,
            COUNT(*) as session_count,
            COALESCE(SUM(duration_minutes), 0) as total_min
        FROM study_sessions
        WHERE completed = 1 AND date(start_time) >= ?
        GROUP BY date(start_time)
    """, (start_date.isoformat(),))
    study_map = {r["study_date"]: {"minutes": r["total_min"], "sessions": r["session_count"]} for r in cursor.fetchall()}

    # Get tasks completed count per day
    cursor.execute("""
        SELECT task_date, COUNT(*) as task_count
        FROM tasks
        WHERE completed = 1 AND task_date >= ?
        GROUP BY task_date
    """, (start_date.isoformat(),))
    task_map = {r["task_date"]: r["task_count"] for r in cursor.fetchall()}

    conn.close()

    matrix = []
    curr = start_date
    total_hours_year = 0.0

    while curr <= end_date:
        d_str = curr.isoformat()
        s_info = study_map.get(d_str, {"minutes": 0, "sessions": 0})
        m = s_info["minutes"]
        sess = s_info["sessions"]
        tasks_cnt = task_map.get(d_str, 0)

        hours = m / 60.0
        total_hours_year += hours

        # Intensity based on study hours:
        # 0 hours: 0
        # < 1 hour: 1
        # 1-2 hours: 2
        # 2-4 hours: 3
        # 4+ hours: 4
        if m == 0:
            level = 0
        elif m < 60:
            level = 1
        elif m < 120:
            level = 2
        elif m < 240:
            level = 3
        else:
            level = 4

        matrix.append({
            "date": d_str,
            "minutes": m,
            "hours": round(hours, 1),
            "study_time_formatted": format_minutes_to_hm(m),
            "sessions": sess,
            "tasks_completed": tasks_cnt,
            "level": level,
            "formatted": curr.strftime("%b %d, %Y")
        })
        curr += timedelta(days=1)

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_study_hours": round(total_hours_year, 1),
        "data": matrix
    }

def get_combined_productivity_score() -> Dict[str, Any]:
    """
    Combined Productivity Score (0 to 100):
    - Task Completion: 40%
    - Study Target Progress: 30%
    - Study Streak Consistency: 15%
    - Task Streak Consistency: 15%
    """
    conn = db.get_connection()
    cursor = conn.cursor()
    today_str = date.today().isoformat()

    # Task stats today
    cursor.execute("""
        SELECT 
            COUNT(*) as total,
            COALESCE(SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END), 0) as comp
        FROM tasks
        WHERE task_date = ?
    """, (today_str,))
    t_row = cursor.fetchone()
    t_tot = t_row["total"] or 0
    t_comp = t_row["comp"] or 0
    task_rate = (t_comp / t_tot * 100.0) if t_tot > 0 else (100.0 if t_comp > 0 else 50.0)

    conn.close()

    today_study = get_study_today_stats()
    study_rate = today_study["today_progress_percent"]

    study_streak_info = calculate_study_streak()
    task_streak_info = calculate_task_streaks()

    study_streak_score = min(100.0, study_streak_info["current_streak"] * 12.5)
    task_streak_score = min(100.0, task_streak_info["current_streak"] * 12.5)

    combined_score = (
        (task_rate * 0.40) +
        (study_rate * 0.30) +
        (study_streak_score * 0.15) +
        (task_streak_score * 0.15)
    )
    score_val = round(min(100.0, max(0.0, combined_score)), 1)

    return {
        "score": score_val,
        "task_completion_rate": round(task_rate, 1),
        "study_progress_rate": round(study_rate, 1),
        "study_streak": study_streak_info["current_streak"],
        "task_streak": task_streak_info["current_streak"]
    }

