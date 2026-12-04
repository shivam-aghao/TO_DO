import os
from datetime import date, timedelta
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from backend.services.ai_assistant_service import process_ai_command
from backend.services.ai_coach_service import (
    DEFAULT_GEMINI_MODEL,
    is_study_coach_prompt,
    run_ai_study_coach,
)
from backend.database import db, study_planner_db

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _require_auth_in_prod(request: Request) -> None:
    if os.getenv("VERCEL") and not request.headers.get("Authorization"):
        raise HTTPException(status_code=401, detail="Authentication required for AI Study Coach.")


class AICommandRequest(BaseModel):
    command: str
    mode: Optional[str] = None
    daily_hours: Optional[float] = Field(default=None, ge=0.5, le=16.0)


class AICommandResponse(BaseModel):
    success: bool
    reply: str
    action: str
    tasks: List[Dict[str, Any]] = []
    count: Optional[int] = 0
    ai_configured: Optional[bool] = None
    strategy: Optional[str] = ""
    weak_topic_recommendations: List[str] = []
    mock_test_suggestions: List[str] = []
    recommended_plans: List[Dict[str, Any]] = []
    usage: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class AcceptPlanItem(BaseModel):
    subject_name: str
    unit_name: Optional[str] = ""
    chapter_title: str
    planned_date: str
    planned_time: Optional[str] = "17:00"
    target_minutes: int = Field(default=45, ge=10, le=240)
    priority: Optional[str] = "High"
    reason: Optional[str] = ""
    save_as_task: bool = True


class AcceptPlansRequest(BaseModel):
    plans: List[AcceptPlanItem]


@router.post("/command", response_model=AICommandResponse)
def execute_ai_command(req: AICommandRequest, request: Request):
    """Processes a natural language command or AI Study Coach query for the authenticated user."""
    _require_auth_in_prod(request)
    cmd = (req.command or "").strip()
    if not cmd:
        raise HTTPException(status_code=400, detail="Command cannot be empty")
    if len(cmd) > 2000:
        raise HTTPException(status_code=400, detail="Command is too long (max 2000 characters)")

    if is_study_coach_prompt(cmd, req.mode):
        result = run_ai_study_coach(cmd, daily_hours=req.daily_hours)
        return AICommandResponse(**result)

    result = process_ai_command(cmd)
    return AICommandResponse(**result)


@router.post("/coach/accept")
def accept_ai_study_plans(req: AcceptPlansRequest, request: Request):
    """Saves user-approved (and optionally edited) AI suggestions into study_plans (and tasks) without overwriting existing plans."""
    _require_auth_in_prod(request)
    if not req.plans:
        raise HTTPException(status_code=400, detail="No plans provided to save")

    saved_plans = []
    saved_tasks = []
    for item in req.plans:
        if not item.chapter_title.strip():
            continue
        reason_note = f"[AI Coach] {item.reason}".strip() if item.reason else "[AI Coach] Recommended study session"
        created_plan = study_planner_db.create_study_plan({
            "subject_name": item.subject_name.strip(),
            "unit_name": (item.unit_name or "").strip(),
            "chapter_title": item.chapter_title.strip(),
            "planned_date": item.planned_date[:10],
            "planned_time": (item.planned_time or "17:00")[:5],
            "target_minutes": item.target_minutes,
            "notes": reason_note,
        })
        saved_plans.append(created_plan)

        if item.save_as_task:
            created_task = db.create_task({
                "title": f"{item.subject_name.strip()}: {item.chapter_title.strip()}",
                "task_date": item.planned_date[:10],
                "start_time": (item.planned_time or "17:00")[:5],
                "priority": item.priority or "High",
                "category": "Study",
                "notes": reason_note,
            })
            saved_tasks.append(created_task)

    return {
        "success": True,
        "saved_plans_count": len(saved_plans),
        "saved_tasks_count": len(saved_tasks),
        "saved_plans": saved_plans,
    }


@router.get("/coach/prompts")
def get_study_coach_prompts():
    """Returns curated AIRA AI Productivity & Study Coach example prompts."""
    return [
        "What should I do today?",
        "Which tasks are overdue?",
        "Which subjects need more attention?",
        "Which revisions are due?",
        "Am I following my study plan?",
        "How productive was my week?",
        "How should I organize tomorrow?",
        "Prepare me for my next examination.",
    ]


@router.get("/suggestions")
def get_ai_suggestions():
    """Returns sample voice and text commands for the AI assistant."""
    return [
        {"title": "Study Coach: Today", "command": "What should I study today?"},
        {"title": "Study Coach: Revision", "command": "Prepare my revision schedule."},
        {"title": "Study Coach: Next Exam", "command": "Prepare me for my next examination."},
        {"title": "Study Coach: Mock Analysis", "command": "Analyze my mock test performance."},
        {"title": "Zero-Command Shorthand", "command": "gym at 7"},
        {"title": "Deadline by Hour", "command": "finish assignment by 5"},
        {"title": "Study Mission with Priority", "command": "study physics tomorrow 4pm urgent"},
        {"title": "Check Schedule", "command": "What are my tasks for today?"},
        {"title": "Clean Completed", "command": "Clear completed tasks"}
    ]


@router.get("/status")
def get_ai_status():
    """Reports whether GEMINI_API_KEY is configured, plus live workspace data insights."""
    configured = bool((os.getenv("GEMINI_API_KEY") or "").strip())
    today_str = date.today().isoformat()
    soon_str = (date.today() + timedelta(days=3)).isoformat()
    tasks = db.get_tasks()
    pending = [t for t in tasks if not t.get("completed")]
    overdue = [t for t in pending if t.get("task_date") and str(t.get("task_date")) < today_str]
    approaching = [t for t in pending if t.get("task_date") and today_str <= str(t.get("task_date")) <= soon_str]
    high_prio = [t for t in pending if str(t.get("priority", "")).lower() in ("high", "urgent")]

    return {
        "ai_configured": configured,
        "model": DEFAULT_GEMINI_MODEL,
        "message": (
            f"Gemini AI Study Coach ({DEFAULT_GEMINI_MODEL}) is active."
            if configured
            else "Gemini AI Study Coach requires GEMINI_API_KEY configured on the backend server."
        ),
        "insights": {
            "pending_count": len(pending),
            "overdue_count": len(overdue),
            "approaching_deadlines_count": len(approaching),
            "high_priority_pending": len(high_prio),
            "approaching_titles": [t.get("title") for t in approaching[:5]],
        }
    }
