from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from backend.database import productivity_db

router = APIRouter(tags=["productivity"])

productivity_db.init_productivity_tables()


class HabitCreate(BaseModel):
    title: str
    category: Optional[str] = "Personal"
    target_per_week: Optional[int] = 7
    icon: Optional[str] = "fa-check-double"
    color: Optional[str] = "#6C63FF"


class HabitToggle(BaseModel):
    log_date: Optional[str] = None


class NoteCreate(BaseModel):
    title: str
    content: Optional[str] = ""
    category: Optional[str] = "General"
    is_pinned: Optional[bool] = False


class NoteUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    category: Optional[str] = None
    is_pinned: Optional[int] = None


class GoalCreate(BaseModel):
    title: str
    timeframe: Optional[str] = "Weekly"
    category: Optional[str] = "Personal"
    target_value: Optional[float] = 100
    current_value: Optional[float] = 0
    unit: Optional[str] = "%"
    deadline: Optional[str] = None


class GoalUpdate(BaseModel):
    title: Optional[str] = None
    timeframe: Optional[str] = None
    category: Optional[str] = None
    target_value: Optional[float] = None
    current_value: Optional[float] = None
    unit: Optional[str] = None
    deadline: Optional[str] = None
    completed: Optional[int] = None


@router.get("/api/habits")
def list_habits():
    return productivity_db.get_habits()


@router.post("/api/habits")
def add_habit(payload: HabitCreate):
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="Habit title is required")
    return {"success": True, "habit": productivity_db.create_habit(payload.dict())}


@router.post("/api/habits/{habit_id}/toggle")
def toggle_habit(habit_id: str, payload: Optional[HabitToggle] = None):
    ldate = payload.log_date if payload else None
    return {"success": True, "habit": productivity_db.toggle_habit_log(habit_id, ldate)}


@router.delete("/api/habits/{habit_id}")
def delete_habit(habit_id: str):
    if not productivity_db.delete_habit(habit_id):
        raise HTTPException(status_code=404, detail="Habit not found")
    return {"success": True}


@router.get("/api/notes")
def list_notes(search: Optional[str] = None, category: Optional[str] = None):
    return productivity_db.get_notes(search=search, category=category)


@router.post("/api/notes")
def add_note(payload: NoteCreate):
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="Note title is required")
    return {"success": True, "note": productivity_db.create_note(payload.dict())}


@router.put("/api/notes/{note_id}")
def edit_note(note_id: str, payload: NoteUpdate):
    updated = productivity_db.update_note(note_id, payload.dict(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Note not found")
    return {"success": True, "note": updated}


@router.delete("/api/notes/{note_id}")
def remove_note(note_id: str):
    if not productivity_db.delete_note(note_id):
        raise HTTPException(status_code=404, detail="Note not found")
    return {"success": True}


@router.get("/api/goals")
def list_goals(timeframe: Optional[str] = None):
    return productivity_db.get_goals(timeframe=timeframe)


@router.post("/api/goals")
def add_goal(payload: GoalCreate):
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="Goal title is required")
    return {"success": True, "goal": productivity_db.create_goal(payload.dict())}


@router.put("/api/goals/{goal_id}")
def edit_goal(goal_id: str, payload: GoalUpdate):
    updated = productivity_db.update_goal(goal_id, payload.dict(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Goal not found")
    return {"success": True, "goal": updated}


@router.delete("/api/goals/{goal_id}")
def remove_goal(goal_id: str):
    if not productivity_db.delete_goal(goal_id):
        raise HTTPException(status_code=404, detail="Goal not found")
    return {"success": True}


@router.get("/api/notifications")
def list_notifications():
    return productivity_db.get_live_notifications()
