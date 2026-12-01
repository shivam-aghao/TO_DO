from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from backend.database import course_tracker_db, study_planner_db, exam_db, practicals_db, settings_db
from backend.database.auth_context import get_effective_user_id

router = APIRouter(prefix="/api/course", tags=["course"])


class LectureUpdateIn(BaseModel):
    title: Optional[str] = None
    planned_date: Optional[str] = None
    status: Optional[str] = None
    actual_duration_minutes: Optional[int] = Field(default=None, ge=0, le=600)
    coding_practice_done: Optional[int] = Field(default=None, ge=0, le=1)
    notes: Optional[str] = None


class RescheduleIn(BaseModel):
    daily_target: int = Field(default=7, ge=1, le=15)
    start_date: Optional[str] = None


class TimetableSlotIn(BaseModel):
    id: Optional[str] = None
    start: str
    end: str
    activity: str
    category: Optional[str] = "Study"
    protected: Optional[bool] = False


class TimetableSaveIn(BaseModel):
    slots: List[TimetableSlotIn]


@router.get("/overview")
def get_course_overview():
    return course_tracker_db.get_course_overview()


@router.patch("/lectures/{lecture_id}")
def update_lecture(lecture_id: str, payload: LectureUpdateIn):
    updated = course_tracker_db.update_lecture(lecture_id, payload.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Lecture not found")
    return updated


@router.post("/reschedule")
def reschedule_lectures(payload: RescheduleIn):
    return course_tracker_db.reschedule_incomplete_lectures(
        daily_target=payload.daily_target,
        start_date=payload.start_date,
    )


@router.get("/timetable")
def get_daily_timetable():
    return course_tracker_db.get_daily_timetable()


@router.put("/timetable")
def save_daily_timetable(payload: TimetableSaveIn):
    return course_tracker_db.save_daily_timetable([s.model_dump() for s in payload.slots])


@router.post("/theory-plan/seed")
def seed_theory_plan():
    created = study_planner_db.seed_theory_exam_plan()
    return {"success": True, "created_count": created}


@router.get("/morning-brief")
def get_morning_brief():
    """Returns the unified Daily Study Dashboard / Morning Brief from live Supabase/DB data."""
    uid = get_effective_user_id()
    course = course_tracker_db.get_course_overview(user_id=uid)
    study_planner_db.seed_theory_exam_plan(user_id=uid)
    planner = study_planner_db.get_study_planner_overview()
    exams_ov = exam_db.get_exam_overview()
    practicals = practicals_db.get_practicals_overview(user_id=uid)
    timetable = course_tracker_db.get_daily_timetable(user_id=uid)

    return {
        "today_date": course["today_date"],
        "web_dev": {
            "total_lectures": course["total_lectures"],
            "completed_lectures": course["completed_lectures"],
            "remaining_lectures": course["remaining_lectures"],
            "completion_pct": course["completion_pct"],
            "target_completion_date": course["target_completion_date"],
            "today_target_count": course["today_target_count"],
            "today_completed_count": course["today_completed_count"],
            "today_lectures": course["today_lectures"],
            "overdue_count": course["overdue_count"],
            "on_schedule": course["on_schedule"],
            "required_daily_rate": course["required_daily_rate"],
            "schedule_status_text": course["schedule_status_text"],
            "estimated_remaining_hours_min": course["estimated_remaining_hours_min"],
            "estimated_remaining_hours_max": course["estimated_remaining_hours_max"],
        },
        "today_plans": planner.get("today_plans", []),
        "today_revisions": planner.get("today_revisions", []),
        "overdue_revisions": planner.get("overdue_revisions", []),
        "pending_chapters": planner.get("pending_chapters", 0),
        "overall_preparation_pct": planner.get("overall_preparation_pct", 0),
        "nearest_exam": exams_ov.get("nearest_exam"),
        "upcoming_exams": exams_ov.get("upcoming_exams", []),
        "practicals": {
            "total_experiments": practicals["total_experiments"],
            "completed_experiments": practicals["completed_experiments"],
            "pending_experiments": practicals["pending_experiments"],
            "preparation_pct": practicals["preparation_pct"],
            "exams": practicals["exams"],
        },
        "timetable_warnings": timetable.get("warnings", []),
        "goals": [
            {
                "title": "Complete Web Development Course",
                "progress_pct": course["completion_pct"],
                "detail": f"{course['completed_lectures']}/{course['total_lectures']} lectures • Target 9 Dec 2026",
            },
            {
                "title": "Semester Examination Preparation",
                "progress_pct": exams_ov.get("overall_readiness", 0),
                "detail": f"{exams_ov.get('remaining_exams', 0)} upcoming exams",
            },
            {
                "title": "Practical Examination Preparation",
                "progress_pct": practicals["preparation_pct"],
                "detail": f"{practicals['completed_experiments']}/{practicals['total_experiments']} experiments • 14–19 Dec 2026",
            },
            {
                "title": "Daily Revision",
                "progress_pct": 100.0 if len(planner.get("overdue_revisions", [])) == 0 else max(0.0, 100.0 - len(planner.get("overdue_revisions", [])) * 10),
                "detail": f"{len(planner.get('today_revisions', []))} due today • {len(planner.get('overdue_revisions', []))} overdue",
            },
        ],
    }
