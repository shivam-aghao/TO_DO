import logging
from typing import Dict, Any, List
from backend.config import settings
from backend.database.supabase_client import get_supabase_client
from backend.database import db

logger = logging.getLogger("aira.supabase_sync")

def test_supabase_detailed() -> Dict[str, Any]:
    """Tests read, write, and RLS status on Supabase."""
    client = get_supabase_client()
    if not client:
        return {
            "status": "unconfigured",
            "message": "Supabase URL or Key is missing in backend/.env",
            "can_read": False,
            "can_write": False,
            "rls_blocking": False,
            "tables": {}
        }

    url = settings.SUPABASE_URL
    tables_to_check = ["tasks", "categories", "subjects", "study_sessions", "study_goals", "daily_productivity"]
    tables_status = {}
    can_read_tasks = False
    can_write_tasks = False
    rls_blocking = False
    write_error_msg = ""

    # 1. Check tables presence
    for t in tables_to_check:
        try:
            res = client.table(t).select("id").limit(1).execute()
            tables_status[t] = {"exists": True, "count": len(res.data)}
            if t == "tasks":
                can_read_tasks = True
        except Exception as e:
            err_str = str(e)
            if "PGRST205" in err_str or "Could not find the table" in err_str:
                tables_status[t] = {"exists": False, "error": "Table does not exist"}
            else:
                tables_status[t] = {"exists": True, "error": err_str}
                if t == "tasks":
                    can_read_tasks = True

    # 2. Test write/insert on tasks table
    test_probe_id = "00000000-0000-0000-0000-000000000001"
    user_id = getattr(settings, "DEFAULT_USER_ID", "436bf98c-0e24-49de-a83a-f9f8b3e4ea3c")
    try:
        probe_payload = {
            "id": test_probe_id,
            "user_id": user_id,
            "title": "[AIRA Probe Check]",
            "description": "Connection test probe",
            "due_date": "2026-10-23",
            "priority": "p4",
            "status": "todo"
        }
        client.table("tasks").upsert(probe_payload).execute()
        can_write_tasks = True
        # Clean up probe
        try:
            client.table("tasks").delete().eq("id", test_probe_id).execute()
        except Exception:
            pass
    except Exception as e:
        can_write_tasks = False
        write_error_msg = str(e)
        if "42501" in write_error_msg or "row-level security" in write_error_msg.lower():
            rls_blocking = True

    overall_status = "connected"
    if not can_read_tasks:
        overall_status = "error"
    elif rls_blocking:
        overall_status = "rls_restricted"
    elif can_write_tasks:
        overall_status = "fully_operational"

    return {
        "status": overall_status,
        "url": url,
        "has_service_key": bool(settings.SUPABASE_SERVICE_ROLE_KEY),
        "can_read": can_read_tasks,
        "can_write": can_write_tasks,
        "rls_blocking": rls_blocking,
        "write_error": write_error_msg,
        "tables": tables_status
    }

def sync_all_to_supabase() -> Dict[str, Any]:
    """Pushes all tasks, subjects, categories, and study sessions from SQLite to Supabase."""
    client = get_supabase_client()
    if not client:
        return {"success": False, "message": "Supabase client not initialized"}

    user_id = getattr(settings, "DEFAULT_USER_ID", "436bf98c-0e24-49de-a83a-f9f8b3e4ea3c")
    prio_map = {
        "urgent": "p1",
        "high": "p2",
        "medium": "p3",
        "low": "p4",
        "p1": "p1",
        "p2": "p2",
        "p3": "p3",
        "p4": "p4"
    }

    results = {
        "tasks": {"synced": 0, "failed": 0, "errors": []},
        "categories": {"synced": 0, "failed": 0, "errors": []},
        "subjects": {"synced": 0, "failed": 0, "errors": []},
        "study_sessions": {"synced": 0, "failed": 0, "errors": []}
    }

    # 1. Sync Categories
    categories = db.get_categories()
    for c in categories:
        try:
            payload = {
                "name": c.get("name"),
                "icon": c.get("icon", "folder"),
                "color": c.get("color", "#3b82f6"),
                "is_default": bool(c.get("is_default", False))
            }
            client.table("categories").upsert(payload, on_conflict="name").execute()
            results["categories"]["synced"] += 1
        except Exception as e:
            results["categories"]["failed"] += 1
            results["categories"]["errors"].append(str(e))

    # 2. Sync Subjects
    subjects = db.get_subjects()
    for s in subjects:
        try:
            payload = {
                "user_id": user_id,
                "name": s.get("name"),
                "icon": s.get("icon", "book"),
                "color": s.get("color", "#6366f1"),
                "description": s.get("description", ""),
                "target_weekly_hours": float(s.get("target_weekly_hours", 8.0))
            }
            client.table("subjects").upsert(payload, on_conflict="name").execute()
            results["subjects"]["synced"] += 1
        except Exception as e:
            results["subjects"]["failed"] += 1
            results["subjects"]["errors"].append(str(e))

    # 3. Sync Tasks
    tasks = db.get_tasks()
    for t in tasks:
        try:
            raw_prio = (t.get("priority") or "medium").lower()
            supa_prio = prio_map.get(raw_prio, "p3")
            is_comp = bool(t.get("completed", False)) or (t.get("status") == "completed")
            supa_status = "completed" if is_comp else ("archived" if t.get("status") == "archived" else "todo")

            payload = {
                "id": t.get("id"),
                "user_id": user_id,
                "title": t.get("title"),
                "description": t.get("description", ""),
                "due_date": t.get("task_date") or t.get("due_date"),
                "priority": supa_prio,
                "status": supa_status,
                "completed_at": t.get("completed_at")
            }
            client.table("tasks").upsert(payload).execute()
            results["tasks"]["synced"] += 1
        except Exception as e:
            results["tasks"]["failed"] += 1
            err_msg = str(e)
            if err_msg not in results["tasks"]["errors"]:
                results["tasks"]["errors"].append(err_msg)

    # 4. Sync Study Sessions
    # Map local subject IDs to remote Supabase subject IDs via subject name
    supa_sub_rows = client.table("subjects").select("id, name").execute()
    supa_name_to_id = {row["name"]: row["id"] for row in (supa_sub_rows.data or [])}
    local_id_to_name = {s.get("id"): s.get("name") for s in subjects}

    sessions = db.get_study_sessions(limit=500)
    for s in sessions:
        try:
            local_sub_id = s.get("subject_id")
            sub_name = local_id_to_name.get(local_sub_id)
            supa_sub_id = supa_name_to_id.get(sub_name)

            payload = {
                "id": s.get("id"),
                "user_id": user_id,
                "subject_id": supa_sub_id,
                "start_time": s.get("start_time"),
                "end_time": s.get("end_time"),
                "duration_minutes": s.get("duration_minutes", 0),
                "session_type": s.get("session_type", "pomodoro"),
                "notes": s.get("notes", ""),
                "completed": bool(s.get("completed", True))
            }
            client.table("study_sessions").upsert(payload).execute()
            results["study_sessions"]["synced"] += 1
        except Exception as e:
            results["study_sessions"]["failed"] += 1
            err_msg = str(e)
            if err_msg not in results["study_sessions"]["errors"]:
                results["study_sessions"]["errors"].append(err_msg)

    total_synced = (
        results["tasks"]["synced"] +
        results["categories"]["synced"] +
        results["subjects"]["synced"] +
        results["study_sessions"]["synced"]
    )
    total_failed = (
        results["tasks"]["failed"] +
        results["categories"]["failed"] +
        results["subjects"]["failed"] +
        results["study_sessions"]["failed"]
    )

    return {
        "success": total_synced > 0 or total_failed == 0,
        "total_synced": total_synced,
        "total_failed": total_failed,
        "details": results
    }
