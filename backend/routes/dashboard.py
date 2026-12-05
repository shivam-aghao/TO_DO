from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional, List
from datetime import date
from backend.services import analytics_service, streak_service
from backend.database import db

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


class StreakSettingsUpdate(BaseModel):
    qualifying_activity_types: Optional[List[str]] = None
    weekly_goal: Optional[int] = None
    reminder_enabled: Optional[bool] = None
    reminder_time: Optional[str] = None
    timezone: Optional[str] = None
    user_id: Optional[str] = None

@router.get("/stats")
def get_dashboard_stats():
    return analytics_service.get_dashboard_summary()

@router.get("/today")
def get_today_data():
    today_d = db.ist_today()
    today_str = today_d.isoformat()
    tasks = db.get_tasks(task_date=today_str, sort_by="time")
    focus_tasks = [t for t in tasks if t.get("is_focus")]
    pending_tasks = [t for t in tasks if not t.get("completed")]
    completed_tasks = [t for t in tasks if t.get("completed")]
    
    return {
        "date": today_str,
        "formatted_date": today_d.strftime("%A, %B %d, %Y"),
        "total_tasks": len(tasks),
        "completed_count": len(completed_tasks),
        "pending_count": len(pending_tasks),
        "focus_tasks": focus_tasks[:3],
        "all_tasks": tasks
    }

@router.get("/streaks")
def get_streak_stats(user_id: Optional[str] = Query(None)):
    return streak_service.calculate_streaks(user_id=user_id)


@router.get("/streaks/heatmap")
def get_streak_heatmap(year: Optional[int] = Query(None), user_id: Optional[str] = Query(None)):
    return streak_service.get_yearly_heatmap(year=year, user_id=user_id)


@router.get("/streaks/day/{date_str}")
def get_streak_day_breakdown(date_str: str):
    return streak_service.get_day_activity_breakdown(date_str)


@router.put("/streaks/settings")
def update_streak_settings(payload: StreakSettingsUpdate):
    data = payload.model_dump(exclude_unset=True)
    uid = data.pop("user_id", None)
    streak_service.save_streak_settings(data, user_id=uid)
    return streak_service.calculate_streaks(user_id=uid)

