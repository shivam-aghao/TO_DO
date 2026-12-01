from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List
from backend.database import courses_db

router = APIRouter(prefix="/api/courses", tags=["courses"])


class CourseCreateIn(BaseModel):
    name: str
    instructor: Optional[str] = ""
    platform: Optional[str] = "YouTube"
    description: Optional[str] = ""
    course_url: Optional[str] = ""
    thumbnail_url: Optional[str] = ""
    total_lectures: int = Field(default=0, ge=0, le=500)
    completed_lectures: int = Field(default=0, ge=0, le=500)
    avg_lecture_minutes: int = Field(default=75, ge=5, le=600)
    start_date: Optional[str] = None
    target_date: Optional[str] = None
    priority: Optional[str] = "High"
    status: Optional[str] = "In Progress"


class CourseUpdateIn(BaseModel):
    name: Optional[str] = None
    instructor: Optional[str] = None
    platform: Optional[str] = None
    description: Optional[str] = None
    course_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    avg_lecture_minutes: Optional[int] = Field(default=None, ge=5, le=600)
    start_date: Optional[str] = None
    target_date: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None


class LectureCreateIn(BaseModel):
    lecture_number: Optional[int] = None
    title: Optional[str] = None
    video_url: Optional[str] = ""
    start_timestamp: Optional[str] = ""
    end_timestamp: Optional[str] = ""
    total_duration_minutes: int = Field(default=75, ge=1, le=600)
    estimated_minutes: int = Field(default=75, ge=1, le=600)
    planned_date: Optional[str] = None
    scheduled_start_time: Optional[str] = ""
    scheduled_end_time: Optional[str] = ""
    status: Optional[str] = "Pending"
    notes: Optional[str] = ""
    attachments: Optional[str] = ""
    difficulty: Optional[str] = "Medium"


class LectureFullUpdateIn(BaseModel):
    lecture_number: Optional[int] = None
    title: Optional[str] = None
    video_url: Optional[str] = None
    start_timestamp: Optional[str] = None
    end_timestamp: Optional[str] = None
    total_duration_minutes: Optional[int] = Field(default=None, ge=1, le=600)
    estimated_minutes: Optional[int] = Field(default=None, ge=1, le=600)
    planned_date: Optional[str] = None
    scheduled_start_time: Optional[str] = None
    scheduled_end_time: Optional[str] = None
    status: Optional[str] = None
    actual_duration_minutes: Optional[int] = Field(default=None, ge=0, le=600)
    coding_practice_done: Optional[int] = Field(default=None, ge=0, le=1)
    notes: Optional[str] = None
    attachments: Optional[str] = None
    difficulty: Optional[str] = None
    last_watched_timestamp: Optional[str] = None
    sort_order: Optional[int] = None


class TimestampCreateIn(BaseModel):
    title: str
    start_time: str
    notes: Optional[str] = ""


class AccessLectureIn(BaseModel):
    watched_timestamp: Optional[str] = None


class ScheduleCreateIn(BaseModel):
    course_id: str
    lecture_id: Optional[str] = None
    activity_type: Optional[str] = "Lecture"
    title: str
    scheduled_date: str
    start_time: Optional[str] = "06:00"
    end_time: Optional[str] = "07:30"
    duration_minutes: int = Field(default=75, ge=5, le=600)
    notes: Optional[str] = ""


class RescheduleItemIn(BaseModel):
    scheduled_date: str


class CourseRevisionIn(BaseModel):
    course_id: str
    lecture_id: Optional[str] = None
    revision_date: str
    notes: Optional[str] = ""
    important_timestamps: Optional[str] = ""
    key_concepts: Optional[str] = ""
    coding_exercises: Optional[str] = ""


@router.get("/dashboard")
def get_courses_dashboard(status: Optional[str] = Query(None)):
    return courses_db.get_courses_dashboard(status_filter=status)


@router.get("")
def list_courses(status: Optional[str] = Query(None)):
    return courses_db.get_courses(status_filter=status)


@router.post("", status_code=201)
def create_course(payload: CourseCreateIn):
    if not payload.name.strip():
        raise HTTPException(status_code=400, detail="Course name is required")
    try:
        return courses_db.create_course(payload.model_dump())
    except ValueError as e:
        msg = str(e)
        status_code = 409 if "already exists" in msg.lower() else 400
        raise HTTPException(status_code=status_code, detail=msg)


@router.put("/{course_id}")
def update_course(course_id: str, payload: CourseUpdateIn):
    try:
        updated = courses_db.update_course(course_id, payload.model_dump(exclude_unset=True))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not updated:
        raise HTTPException(status_code=404, detail="Course not found")
    return updated


@router.delete("/{course_id}")
def delete_course(course_id: str):
    if not courses_db.delete_course(course_id):
        raise HTTPException(status_code=404, detail="Course not found")
    return {"success": True}


@router.get("/{course_id}/lectures")
def list_course_lectures(course_id: str):
    return courses_db.get_course_lectures(course_id)


@router.post("/{course_id}/lectures", status_code=201)
def create_lecture(course_id: str, payload: LectureCreateIn):
    try:
        return courses_db.create_lecture(course_id, payload.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/lectures/{lecture_id}")
def update_lecture(lecture_id: str, payload: LectureFullUpdateIn):
    try:
        updated = courses_db.update_lecture_full(lecture_id, payload.model_dump(exclude_unset=True))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not updated:
        raise HTTPException(status_code=404, detail="Lecture not found")
    return updated


@router.delete("/lectures/{lecture_id}")
def delete_lecture(lecture_id: str):
    if not courses_db.delete_lecture(lecture_id):
        raise HTTPException(status_code=404, detail="Lecture not found")
    return {"success": True}


@router.post("/lectures/{lecture_id}/access")
def record_access(lecture_id: str, payload: AccessLectureIn):
    try:
        updated = courses_db.record_lecture_access(lecture_id, watched_timestamp=payload.watched_timestamp)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not updated:
        raise HTTPException(status_code=404, detail="Lecture not found")
    return updated


@router.post("/lectures/{lecture_id}/timestamps", status_code=201)
def add_lecture_timestamp(lecture_id: str, payload: TimestampCreateIn):
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="Timestamp title is required")
    try:
        return courses_db.add_timestamp(lecture_id, payload.title, payload.start_time, payload.notes or "")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/timestamps/{ts_id}")
def delete_lecture_timestamp(ts_id: str):
    if not courses_db.delete_timestamp(ts_id):
        raise HTTPException(status_code=404, detail="Timestamp not found")
    return {"success": True}


@router.get("/schedule/all")
def list_course_schedule(course_id: Optional[str] = Query(None)):
    return courses_db.get_course_schedule(course_id=course_id)


@router.post("/schedule", status_code=201)
def create_schedule_item(payload: ScheduleCreateIn):
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="Schedule title is required")
    try:
        return courses_db.schedule_course_item(payload.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.patch("/schedule/{sched_id}/reschedule")
def reschedule_item(sched_id: str, payload: RescheduleItemIn):
    updated = courses_db.reschedule_schedule_item(sched_id, payload.scheduled_date)
    if not updated:
        raise HTTPException(status_code=404, detail="Schedule entry not found")
    return updated


@router.delete("/schedule/{sched_id}")
def delete_schedule_item(sched_id: str):
    if not courses_db.delete_schedule_item(sched_id):
        raise HTTPException(status_code=404, detail="Schedule entry not found")
    return {"success": True}


@router.get("/revisions/all")
def list_course_revisions(course_id: Optional[str] = Query(None)):
    return courses_db.get_course_revisions(course_id=course_id)


@router.post("/revisions", status_code=201)
def create_course_revision(payload: CourseRevisionIn):
    return courses_db.create_course_revision(payload.model_dump())


@router.patch("/revisions/{rev_id}/toggle")
def toggle_course_revision(rev_id: str):
    updated = courses_db.toggle_course_revision(rev_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Course revision not found")
    return updated


class SmartLinkUpsertIn(BaseModel):
    lecture_id: str
    topic_id: Optional[str] = None
    subject_name: Optional[str] = "DBMS"
    syllabus_topic_title: Optional[str] = ""
    match_status: Optional[str] = "Confirmed"
    notes: Optional[str] = ""


class CombinedSessionIn(BaseModel):
    lecture_id: str
    topic_id: Optional[str] = None
    syllabus_topic_title: Optional[str] = ""
    duration_minutes: int = Field(default=90, ge=5, le=600)
    complete_lecture: bool = True
    dbms_coverage_status: Optional[str] = "Partially Covered"
    notes: Optional[str] = ""


@router.get("/smart-links")
def get_smart_links_dashboard():
    from backend.database import smart_sync_db
    return smart_sync_db.get_smart_combined_dashboard()


@router.post("/smart-links", status_code=201)
def upsert_smart_link(payload: SmartLinkUpsertIn):
    from backend.database import smart_sync_db
    try:
        return smart_sync_db.upsert_smart_link(payload.model_dump())
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/smart-links/{link_id}")
def delete_smart_link(link_id: str):
    from backend.database import smart_sync_db
    if not smart_sync_db.remove_smart_link(link_id):
        raise HTTPException(status_code=404, detail="Smart link not found")
    return {"success": True}


@router.post("/smart-links/log-session")
def log_combined_session(payload: CombinedSessionIn):
    from backend.database import smart_sync_db
    try:
        return smart_sync_db.log_combined_study_session(payload.model_dump())
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
