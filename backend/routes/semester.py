from fastapi import APIRouter
from backend.database import semester_v_seed

router = APIRouter(prefix="/api/semester", tags=["Semester V"])


@router.get("/progress")
def get_semester_progress():
    return semester_v_seed.get_semester_prep_progress()


@router.post("/sync")
def sync_semester_plan():
    res = semester_v_seed.ensure_semester_v_plan(force=True)
    return {
        "success": True,
        **res,
        "progress": semester_v_seed.get_semester_prep_progress(),
    }
