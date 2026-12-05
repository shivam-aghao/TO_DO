from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import date, datetime, time

class TaskBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = ""
    task_date: Optional[str] = None  # YYYY-MM-DD
    due_date: Optional[str] = None
    start_time: Optional[str] = None  # HH:MM
    end_time: Optional[str] = None    # HH:MM
    estimated_minutes: Optional[int] = Field(default=None, ge=5, le=720)
    priority: Optional[str] = "Medium"  # Low, Medium, High, Urgent
    category: Optional[str] = "Personal" # Study, Coding, College, Project, Gym, Personal, Other
    subject: Optional[str] = ""
    unit_number: Optional[str] = ""
    task_type: Optional[str] = "personal"  # study, revision, exam, personal
    task_status: Optional[str] = None      # Pending, In Progress, Completed
    status: Optional[str] = "pending"      # pending, in_progress, completed, archived
    completed: Optional[bool] = False
    is_focus: Optional[bool] = False
    is_recurring: Optional[bool] = False
    recurrence_rule: Optional[str] = None
    notes: Optional[str] = ""
    checklist: Optional[List[Dict[str, Any]]] = None
    plan_key: Optional[str] = None

class TaskCreate(TaskBase):
    pass

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    task_date: Optional[str] = None
    due_date: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    estimated_minutes: Optional[int] = Field(default=None, ge=5, le=720)
    priority: Optional[str] = None
    category: Optional[str] = None
    subject: Optional[str] = None
    unit_number: Optional[str] = None
    task_type: Optional[str] = None
    task_status: Optional[str] = None
    status: Optional[str] = None
    completed: Optional[bool] = None
    is_focus: Optional[bool] = None
    is_recurring: Optional[bool] = None
    recurrence_rule: Optional[str] = None
    notes: Optional[str] = None
    checklist: Optional[List[Dict[str, Any]]] = None
    plan_key: Optional[str] = None

class TaskResponse(TaskBase):
    id: str
    completed_at: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    position: Optional[int] = 0

class CategoryBase(BaseModel):
    name: str
    icon: Optional[str] = "folder"
    color: Optional[str] = "#3b82f6"

class CategoryCreate(CategoryBase):
    pass

class CategoryResponse(CategoryBase):
    id: str
    is_default: bool = False
    created_at: Optional[str] = None

class DashboardStats(BaseModel):
    today_completed: int
    today_total: int
    today_progress_percent: float
    current_streak: int
    best_streak: int
    total_completed: int
    productivity_score: float
    active_days: int

class CSVImportResult(BaseModel):
    success: bool
    imported_count: int
    skipped_count: int
    errors: List[str] = []
    sample_tasks: List[TaskResponse] = []

# --- STUDY MODE SCHEMAS ---

class SubjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    icon: Optional[str] = "book"
    color: Optional[str] = "#6366f1"
    description: Optional[str] = ""
    target_weekly_hours: Optional[float] = 8.0

class SubjectCreate(SubjectBase):
    pass

class SubjectUpdate(BaseModel):
    name: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    description: Optional[str] = None
    target_weekly_hours: Optional[float] = None

class SubjectResponse(SubjectBase):
    id: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

class StudySessionCreate(BaseModel):
    subject_id: Optional[str] = None
    task_id: Optional[str] = None
    course_id: Optional[str] = None
    lecture_id: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    duration_minutes: int = Field(..., ge=1)
    session_type: Optional[str] = "pomodoro" # pomodoro, custom, stopwatch
    notes: Optional[str] = ""
    completed: Optional[bool] = True
    mark_task_completed: Optional[bool] = False

class StudySessionResponse(BaseModel):
    id: str
    subject_id: Optional[str] = None
    subject_name: Optional[str] = None
    subject_color: Optional[str] = None
    subject_icon: Optional[str] = None
    task_id: Optional[str] = None
    task_title: Optional[str] = None
    start_time: str
    end_time: str
    duration_minutes: int
    session_type: str
    notes: Optional[str] = ""
    completed: bool = True
    created_at: Optional[str] = None

class StudyGoalBase(BaseModel):
    subject_id: Optional[str] = None
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = ""
    target_value: float = Field(..., gt=0)
    current_value: Optional[float] = 0.0
    unit: Optional[str] = "Chapters" # e.g. Videos, Problems, Chapters, Hours
    deadline: Optional[str] = None
    status: Optional[str] = "in_progress" # in_progress, completed, paused

class StudyGoalCreate(StudyGoalBase):
    pass

class StudyGoalUpdate(BaseModel):
    subject_id: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    target_value: Optional[float] = None
    current_value: Optional[float] = None
    unit: Optional[str] = None
    deadline: Optional[str] = None
    status: Optional[str] = None

class StudyGoalResponse(StudyGoalBase):
    id: str
    subject_name: Optional[str] = None
    subject_color: Optional[str] = None
    progress_percentage: float = 0.0
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
