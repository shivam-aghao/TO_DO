from fastapi import APIRouter, Query
from backend.services import analytics_service

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])

@router.get("")
def get_analytics(days: int = Query(30, description="7, 30, 90, 365")):
    return analytics_service.get_analytics(days=days)

@router.get("/heatmap")
def get_heatmap():
    return analytics_service.get_heatmap_matrix(days=365)

