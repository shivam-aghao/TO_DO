from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List
from backend.database import exam_db

router = APIRouter(prefix="/api/exams", tags=["exams"])

exam_db.init_exam_tables()


class SubjectCreate(BaseModel):
    subject_name: str
    subject_code: Optional[str] = ""
    exam_date: str
    exam_time: Optional[str] = "10:00"
    priority: Optional[str] = "High"
    target_hours: Optional[float] = 15.0
    cheat_sheet: Optional[str] = ""
    color: Optional[str] = "#8B5CF6"
    num_units: Optional[int] = 5
    unit_names: Optional[List[str]] = None


class SubjectUpdate(BaseModel):
    subject_name: Optional[str] = None
    subject_code: Optional[str] = None
    exam_date: Optional[str] = None
    exam_time: Optional[str] = None
    priority: Optional[str] = None
    target_hours: Optional[float] = None
    cheat_sheet: Optional[str] = None
    color: Optional[str] = None


class UnitCreate(BaseModel):
    unit_name: str
    planned_date: Optional[str] = None


class UnitUpdate(BaseModel):
    unit_name: Optional[str] = None
    planned_date: Optional[str] = None
    reading_done: Optional[int] = None
    revision_done: Optional[int] = None
    pyq_done: Optional[int] = None


class PyqCreate(BaseModel):
    paper_label: str


class StudyLogCreate(BaseModel):
    subject_id: str
    hours: float
    log_date: Optional[str] = None
    notes: Optional[str] = ""


@router.get("/overview")
def get_overview():
    from backend.database.semester_v_seed import ensure_semester_v_plan
    ensure_semester_v_plan()
    return exam_db.get_exam_overview()


@router.get("/subjects")
def list_subjects():
    from backend.database.semester_v_seed import ensure_semester_v_plan
    ensure_semester_v_plan()
    return exam_db.get_subjects()


@router.post("/subjects")
def add_subject(payload: SubjectCreate):
    if not payload.subject_name.strip():
        raise HTTPException(status_code=400, detail="Subject name is required")
    try:
        return {"success": True, "subject": exam_db.create_subject(payload.dict())}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/subjects/{subject_id}")
def update_subject(subject_id: str, payload: SubjectUpdate):
    updated = exam_db.update_subject(subject_id, payload.dict(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Subject not found")
    return {"success": True, "subject": updated}


@router.delete("/subjects/{subject_id}")
def delete_subject(subject_id: str):
    if not exam_db.delete_subject(subject_id):
        raise HTTPException(status_code=404, detail="Subject not found")
    return {"success": True}


@router.post("/subjects/{subject_id}/units")
def create_unit(subject_id: str, payload: UnitCreate):
    if not payload.unit_name.strip():
        raise HTTPException(status_code=400, detail="Unit name is required")
    return {"success": True, "unit": exam_db.add_unit(subject_id, payload.unit_name, payload.planned_date)}


@router.patch("/units/{unit_id}")
def update_unit(unit_id: str, payload: UnitUpdate):
    updated = exam_db.update_unit(unit_id, payload.dict(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Unit not found")
    return {"success": True, "unit": updated}


@router.delete("/units/{unit_id}")
def delete_unit(unit_id: str):
    if not exam_db.delete_unit(unit_id):
        raise HTTPException(status_code=404, detail="Unit not found")
    return {"success": True}


@router.post("/subjects/{subject_id}/pyqs")
def add_pyq(subject_id: str, payload: PyqCreate):
    if not payload.paper_label.strip():
        raise HTTPException(status_code=400, detail="Paper label is required")
    return {"success": True, "pyq": exam_db.add_pyq(subject_id, payload.paper_label)}


@router.patch("/pyqs/{pyq_id}/toggle")
def toggle_pyq(pyq_id: str):
    updated = exam_db.toggle_pyq(pyq_id)
    if not updated:
        raise HTTPException(status_code=404, detail="PYQ not found")
    return {"success": True, "pyq": updated}


@router.get("/planner")
def get_planner():
    return exam_db.get_planner()


@router.post("/planner/auto-generate")
def auto_generate_planner():
    res = exam_db.auto_generate_study_plan()
    return {"success": True, **res}


@router.post("/planner/shift-missed")
def shift_missed():
    moved = exam_db.shift_missed_units_to_today()
    return {"success": True, "moved_count": moved}


@router.post("/logs")
def log_study_hours(payload: StudyLogCreate):
    if payload.hours <= 0:
        raise HTTPException(status_code=400, detail="Hours must be positive")
    return {"success": True, "log": exam_db.log_study_hours(payload.subject_id, payload.hours, payload.log_date, payload.notes or "")}


class LinkSyllabusPayload(BaseModel):
    syllabus_subject: str = ""
    allow_duplicate: bool = False


@router.get("/linkable-subjects")
def get_linkable_subjects():
    from backend.database import study_planner_db
    topics = study_planner_db.get_topics()
    core_opts = ["Introduction to Microprocessors", "Microcontroller Applications"]
    seen = {c.lower() for c in core_opts}
    # Include any custom subjects (exclude the 5 non-MDM core subjects)
    fixed_core = {"compiler design", "dbms", "cao", "dss", "industrial robotics and automation"}
    custom_opts = []
    for t in topics:
        sn = (t.get("subject_name") or "").strip()
        if sn and sn.lower() not in seen and sn.lower() not in fixed_core:
            seen.add(sn.lower())
            custom_opts.append(sn)
    return {
        "presets": core_opts,
        "custom_subjects": custom_opts,
    }


@router.post("/subjects/{subject_id}/link-syllabus")
def link_subject_syllabus(subject_id: str, payload: LinkSyllabusPayload):
    from fastapi.responses import JSONResponse
    try:
        updated = exam_db.link_exam_syllabus(
            subject_id=subject_id,
            syllabus_subject=payload.syllabus_subject,
            allow_duplicate=payload.allow_duplicate,
        )
        return {"success": True, "subject": updated}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("DUPLICATE_LINK|"):
            _, conflict_id, conflict_name = msg.split("|", 2)
            return JSONResponse(
                status_code=409,
                content={
                    "detail": f"'{payload.syllabus_subject}' is already linked to {conflict_name}.",
                    "conflict_exam_id": conflict_id,
                    "conflict_exam_name": conflict_name,
                },
            )
        raise HTTPException(status_code=400, detail=msg)


@router.get("/heatmap")
def get_heatmap(days: int = Query(90, ge=30, le=180)):
    return exam_db.get_exam_heatmap(days_back=days)
