from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Set
from backend.database.db import get_connection
from backend.config import settings

def calculate_streaks(min_tasks_per_day: int = None) -> Dict[str, Any]:
    """
    Computes accurate date-based streak statistics:
    - current_streak
    - best_streak
    - total_active_days
    - daily_completion_counts
    """
    if min_tasks_per_day is None:
        min_tasks_per_day = settings.STREAK_MIN_TASKS

    conn = get_connection()
    cursor = conn.cursor()
    # Find all dates where tasks were completed, grouping by task_date
    cursor.execute("""
        SELECT task_date, COUNT(*) as comp_count
        FROM tasks
        WHERE completed = 1
        GROUP BY task_date
        HAVING comp_count >= ?
        ORDER BY task_date ASC
    """, (min_tasks_per_day,))
    rows = cursor.fetchall()
    conn.close()

    active_dates: Set[date] = set()
    for r in rows:
        try:
            d = datetime.strptime(r["task_date"], "%Y-%m-%d").date()
            active_dates.add(d)
        except Exception:
            continue

    total_active_days = len(active_dates)

    if not active_dates:
        return {
            "current_streak": 0,
            "best_streak": 0,
            "total_active_days": 0,
            "is_active_today": False
        }

    sorted_dates = sorted(list(active_dates))
    today = date.today()
    yesterday = today - timedelta(days=1)

    # 1. Best Streak calculation across all history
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

    # 2. Current Streak calculation
    is_active_today = today in active_dates
    is_active_yesterday = yesterday in active_dates

    current_streak = 0
    if is_active_today:
        # Count backwards from today
        check_date = today
        while check_date in active_dates:
            current_streak += 1
            check_date -= timedelta(days=1)
    elif is_active_yesterday:
        # Today still open, count backwards from yesterday
        check_date = yesterday
        while check_date in active_dates:
            current_streak += 1
            check_date -= timedelta(days=1)
    else:
        # Missed yesterday and no completed tasks today -> reset to 0
        current_streak = 0

    return {
        "current_streak": current_streak,
        "best_streak": max(best_streak, current_streak),
        "total_active_days": total_active_days,
        "is_active_today": is_active_today
    }

