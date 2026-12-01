import os
from datetime import date, timedelta
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from backend.services.ai_assistant_service import process_ai_command
from backend.database import db

router = APIRouter(prefix="/api/ai", tags=["ai"])

class AICommandRequest(BaseModel):
    command: str

class AICommandResponse(BaseModel):
    success: bool
    reply: str
    action: str
    tasks: List[Dict[str, Any]] = []
    count: Optional[int] = 0

@router.post("/command", response_model=AICommandResponse)
def execute_ai_command(req: AICommandRequest):
    """Processes a natural language command and performs task operations."""
    if not req.command or not req.command.strip():
        raise HTTPException(status_code=400, detail="Command cannot be empty")
    
    result = process_ai_command(req.command)
    return AICommandResponse(**result)

@router.get("/suggestions")
def get_ai_suggestions():
    """Returns sample voice and text commands for the AI assistant."""
    return [
        {"title": "Zero-Command Shorthand", "command": "gym at 7"},
        {"title": "Casual Everyday Task", "command": "buy milk"},
        {"title": "Conversational Reminder", "command": "need to call mom tonight"},
        {"title": "Deadline by Hour", "command": "finish assignment by 5"},
        {"title": "Ordinal Date Target", "command": "exam on 28th"},
        {"title": "Multi-Task Quick List", "command": "groceries, laundry, haircut"},
        {"title": "Study Mission with Priority", "command": "study physics tomorrow 4pm urgent"},
        {"title": "Check Schedule", "command": "What are my tasks for today?"},
        {"title": "Clean Completed", "command": "Clear completed tasks"}
    ]


@router.get("/status")
def get_ai_status():
    """Reports whether a real external AI API key is configured, plus real DB-backed insights."""
    configured = bool(os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY"))
    today_str = date.today().isoformat()
    soon_str = (date.today() + timedelta(days=3)).isoformat()
    tasks = db.get_tasks()
    pending = [t for t in tasks if not t.get("completed")]
    overdue = [t for t in pending if t.get("task_date") and str(t.get("task_date")) < today_str]
    approaching = [t for t in pending if t.get("task_date") and today_str <= str(t.get("task_date")) <= soon_str]
    high_prio = [t for t in pending if str(t.get("priority", "")).lower() in ("high", "urgent")]

    return {
        "ai_configured": configured,
        "message": (
            "External AI API is configured and active."
            if configured
            else "External LLM AI requires GEMINI_API_KEY or OPENAI_API_KEY configured on the backend server. Showing live workspace data insights below."
        ),
        "insights": {
            "pending_count": len(pending),
            "overdue_count": len(overdue),
            "approaching_deadlines_count": len(approaching),
            "high_priority_pending": len(high_prio),
            "approaching_titles": [t.get("title") for t in approaching[:5]],
        }
    }
