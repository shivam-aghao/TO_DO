from datetime import date, datetime, timedelta, timezone
from typing import Dict, Any, List, Set, Optional
try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None

from backend.database import db, settings_db, productivity_db
from backend.config import settings

MILESTONES = [
    {"key": "first_day", "title": "First Day", "days": 1, "icon": "fa-seedling"},
    {"key": "getting_started", "title": "Getting Started", "days": 3, "icon": "fa-fire"},
    {"key": "one_week", "title": "One Week Strong", "days": 7, "icon": "fa-bolt"},
    {"key": "consistent_student", "title": "Consistent Student", "days": 14, "icon": "fa-shield-halved"},
    {"key": "monthly_champion", "title": "Monthly Champion", "days": 30, "icon": "fa-trophy"},
    {"key": "discipline_master", "title": "Discipline Master", "days": 60, "icon": "fa-gem"},
    {"key": "legend_100", "title": "100-Day Legend", "days": 100, "icon": "fa-crown"},
    {"key": "unstoppable", "title": "Unstoppable", "days": 365, "icon": "fa-infinity"},
]

DEFAULT_STREAK_SETTINGS = {
    "qualifying_activity_types": ["tasks", "study_sessions", "habits"],
    "weekly_goal": 5,
    "reminder_enabled": True,
    "reminder_time": "20:00",
    "timezone": "Asia/Kolkata",
}


def _get_tz(tz_name: str = "Asia/Kolkata"):
    if ZoneInfo is not None:
        try:
            return ZoneInfo(tz_name or "Asia/Kolkata")
        except Exception:
            pass
    if (tz_name or "").upper() in ("UTC", "GMT"):
        return timezone.utc
    return timezone(timedelta(hours=5, minutes=30))


def get_today_in_tz(tz_name: str = "Asia/Kolkata") -> date:
    tz = _get_tz(tz_name)
    return datetime.now(tz).date()


def get_streak_settings(user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = user_id or settings.DEFAULT_USER_ID
    prefs = settings_db.get_preferences(uid)
    saved = (prefs.get("appearance") or {}).get("streak_settings") or {}
    merged = {**DEFAULT_STREAK_SETTINGS, **saved}
    if not isinstance(merged.get("qualifying_activity_types"), list):
        merged["qualifying_activity_types"] = list(DEFAULT_STREAK_SETTINGS["qualifying_activity_types"])
    merged["weekly_goal"] = max(1, min(7, int(merged.get("weekly_goal") or 5)))
    return merged


def save_streak_settings(payload: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = user_id or settings.DEFAULT_USER_ID
    prefs = settings_db.get_preferences(uid)
    appearance = dict(prefs.get("appearance") or {})
    current = get_streak_settings(uid)
    updated = {**current, **{k: v for k, v in payload.items() if v is not None}}
    updated["weekly_goal"] = max(1, min(7, int(updated.get("weekly_goal") or 5)))
    appearance["streak_settings"] = updated
    settings_db.save_preferences({"appearance": appearance}, uid)
    return updated


def _sync_achievements(best_streak: int, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = user_id or settings.DEFAULT_USER_ID
    prefs = settings_db.get_preferences(uid)
    appearance = dict(prefs.get("appearance") or {})
    unlocked_map: Dict[str, str] = dict(appearance.get("streak_achievements") or {})

    changed = False
    now_iso = datetime.now(_get_tz("Asia/Kolkata")).isoformat()
    result = []
    for m in MILESTONES:
        key = m["key"]
        if best_streak >= m["days"] and key not in unlocked_map:
            unlocked_map[key] = now_iso
            changed = True
        unlocked_at = unlocked_map.get(key)
        result.append({
            **m,
            "unlocked": bool(unlocked_at),
            "unlocked_at": unlocked_at[:10] if unlocked_at else None,
        })

    if changed:
        appearance["streak_achievements"] = unlocked_map
        try:
            settings_db.save_preferences({"appearance": appearance}, uid)
        except Exception:
            pass
    return result


def _collect_daily_activity_counts(
    qualifying_types: List[str],
    min_tasks_per_day: int = 1,
    tz_name: str = "Asia/Kolkata",
) -> Dict[str, Dict[str, int]]:
    """
    Aggregates completed qualifying activities per date (YYYY-MM-DD) without
    double-counting or modifying existing records.
    """
    counts: Dict[str, Dict[str, int]] = {}
    qset = set(qualifying_types or [])
    tz = _get_tz(tz_name)

    def _bump(d_str: str, kind: str):
        if not d_str or len(d_str) < 10:
            return
        d_key = d_str[:10]
        if d_key not in counts:
            counts[d_key] = {"tasks": 0, "study_sessions": 0, "habits": 0, "total": 0}
        counts[d_key][kind] += 1

    if "tasks" in qset:
        task_per_day: Dict[str, int] = {}
        for t in db.get_tasks():
            if not t.get("completed"):
                continue
            d_str = (t.get("task_date") or "").strip()
            if not d_str and t.get("completed_at"):
                try:
                    dt = datetime.fromisoformat(str(t["completed_at"]).replace("Z", "+00:00"))
                    d_str = dt.astimezone(tz).date().isoformat()
                except Exception:
                    d_str = str(t["completed_at"])[:10]
            if d_str:
                task_per_day[d_str[:10]] = task_per_day.get(d_str[:10], 0) + 1
        for d_key, cnt in task_per_day.items():
            if cnt >= max(1, min_tasks_per_day):
                if d_key not in counts:
                    counts[d_key] = {"tasks": 0, "study_sessions": 0, "habits": 0, "total": 0}
                counts[d_key]["tasks"] = cnt

    if "study_sessions" in qset:
        for s in db.get_study_sessions(limit=1000):
            if s.get("completed") is False or (s.get("duration_minutes") or 0) <= 0:
                continue
            d_str = (s.get("session_date") or s.get("created_at") or "")[:10]
            if not d_str and s.get("created_at"):
                try:
                    dt = datetime.fromisoformat(str(s["created_at"]).replace("Z", "+00:00"))
                    d_str = dt.astimezone(tz).date().isoformat()
                except Exception:
                    pass
            if d_str:
                _bump(d_str, "study_sessions")

        # Also count completed spaced revisions, study plans, Web Dev lectures (with practice), and practicals
        try:
            from backend.database import study_planner_db, course_tracker_db, practicals_db
            for r in study_planner_db._get_all_revisions_raw():
                if r.get("status") == "Completed" and r.get("completed_at"):
                    try:
                        dt = datetime.fromisoformat(str(r["completed_at"]).replace("Z", "+00:00"))
                        _bump(dt.astimezone(tz).date().isoformat(), "study_sessions")
                    except Exception:
                        _bump(str(r["completed_at"])[:10], "study_sessions")

            for p in study_planner_db.get_study_plans():
                if p.get("completed") and p.get("planned_date"):
                    _bump(str(p["planned_date"])[:10], "study_sessions")

            for lec in course_tracker_db.get_lectures():
                if lec.get("status") == "Completed" and lec.get("coding_practice_done") and lec.get("completed_at"):
                    try:
                        dt = datetime.fromisoformat(str(lec["completed_at"]).replace("Z", "+00:00"))
                        _bump(dt.astimezone(tz).date().isoformat(), "study_sessions")
                    except Exception:
                        _bump(str(lec["completed_at"])[:10], "study_sessions")

            for exp in practicals_db.get_experiments():
                if exp.get("status") == "Completed" and exp.get("completed_at"):
                    try:
                        dt = datetime.fromisoformat(str(exp["completed_at"]).replace("Z", "+00:00"))
                        _bump(dt.astimezone(tz).date().isoformat(), "study_sessions")
                    except Exception:
                        _bump(str(exp["completed_at"])[:10], "study_sessions")
        except Exception:
            pass

    if "habits" in qset:
        for h in productivity_db.get_habits():
            for w in (h.get("week_status") or []):
                if w.get("done") and w.get("date"):
                    _bump(w["date"], "habits")

    for d_key, entry in counts.items():
        entry["total"] = entry["tasks"] + entry["study_sessions"] + entry["habits"]
    return counts


def calculate_streaks(
    min_tasks_per_day: int = None,
    user_id: Optional[str] = None,
    streak_cfg: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Centralized consecutive-day streak calculator using Asia/Kolkata (or configured timezone).
    Never increases streaks on login/refresh; only counts completed qualifying activities.
    """
    if min_tasks_per_day is None:
        min_tasks_per_day = settings.STREAK_MIN_TASKS

    cfg = streak_cfg or get_streak_settings(user_id)
    tz_name = cfg.get("timezone") or "Asia/Kolkata"
    qualifying = cfg.get("qualifying_activity_types") or ["tasks", "study_sessions", "habits"]
    weekly_goal = max(1, min(7, int(cfg.get("weekly_goal") or 5)))

    daily_counts = _collect_daily_activity_counts(qualifying, min_tasks_per_day=min_tasks_per_day, tz_name=tz_name)

    active_dates: Set[date] = set()
    for d_str, entry in daily_counts.items():
        if entry.get("total", 0) > 0:
            try:
                active_dates.add(datetime.strptime(d_str, "%Y-%m-%d").date())
            except Exception:
                continue

    today = get_today_in_tz(tz_name)
    yesterday = today - timedelta(days=1)
    sorted_dates = sorted(active_dates)
    total_active_days = len(active_dates)

    best_streak = 0
    running = 0
    prev = None
    for d in sorted_dates:
        if prev is None or d != prev + timedelta(days=1):
            running = 1
        else:
            running += 1
        if running > best_streak:
            best_streak = running
        prev = d

    is_active_today = today in active_dates
    current_streak = 0
    if is_active_today:
        chk = today
        while chk in active_dates:
            current_streak += 1
            chk -= timedelta(days=1)
    elif yesterday in active_dates:
        chk = yesterday
        while chk in active_dates:
            current_streak += 1
            chk -= timedelta(days=1)

    best_streak = max(best_streak, current_streak)
    last_active_date = sorted_dates[-1].isoformat() if sorted_dates else None

    # Weekly Tracker (Mon-Sun of current week in user's timezone)
    monday = today - timedelta(days=today.weekday())
    day_letters = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    weekly_tracker = []
    weekly_active_days = 0
    for i in range(7):
        d = monday + timedelta(days=i)
        d_iso = d.isoformat()
        active = d in active_dates
        if active:
            weekly_active_days += 1
        weekly_tracker.append({
            "day": day_letters[i],
            "date": d_iso,
            "active": active,
            "is_today": d == today,
            "count": daily_counts.get(d_iso, {}).get("total", 0),
        })

    weekly_pct = min(100, round((weekly_active_days / weekly_goal) * 100)) if weekly_goal > 0 else 0

    # Monthly consistency
    month_start = today.replace(day=1)
    days_elapsed = (today - month_start).days + 1
    month_active = sum(1 for d in active_dates if month_start <= d <= today)
    monthly_pct = min(100, round((month_active / max(1, days_elapsed)) * 100))

    achievements = _sync_achievements(best_streak, user_id)

    return {
        "current_streak": current_streak,
        "best_streak": best_streak,
        "total_active_days": total_active_days,
        "is_active_today": is_active_today,
        "last_active_date": last_active_date,
        "today_date": today.isoformat(),
        "weekly_tracker": weekly_tracker,
        "weekly_active_days": weekly_active_days,
        "weekly_goal": weekly_goal,
        "weekly_pct": weekly_pct,
        "monthly_active_days": month_active,
        "monthly_pct": monthly_pct,
        "achievements": achievements,
        "settings": cfg,
    }


def get_yearly_heatmap(year: int = None, user_id: Optional[str] = None) -> Dict[str, Any]:
    cfg = get_streak_settings(user_id)
    tz_name = cfg.get("timezone") or "Asia/Kolkata"
    today = get_today_in_tz(tz_name)
    target_year = year or today.year
    qualifying = cfg.get("qualifying_activity_types") or ["tasks", "study_sessions", "habits"]
    counts = _collect_daily_activity_counts(qualifying, tz_name=tz_name)

    start_d = date(target_year, 1, 1)
    end_d = date(target_year, 12, 31)
    days = []
    cur = start_d
    while cur <= end_d:
        iso = cur.isoformat()
        c = counts.get(iso, {"tasks": 0, "study_sessions": 0, "habits": 0, "total": 0})
        tot = c["total"]
        level = 0 if tot == 0 else (1 if tot == 1 else (2 if tot <= 3 else (3 if tot <= 5 else 4)))
        days.append({
            "date": iso,
            "count": tot,
            "level": level,
            "is_today": cur == today,
            "tasks": c["tasks"],
            "study_sessions": c["study_sessions"],
            "habits": c["habits"],
        })
        cur += timedelta(days=1)

    return {"year": target_year, "today": today.isoformat(), "days": days}


def get_day_activity_breakdown(date_str: str) -> Dict[str, Any]:
    d_key = (date_str or "")[:10]
    tasks = [t for t in db.get_tasks(task_date=d_key) if t.get("completed")]
    sessions = [s for s in db.get_study_sessions(date_str=d_key, limit=100) if s.get("completed") is not False]
    habits_done = []
    for h in productivity_db.get_habits():
        for w in (h.get("week_status") or []):
            if w.get("date") == d_key and w.get("done"):
                habits_done.append({"id": h["id"], "title": h["title"], "category": h.get("category", "Personal")})
    return {
        "date": d_key,
        "tasks": [{"id": t["id"], "title": t["title"], "category": t.get("category", "Personal")} for t in tasks],
        "study_sessions": [{"id": s["id"], "duration_minutes": s.get("duration_minutes", 0), "notes": s.get("notes", "")} for s in sessions],
        "habits": habits_done,
    }
