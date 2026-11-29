from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from backend.services.ai_assistant_service import process_ai_command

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
