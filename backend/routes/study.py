from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from backend.models.schemas import (
    SubjectCreate, SubjectUpdate, SubjectResponse,
    StudySessionCreate, StudySessionResponse,
    StudyGoalCreate, StudyGoalUpdate, StudyGoalResponse
)
from backend.database import db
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

