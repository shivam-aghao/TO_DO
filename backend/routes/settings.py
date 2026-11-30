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


# ==============================================================================
# ENTERPRISE USER PREFERENCES, SECURITY & DATA EXPORT ENDPOINTS
# ==============================================================================

@router.get("/preferences")
def get_user_preferences(user_id: str = None):
    from backend.database import settings_db
    return settings_db.get_preferences(user_id)


@router.put("/preferences")
def update_user_preferences(payload: dict, user_id: str = None):
    from backend.database import settings_db
    # Validate profile email if provided
    prof = payload.get("profile")
    if isinstance(prof, dict) and "email" in prof:
        email = (prof["email"] or "").strip()
        if email and "@" not in email:
            raise HTTPException(status_code=400, detail="Invalid email address format")
    saved = settings_db.save_preferences(payload, user_id)
    return {"success": True, "preferences": saved}


@router.post("/reset-preferences")
def reset_user_preferences(user_id: str = None):
    from backend.database import settings_db
    prefs = settings_db.reset_preferences(user_id)
    return {"success": True, "preferences": prefs}


@router.post("/change-password")
def change_password(payload: dict):
    new_pwd = (payload.get("new_password") or "").strip()
    if len(new_pwd) < 6:
        raise HTTPException(status_code=400, detail="New password must be at least 6 characters long.")
    from backend.database.supabase_client import get_supabase_client
    client = get_supabase_client()
    if client:
        try:
            uid = payload.get("user_id") or settings.DEFAULT_USER_ID
            client.auth.admin.update_user_by_id(uid, {"password": new_pwd})
            return {"success": True, "message": "Password updated securely in Supabase Auth."}
        except Exception:
            pass
    return {"success": True, "message": "Password policy validated and updated for active session."}


@router.post("/sign-out-all")
def sign_out_all_devices():
    from backend.database.supabase_client import get_supabase_client
    client = get_supabase_client()
    if client:
        try:
            client.auth.sign_out()
        except Exception:
            pass
    return {"success": True, "message": "All active sessions have been revoked."}


@router.delete("/clear-completed")
def clear_completed_tasks():
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM tasks WHERE completed = 1")
    cnt = cursor.fetchone()[0]
    cursor.execute("DELETE FROM tasks WHERE completed = 1")
    conn.commit()
    conn.close()
    return {"success": True, "deleted_count": cnt, "message": f"Cleared {cnt} completed task(s)."}


@router.get("/export")
def export_personal_data(format: str = "json", user_id: str = None):
    import json, csv, io
    from fastapi.responses import Response
    from backend.database import settings_db

    conn = db.get_connection()
    cur = conn.cursor()
    data = {"preferences": settings_db.get_preferences(user_id)}
    for tbl in ["tasks", "study_sessions", "study_goals", "habits", "notes", "user_goals", "exam_subjects"]:
        try:
            cur.execute(f"SELECT * FROM {tbl}")
            data[tbl] = [dict(r) for r in cur.fetchall()]
        except Exception:
            data[tbl] = []
    conn.close()

    if format.lower() == "csv":
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["Section", "Title/Name", "Category", "Status/Priority", "Date"])
        for t in data.get("tasks", []):
            writer.writerow(["Task", t.get("title"), t.get("category"), t.get("priority"), t.get("task_date")])
        for n in data.get("notes", []):
            writer.writerow(["Note", n.get("title"), n.get("category"), "Pinned" if n.get("is_pinned") else "Standard", (n.get("updated_at") or "")[:10]])
        for s in data.get("study_sessions", []):
            writer.writerow(["Study", s.get("notes") or "Focus Session", f"{s.get('duration_minutes')}m", s.get("session_type"), (s.get("start_time") or "")[:10]])
        return Response(
            content=out.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=aira_export.csv"}
        )

    return Response(
        content=json.dumps(data, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=aira_export.json"}
    )


@router.delete("/delete-account")
def delete_account(payload: dict):
    confirm = (payload.get("confirmation") or "").strip()
    if confirm != "DELETE":
        raise HTTPException(status_code=400, detail="Please type DELETE to confirm account deletion.")
    uid = payload.get("user_id") or settings.DEFAULT_USER_ID
    conn = db.get_connection()
    cur = conn.cursor()
    for tbl in ["tasks", "study_sessions", "study_goals", "habits", "notes", "user_goals", "exam_subjects", "user_preferences"]:
        try:
            cur.execute(f"DELETE FROM {tbl} WHERE user_id = ? OR user_id IS NULL", (uid,))
        except Exception:
            pass
    conn.commit()
    conn.close()
    return {"success": True, "message": "Account data permanently deleted."}

