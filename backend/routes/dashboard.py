from fastapi import APIRouter
from datetime import date
from backend.services import analytics_service, streak_service
from backend.database import db

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])

@router.get("/stats")
def get_dashboard_stats():
    return analytics_service.get_dashboard_summary()

@router.get("/today")
def get_today_data():
    today_str = date.today().isoformat()
    tasks = db.get_tasks(task_date=today_str, sort_by="time")
    focus_tasks = [t for t in tasks if t.get("is_focus")]
    pending_tasks = [t for t in tasks if not t.get("completed")]
    completed_tasks = [t for t in tasks if t.get("completed")]
    
    return {
        "date": today_str,
        "formatted_date": date.today().strftime("%A, %B %d, %Y"),
        "total_tasks": len(tasks),
        "completed_count": len(completed_tasks),
        "pending_count": len(pending_tasks),
        "focus_tasks": focus_tasks[:3],
        "all_tasks": tasks
    }

@router.get("/streaks")
def get_streak_stats():
    return streak_service.calculate_streaks()

