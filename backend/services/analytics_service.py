from datetime import date, datetime, timedelta
from typing import Dict, Any, List
import calendar
from backend.database import db
from backend.services.streak_service import calculate_streaks
from backend.config import settings

def calculate_productivity_score(completed: int, total: int, high_prio_comp: int, high_prio_tot: int, current_streak: int) -> float:
    """
    Dynamic productivity score formula:
    Completion Rate * 0.7 + Priority Completion * 0.2 + Consistency * 0.1
    """
    if total == 0:
        return 100.0 if completed > 0 else 0.0

    comp_rate = (completed / total) * 100.0
    
    if high_prio_tot > 0:
        prio_rate = (high_prio_comp / high_prio_tot) * 100.0
    else:
        prio_rate = comp_rate

    consistency_rate = min(100.0, current_streak * 12.5)

    score = (comp_rate * 0.70) + (prio_rate * 0.20) + (consistency_rate * 0.10)
    return round(score, 1)

def get_dashboard_summary() -> Dict[str, Any]:
    today_str = date.today().isoformat()
    all_tasks = db.get_tasks()

    today_tasks = [t for t in all_tasks if t.get("task_date") == today_str]
    today_total = len(today_tasks)
    today_comp = sum(1 for t in today_tasks if t.get("completed"))
    high_tot = sum(1 for t in today_tasks if str(t.get("priority", "")).lower() in ("high", "urgent"))
    high_comp = sum(1 for t in today_tasks if str(t.get("priority", "")).lower() in ("high", "urgent") and t.get("completed"))
    today_progress = round((today_comp / today_total * 100.0), 1) if today_total > 0 else 0.0

    total_tasks = len(all_tasks)
    total_completed = sum(1 for t in all_tasks if t.get("completed"))
    pending_tasks = total_tasks - total_completed
    overdue_tasks = sum(
        1 for t in all_tasks
        if not t.get("completed") and t.get("task_date") and str(t.get("task_date")) < today_str
    )

    streak_data = calculate_streaks()
    curr_streak = streak_data["current_streak"]

    prod_score = calculate_productivity_score(today_comp, today_total, high_comp, high_tot, curr_streak)

    return {
        "total_tasks": total_tasks,
        "completed_tasks": total_completed,
        "pending_tasks": pending_tasks,
        "overdue_tasks": overdue_tasks,
        "today_completed": today_comp,
        "today_total": today_total,
        "today_progress_percent": today_progress,
        "current_streak": curr_streak,
        "best_streak": streak_data["best_streak"],
        "total_completed": total_completed,
        "productivity_score": prod_score,
        "active_days": streak_data["total_active_days"]
    }

def get_analytics(days: int = 30) -> Dict[str, Any]:
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)
    start_str = start_date.isoformat()
    end_str = end_date.isoformat()

    # Use Supabase-first / user-isolated tasks instead of raw unauthenticated SQLite
    all_tasks = db.get_tasks()
    trend_rows: Dict[str, Dict[str, int]] = {}
    cat_map: Dict[str, Dict[str, int]] = {}
    prio_map: Dict[str, Dict[str, int]] = {}
    dow_counts: Dict[int, int] = {}

    for t in all_tasks:
        tdate = (t.get("task_date") or "")[:10]
        comp = 1 if t.get("completed") else 0
        if tdate and start_str <= tdate <= end_str:
            bucket = trend_rows.setdefault(tdate, {"total": 0, "completed": 0})
            bucket["total"] += 1
            bucket["completed"] += comp

        cat = t.get("category") or "Personal"
        cb = cat_map.setdefault(cat, {"total": 0, "completed": 0})
        cb["total"] += 1
        cb["completed"] += comp

        prio = (t.get("priority") or "Medium").capitalize()
        pb = prio_map.setdefault(prio, {"total": 0, "completed": 0})
        pb["total"] += 1
        pb["completed"] += comp

        if comp and tdate:
            try:
                dow = date.fromisoformat(tdate).weekday()
                dow_counts[dow] = dow_counts.get(dow, 0) + 1
            except Exception:
                pass

    daily_trends = []
    curr = start_date
    while curr <= end_date:
        d_str = curr.isoformat()
        row = trend_rows.get(d_str, {"total": 0, "completed": 0})
        tot = row["total"]
        comp = row["completed"]
        rate = round((comp / tot * 100.0), 1) if tot > 0 else 0.0
        daily_trends.append({
            "date": d_str,
            "display_date": curr.strftime("%b %d"),
            "total": tot,
            "completed": comp,
            "completion_rate": rate,
        })
        curr += timedelta(days=1)

    category_stats = sorted([
        {
            "category": k,
            "total": v["total"],
            "completed": v["completed"],
            "completion_rate": round((v["completed"] / v["total"] * 100.0), 1) if v["total"] > 0 else 0.0,
        }
        for k, v in cat_map.items()
    ], key=lambda x: x["total"], reverse=True)

    prio_order = {"Urgent": 1, "High": 2, "Medium": 3, "Low": 4}
    priority_stats = sorted([
        {
            "priority": k,
            "total": v["total"],
            "completed": v["completed"],
            "completion_rate": round((v["completed"] / v["total"] * 100.0), 1) if v["total"] > 0 else 0.0,
        }
        for k, v in prio_map.items()
    ], key=lambda x: prio_order.get(x["priority"], 5))

    grand_tot = len(all_tasks)
    grand_comp = sum(1 for t in all_tasks if t.get("completed"))
    overall_rate = round((grand_comp / grand_tot * 100.0), 1) if grand_tot > 0 else 0.0

    dow_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    most_prod_day = dow_names[max(dow_counts.items(), key=lambda kv: kv[1])[0]] if dow_counts else "Thursday"
    top_cat = category_stats[0]["category"] if category_stats else "Personal"

    return {
        "daily_trends": daily_trends,
        "category_stats": category_stats,
        "priority_stats": priority_stats,
        "overall_completion_rate": overall_rate,
        "grand_total": grand_tot,
        "grand_completed": grand_comp,
        "top_category": top_cat,
        "most_productive_day": most_prod_day,
    }


def get_heatmap_matrix(days: int = 365) -> Dict[str, Any]:
    """Generates GitHub-style heatmap data for the past 365 days across authenticated user tasks."""
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)
    start_str = start_date.isoformat()

    rows: Dict[str, int] = {}
    for t in db.get_tasks():
        if t.get("completed"):
            tdate = (t.get("task_date") or "")[:10]
            if tdate >= start_str:
                rows[tdate] = rows.get(tdate, 0) + 1

    # Build full matrix
    matrix = []
    curr = start_date
    total_contributions = 0

    while curr <= end_date:
        d_str = curr.isoformat()
        cnt = rows.get(d_str, 0)
        total_contributions += cnt
        
        # Determine intensity level 0-4
        if cnt == 0:
            level = 0
        elif cnt <= 2:
            level = 1
        elif cnt <= 4:
            level = 2
        elif cnt <= 7:
            level = 3
        else:
            level = 4

        matrix.append({
            "date": d_str,
            "count": cnt,
            "level": level,
            "day_of_week": curr.weekday(), # 0=Monday, 6=Sunday
            "formatted": curr.strftime("%b %d, %Y")
        })
        curr += timedelta(days=1)

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_contributions": total_contributions,
        "data": matrix
    }

def get_calendar_month(year: int, month: int) -> Dict[str, Any]:
    """Fetches calendar days for a specific month with task types, exams & productivity status (Asia/Kolkata, Supabase-first)."""
    from backend.database.semester_v_seed import ensure_semester_v_plan
    ensure_semester_v_plan()

    num_days = calendar.monthrange(year, month)[1]
    start_str = f"{year:04d}-{month:02d}-01"
    end_str = f"{year:04d}-{month:02d}-{num_days:02d}"

    all_tasks = db.get_tasks()
    day_map: Dict[str, Dict[str, Any]] = {}
    for t in all_tasks:
        td = (t.get("task_date") or "")[:10]
        if start_str <= td <= end_str:
            entry = day_map.setdefault(td, {
                "total": 0, "completed": 0,
                "study_count": 0, "revision_count": 0, "exam_task_count": 0, "personal_count": 0,
                "events": [],
            })
            entry["total"] += 1
            if t.get("completed"):
                entry["completed"] += 1
            ttype = (t.get("task_type") or "personal").lower()
            if ttype == "study":
                entry["study_count"] += 1
            elif ttype in ("revision", "mock_test"):
                entry["revision_count"] += 1
            elif ttype == "exam":
                entry["exam_task_count"] += 1
            else:
                entry["personal_count"] += 1
            entry["events"].append({
                "id": t["id"],
                "title": t.get("title", ""),
                "subject": t.get("subject", ""),
                "unit_number": t.get("unit_number", ""),
                "start_time": t.get("start_time") or "",
                "estimated_minutes": t.get("estimated_minutes"),
                "priority": t.get("priority", "Medium"),
                "task_type": ttype,
                "task_status": t.get("task_status", "Pending"),
                "completed": bool(t.get("completed")),
            })

    from backend.database import exam_db, study_planner_db, course_tracker_db, practicals_db
    exams_by_date: Dict[str, List[Dict[str, Any]]] = {}
    practical_exams_by_date: Dict[str, List[Dict[str, Any]]] = {}
    lectures_by_date: Dict[str, Dict[str, int]] = {}
    plans_by_date: Dict[str, int] = {}
    revs_by_date: Dict[str, int] = {}
    for r in study_planner_db._get_all_revisions_raw():
        if r.get("status") != "Completed" and r.get("due_date"):
            rd = r["due_date"][:10]
            revs_by_date[rd] = revs_by_date.get(rd, 0) + 1
    for p in study_planner_db.get_study_plans():
        if p.get("planned_date"):
            pd = p["planned_date"][:10]
            plans_by_date[pd] = plans_by_date.get(pd, 0) + 1
    for lec in course_tracker_db.get_lectures():
        if lec.get("planned_date"):
            ld = lec["planned_date"][:10]
            entry = lectures_by_date.setdefault(ld, {"target": 0, "completed": 0})
            entry["target"] += 1
            if lec.get("status") == "Completed":
                entry["completed"] += 1
    for pe in practicals_db.get_practical_exams():
        ped = (pe.get("exam_date") or "")[:10]
        if ped:
            practical_exams_by_date.setdefault(ped, []).append({
                "id": pe["id"],
                "subject_name": pe["subject_name"],
                "exam_time": pe.get("exam_time", "10:00"),
                "notes": pe.get("notes", ""),
            })
    seen_exam_keys = set()
    for ex in exam_db.get_subjects():
        ed = (ex.get("exam_date") or "")[:10]
        key = (ed, ex.get("subject_name", ""))
        if ed and key not in seen_exam_keys:
            seen_exam_keys.add(key)
            exams_by_date.setdefault(ed, []).append({
                "id": ex["id"],
                "subject_name": ex["subject_name"],
                "subject_code": ex.get("subject_code", ""),
                "linked_syllabus_subject": ex.get("linked_syllabus_subject", ""),
                "exam_date": ed,
                "exam_time": ex.get("exam_time", "10:00"),
                "exam_time_end": ex.get("exam_time_end", ""),
                "exam_time_label": ex.get("exam_time_label", ""),
                "completed_units": ex.get("completed_units", 0),
                "total_units": ex.get("total_units", 0),
                "days_left": ex.get("days_left", 0),
                "readiness_pct": ex.get("readiness_pct", 0),
                "prep_status": ex.get("prep_status", "Not Started"),
                "color": ex.get("color", "#8B5CF6"),
            })

    days_data = []
    for day in range(1, num_days + 1):
        d_str = f"{year:04d}-{month:02d}-{day:02d}"
        d_info = day_map.get(d_str, {"total": 0, "completed": 0, "study_count": 0, "revision_count": 0, "exam_task_count": 0, "personal_count": 0, "events": []})
        t = d_info["total"]
        c = d_info["completed"]
        rate = round((c / t * 100.0), 1) if t > 0 else 0.0

        if t == 0:
            indicator = "none" # ⚪
        elif rate >= 80:
            indicator = "high" # 🟢
        elif rate >= 50:
            indicator = "medium" # 🟡
        else:
            indicator = "low" # 🔴

        days_data.append({
            "date": d_str,
            "day": day,
            "total_tasks": t,
            "completed_tasks": c,
            "completion_rate": rate,
            "indicator": indicator,
            "study_count": d_info.get("study_count", 0),
            "revision_count": d_info.get("revision_count", 0),
            "exam_task_count": d_info.get("exam_task_count", 0),
            "personal_count": d_info.get("personal_count", 0),
            "events": d_info.get("events", []),
            "exams": exams_by_date.get(d_str, []),
            "practical_exams": practical_exams_by_date.get(d_str, []),
            "revisions_due": revs_by_date.get(d_str, 0),
            "study_plans_count": plans_by_date.get(d_str, 0),
            "lecture_targets": lectures_by_date.get(d_str, {"target": 0, "completed": 0}),
        })

    month_name = calendar.month_name[month]
    first_weekday = calendar.weekday(year, month, 1) # 0=Mon, 6=Sun

    return {
        "year": year,
        "month": month,
        "month_name": month_name,
        "first_weekday": first_weekday,
        "days_in_month": num_days,
        "days": days_data
    }

