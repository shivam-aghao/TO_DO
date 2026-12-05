from fastapi import APIRouter, HTTPException, UploadFile, File, Query, Response
from typing import Optional, List
from backend.models.schemas import TaskCreate, TaskUpdate, TaskResponse, CSVImportResult
from backend.database import db
from backend.services import task_service

router = APIRouter(prefix="/api/tasks", tags=["Tasks"])

@router.get("", response_model=List[TaskResponse])
def get_tasks(
    status: Optional[str] = Query(None, description="all, pending, in_progress, completed, overdue, today, upcoming"),
    priority: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    subject: Optional[str] = Query(None),
    task_type: Optional[str] = Query(None),
    task_date: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sort_by: str = Query("time", description="priority, time, created, status")
):
    from backend.database.semester_v_seed import ensure_semester_v_plan
    ensure_semester_v_plan()
    return db.get_tasks(
        status=status,
        priority=priority,
        category=category,
        task_date=task_date,
        search=search,
        sort_by=sort_by,
        subject=subject,
        task_type=task_type,
    )

@router.post("", response_model=TaskResponse, status_code=201)
def create_task(task_in: TaskCreate):
    created = db.create_task(task_in.model_dump())
    return created

@router.get("/export-csv")
def export_csv():
    csv_data = task_service.export_tasks_as_csv()
    return Response(
        content=csv_data.encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=aira_export.csv"}
    )

@router.get("/sample-csv")
def sample_csv():
    sample = (
        "title,description,date,start_time,end_time,priority,category,notes\n"
        "Complete DSA Assignment,Practice tree & graph algorithms,today,10:00,11:30,High,Study,Due by midnight\n"
        "Build FastAPI Backend,Implement REST endpoints & CORS,today,14:00,16:00,Urgent,Coding,Check documentation\n"
        "Leg Day Workout,Squats and Romanian deadlifts,today,18:00,19:15,Medium,Gym,Hydrate well\n"
        "Review College Project,Prepare presentation slides,tomorrow,11:00,12:30,High,College,Coordinate with team\n"
        "Read 20 pages of Book,Personal development reading,tomorrow,21:00,21:45,Low,Personal,Deep work\n"
    )
    return Response(
        content=sample,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sample_tasks.csv"}
    )

@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: str):
    task = db.get_task_by_id(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@router.put("/{task_id}", response_model=TaskResponse)
def update_task(task_id: str, updates: TaskUpdate):
    data = {k: v for k, v in updates.model_dump().items() if v is not None}
    updated = db.update_task(task_id, data)
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")
    return updated

@router.delete("/{task_id}")
def delete_task(task_id: str):
    success = db.delete_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"success": True, "message": "Task deleted"}

@router.patch("/{task_id}/toggle-complete", response_model=TaskResponse)
def toggle_task_complete(task_id: str):
    updated = db.toggle_complete(task_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")
    return updated

@router.patch("/{task_id}/toggle-focus", response_model=TaskResponse)
def toggle_task_focus(task_id: str):
    updated = db.toggle_focus(task_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")
    return updated

@router.post("/upload-csv", response_model=CSVImportResult)
async def upload_tasks_csv(file: UploadFile = File(...)):
    filename = (file.filename or "").lower()
    if not filename.endswith((".csv", ".txt")):
        raise HTTPException(status_code=400, detail="Only CSV files are allowed.")

    contents = await file.read()
    if not contents or not contents.strip():
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    content_str = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            content_str = contents.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if content_str is None:
        content_str = contents.decode("latin-1", errors="ignore")

    imported, skipped, errors, sample_tasks = task_service.import_tasks_from_csv(content_str)
    return {
        "success": imported > 0,
        "imported_count": imported,
        "skipped_count": skipped,
        "errors": errors,
        "sample_tasks": sample_tasks
    }

