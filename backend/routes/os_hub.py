import uuid
from datetime import datetime, date, timedelta
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.config import settings
from backend.database.auth_context import get_effective_user_id
from backend.database import (
    db,
    courses_db,
    study_planner_db,
    exam_db,
    practicals_db,
    productivity_db,
    daily_review_db,
)
from backend.services import study_service

router = APIRouter(tags=["os_hub"])


def _user_now_and_today(uid: str):
    cfg = daily_review_db.get_notification_settings(uid)
    tz_name = cfg.get("timezone") or "Asia/Kolkata"
    now_dt = daily_review_db._now_in_tz(tz_name)
    return now_dt, now_dt.date(), now_dt.date().isoformat(), cfg


def _parse_hhmm(hhmm: str) -> Optional[int]:
    if not hhmm or ":" not in hhmm:
        return None
    try:
        parts = hhmm.strip()[:5].split(":")
        h, m = int(parts[0]), int(parts[1])
        if 0 <= h <= 23 and 0 <= m <= 59:
            return h * 60 + m
    except Exception:
        return None
    return None


def _fmt_hhmm(mins: int) -> str:
    mins = max(0, min(23 * 60 + 59, mins))
    return f"{mins // 60:02d}:{mins % 60:02d}"


# ==============================================================================
# 1. MY DAY — CENTRAL DAILY PRODUCTIVITY ENDPOINT
# ==============================================================================

@router.get("/api/daily/my-day")
def get_my_day(plan_date: Optional[str] = Query(None)):
    uid = get_effective_user_id()
    now_dt, today_d, today_iso, cfg = _user_now_and_today(uid)
    target_date = (plan_date or today_iso)[:10]

    hour = now_dt.hour
    tod = "Morning" if 5 <= hour < 12 else ("Afternoon" if 12 <= hour < 17 else "Evening")
    user_name = settings.USER_NAME if uid == settings.DEFAULT_USER_ID else "there"

    # Fetch real records for current user
    all_tasks = db.get_tasks()
    today_tasks = [t for t in all_tasks if (t.get("task_date") or "")[:10] == target_date]
    overdue_tasks = [t for t in all_tasks if not t.get("completed") and t.get("task_date") and str(t["task_date"])[:10] < target_date]
    daily_focus = daily_review_db.get_todays_focus(plan_date=target_date, user_id=uid)

    # Learning records
    course_dash = courses_db.get_courses_dashboard(user_id=uid)
    all_schedule = courses_db.get_course_schedule(user_id=uid)
    today_sched_lectures = [s for s in all_schedule if (s.get("scheduled_date") or "")[:10] == target_date]
    all_lectures = courses_db._get_all_lectures_raw(uid)
    today_planned_lectures = [
        l for l in all_lectures
        if (l.get("planned_date") or "")[:10] == target_date
    ]
    # Merge without duplicates by lecture_id
    seen_lec_ids = {s.get("lecture_id") for s in today_sched_lectures if s.get("lecture_id")}
    scheduled_lectures = list(today_sched_lectures)
    for l in today_planned_lectures:
        if l.get("id") not in seen_lec_ids:
            scheduled_lectures.append({
                "id": l.get("id"),
                "lecture_id": l.get("id"),
                "course_id": l.get("course_id"),
                "title": l.get("title"),
                "scheduled_date": l.get("planned_date"),
                "start_time": l.get("scheduled_start_time") or "",
                "duration_minutes": l.get("total_duration_minutes") or 75,
                "completed": 1 if l.get("status") == "Completed" else 0,
                "source": "course_lecture",
            })

    study_plans = [
        p for p in study_planner_db.get_study_plans(user_id=uid)
        if (p.get("planned_date") or "")[:10] == target_date
    ]
    revs_grouped = study_planner_db.get_revisions_grouped(user_id=uid)
    due_revisions = (revs_grouped.get("overdue") or []) + (revs_grouped.get("today") or [])

    prac_exams = practicals_db.get_practical_exams(user_id=uid)
    prac_exps = practicals_db.get_experiments(user_id=uid)
    pending_practicals = [e for e in prac_exps if e.get("status") != "Completed"][:5]

    # Actual focus / study time today
    study_today = study_service.get_study_today_stats()
    actual_study_minutes = int(study_today.get("total_minutes") or 0)
    focus_sessions_today = int(study_today.get("sessions_count") or 0)

    # Exams & notifications for Reminders
    exams = [e for e in exam_db.get_subjects() if (e.get("days_left") or 0) >= 0]
    exams.sort(key=lambda e: e.get("days_left") if e.get("days_left") is not None else 999)
    upcoming_deadlines = [
        {
            "type": "exam",
            "title": f"{e['subject_name']} Exam",
            "date": e.get("exam_date"),
            "days_left": e.get("days_left"),
            "href": "exams.html",
        }
        for e in exams[:4]
    ]
    for pe in prac_exams[:3]:
        upcoming_deadlines.append({
            "type": "practical",
            "title": f"{pe.get('subject_name')} Practical",
            "date": pe.get("exam_date"),
            "days_left": None,
            "href": "practicals.html",
        })

    notifications = daily_review_db.generate_and_list_notifications(user_id=uid)
    unread_notifs = [n for n in notifications if not n.get("is_read")][:6]

    # Combined task + learning planned/completed counts
    combined_tasks = list(today_tasks)
    completed_tasks = sum(1 for t in combined_tasks if t.get("completed"))
    remaining_tasks = len(combined_tasks) - completed_tasks

    planned_mins_tasks = int(daily_focus.get("estimated_minutes") or 0) + (remaining_tasks * 30 if not daily_focus.get("total_planned") else 0)
    planned_mins_learning = sum(int(l.get("duration_minutes") or 60) for l in scheduled_lectures) + sum(int(p.get("target_minutes") or 45) for p in study_plans)
    total_planned_minutes = planned_mins_tasks + planned_mins_learning

    total_activities = len(combined_tasks) + len(scheduled_lectures) + len(study_plans) + len(due_revisions)
    completed_activities = (
        completed_tasks
        + sum(1 for l in scheduled_lectures if l.get("completed"))
        + sum(1 for p in study_plans if p.get("completed"))
    )
    completion_pct = round((completed_activities / total_activities) * 100.0, 1) if total_activities > 0 else 0.0
    score_data = study_service.get_combined_productivity_score()
    daily_score = round(
        0.5 * completion_pct + 0.5 * float(score_data.get("productivity_score") or completion_pct),
        1
    )

    # Next Best Action (strictly derived from real database records)
    next_best_action: Dict[str, Any]
    if overdue_tasks:
        top_ot = sorted(overdue_tasks, key=lambda x: {"urgent": 0, "high": 1, "medium": 2, "low": 3}.get((x.get("priority") or "").lower(), 4))[0]
        next_best_action = {
            "title": f"Clear overdue task: {top_ot.get('title')}",
            "reason": f"Due {top_ot.get('task_date')} • Priority {top_ot.get('priority', 'Medium')}",
            "source": "Tasks",
            "action_label": "Open Tasks",
            "action_url": "tasks.html",
        }
    elif exams and (exams[0].get("days_left") or 99) <= 5:
        ex = exams[0]
        next_best_action = {
            "title": f"Prepare for {ex['subject_name']} ({ex.get('days_left')}d left)",
            "reason": f"Exam on {ex.get('exam_date')} • Readiness {ex.get('readiness_pct', 0)}%",
            "source": "Semester Exams",
            "action_label": "Study Subject",
            "action_url": "exams.html",
        }
    elif due_revisions:
        rev = due_revisions[0]
        next_best_action = {
            "title": f"Complete revision: {rev.get('subject_name')} — {rev.get('chapter_title')}",
            "reason": f"{rev.get('label', 'Revision')} due {rev.get('due_date')}",
            "source": "Study Planner",
            "action_label": "Open Revisions",
            "action_url": "study.html#study-planner-hub",
        }
    elif any(not l.get("completed") for l in scheduled_lectures):
        lec = next(l for l in scheduled_lectures if not l.get("completed"))
        next_best_action = {
            "title": f"Watch scheduled lecture: {lec.get('title')}",
            "reason": f"Scheduled today ({lec.get('duration_minutes', 75)}m)",
            "source": "My Courses",
            "action_label": "Resume Course",
            "action_url": "courses.html",
        }
    elif any(not t.get("completed") for t in combined_tasks):
        tsk = next(t for t in combined_tasks if not t.get("completed"))
        next_best_action = {
            "title": f"Complete task: {tsk.get('title')}",
            "reason": f"Scheduled today • Priority {tsk.get('priority', 'Medium')}",
            "source": "Today's Tasks",
            "action_label": "Start Focus",
            "action_url": "study.html",
        }
    elif course_dash.get("continue_lecture"):
        cl = course_dash["continue_lecture"]
        next_best_action = {
            "title": f"Continue {cl.get('course_name')}: {cl.get('title')}",
            "reason": f"Lecture #{cl.get('lecture_number')} • Resume learning",
            "source": "My Courses",
            "action_label": "Continue Lecture",
            "action_url": "courses.html",
        }
    else:
        next_best_action = {
            "title": "All scheduled activities are clear",
            "reason": "Use Quick Add or Smart Plan to schedule your next priority, or log a focus session.",
            "source": "AIRA OS",
            "action_label": "Start Focus Mode",
            "action_url": "study.html",
        }

    return {
        "date": target_date,
        "overview": {
            "greeting": f"Good {tod}, {user_name}",
            "date_formatted": now_dt.strftime("%A, %d %B %Y"),
            "daily_score": daily_score,
            "completed_tasks": completed_tasks,
            "remaining_tasks": remaining_tasks,
            "overdue_count": len(overdue_tasks),
            "total_planned_minutes": total_planned_minutes,
            "actual_study_minutes": actual_study_minutes,
            "focus_sessions_count": focus_sessions_today,
        },
        "tasks": combined_tasks + [dict(t, is_overdue=True) for t in overdue_tasks[:6]],
        "plan_tasks": daily_focus.get("tasks") or [],
        "learning": {
            "scheduled_lectures": scheduled_lectures,
            "continue_lecture": course_dash.get("continue_lecture"),
            "study_plans": study_plans,
            "due_revisions": due_revisions[:8],
            "pending_practicals": pending_practicals,
        },
        "reminders": {
            "upcoming_deadlines": upcoming_deadlines,
            "pending_revisions_count": len(due_revisions),
            "unread_notifications": unread_notifs,
        },
        "progress": {
            "total_activities": total_activities,
            "completed_activities": completed_activities,
            "completion_pct": completion_pct,
            "actual_focus_minutes": actual_study_minutes,
        },
        "next_best_action": next_best_action,
    }


# ==============================================================================
# 2. GLOBAL SEARCH ACROSS ALL AUTHENTICATED ENTITIES
# ==============================================================================

@router.get("/api/search")
def global_search(q: str = Query("", max_length=200), category: str = Query("all")):
    uid = get_effective_user_id()
    query = (q or "").strip().lower()
    cat = (category or "all").strip().lower()
    results: List[Dict[str, Any]] = []

    def match(text: str) -> bool:
        return (not query) or (query in (text or "").lower())

    if cat in ("all", "task", "tasks"):
        for t in db.get_tasks():
            if match(f"{t.get('title','')} {t.get('category','')} {t.get('notes','')}"):
                results.append({
                    "category": "Tasks",
                    "type": "task",
                    "title": t.get("title"),
                    "subtitle": f"{t.get('task_date') or 'No date'} • {t.get('priority', 'Medium')} • {t.get('category', 'Personal')}",
                    "href": "tasks.html",
                    "completed": bool(t.get("completed")),
                })

    if cat in ("all", "course", "courses"):
        for c in courses_db.get_courses(user_id=uid):
            if match(f"{c.get('name','')} {c.get('platform','')} {c.get('instructor','')}"):
                results.append({
                    "category": "Courses",
                    "type": "course",
                    "title": c.get("name"),
                    "subtitle": f"{c.get('platform', 'Course')} • {c.get('completed_lectures', 0)}/{c.get('total_lectures', 0)} lectures",
                    "href": "courses.html",
                })

    if cat in ("all", "lecture", "lectures"):
        for l in courses_db._get_all_lectures_raw(uid):
            if match(f"{l.get('title','')} {l.get('notes','')} {l.get('course_name','')}"):
                results.append({
                    "category": "Lectures",
                    "type": "lecture",
                    "title": f"#{l.get('lecture_number', '')} {l.get('title')}",
                    "subtitle": f"{l.get('course_name', 'Course')} • {l.get('status', 'Pending')}",
                    "href": "courses.html",
                })

    if cat in ("all", "note", "notes"):
        for n in productivity_db.get_notes():
            if match(f"{n.get('title','')} {n.get('content','')} {n.get('category','')}"):
                results.append({
                    "category": "Notes",
                    "type": "note",
                    "title": n.get("title"),
                    "subtitle": n.get("category") or "General",
                    "href": "notes.html",
                })

    if cat in ("all", "exam", "exams"):
        for ex in exam_db.get_subjects():
            if match(f"{ex.get('subject_name','')} {ex.get('subject_code','')}"):
                results.append({
                    "category": "Exams",
                    "type": "exam",
                    "title": ex.get("subject_name"),
                    "subtitle": f"Exam: {ex.get('exam_date')} ({ex.get('days_left')}d left) • {ex.get('readiness_pct', 0)}% ready",
                    "href": "exams.html",
                })

    if cat in ("all", "subject", "subjects"):
        for sub in db.get_subjects():
            if match(f"{sub.get('name','')} {sub.get('description','')}"):
                results.append({
                    "category": "Subjects",
                    "type": "subject",
                    "title": sub.get("name"),
                    "subtitle": f"Target {sub.get('target_weekly_hours', 6)}h/week",
                    "href": "study.html",
                })

    if cat in ("all", "goal", "goals"):
        for g in productivity_db.get_goals():
            if match(f"{g.get('title','')} {g.get('category','')} {g.get('timeframe','')}"):
                results.append({
                    "category": "Goals",
                    "type": "goal",
                    "title": g.get("title"),
                    "subtitle": f"{g.get('timeframe', 'Weekly')} • {g.get('current_value', 0)}/{g.get('target_value', 100)} {g.get('unit', '%')}",
                    "href": "goals.html",
                })

    return {"query": q, "category": category, "count": len(results), "results": results[:35]}


# ==============================================================================
# 3. QUICK CAPTURE (UNIFIED CREATE ACROSS MODULES)
# ==============================================================================

class QuickCaptureIn(BaseModel):
    type: str = Field(..., description="task | reminder | note | course | lecture | study_session | goal")
    title: str
    description: Optional[str] = ""
    date: Optional[str] = None
    time: Optional[str] = ""
    priority: Optional[str] = "Medium"
    category: Optional[str] = "Personal"
    url: Optional[str] = ""
    course_id: Optional[str] = None
    subject_id: Optional[str] = None
    duration_minutes: int = Field(default=30, ge=5, le=600)
    target_value: float = Field(default=100.0, ge=1.0)
    unit: Optional[str] = "%"
    timeframe: Optional[str] = "Weekly"


@router.post("/api/capture", status_code=201)
def quick_capture(payload: QuickCaptureIn):
    uid = get_effective_user_id()
    title = (payload.title or "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="Title is required")

    kind = payload.type.strip().lower()
    _, _, today_iso, _ = _user_now_and_today(uid)
    target_date = (payload.date or today_iso)[:10]

    if kind == "task":
        created = db.create_task({
            "user_id": uid,
            "title": title,
            "description": (payload.description or "").strip(),
            "task_date": target_date,
            "due_date": target_date,
            "start_time": payload.time or None,
            "priority": payload.priority or "Medium",
            "category": payload.category or "Personal",
        })
        return {"success": True, "type": "task", "item": created}

    if kind == "reminder":
        notif_key = f"custom_reminder_{uuid.uuid4().hex[:10]}"
        daily_review_db._ensure_notif_by_key(
            uid,
            notif_key=notif_key,
            kind="reminder",
            title=f"Reminder: {title}",
            message=(payload.description or f"Scheduled for {target_date} {payload.time or ''}").strip(),
            action_url="my-day.html",
            scheduled_for=f"{target_date} {payload.time or '09:00'}".strip(),
        )
        return {"success": True, "type": "reminder", "item": {"title": title, "scheduled_for": target_date}}

    if kind == "note":
        created = productivity_db.create_note({
            "title": title,
            "content": (payload.description or "").strip(),
            "category": payload.category or "General",
        })
        return {"success": True, "type": "note", "item": created}

    if kind == "course":
        try:
            created = courses_db.create_course({
                "name": title,
                "platform": payload.category or "YouTube",
                "course_url": payload.url or "",
                "description": (payload.description or "").strip(),
                "priority": payload.priority or "High",
                "target_date": payload.date or None,
            }, user_id=uid)
            return {"success": True, "type": "course", "item": created}
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

    if kind == "lecture":
        cid = payload.course_id
        if not cid:
            existing_courses = courses_db.get_courses(user_id=uid)
            if not existing_courses:
                raise HTTPException(status_code=400, detail="Create a course first before adding a lecture")
            cid = existing_courses[0]["id"]
        try:
            created = courses_db.create_lecture(cid, {
                "title": title,
                "video_url": payload.url or "",
                "planned_date": target_date,
                "scheduled_start_time": payload.time or "",
                "total_duration_minutes": payload.duration_minutes,
                "notes": (payload.description or "").strip(),
            }, user_id=uid)
            return {"success": True, "type": "lecture", "item": created}
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))

    if kind == "study_session":
        created = db.create_study_session({
            "subject_id": payload.subject_id or None,
            "duration_minutes": payload.duration_minutes,
            "session_type": "custom",
            "notes": f"{title}" + (f" — {payload.description}" if payload.description else ""),
            "completed": True,
        })
        return {"success": True, "type": "study_session", "item": created}

    if kind == "goal":
        created = productivity_db.create_goal({
            "title": title,
            "timeframe": payload.timeframe or "Weekly",
            "category": payload.category or "Personal",
            "target_value": payload.target_value,
            "current_value": 0,
            "unit": payload.unit or "%",
            "deadline": payload.date or None,
        })
        return {"success": True, "type": "goal", "item": created}

    raise HTTPException(status_code=400, detail=f"Unsupported capture type: {payload.type}")


# ==============================================================================
# 4. SMART DAILY PLANNER — PROPOSAL, CONFLICT DETECTION & EXPLICIT APPROVAL
# ==============================================================================

class SmartPlanProposeIn(BaseModel):
    plan_date: Optional[str] = None
    available_hours: float = Field(default=6.0, ge=0.5, le=16.0)


class SmartPlanApproveItem(BaseModel):
    source_task_id: Optional[str] = None
    title: str
    category: Optional[str] = "Personal"
    priority: Optional[str] = "Medium"
    estimated_minutes: int = Field(default=30, ge=5, le=480)
    start_time: Optional[str] = ""
    deadline: Optional[str] = ""


class SmartPlanApproveIn(BaseModel):
    plan_date: str
    overwrite_existing: bool = False
    items: List[SmartPlanApproveItem]


@router.post("/api/daily/smart-plan/propose")
def propose_smart_daily_plan(payload: SmartPlanProposeIn):
    uid = get_effective_user_id()
    _, _, today_iso, cfg = _user_now_and_today(uid)
    target_date = (payload.plan_date or today_iso)[:10]
    avail_minutes = int(round(payload.available_hours * 60))

    existing_plan_tasks = daily_review_db.get_plan_tasks_for_date(target_date, user_id=uid)
    existing_titles_norm = {(t.get("title") or "").strip().lower() for t in existing_plan_tasks}
    occupied_blocks: List[tuple[int, int, str]] = []
    existing_minutes = 0
    for t in existing_plan_tasks:
        dur = int(t.get("estimated_minutes") or 30)
        existing_minutes += dur
        st = _parse_hhmm(t.get("start_time") or "")
        if st is not None:
            occupied_blocks.append((st, st + dur, t.get("title") or "Existing item"))

    # Also respect scheduled course lectures as occupied time blocks
    for sc in courses_db.get_course_schedule(user_id=uid):
        if (sc.get("scheduled_date") or "")[:10] == target_date and not sc.get("completed"):
            dur = int(sc.get("duration_minutes") or 60)
            st = _parse_hhmm(sc.get("start_time") or "")
            if st is not None:
                occupied_blocks.append((st, st + dur, sc.get("title") or "Scheduled Lecture"))

    def find_free_slot(duration: int, preferred_start: int = 9 * 60) -> tuple[str, Optional[str]]:
        cursor = preferred_start
        conflict_note = None
        while cursor + duration <= 22 * 60 + 30:
            overlaps = [b for b in occupied_blocks if not (cursor + duration <= b[0] or cursor >= b[1])]
            if not overlaps:
                occupied_blocks.append((cursor, cursor + duration, "Proposed"))
                return _fmt_hhmm(cursor), conflict_note
            conflict_note = f"Shifted past '{overlaps[0][2]}' ({_fmt_hhmm(overlaps[0][0])}-{_fmt_hhmm(overlaps[0][1])})"
            cursor = overlaps[0][1] + 15
        return "", "Schedule is full between 09:00 and 22:30"

    candidates: List[Dict[str, Any]] = []
    all_tasks = db.get_tasks()
    for t in all_tasks:
        if t.get("completed"):
            continue
        tdate = (t.get("task_date") or "")[:10]
        if tdate and tdate <= target_date:
            prio_score = {"urgent": 100, "high": 75, "medium": 50, "low": 25}.get((t.get("priority") or "").lower(), 40)
            if tdate < target_date:
                prio_score += 20
            candidates.append({
                "score": prio_score,
                "source_task_id": t.get("id"),
                "title": t.get("title"),
                "category": t.get("category") or "Personal",
                "priority": t.get("priority") or "Medium",
                "estimated_minutes": 45 if prio_score >= 75 else 30,
                "preferred_start": _parse_hhmm(t.get("start_time") or "") or 9 * 60,
                "deadline": tdate,
                "reason": "Overdue pending task" if tdate < target_date else "Due today",
            })

    revs = study_planner_db.get_revisions_grouped(user_id=uid)
    for r in (revs.get("overdue") or [])[:2] + (revs.get("today") or [])[:2]:
        candidates.append({
            "score": 85,
            "source_task_id": None,
            "title": f"Revise: {r.get('subject_name')} — {r.get('chapter_title')}",
            "category": "Exam",
            "priority": "High",
            "estimated_minutes": 40,
            "preferred_start": 11 * 60,
            "deadline": r.get("due_date") or target_date,
            "reason": f"{r.get('label', 'Revision')} due {r.get('due_date')}",
        })

    for ex in exam_db.get_subjects():
        dl = ex.get("days_left")
        if dl is not None and 0 <= dl <= 10:
            candidates.append({
                "score": 95 - dl * 4,
                "source_task_id": None,
                "title": f"Exam Prep: {ex.get('subject_name')}",
                "category": "Exam",
                "priority": "Urgent" if dl <= 3 else "High",
                "estimated_minutes": 60,
                "preferred_start": 16 * 60,
                "deadline": ex.get("exam_date") or "",
                "reason": f"Exam in {dl} days ({ex.get('readiness_pct', 0)}% ready)",
            })

    next_lecs = [l for l in courses_db._get_all_lectures_raw(uid) if l.get("status") != "Completed"]
    if next_lecs:
        nl = next_lecs[0]
        candidates.append({
            "score": 70,
            "source_task_id": None,
            "title": f"Course Lecture #{nl.get('lecture_number')}: {nl.get('title')}",
            "category": "Web Development",
            "priority": "High",
            "estimated_minutes": min(90, int(nl.get("total_duration_minutes") or 60)),
            "preferred_start": 19 * 60,
            "deadline": nl.get("planned_date") or target_date,
            "reason": f"Next pending lecture in {nl.get('course_name', 'Course')}",
        })

    candidates.sort(key=lambda c: c["score"], reverse=True)

    proposed: List[Dict[str, Any]] = []
    conflicts: List[str] = []
    proposed_minutes = 0
    seen_titles = set(existing_titles_norm)

    for cand in candidates:
        norm = (cand["title"] or "").strip().lower()
        if norm in seen_titles:
            continue
        dur = cand["estimated_minutes"]
        if existing_minutes + proposed_minutes + dur > avail_minutes:
            conflicts.append(
                f"Skipped '{cand['title']}' ({dur}m): exceeds your {payload.available_hours}h available budget. Try tomorrow or increase available hours."
            )
            continue
        slot, c_note = find_free_slot(dur, cand["preferred_start"])
        if not slot:
            conflicts.append(f"'{cand['title']}': {c_note}. Suggested alternative: move to tomorrow.")
            continue
        if c_note:
            conflicts.append(f"'{cand['title']}' adjusted to {slot}: {c_note}.")
        seen_titles.add(norm)
        proposed_minutes += dur
        proposed.append({
            "source_task_id": cand["source_task_id"],
            "title": cand["title"],
            "category": cand["category"],
            "priority": cand["priority"],
            "estimated_minutes": dur,
            "start_time": slot,
            "deadline": cand["deadline"],
            "reason": cand["reason"],
        })

    remaining_free = max(0, avail_minutes - existing_minutes - proposed_minutes)
    return {
        "plan_date": target_date,
        "available_minutes": avail_minutes,
        "existing_planned_minutes": existing_minutes,
        "existing_count": len(existing_plan_tasks),
        "proposed_minutes": proposed_minutes,
        "remaining_free_minutes": remaining_free,
        "proposed_items": proposed,
        "conflicts": conflicts,
        "requires_approval": True,
    }


@router.post("/api/daily/smart-plan/approve", status_code=201)
def approve_smart_daily_plan(payload: SmartPlanApproveIn):
    uid = get_effective_user_id()
    if not payload.items:
        raise HTTPException(status_code=400, detail="Select at least one item to approve")

    existing = daily_review_db.get_plan_tasks_for_date(payload.plan_date, user_id=uid)
    if existing and payload.overwrite_existing is False:
        # Merge without duplicates and never silently wipe existing items!
        existing_norm = {(t.get("title") or "").strip().lower() for t in existing}
        merged_tasks = [
            {
                "source_task_id": t.get("source_task_id"),
                "title": t.get("title"),
                "category": t.get("category") or "Personal",
                "priority": t.get("priority") or "Medium",
                "estimated_minutes": int(t.get("estimated_minutes") or 30),
                "start_time": t.get("start_time") or "",
                "deadline": t.get("deadline") or "",
                "status": t.get("status") or "Pending",
            }
            for t in existing
        ]
        added = 0
        for it in payload.items:
            if (it.title or "").strip().lower() not in existing_norm:
                existing_norm.add((it.title or "").strip().lower())
                merged_tasks.append({
                    "source_task_id": it.source_task_id,
                    "title": it.title.strip(),
                    "category": it.category or "Personal",
                    "priority": it.priority or "Medium",
                    "estimated_minutes": it.estimated_minutes,
                    "start_time": it.start_time or "",
                    "deadline": it.deadline or "",
                    "status": "Pending",
                })
                added += 1
        saved = daily_review_db.set_daily_plan(payload.plan_date, merged_tasks, user_id=uid)
        return {"success": True, "added_count": added, "preserved_existing": len(existing), "plan": saved}

    saved = daily_review_db.set_daily_plan(
        payload.plan_date,
        [{**it.model_dump(), "status": "Pending"} for it in payload.items],
        user_id=uid,
    )
    return {"success": True, "added_count": len(payload.items), "preserved_existing": 0, "plan": saved}


# ==============================================================================
# 5. WEEKLY PRODUCTIVITY REVIEW
# ==============================================================================

def _init_weekly_review_table():
    conn = db.get_connection()
    conn.execute("""
    CREATE TABLE IF NOT EXISTS weekly_reviews (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        week_start TEXT NOT NULL,
        week_end TEXT NOT NULL,
        tasks_completed INTEGER NOT NULL DEFAULT 0,
        tasks_missed INTEGER NOT NULL DEFAULT 0,
        study_hours REAL NOT NULL DEFAULT 0.0,
        lectures_completed INTEGER NOT NULL DEFAULT 0,
        focus_sessions INTEGER NOT NULL DEFAULT 0,
        habit_consistency_pct REAL NOT NULL DEFAULT 0.0,
        goals_achieved INTEGER NOT NULL DEFAULT 0,
        wins TEXT DEFAULT '',
        improvements TEXT DEFAULT '',
        next_week_focus TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE(user_id, week_start)
    )
    """)
    conn.commit()
    conn.close()


def _parse_week_bounds(week_str: Optional[str], ref_today: date):
    if week_str and "-W" in week_str:
        try:
            year_s, wk_s = week_str.split("-W", 1)
            start_d = date.fromisocalendar(int(year_s), int(wk_s), 1)
            return start_d, start_d + timedelta(days=6)
        except Exception:
            pass
    if week_str and len(week_str) == 10:
        try:
            d = date.fromisoformat(week_str)
            start_d = d - timedelta(days=d.weekday())
            return start_d, start_d + timedelta(days=6)
        except Exception:
            pass
    start_d = ref_today - timedelta(days=ref_today.weekday())
    return start_d, start_d + timedelta(days=6)


class WeeklyReviewSaveIn(BaseModel):
    week_start: str
    week_end: str
    wins: Optional[str] = ""
    improvements: Optional[str] = ""
    next_week_focus: Optional[str] = ""


def _compute_weekly_report(uid: str, start_d: date, end_d: date) -> Dict[str, Any]:
    s_iso, e_iso = start_d.isoformat(), end_d.isoformat()
    prev_s, prev_e = (start_d - timedelta(days=7)).isoformat(), (start_d - timedelta(days=1)).isoformat()

    all_tasks = db.get_tasks()
    sessions = db.get_study_sessions(limit=400)
    all_lectures = courses_db._get_all_lectures_raw(uid)
    habits = productivity_db.get_habits()
    goals = productivity_db.get_goals()
    exams = exam_db.get_subjects()

    # Current week vs previous week tasks
    wk_tasks_done = 0
    wk_tasks_missed = 0
    prev_tasks_done = 0
    daily_map: Dict[str, Dict[str, Any]] = {
        (start_d + timedelta(days=i)).isoformat(): {
            "date": (start_d + timedelta(days=i)).isoformat(),
            "label": (start_d + timedelta(days=i)).strftime("%a"),
            "tasks_completed": 0,
            "study_minutes": 0,
            "lectures_completed": 0,
            "score": 0.0,
        }
        for i in range(7)
    }

    for t in all_tasks:
        td = (t.get("task_date") or "")[:10]
        comp_d = (t.get("completed_at") or td)[:10] if t.get("completed") else ""
        if t.get("completed") and comp_d and s_iso <= comp_d <= e_iso:
            wk_tasks_done += 1
            if comp_d in daily_map:
                daily_map[comp_d]["tasks_completed"] += 1
        elif not t.get("completed") and td and s_iso <= td <= e_iso and td <= date.today().isoformat():
            wk_tasks_missed += 1
        if t.get("completed") and comp_d and prev_s <= comp_d <= prev_e:
            prev_tasks_done += 1

    # Focus sessions & study hours
    wk_study_mins = 0
    wk_sessions = 0
    prev_study_mins = 0
    for sess in sessions:
        sd = (sess.get("start_time") or sess.get("created_at") or "")[:10]
        mins = int(sess.get("duration_minutes") or 0)
        if s_iso <= sd <= e_iso:
            wk_study_mins += mins
            wk_sessions += 1
            if sd in daily_map:
                daily_map[sd]["study_minutes"] += mins
        elif prev_s <= sd <= prev_e:
            prev_study_mins += mins

    # Completed course lectures
    wk_lecs = 0
    prev_lecs = 0
    for l in all_lectures:
        if l.get("status") == "Completed":
            cd = (l.get("completed_at") or l.get("updated_at") or l.get("planned_date") or "")[:10]
            if s_iso <= cd <= e_iso:
                wk_lecs += 1
                if cd in daily_map:
                    daily_map[cd]["lectures_completed"] += 1
            elif prev_s <= cd <= prev_e:
                prev_lecs += 1

    # Habits consistency across active habits in selected week
    habit_rates = []
    for h in habits:
        done_in_wk = sum(1 for w in (h.get("week_status") or []) if w.get("done") and s_iso <= (w.get("date") or "") <= e_iso)
        if not (h.get("week_status") or []):
            habit_rates.append(float(h.get("completion_rate") or 0))
        else:
            target = max(int(h.get("target_per_week") or 7), 1)
            habit_rates.append(min(100.0, (done_in_wk / target) * 100.0))
    habit_pct = round(sum(habit_rates) / len(habit_rates), 1) if habit_rates else 0.0

    goals_achieved = sum(1 for g in goals if g.get("completed"))

    for d_row in daily_map.values():
        d_row["score"] = round(
            d_row["tasks_completed"] * 15 + (d_row["study_minutes"] / 15.0) * 5 + d_row["lectures_completed"] * 20,
            1,
        )

    days_list = list(daily_map.values())
    best_day = max(days_list, key=lambda x: x["score"]) if days_list else None
    if best_day and best_day["score"] == 0:
        best_day = None

    # Improvement areas & suggestions grounded in real metrics
    improvements: List[str] = []
    suggestions: List[str] = []
    if wk_tasks_missed > 0:
        improvements.append(f"{wk_tasks_missed} planned/due tasks remained unfinished this week.")
        suggestions.append("Use My Day Smart Planner each morning to limit daily plans to realistic hours.")
    if wk_study_mins < 180:
        improvements.append(f"Total focus study time was {round(wk_study_mins / 60, 1)}h this week.")
        suggestions.append("Schedule at least two 50-minute Focus Mode blocks next week.")
    if habit_pct < 65 and habits:
        improvements.append(f"Habit consistency averaged {habit_pct}% across {len(habits)} active habits.")
        suggestions.append("Keep core habits small and check them off daily in Habit Tracker.")
    if not improvements:
        improvements.append("Strong execution across tasks, study hours, and habits this week.")
        suggestions.append("Maintain momentum and advance upcoming exam/course milestones.")

    upcoming_priorities = []
    for ex in sorted([e for e in exams if (e.get("days_left") or 99) >= 0], key=lambda e: e.get("days_left", 999))[:3]:
        upcoming_priorities.append({
            "type": "Exam",
            "title": f"{ex['subject_name']} ({ex.get('days_left')}d left)",
            "meta": f"{ex.get('exam_date')} • {ex.get('readiness_pct', 0)}% ready",
            "href": "exams.html",
        })
    for t in [x for x in all_tasks if not x.get("completed")][:4]:
        upcoming_priorities.append({
            "type": t.get("priority", "Medium"),
            "title": t.get("title"),
            "meta": f"Due {t.get('task_date') or 'Soon'}",
            "href": "tasks.html",
        })

    return {
        "week_start": s_iso,
        "week_end": e_iso,
        "tasks_completed": wk_tasks_done,
        "tasks_missed": wk_tasks_missed,
        "study_hours": round(wk_study_mins / 60.0, 2),
        "focus_sessions": wk_sessions,
        "lectures_completed": wk_lecs,
        "habit_consistency_pct": habit_pct,
        "goals_achieved": goals_achieved,
        "comparison": {
            "tasks_delta": wk_tasks_done - prev_tasks_done,
            "study_hours_delta": round((wk_study_mins - prev_study_mins) / 60.0, 2),
            "lectures_delta": wk_lecs - prev_lecs,
        },
        "best_productive_day": best_day,
        "daily_breakdown": days_list,
        "areas_needing_improvement": improvements,
        "suggestions_next_week": suggestions,
        "upcoming_priorities": upcoming_priorities[:6],
    }


@router.get("/api/daily/weekly-review")
def get_weekly_review(week: Optional[str] = Query(None)):
    uid = get_effective_user_id()
    _, today_d, _, _ = _user_now_and_today(uid)
    start_d, end_d = _parse_week_bounds(week, today_d)
    report = _compute_weekly_report(uid, start_d, end_d)

    saved_list: List[Dict[str, Any]] = []
    if daily_review_db._sb_ready("weekly_reviews"):
        try:
            saved_list = (
                daily_review_db.get_supabase_client()
                .table("weekly_reviews")
                .select("*")
                .eq("user_id", uid)
                .order("week_start", desc=True)
                .limit(12)
                .execute()
                .data or []
            )
        except Exception:
            saved_list = []
    if not saved_list:
        _init_weekly_review_table()
        conn = db.get_connection()
        rows = conn.execute(
            "SELECT * FROM weekly_reviews WHERE user_id = ? ORDER BY week_start DESC LIMIT 12",
            (uid,),
        ).fetchall()
        conn.close()
        saved_list = [dict(r) for r in rows]

    current_saved = next((r for r in saved_list if r.get("week_start") == report["week_start"]), None)
    return {**report, "current_saved": current_saved, "saved_reports": saved_list}


@router.post("/api/daily/weekly-review", status_code=201)
def save_weekly_review(payload: WeeklyReviewSaveIn):
    uid = get_effective_user_id()
    start_d = date.fromisoformat(payload.week_start[:10])
    end_d = date.fromisoformat(payload.week_end[:10])
    report = _compute_weekly_report(uid, start_d, end_d)
    now_iso = datetime.utcnow().isoformat()
    row = {
        "id": str(uuid.uuid4()),
        "user_id": uid,
        "week_start": report["week_start"],
        "week_end": report["week_end"],
        "tasks_completed": report["tasks_completed"],
        "tasks_missed": report["tasks_missed"],
        "study_hours": report["study_hours"],
        "lectures_completed": report["lectures_completed"],
        "focus_sessions": report["focus_sessions"],
        "habit_consistency_pct": report["habit_consistency_pct"],
        "goals_achieved": report["goals_achieved"],
        "wins": (payload.wins or "").strip(),
        "improvements": (payload.improvements or "").strip(),
        "next_week_focus": (payload.next_week_focus or "").strip(),
        "created_at": now_iso,
        "updated_at": now_iso,
    }

    if daily_review_db._sb_ready("weekly_reviews"):
        try:
            sb = daily_review_db.get_supabase_client()
            res = sb.table("weekly_reviews").upsert(row, on_conflict="user_id,week_start").execute()
            if res.data:
                return {"success": True, "review": res.data[0]}
        except Exception:
            pass

    _init_weekly_review_table()
    conn = db.get_connection()
    conn.execute("""
    INSERT INTO weekly_reviews (
        id, user_id, week_start, week_end, tasks_completed, tasks_missed,
        study_hours, lectures_completed, focus_sessions, habit_consistency_pct,
        goals_achieved, wins, improvements, next_week_focus, created_at, updated_at
    ) VALUES (
        :id, :user_id, :week_start, :week_end, :tasks_completed, :tasks_missed,
        :study_hours, :lectures_completed, :focus_sessions, :habit_consistency_pct,
        :goals_achieved, :wins, :improvements, :next_week_focus, :created_at, :updated_at
    )
    ON CONFLICT(user_id, week_start) DO UPDATE SET
        tasks_completed=excluded.tasks_completed,
        tasks_missed=excluded.tasks_missed,
        study_hours=excluded.study_hours,
        lectures_completed=excluded.lectures_completed,
        focus_sessions=excluded.focus_sessions,
        habit_consistency_pct=excluded.habit_consistency_pct,
        goals_achieved=excluded.goals_achieved,
        wins=excluded.wins,
        improvements=excluded.improvements,
        next_week_focus=excluded.next_week_focus,
        updated_at=excluded.updated_at
    """, row)
    conn.commit()
    conn.close()
    return {"success": True, "review": row}
