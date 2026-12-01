import uuid
import logging
from datetime import datetime, date, timedelta, timezone
from typing import List, Dict, Any, Optional

from backend.database.db import get_connection
from backend.database.supabase_client import get_supabase_client
from backend.database.auth_context import get_effective_user_id
from backend.database import settings_db

try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))

logger = logging.getLogger("taskflow.practicals")

PRACTICAL_PERIOD_START = "2026-12-14"
PRACTICAL_PERIOD_END = "2026-12-19"

DEFAULT_CHECKLIST_ITEMS = [
    {"key": "morning", "session": "Morning", "label": "Practical experiment preparation", "done": False},
    {"key": "second", "session": "Second session", "label": "Viva questions", "done": False},
    {"key": "evening", "session": "Evening", "label": "Theory revision", "done": False},
    {"key": "night", "session": "Night", "label": "Review mistakes and pending practicals", "done": False},
]

_SB_READY_CACHE: Dict[str, bool] = {}


def ist_today() -> date:
    try:
        return datetime.now(IST_TZ).date()
    except Exception:
        return (datetime.utcnow() + timedelta(hours=5, minutes=30)).date()


def ist_now_iso() -> str:
    try:
        return datetime.now(IST_TZ).isoformat()
    except Exception:
        return (datetime.utcnow() + timedelta(hours=5, minutes=30)).isoformat()


def _sb_ready(table_name: str) -> bool:
    if table_name in _SB_READY_CACHE:
        return _SB_READY_CACHE[table_name]
    sb = get_supabase_client()
    if not sb:
        return False
    try:
        sb.table(table_name).select("id").limit(1).execute()
        _SB_READY_CACHE[table_name] = True
        return True
    except Exception:
        _SB_READY_CACHE[table_name] = False
        return False


def init_practicals_tables():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS practical_exams (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        subject_name TEXT NOT NULL,
        exam_date TEXT NOT NULL,
        exam_time TEXT DEFAULT '10:00',
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS practical_experiments (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        practical_exam_id TEXT,
        subject_name TEXT NOT NULL,
        experiment_number TEXT NOT NULL DEFAULT '1',
        experiment_name TEXT NOT NULL,
        aim TEXT DEFAULT '',
        requirements TEXT DEFAULT '',
        theory TEXT DEFAULT '',
        algorithm TEXT DEFAULT '',
        program_code TEXT DEFAULT '',
        expected_output TEXT DEFAULT '',
        result_text TEXT DEFAULT '',
        viva_questions TEXT DEFAULT '',
        exam_date TEXT,
        status TEXT NOT NULL DEFAULT 'Not Started',
        completed_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)
    conn.commit()
    conn.close()


def get_practical_exams(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    if _sb_ready("practical_exams"):
        sb = get_supabase_client()
        return sb.table("practical_exams").select("*").eq("user_id", uid).order("exam_date").execute().data or []

    init_practicals_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM practical_exams WHERE user_id = ? ORDER BY exam_date ASC", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def create_practical_exam(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    obj = {
        "id": str(uuid.uuid4()),
        "user_id": uid,
        "subject_name": data["subject_name"].strip(),
        "exam_date": data["exam_date"][:10],
        "exam_time": (data.get("exam_time") or "10:00")[:5],
        "notes": (data.get("notes") or "").strip(),
        "created_at": now_iso,
        "updated_at": now_iso,
    }
    if _sb_ready("practical_exams"):
        sb = get_supabase_client()
        res = sb.table("practical_exams").insert(obj).execute()
        return res.data[0] if res.data else obj

    init_practicals_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO practical_exams (id, user_id, subject_name, exam_date, exam_time, notes, created_at, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (obj["id"], obj["user_id"], obj["subject_name"], obj["exam_date"], obj["exam_time"], obj["notes"], obj["created_at"], obj["updated_at"]))
    conn.commit()
    conn.close()
    return obj


def delete_practical_exam(exam_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    if _sb_ready("practical_exams"):
        sb = get_supabase_client()
        res = sb.table("practical_exams").delete().eq("id", exam_id).eq("user_id", uid).execute()
        return bool(res.data)

    init_practicals_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM practical_exams WHERE id = ? AND user_id = ?", (exam_id, uid))
    changed = cur.rowcount > 0
    conn.commit()
    conn.close()
    return changed


def get_experiments(user_id: Optional[str] = None, subject_name: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    if _sb_ready("practical_experiments"):
        sb = get_supabase_client()
        q = sb.table("practical_experiments").select("*").eq("user_id", uid)
        if subject_name:
            q = q.eq("subject_name", subject_name)
        return q.order("created_at", desc=True).execute().data or []

    init_practicals_tables()
    conn = get_connection()
    cur = conn.cursor()
    if subject_name:
        cur.execute("SELECT * FROM practical_experiments WHERE user_id = ? AND subject_name = ? ORDER BY created_at DESC", (uid, subject_name))
    else:
        cur.execute("SELECT * FROM practical_experiments WHERE user_id = ? ORDER BY created_at DESC", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def create_experiment(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    status = data.get("status") or "Not Started"
    obj = {
        "id": str(uuid.uuid4()),
        "user_id": uid,
        "practical_exam_id": data.get("practical_exam_id") or None,
        "subject_name": data["subject_name"].strip(),
        "experiment_number": str(data.get("experiment_number") or "1").strip(),
        "experiment_name": data["experiment_name"].strip(),
        "aim": (data.get("aim") or "").strip(),
        "requirements": (data.get("requirements") or "").strip(),
        "theory": (data.get("theory") or "").strip(),
        "algorithm": (data.get("algorithm") or "").strip(),
        "program_code": (data.get("program_code") or "").strip(),
        "expected_output": (data.get("expected_output") or "").strip(),
        "result_text": (data.get("result_text") or "").strip(),
        "viva_questions": (data.get("viva_questions") or "").strip(),
        "exam_date": (data.get("exam_date") or "")[:10] or None,
        "status": status,
        "completed_at": now_iso if status == "Completed" else None,
        "created_at": now_iso,
        "updated_at": now_iso,
    }
    if _sb_ready("practical_experiments"):
        sb = get_supabase_client()
        res = sb.table("practical_experiments").insert(obj).execute()
        return res.data[0] if res.data else obj

    init_practicals_tables()
    conn = get_connection()
    cur = conn.cursor()
    cols = list(obj.keys())
    cur.execute(f"INSERT INTO practical_experiments ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", tuple(obj[c] for c in cols))
    conn.commit()
    conn.close()
    return obj


def update_experiment(exp_id: str, data: Dict[str, Any], user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    allowed = {
        "practical_exam_id", "subject_name", "experiment_number", "experiment_name",
        "aim", "requirements", "theory", "algorithm", "program_code",
        "expected_output", "result_text", "viva_questions", "exam_date", "status"
    }
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return None
    updates["updated_at"] = now_iso
    if "status" in updates:
        updates["completed_at"] = now_iso if updates["status"] == "Completed" else None

    if _sb_ready("practical_experiments"):
        sb = get_supabase_client()
        existing = sb.table("practical_experiments").select("id").eq("id", exp_id).eq("user_id", uid).limit(1).execute().data
        if not existing:
            return None
        res = sb.table("practical_experiments").update(updates).eq("id", exp_id).eq("user_id", uid).execute()
        return res.data[0] if res.data else None

    init_practicals_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM practical_experiments WHERE id = ? AND user_id = ?", (exp_id, uid))
    if not cur.fetchone():
        conn.close()
        return None
    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    cur.execute(f"UPDATE practical_experiments SET {set_clause} WHERE id = ? AND user_id = ?", (*updates.values(), exp_id, uid))
    conn.commit()
    cur.execute("SELECT * FROM practical_experiments WHERE id = ?", (exp_id,))
    updated = dict(cur.fetchone())
    conn.close()
    return updated


def delete_experiment(exp_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    if _sb_ready("practical_experiments"):
        sb = get_supabase_client()
        res = sb.table("practical_experiments").delete().eq("id", exp_id).eq("user_id", uid).execute()
        return bool(res.data)

    init_practicals_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM practical_experiments WHERE id = ? AND user_id = ?", (exp_id, uid))
    changed = cur.rowcount > 0
    conn.commit()
    conn.close()
    return changed


def get_practical_checklist(date_str: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    d = (date_str or ist_today().isoformat())[:10]
    prefs = settings_db.get_preferences(uid) or {}
    all_chk = prefs.get("practical_checklist") or {}
    items = all_chk.get(d) if isinstance(all_chk.get(d), list) else [dict(x) for x in DEFAULT_CHECKLIST_ITEMS]
    return {"date": d, "items": items}


def save_practical_checklist(date_str: str, items: List[Dict[str, Any]], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    d = (date_str or ist_today().isoformat())[:10]
    prefs = settings_db.get_preferences(uid) or {}
    all_chk = dict(prefs.get("practical_checklist") or {})
    clean_items = [
        {
            "key": str(it.get("key") or f"item_{i}"),
            "session": str(it.get("session") or "Session"),
            "label": str(it.get("label") or "").strip(),
            "done": bool(it.get("done", False)),
        }
        for i, it in enumerate(items)
    ]
    all_chk[d] = clean_items
    settings_db.save_preferences({"practical_checklist": all_chk}, user_id=uid)
    return {"date": d, "items": clean_items}


def get_practicals_overview(user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    exams = get_practical_exams(uid)
    experiments = get_experiments(uid)
    today_str = ist_today().isoformat()
    checklist = get_practical_checklist(today_str, user_id=uid)

    total = len(experiments)
    completed = sum(1 for e in experiments if e.get("status") == "Completed")
    pct = round((completed / total) * 100, 1) if total > 0 else 0.0

    by_subj: Dict[str, Dict[str, int]] = {}
    for e in experiments:
        sn = e.get("subject_name") or "General"
        st = by_subj.setdefault(sn, {"total": 0, "completed": 0})
        st["total"] += 1
        if e.get("status") == "Completed":
            st["completed"] += 1

    return {
        "period_start": PRACTICAL_PERIOD_START,
        "period_end": PRACTICAL_PERIOD_END,
        "total_experiments": total,
        "completed_experiments": completed,
        "pending_experiments": total - completed,
        "preparation_pct": pct,
        "subject_breakdown": [
            {
                "subject_name": k,
                "total": v["total"],
                "completed": v["completed"],
                "pct": round((v["completed"] / v["total"]) * 100, 1) if v["total"] > 0 else 0.0,
            }
            for k, v in by_subj.items()
        ],
        "exams": exams,
        "experiments": experiments,
        "today_checklist": checklist,
    }
