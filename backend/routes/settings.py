from fastapi import APIRouter, HTTPException
from backend.models.schemas import CategoryCreate, CategoryResponse
from backend.database import db
from backend.database.supabase_client import check_supabase_health
from backend.config import settings

router = APIRouter(prefix="/api/settings", tags=["Settings"])

@router.get("/profile")
def get_profile():
    return {
        "name": settings.USER_NAME,
        "email": settings.USER_EMAIL,
        "daily_target": settings.DAILY_TARGET_TASKS,
        "streak_min_tasks": settings.STREAK_MIN_TASKS
    }

@router.put("/profile")
def update_profile(data: dict):
    if "name" in data:
        settings.USER_NAME = data["name"]
    if "email" in data:
        settings.USER_EMAIL = data["email"]
    if "daily_target" in data:
        settings.DAILY_TARGET_TASKS = int(data["daily_target"])
    if "streak_min_tasks" in data:
        settings.STREAK_MIN_TASKS = int(data["streak_min_tasks"])
    return {
        "success": True,
        "profile": {
            "name": settings.USER_NAME,
            "email": settings.USER_EMAIL,
            "daily_target": settings.DAILY_TARGET_TASKS,
            "streak_min_tasks": settings.STREAK_MIN_TASKS
        }
    }

@router.get("/categories")
def list_categories():
    return db.get_categories()

@router.post("/categories")
def add_category(cat: CategoryCreate):
    created = db.create_category(name=cat.name, icon=cat.icon, color=cat.color)
    return created

@router.delete("/categories/{cat_id}")
def remove_category(cat_id: str):
    success = db.delete_category(cat_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot delete default category or category not found")
    return {"success": True}

@router.get("/database-status")
def database_status():
    from backend.services.supabase_sync_service import test_supabase_detailed
    supa = test_supabase_detailed()
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM tasks")
    total_local_tasks = cursor.fetchone()[0]
    conn.close()

    return {
        "supabase": supa,
        "local_storage": {
            "status": "active",
            "file": "backend/data/taskflow.db",
            "total_tasks_stored": total_local_tasks
        }
    }

@router.get("/supabase/test")
def test_supabase_route():
    from backend.services.supabase_sync_service import test_supabase_detailed
    return test_supabase_detailed()

@router.post("/supabase/sync")
def sync_supabase_route():
    from backend.services.supabase_sync_service import sync_all_to_supabase
    return sync_all_to_supabase()

@router.get("/supabase/schema-sql")
def get_schema_sql():
    schema_path = settings.BASE_DIR / "database" / "schema.sql"
    if schema_path.exists():
        return {"sql": schema_path.read_text(encoding="utf-8")}
    return {"sql": ""}

@router.post("/supabase/save-service-key")
def save_service_key(payload: dict):
    service_key = (payload.get("service_role_key") or "").strip()
    if not service_key:
        raise HTTPException(status_code=400, detail="Service role key cannot be empty")

    env_path = settings.BASE_DIR / ".env"
    content = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    
    # Update or add SUPABASE_SERVICE_ROLE_KEY
    if "SUPABASE_SERVICE_ROLE_KEY=" in content:
        lines = []
        for line in content.splitlines():
            if line.startswith("SUPABASE_SERVICE_ROLE_KEY="):
                lines.append(f"SUPABASE_SERVICE_ROLE_KEY={service_key}")
            else:
                lines.append(line)
        new_content = "\n".join(lines) + "\n"
    else:
        new_content = content.rstrip() + f"\nSUPABASE_SERVICE_ROLE_KEY={service_key}\n"

    env_path.write_text(new_content, encoding="utf-8")
    settings.SUPABASE_SERVICE_ROLE_KEY = service_key

    # Reconnect client
    import backend.database.supabase_client as sc
    sc._supabase_client = None
    sc.get_supabase_client()

    from backend.services.supabase_sync_service import test_supabase_detailed
    return {
        "success": True,
        "message": "Service role key saved. Connection updated.",
        "status": test_supabase_detailed()
    }

@router.post("/clear-data")
def clear_all_data():
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks")
    conn.commit()
    conn.close()
    return {"success": True, "message": "All tasks cleared"}

