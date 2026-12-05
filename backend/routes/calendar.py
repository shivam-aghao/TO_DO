from fastapi import APIRouter, Query
from datetime import date
from backend.services import analytics_service
from backend.database import db, exam_db

router = APIRouter(prefix="/api/calendar", tags=["Calendar"])

@router.get("/month")
def get_calendar_month(
    year: int = Query(default=None),
    month: int = Query(default=None)
):
    today = db.ist_today()
    y = year or today.year
    m = month or today.month
    return analytics_service.get_calendar_month(y, m)

@router.get("/date/{date_str}")
def get_tasks_for_date(date_str: str):
    from backend.database.semester_v_seed import ensure_semester_v_plan
    ensure_semester_v_plan()
    tasks = db.get_tasks(task_date=date_str, sort_by="time")
    exams = [s for s in exam_db.get_subjects() if (s.get("exam_date") or "")[:10] == date_str]
    study_sessions = db.get_study_sessions(date_str=date_str, limit=50)
    from backend.database import study_planner_db, course_tracker_db, practicals_db
    revisions = [r for r in study_planner_db._get_all_revisions_raw() if (r.get("due_date") or "")[:10] == date_str]
    mock_tests = [m for m in study_planner_db.get_mock_tests() if (m.get("test_date") or "")[:10] == date_str]
    study_plans = [p for p in study_planner_db.get_study_plans() if (p.get("planned_date") or "")[:10] == date_str]
    lectures = [l for l in course_tracker_db.get_lectures() if (l.get("planned_date") or "")[:10] == date_str]
    practical_exams = [pe for pe in practicals_db.get_practical_exams() if (pe.get("exam_date") or "")[:10] == date_str]
    return {
        "date": date_str,
        "total": len(tasks),
        "completed": len([t for t in tasks if t.get("completed")]),
        "tasks": tasks,
        "exams": exams,
        "practical_exams": practical_exams,
        "lectures": lectures,
        "study_plans": study_plans,
        "study_sessions": study_sessions,
        "revisions": revisions,
        "mock_tests": mock_tests,
    }

