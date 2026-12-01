import contextvars
import hashlib
import time
from typing import Optional, Dict, Any
from backend.config import settings
from backend.database.supabase_client import get_supabase_client

_current_user_id: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("aira_current_user_id", default=None)
_token_cache: Dict[str, tuple[str, float]] = {}
_CACHE_TTL_SECONDS = 60.0


def set_current_user_id(user_id: Optional[str]):
    return _current_user_id.set(user_id)


def reset_current_user_id(token):
    _current_user_id.reset(token)


def get_effective_user_id(explicit_user_id: Optional[str] = None) -> str:
    """
    Returns the verified authenticated user_id for the current request.
    Falls back to DEFAULT_USER_ID only when no request user context is active.
    """
    ctx_uid = _current_user_id.get()
    if ctx_uid:
        return ctx_uid
    if explicit_user_id:
        return explicit_user_id
    return settings.DEFAULT_USER_ID


def resolve_user_from_bearer(auth_header: Optional[str]) -> Optional[Dict[str, Any]]:
    """
    Verifies a Bearer token against Supabase Auth (with short in-memory cache)
    or recognized owner/demo session tokens. Returns {"id": ..., "email": ..., "name": ...} or None.
    """
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None

    # Owner / demo / local session tokens
    if token in (
        f"demo_active_token_{settings.DEFAULT_USER_ID}",
        f"mock_session_token_{settings.DEFAULT_USER_ID}",
        "local_session_active",
    ):
        return {
            "id": settings.DEFAULT_USER_ID,
            "email": settings.USER_EMAIL,
            "name": settings.USER_NAME or "Shivam",
        }

    # Check TTL cache for real Supabase JWTs
    t_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    cached = _token_cache.get(t_hash)
    now = time.time()
    if cached and (now - cached[1]) < _CACHE_TTL_SECONDS:
        return {"id": cached[0]}

    client = get_supabase_client()
    if not client:
        return None
    try:
        res = client.auth.get_user(token)
        u = getattr(res, "user", None)
        if u and getattr(u, "id", None):
            _token_cache[t_hash] = (u.id, now)
            meta = getattr(u, "user_metadata", None) or {}
            return {
                "id": u.id,
                "email": getattr(u, "email", None),
                "name": meta.get("full_name") or meta.get("name") or (getattr(u, "email", "") or "User").split("@")[0].capitalize(),
            }
    except Exception:
        return None
    return None
