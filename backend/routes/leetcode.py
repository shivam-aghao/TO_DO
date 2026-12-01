from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, HttpUrl
from typing import Optional, List, Dict, Any
from datetime import date
from backend.database import leetcode_db

router = APIRouter(prefix="/api/leetcode", tags=["leetcode"])

# Initialize tables upon router import
leetcode_db.init_leetcode_tables()

class ProblemCreate(BaseModel):
    problem_name: str
    leetcode_url: Optional[str] = ""
    difficulty: str  # Easy, Medium, Hard
    topic: str
    language: str
    notes: Optional[str] = ""
    solved_at: Optional[str] = None

class ProblemUpdate(BaseModel):
    problem_name: Optional[str] = None
    leetcode_url: Optional[str] = None
    difficulty: Optional[str] = None
    topic: Optional[str] = None
    language: Optional[str] = None
    notes: Optional[str] = None
    solved_at: Optional[str] = None

class GoalCreate(BaseModel):
    title: str
    target_count: Optional[int] = 1
    current_count: Optional[int] = 0
    completed: Optional[bool] = False

class SettingsUpdate(BaseModel):
    daily_goal: int
    total_target: Optional[int] = 500

@router.get("/stats")
def get_stats():
    """Returns overall problem counts, streak, daily goal progress, and percentages."""
    return leetcode_db.get_stats()

@router.get("/streak")
def get_streak():
    """Returns current streak, best streak, and Monday-to-Sunday activity list."""
    return leetcode_db.calculate_streak()

@router.get("/progress")
def get_progress(range: str = Query("30D", pattern="^(7D|30D|90D|1Y)$")):
    """Returns daily and cumulative timeline points for progress charts."""
    return leetcode_db.get_progress_graph_data(range_type=range)

@router.get("/heatmap")
def get_heatmap(days: int = Query(180, ge=30, le=365)):
    """Returns GitHub-style contribution heatmap squares."""
    return leetcode_db.get_heatmap(days_back=days)

@router.get("/topics")
def get_topics():
    """Returns roadmap topics with solved count vs target."""
    return leetcode_db.get_topic_progress()

@router.get("/insight")
def get_insight():
    """Returns dynamic AIRA AI insight based on user's actual solved problems."""
    return leetcode_db.get_aira_insight()

@router.get("/problems")
def list_problems(
    search: Optional[str] = None,
    difficulty: Optional[str] = None,
    topic: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100)
):
    """Lists solved LeetCode problems with filtering and pagination."""
    offset = (page - 1) * limit
    problems, total = leetcode_db.get_problems(
        search=search,
        difficulty=difficulty,
        topic=topic,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset
    )
    return {
        "problems": problems,
        "total": total,
        "page": page,
        "limit": limit,
        "pages": (total + limit - 1) // limit if total > 0 else 1
    }

@router.post("/problems")
def add_problem(payload: ProblemCreate):
    """Adds a solved LeetCode problem record."""
    if not payload.problem_name or not payload.problem_name.strip():
        raise HTTPException(status_code=400, detail="Problem name is required")
    created = leetcode_db.create_problem(payload.dict())
    return {"success": True, "problem": created}

@router.get("/problems/{problem_id}")
def get_problem(problem_id: str):
    item = leetcode_db.get_problem(problem_id)
    if not item:
        raise HTTPException(status_code=404, detail="Problem not found")
    return item

@router.put("/problems/{problem_id}")
def update_problem(problem_id: str, payload: ProblemUpdate):
    updated = leetcode_db.update_problem(problem_id, payload.dict(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Problem not found")
    return {"success": True, "problem": updated}

@router.delete("/problems/{problem_id}")
def delete_problem(problem_id: str):
    deleted = leetcode_db.delete_problem(problem_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Problem not found")
    return {"success": True, "message": "Problem deleted"}

@router.get("/goals")
def list_goals():
    return leetcode_db.get_goals()

@router.post("/goals")
def create_goal(payload: GoalCreate):
    if not payload.title or not payload.title.strip():
        raise HTTPException(status_code=400, detail="Goal title is required")
    created = leetcode_db.create_goal(payload.dict())
    return {"success": True, "goal": created}

@router.patch("/goals/{goal_id}/toggle")
def toggle_goal(goal_id: str):
    toggled = leetcode_db.toggle_goal(goal_id)
    if not toggled:
        raise HTTPException(status_code=404, detail="Goal not found")
    return {"success": True, "goal": toggled}

@router.delete("/goals/{goal_id}")
def delete_goal(goal_id: str):
    deleted = leetcode_db.delete_goal(goal_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Goal not found")
    return {"success": True, "message": "Goal deleted"}

@router.post("/settings")
def save_settings(payload: SettingsUpdate):
    saved = leetcode_db.update_user_settings(payload.daily_goal, payload.total_target)
    return {"success": True, "settings": saved}
