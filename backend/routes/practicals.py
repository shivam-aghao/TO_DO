from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from backend.database import practicals_db

router = APIRouter(prefix="/api/practicals", tags=["practicals"])


class PracticalExamIn(BaseModel):
    subject_name: str
    exam_date: str
    exam_time: Optional[str] = "10:00"
    notes: Optional[str] = ""


class ExperimentIn(BaseModel):
    practical_exam_id: Optional[str] = None
    subject_name: str
    experiment_number: Optional[str] = "1"
    experiment_name: str
    aim: Optional[str] = ""
    requirements: Optional[str] = ""
    theory: Optional[str] = ""
    algorithm: Optional[str] = ""
    program_code: Optional[str] = ""
    expected_output: Optional[str] = ""
    result_text: Optional[str] = ""
    viva_questions: Optional[str] = ""
    exam_date: Optional[str] = None
    status: Optional[str] = "Not Started"


class ExperimentUpdateIn(BaseModel):
    practical_exam_id: Optional[str] = None
    subject_name: Optional[str] = None
    experiment_number: Optional[str] = None
    experiment_name: Optional[str] = None
    aim: Optional[str] = None
    requirements: Optional[str] = None
    theory: Optional[str] = None
    algorithm: Optional[str] = None
    program_code: Optional[str] = None
    expected_output: Optional[str] = None
    result_text: Optional[str] = None
    viva_questions: Optional[str] = None
    exam_date: Optional[str] = None
    status: Optional[str] = None


class ChecklistItemIn(BaseModel):
    key: str
    session: str
    label: str
    done: bool


class ChecklistSaveIn(BaseModel):
    date: str
    items: List[ChecklistItemIn]


@router.get("/overview")
def get_overview():
    return practicals_db.get_practicals_overview()


@router.get("/exams")
def list_practical_exams():
    return practicals_db.get_practical_exams()


@router.post("/exams", status_code=201)
def create_practical_exam(payload: PracticalExamIn):
    if not payload.subject_name.strip():
        raise HTTPException(status_code=400, detail="Practical subject name is required")
    return practicals_db.create_practical_exam(payload.model_dump())


@router.delete("/exams/{exam_id}")
def delete_practical_exam(exam_id: str):
    if not practicals_db.delete_practical_exam(exam_id):
        raise HTTPException(status_code=404, detail="Practical exam not found")
    return {"success": True}


@router.get("/experiments")
def list_experiments(subject_name: Optional[str] = Query(None)):
    return practicals_db.get_experiments(subject_name=subject_name)


@router.post("/experiments", status_code=201)
def create_experiment(payload: ExperimentIn):
    if not payload.subject_name.strip() or not payload.experiment_name.strip():
        raise HTTPException(status_code=400, detail="Subject name and experiment name are required")
    return practicals_db.create_experiment(payload.model_dump())


@router.put("/experiments/{exp_id}")
def update_experiment(exp_id: str, payload: ExperimentUpdateIn):
    updated = practicals_db.update_experiment(exp_id, payload.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return updated


@router.delete("/experiments/{exp_id}")
def delete_experiment(exp_id: str):
    if not practicals_db.delete_experiment(exp_id):
        raise HTTPException(status_code=404, detail="Experiment not found")
    return {"success": True}


@router.get("/checklist")
def get_checklist(date_str: Optional[str] = Query(None)):
    return practicals_db.get_practical_checklist(date_str=date_str)


@router.put("/checklist")
def save_checklist(payload: ChecklistSaveIn):
    return practicals_db.save_practical_checklist(payload.date, [i.model_dump() for i in payload.items])
