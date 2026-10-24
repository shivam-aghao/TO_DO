from fastapi import APIRouter, Query
from datetime import date
from backend.services import analytics_service
from backend.database import db

router = APIRouter(prefix="/api/calendar", tags=["Calendar"])

@router.get("/month")
def get_calendar_month(
    year: int = Query(default=None),
    month: int = Query(default=None)
):
    today = date.today()
    y = year or today.year
    m = month or today.month
    return analytics_service.get_calendar_month(y, m)

@router.get("/date/{date_str}")
def get_tasks_for_date(date_str: str):
    tasks = db.get_tasks(task_date=date_str, sort_by="time")
    return {
        "date": date_str,
        "total": len(tasks),
        "completed": len([t for t in tasks if t.get("completed")]),
        "tasks": tasks
    }

