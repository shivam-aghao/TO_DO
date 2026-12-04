from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List
from backend.models.schemas import (
    SubjectCreate, SubjectUpdate, SubjectResponse,
    StudySessionCreate, StudySessionResponse,
    StudyGoalCreate, StudyGoalUpdate, StudyGoalResponse
)
from backend.database import db, study_planner_db, courses_db
from backend.database.auth_context import get_effective_user_id
from backend.services import study_service

router = APIRouter(prefix="/api/study", tags=["Study Mode"])

# --- Study Overview & Metrics ---

@router.get("/today")
def get_study_today():
    return study_service.get_study_today_stats()

@router.get("/weekly")
def get_study_weekly():
    return study_service.get_study_weekly_stats()

@router.get("/monthly")
def get_study_monthly():
    return study_service.get_study_monthly_stats()

@router.get("/analytics")
def get_study_analytics():
    return study_service.get_study_analytics()

@router.get("/heatmap")
def get_study_heatmap(days: int = Query(365)):
    return study_service.get_study_heatmap_matrix(days=days)

@router.get("/streak")
def get_study_streak():
    return study_service.calculate_study_streak()

@router.get("/score")
def get_productivity_score():
    return study_service.get_combined_productivity_score()

# --- Subjects CRUD ---

@router.get("/subjects", response_model=List[SubjectResponse])
def get_subjects():
    return db.get_subjects()

@router.post("/subjects", response_model=SubjectResponse, status_code=201)
def create_subject(sub: SubjectCreate):
    return db.create_subject(sub.model_dump())

@router.put("/subjects/{subject_id}", response_model=SubjectResponse)
def update_subject(subject_id: str, updates: SubjectUpdate):
    data = {k: v for k, v in updates.model_dump().items() if v is not None}
    updated = db.update_subject(subject_id, data)
    if not updated:
        raise HTTPException(status_code=404, detail="Subject not found")
    return updated

@router.delete("/subjects/{subject_id}")
def delete_subject(subject_id: str):
    success = db.delete_subject(subject_id)
    if not success:
        raise HTTPException(status_code=404, detail="Subject not found")
    return {"success": True, "message": "Subject deleted"}

# --- Study Sessions CRUD ---

@router.get("/sessions", response_model=List[StudySessionResponse])
def get_study_sessions(
    subject_id: Optional[str] = Query(None),
    date: Optional[str] = Query(None),
    limit: int = Query(100)
):
    return db.get_study_sessions(subject_id=subject_id, date_str=date, limit=limit)

@router.post("/sessions", response_model=StudySessionResponse, status_code=201)
def create_study_session(session: StudySessionCreate):
    created = db.create_study_session(session.model_dump())
    if session.course_id:
        try:
            uid = get_effective_user_id()
            courses_db._log_history(
                uid,
                session.course_id,
                session.lecture_id,
                "focus_session",
                int(created.get("duration_minutes") or session.duration_minutes),
                "",
                session.notes or "Completed Focus Mode session",
            )
        except Exception:
            pass
    return created

@router.get("/sessions/{session_id}", response_model=StudySessionResponse)
def get_study_session(session_id: str):
    sess = db.get_study_session_by_id(session_id)
    if not sess:
        raise HTTPException(status_code=404, detail="Study session not found")
    return sess

@router.delete("/sessions/{session_id}")
def delete_study_session(session_id: str):
    success = db.delete_study_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Study session not found")
    return {"success": True, "message": "Study session deleted"}

# --- Study Goals CRUD ---

@router.get("/goals", response_model=List[StudyGoalResponse])
def get_study_goals(
    subject_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None)
):
    return db.get_study_goals(subject_id=subject_id, status=status)

@router.post("/goals", response_model=StudyGoalResponse, status_code=201)
def create_study_goal(goal: StudyGoalCreate):
    created = db.create_study_goal(goal.model_dump())
    return created

@router.put("/goals/{goal_id}", response_model=StudyGoalResponse)
def update_study_goal(goal_id: str, updates: StudyGoalUpdate):
    data = {k: v for k, v in updates.model_dump().items() if v is not None}
    updated = db.update_study_goal(goal_id, data)
    if not updated:
        raise HTTPException(status_code=404, detail="Goal not found")
    return updated

@router.delete("/goals/{goal_id}")
def delete_study_goal(goal_id: str):
    success = db.delete_study_goal(goal_id)
    if not success:
        raise HTTPException(status_code=404, detail="Goal not found")
    return {"success": True, "message": "Goal deleted"}


# --- Study Topics, Automatic Revisions, Daily Plans & Mock Tests ---

class TopicCreateIn(BaseModel):
    subject_name: str
    unit_name: Optional[str] = "Unit 1"
    chapter_title: str
    difficulty: Optional[str] = "Medium"
    status: Optional[str] = "Not Started"
    notes: Optional[str] = ""
    important_questions: Optional[str] = ""


class TopicUpdateIn(BaseModel):
    subject_name: Optional[str] = None
    unit_name: Optional[str] = None
    chapter_title: Optional[str] = None
    difficulty: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None
    important_questions: Optional[str] = None


class RevisionRescheduleIn(BaseModel):
    due_date: str


class StudyPlanCreateIn(BaseModel):
    subject_name: str
    unit_name: Optional[str] = ""
    chapter_title: str
    planned_date: Optional[str] = None
    planned_time: Optional[str] = "16:00"
    target_minutes: Optional[int] = 60
    notes: Optional[str] = ""


class MockTestCreateIn(BaseModel):
    subject_name: str
    unit_name: Optional[str] = ""
    test_date: Optional[str] = None
    total_marks: float
    obtained_marks: float
    mistakes: Optional[str] = ""
    weak_topics: Optional[str] = ""
    improvement_notes: Optional[str] = ""


@router.get("/planner/overview")
def get_study_planner_overview():
    return study_planner_db.get_study_planner_overview()


@router.get("/subjects-progress")
def get_subjects_progress():
    return study_planner_db.get_subject_progress_summary()


@router.post("/plans/auto-schedule")
def auto_schedule_plans(daily_hours: float = Query(3.0, ge=0.5, le=16.0)):
    return study_planner_db.auto_schedule_daily_plans(daily_hours=daily_hours)


@router.post("/plans/reset")
def reset_plans():
    cnt = study_planner_db.reset_study_plans()
    return {"success": True, "deleted_count": cnt}


@router.get("/topics")
def list_topics(subject_name: Optional[str] = Query(None)):
    return study_planner_db.get_topics(subject_name=subject_name)


@router.post("/topics", status_code=201)
def create_topic(payload: TopicCreateIn):
    if not payload.chapter_title.strip():
        raise HTTPException(status_code=400, detail="Chapter/Topic title is required")
    return study_planner_db.create_topic(payload.model_dump())


@router.put("/topics/{topic_id}")
def update_topic(topic_id: str, payload: TopicUpdateIn):
    updated = study_planner_db.update_topic(topic_id, payload.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Topic not found")
    return updated


@router.delete("/topics/{topic_id}")
def delete_topic(topic_id: str):
    if not study_planner_db.delete_topic(topic_id):
        raise HTTPException(status_code=404, detail="Topic not found")
    return {"success": True}


@router.get("/revisions")
def list_revisions():
    return study_planner_db.get_revisions_grouped()


@router.patch("/revisions/{rev_id}/complete")
def complete_revision(rev_id: str):
    updated = study_planner_db.complete_revision(rev_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Revision not found")
    return updated


@router.patch("/revisions/{rev_id}/reschedule")
def reschedule_revision(rev_id: str, payload: RevisionRescheduleIn):
    updated = study_planner_db.reschedule_revision(rev_id, payload.due_date)
    if not updated:
        raise HTTPException(status_code=404, detail="Revision not found")
    return updated


class RevisionNotesIn(BaseModel):
    notes: str = ""


@router.patch("/revisions/{rev_id}/notes")
def update_revision_notes(rev_id: str, payload: RevisionNotesIn):
    updated = study_planner_db.update_revision_notes(rev_id, payload.notes)
    if not updated:
        raise HTTPException(status_code=404, detail="Revision not found")
    return updated


class RevisionIntervalsIn(BaseModel):
    intervals: List[int] = [0, 1, 3, 7]


@router.get("/revisions/intervals")
def get_revision_intervals():
    from backend.database import settings_db
    prefs = settings_db.get_preferences() or {}
    return {"intervals": prefs.get("revision_intervals") or [0, 1, 3, 7]}


@router.put("/revisions/intervals")
def save_revision_intervals(payload: RevisionIntervalsIn):
    from backend.database import settings_db
    clean = [max(0, int(x)) for x in payload.intervals[:6]] or [0, 1, 3, 7]
    settings_db.save_preferences({"revision_intervals": clean})
    return {"intervals": clean}


@router.get("/suggestions")
def get_study_suggestions():
    return study_planner_db.get_exam_study_suggestions()


@router.get("/plans")
def list_study_plans(planned_date: Optional[str] = Query(None)):
    return study_planner_db.get_study_plans(planned_date=planned_date)


@router.post("/plans", status_code=201)
def create_study_plan(payload: StudyPlanCreateIn):
    if not payload.chapter_title.strip():
        raise HTTPException(status_code=400, detail="Chapter title is required")
    return study_planner_db.create_study_plan(payload.model_dump())


@router.patch("/plans/{plan_id}/toggle")
def toggle_study_plan(plan_id: str):
    updated = study_planner_db.toggle_study_plan(plan_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Study plan not found")
    return updated


@router.delete("/plans/{plan_id}")
def delete_study_plan(plan_id: str):
    if not study_planner_db.delete_study_plan(plan_id):
        raise HTTPException(status_code=404, detail="Study plan not found")
    return {"success": True}


@router.get("/mock-tests")
def list_mock_tests():
    return study_planner_db.get_mock_tests()


@router.post("/mock-tests", status_code=201)
def create_mock_test(payload: MockTestCreateIn):
    if payload.total_marks <= 0:
        raise HTTPException(status_code=400, detail="Total marks must be positive")
    return study_planner_db.create_mock_test(payload.model_dump())


@router.delete("/mock-tests/{test_id}")
def delete_mock_test(test_id: str):
    if not study_planner_db.delete_mock_test(test_id):
        raise HTTPException(status_code=404, detail="Mock test not found")
    return {"success": True}


class CustomTopicIn(BaseModel):
    chapter_title: str
    difficulty: Optional[str] = "Medium"


class CustomUnitIn(BaseModel):
    unit_name: str
    topics: List[CustomTopicIn] = []


class CustomSubjectSaveIn(BaseModel):
    subject_name: str
    exam_date: Optional[str] = None
    exam_time: Optional[str] = "14:00"
    link_exam_id: Optional[str] = None
    previous_subject_name: Optional[str] = None
    allow_duplicate: bool = False
    update_exam_date: bool = False
    units: List[CustomUnitIn] = []


@router.post("/custom-subject")
def save_custom_subject(payload: CustomSubjectSaveIn):
    from fastapi.responses import JSONResponse
    if not payload.subject_name.strip():
        raise HTTPException(status_code=400, detail="Subject name is required")
    try:
        return study_planner_db.save_custom_subject_syllabus(
            subject_name=payload.subject_name,
            units=[u.model_dump() for u in payload.units],
            exam_date=payload.exam_date,
            exam_time=payload.exam_time or "14:00",
            link_exam_id=payload.link_exam_id,
            previous_subject_name=payload.previous_subject_name,
            allow_duplicate=payload.allow_duplicate,
            update_exam_date=payload.update_exam_date,
        )
    except ValueError as e:
        msg = str(e)
        if msg.startswith("DUPLICATE_LINK|"):
            _, conflict_id, conflict_name = msg.split("|", 2)
            return JSONResponse(
                status_code=409,
                content={
                    "detail": f"'{payload.subject_name}' is already linked to {conflict_name}.",
                    "conflict_exam_id": conflict_id,
                    "conflict_exam_name": conflict_name,
                },
            )
        raise HTTPException(status_code=400, detail=msg)

