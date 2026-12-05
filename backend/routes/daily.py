from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from backend.database import daily_review_db

router = APIRouter(prefix="/api/daily", tags=["daily"])


class DailyPlanTaskIn(BaseModel):
    source_task_id: Optional[str] = None
    title: str
    category: Optional[str] = "Personal"
    priority: Optional[str] = "Medium"
    estimated_minutes: int = Field(default=30, ge=5, le=600)
    start_time: Optional[str] = ""
    deadline: Optional[str] = ""
    status: Optional[str] = "Pending"


class SetDailyPlanIn(BaseModel):
    plan_date: str
    tasks: List[DailyPlanTaskIn]


class PlanTaskUpdateIn(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = None
    estimated_minutes: Optional[int] = Field(default=None, ge=5, le=600)
    actual_minutes: Optional[int] = Field(default=None, ge=0, le=600)
    start_time: Optional[str] = None
    deadline: Optional[str] = None
    status: Optional[str] = None
    skip_reason: Optional[str] = None
    postpone_to_date: Optional[str] = None


class DailyReviewIn(BaseModel):
    review_date: Optional[str] = None
    completed_summary: Optional[str] = ""
    pending_summary: Optional[str] = ""
    biggest_achievement: Optional[str] = ""
    tomorrow_first_priority: Optional[str] = ""
    actual_study_hours: float = Field(default=0.0, ge=0.0, le=24.0)
    extra_completed_activities: Optional[str] = ""


class MoveTomorrowIn(BaseModel):
    task_ids: List[str]
    tomorrow_date: str


class NotificationSettingsIn(BaseModel):
    morning_planning_enabled: Optional[bool] = None
    morning_planning_time: Optional[str] = None
    evening_review_enabled: Optional[bool] = None
    evening_review_time: Optional[str] = None
    study_reminder_time: Optional[str] = None
    revision_reminder_time: Optional[str] = None
    exam_reminder_days: Optional[int] = Field(default=None, ge=0, le=30)
    upcoming_session_lead_minutes: Optional[int] = Field(default=None, ge=5, le=240)
    task_deadline_reminders: Optional[bool] = None
    exam_reminders: Optional[bool] = None
    course_lecture_reminders: Optional[bool] = None
    revision_reminders: Optional[bool] = None
    browser_push_enabled: Optional[bool] = None
    timezone: Optional[str] = None


@router.get("/morning-plan")
def get_morning_plan(plan_date: Optional[str] = Query(None)):
    return daily_review_db.get_morning_plan_context(plan_date=plan_date)


@router.post("/plan", status_code=201)
def set_daily_plan(payload: SetDailyPlanIn):
    if not payload.tasks:
        raise HTTPException(status_code=400, detail="Select or add at least one task")
    return daily_review_db.set_daily_plan(payload.plan_date, [t.model_dump() for t in payload.tasks])


@router.get("/focus")
def get_todays_focus(plan_date: Optional[str] = Query(None)):
    return daily_review_db.get_todays_focus(plan_date=plan_date)


@router.patch("/plan-tasks/{task_id}")
def update_plan_task(task_id: str, payload: PlanTaskUpdateIn):
    updated = daily_review_db.update_plan_task(task_id, payload.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Daily plan task not found")
    return updated


@router.delete("/plan-tasks/{task_id}")
def delete_plan_task(task_id: str):
    if not daily_review_db.delete_plan_task(task_id):
        raise HTTPException(status_code=404, detail="Daily plan task not found")
    return {"success": True}


@router.post("/review", status_code=201)
def save_daily_review(payload: DailyReviewIn):
    return daily_review_db.save_daily_review(payload.model_dump())


@router.get("/reviews")
def list_daily_reviews():
    return daily_review_db.get_daily_reviews()


@router.get("/tomorrow-preview")
def tomorrow_preview(from_date: Optional[str] = Query(None)):
    return daily_review_db.get_tomorrow_plan_preview(from_date=from_date)


@router.post("/move-to-tomorrow")
def move_to_tomorrow(payload: MoveTomorrowIn):
    return daily_review_db.move_tasks_to_tomorrow(payload.task_ids, payload.tomorrow_date)


@router.get("/analytics")
def get_daily_analytics():
    return daily_review_db.get_daily_analytics()


@router.get("/notification-settings")
def get_notif_settings():
    return daily_review_db.get_notification_settings()


@router.put("/notification-settings")
def save_notif_settings(payload: NotificationSettingsIn):
    return daily_review_db.save_notification_settings(payload.model_dump(exclude_unset=True))


@router.get("/notifications")
def list_persistent_notifications():
    return daily_review_db.generate_and_list_notifications()


@router.patch("/notifications/{notif_id}/read")
def mark_notif_read(notif_id: str):
    if not daily_review_db.mark_notification_read(notif_id):
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"success": True}


@router.post("/notifications/read-all")
def mark_all_notifs_read():
    count = daily_review_db.mark_all_notifications_read()
    return {"success": True, "marked_count": count}
