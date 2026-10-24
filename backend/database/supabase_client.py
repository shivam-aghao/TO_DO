import logging
from typing import Optional
from supabase import create_client, Client
from backend.config import settings

logger = logging.getLogger("taskflow.supabase")

_supabase_client: Optional[Client] = None
_is_connected: bool = False

def get_supabase_client() -> Optional[Client]:
    global _supabase_client, _is_connected
    if _supabase_client is not None:
        return _supabase_client
    
    if settings.SUPABASE_URL and (settings.SUPABASE_KEY or settings.SUPABASE_SERVICE_ROLE_KEY):
        try:
            key_to_use = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_KEY
            _supabase_client = create_client(settings.SUPABASE_URL, key_to_use)
            _is_connected = True
            logger.info("Connected to Supabase client successfully")
            return _supabase_client
        except Exception as e:
            logger.warning(f"Could not initialize Supabase client: {e}")
            _is_connected = False
            return None
    return None

def check_supabase_health() -> dict:
    client = get_supabase_client()
    if not client:
        return {"status": "unconfigured", "message": "Supabase URL or Key not set"}
    try:
        res = client.table("tasks").select("id").limit(1).execute()
        return {
            "status": "connected",
            "url": settings.SUPABASE_URL,
            "message": "Connected to Supabase PostgreSQL",
            "tables_accessible": True
        }
    except Exception as e:
        err_msg = str(e)
        rls_error = "row-level security" in err_msg.lower() or "42501" in err_msg
        return {
            "status": "rls_restricted" if rls_error else "error",
            "url": settings.SUPABASE_URL,
            "message": err_msg,
            "rls_warning": rls_error
        }

