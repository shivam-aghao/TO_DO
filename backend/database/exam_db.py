import uuid
import logging
from datetime import datetime, date, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))
from typing import List, Dict, Any, Optional

def ist_today() -> date:
    try:
        return datetime.now(IST_TZ).date()
    except Exception:
        return (datetime.utcnow() + timedelta(hours=5, minutes=30)).date()
from backend.database.db import get_connection
from backend.database.supabase_client import get_supabase_client
from backend.database.auth_context import get_effective_user_id
from backend.config import settings

logger = logging.getLogger("taskflow.exams")


def init_exam_tables():
    """Initializes Semester Exam SQLite tables and seeds sample data if empty."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS exam_subjects (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        subject_name TEXT NOT NULL,
        subject_code TEXT DEFAULT '',
        exam_date TEXT NOT NULL,
        exam_time TEXT DEFAULT '10:00',
        priority TEXT DEFAULT 'High',
        target_hours REAL DEFAULT 15.0,
        studied_hours REAL DEFAULT 0.0,
        cheat_sheet TEXT DEFAULT '',
        color TEXT DEFAULT '#8B5CF6',
        created_at TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS exam_units (
        id TEXT PRIMARY KEY,
        subject_id TEXT NOT NULL,
        unit_name TEXT NOT NULL,
        planned_date TEXT,
        reading_done INTEGER DEFAULT 0,
        revision_done INTEGER DEFAULT 0,
        pyq_done INTEGER DEFAULT 0,
        completed INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS exam_study_logs (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        subject_id TEXT,
        log_date TEXT NOT NULL,
        hours REAL NOT NULL,
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS exam_pyqs (
        id TEXT PRIMARY KEY,
        subject_id TEXT NOT NULL,
        paper_label TEXT NOT NULL,
        solved INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """)

    cursor.execute("PRAGMA table_info(exam_subjects)")
    cols = {row[1] for row in cursor.fetchall()}
    if "linked_syllabus_subject" not in cols:
        cursor.execute("ALTER TABLE exam_subjects ADD COLUMN linked_syllabus_subject TEXT DEFAULT ''")

    conn.commit()
    conn.close()
    seed_semester_timetable()


SEMESTER_TIMETABLE_SEED = [
    ("2026-12-07", "OE", "Industrial Robotics & Automation (OE)", "11:00", 3, "#8B5CF6"),
    ("2026-12-09", "Foundation of Artificial Intelligence", "Foundation of Artificial Intelligence", "11:00", 3, "#06B6D4"),
    ("2026-12-21", "DBMS", "Database Management Systems", "14:00", 6, "#22D3EE"),
    ("2026-12-23", "CD", "Compiler Design (CD)", "14:00", 6, "#A78BFA"),
    ("2026-12-26", "CAO", "Computer Architecture & Organization (CAO)", "14:00", 6, "#3B82F6"),
    ("2026-12-29", "DSS", "Data Science and Statistics (DSS)", "14:00", 6, "#F59E0B"),
    ("2026-12-31", "MDM 3", "Introduction to Microprocessors", "14:00", 3, "#EC4899"),
    ("2027-01-04", "MDM 4", "Microcontroller Applications", "14:00", 3, "#10B981"),
]


def seed_semester_timetable():
    """Seeds the semester examination timetable if exam_subjects is empty."""
    existing = get_subjects()
    if existing:
        return
    for edate, name, code, etime, num_units, color in SEMESTER_TIMETABLE_SEED:
        create_subject({
            "subject_name": name,
            "subject_code": code,
            "exam_date": edate,
            "exam_time": etime,
            "priority": "High",
            "target_hours": float(num_units * 3),
            "cheat_sheet": "",
            "color": color,
            "num_units": num_units,
        })


def _compute_subject_readiness(units: List[Dict[str, Any]], pyqs: List[Dict[str, Any]]) -> float:
    if not units and not pyqs:
        return 0.0
    total_points = 0.0
    earned_points = 0.0
    for u in units:
        total_points += 3.0
        earned_points += (1.0 if u["reading_done"] else 0.0)
        earned_points += (1.0 if u["revision_done"] else 0.0)
        earned_points += (1.0 if u["pyq_done"] else 0.0)
    for p in pyqs:
        total_points += 1.5
        earned_points += (1.5 if p["solved"] else 0.0)
    return round((earned_points / total_points) * 100, 1) if total_points > 0 else 0.0


NON_MDM_SYLLABUS_ALIASES = {
    "oe": "Industrial Robotics and Automation",
    "open elective": "Industrial Robotics and Automation",
    "industrial robotics & automation (oe)": "Industrial Robotics and Automation",
    "industrial robotics and automation (oe)": "Industrial Robotics and Automation",
    "fai": "Foundation of Artificial Intelligence",
    "foundation of artificial intelligence": "Foundation of Artificial Intelligence",
    "cd": "Compiler Design",
    "compiler design (cd)": "Compiler Design",
    "dbms": "DBMS",
    "cao": "CAO",
    "computer architecture & organization (cao)": "CAO",
    "dss": "DSS",
    "data science and statistics": "DSS",
    "data science and statistics (dss)": "DSS",
    "introduction to microprocessors": "Introduction to Microprocessors",
    "microcontroller applications": "Microcontroller Applications",
}

DEFAULT_EXAM_TIME_LABELS = {
    "2026-12-07": "11 AM–1 PM",
    "2026-12-09": "11 AM–1 PM",
    "2026-12-21": "2 PM–5 PM",
    "2026-12-23": "2 PM–5 PM",
    "2026-12-26": "2 PM–5 PM",
    "2026-12-29": "2 PM–4 PM",
    "2026-12-31": "2 PM–4 PM",
    "2027-01-04": "2 PM–4 PM",
}


def _get_exam_meta_map(user_id: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    try:
        from backend.database import settings_db
        prefs = settings_db.get_preferences(user_id=user_id)
        if isinstance(prefs, dict) and isinstance(prefs.get("sem5_exam_meta"), dict):
            return prefs["sem5_exam_meta"]
    except Exception:
        pass
    return {}


def _get_mdm_links_map(user_id: Optional[str] = None) -> Dict[str, str]:
    """Reads per-user exam->syllabus link map from user_preferences (Supabase-backed with RLS)."""
    try:
        from backend.database import settings_db
        prefs = settings_db.get_preferences(user_id=user_id)
        if isinstance(prefs, dict):
            raw = prefs.get("mdm_subject_links")
            if isinstance(raw, dict):
                return {str(k): str(v or "") for k, v in raw.items()}
    except Exception:
        pass
    return {}


def _save_mdm_link_to_prefs(exam_id: str, syllabus_subject: str, user_id: Optional[str] = None) -> None:
    try:
        from backend.database import settings_db
        prefs = settings_db.get_preferences(user_id=user_id) or {}
        links = dict(prefs.get("mdm_subject_links") or {})
        if syllabus_subject:
            links[str(exam_id)] = syllabus_subject
        else:
            links.pop(str(exam_id), None)
        settings_db.save_preferences({"mdm_subject_links": links}, user_id=user_id)
    except Exception as exc:
        logger.warning(f"Failed saving mdm_subject_links to preferences: {exc}")


def _enrich_exam_subjects(subjects: List[Dict[str, Any]], units_by_sub: Dict[str, List[Dict[str, Any]]], pyqs_by_sub: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    today = ist_today()
    links_map = _get_mdm_links_map()
    exam_meta_map = _get_exam_meta_map()
    try:
        from backend.database import study_planner_db
        all_topics = study_planner_db.get_topics()
    except Exception:
        all_topics = []

    topics_by_subject: Dict[str, List[Dict[str, Any]]] = {}
    for t in all_topics:
        sname_key = (t.get("subject_name") or "").strip().lower()
        if sname_key:
            topics_by_subject.setdefault(sname_key, []).append(t)

    for subj in subjects:
        sid = subj["id"]
        units = units_by_sub.get(sid, [])
        pyqs = pyqs_by_sub.get(sid, [])
        edate_raw = (subj.get("exam_date") or "")[:10]
        subj["exam_date"] = edate_raw
        try:
            edate = datetime.strptime(edate_raw, "%Y-%m-%d").date()
            days_left = (edate - today).days
        except Exception:
            days_left = 0

        subj["units"] = units
        subj["pyqs"] = pyqs
        subj["days_left"] = days_left
        meta_ex = exam_meta_map.get(str(sid)) or {}
        subj["exam_time_end"] = meta_ex.get("end_time") or ""
        subj["exam_time_label"] = meta_ex.get("time_label") or DEFAULT_EXAM_TIME_LABELS.get(edate_raw, "")
        subj["priority_tier"] = meta_ex.get("priority_tier") or ""
        subj["readiness_pct"] = _compute_subject_readiness(units, pyqs)
        subj["completed_units"] = sum(1 for u in units if u.get("reading_done"))
        subj["total_units"] = len(units)
        if subj["readiness_pct"] >= 100 or (subj["total_units"] > 0 and subj["completed_units"] == subj["total_units"]):
            subj["prep_status"] = "Completed"
        elif subj["readiness_pct"] > 0 or (subj.get("studied_hours") or 0) > 0:
            subj["prep_status"] = "In Progress"
        else:
            subj["prep_status"] = "Not Started"

        explicit_link = (subj.get("linked_syllabus_subject") or links_map.get(str(sid)) or "").strip()
        subj["linked_syllabus_subject"] = explicit_link

        sname_low = (subj.get("subject_name") or "").strip().lower()
        is_mdm = sname_low in ("mdm 3", "mdm 4", "mdm3", "mdm4")
        resolved_syllabus = explicit_link
        if not resolved_syllabus and not is_mdm:
            if sname_low in topics_by_subject:
                resolved_syllabus = (subj.get("subject_name") or "").strip()
            elif sname_low in NON_MDM_SYLLABUS_ALIASES:
                resolved_syllabus = NON_MDM_SYLLABUS_ALIASES[sname_low]

        subj["resolved_syllabus_subject"] = resolved_syllabus
        matched_topics = topics_by_subject.get(resolved_syllabus.lower(), []) if resolved_syllabus else []

        units_grouped: Dict[str, List[Dict[str, Any]]] = {}
        for t in matched_topics:
            un = t.get("unit_name") or "Unit 1"
            units_grouped.setdefault(un, []).append(t)

        syllabus_units = []
        for uname, ulist in units_grouped.items():
            utot = len(ulist)
            ucomp = sum(1 for x in ulist if x.get("status") == "Completed")
            syllabus_units.append({
                "unit_name": uname,
                "total": utot,
                "completed": ucomp,
                "pct": round((ucomp / utot) * 100, 1) if utot > 0 else 0.0,
                "topics": [
                    {
                        "id": x["id"],
                        "chapter_title": x["chapter_title"],
                        "difficulty": x.get("difficulty", "Medium"),
                        "status": x.get("status", "Not Started"),
                    }
                    for x in ulist
                ],
            })

        tot_t = len(matched_topics)
        comp_t = sum(1 for x in matched_topics if x.get("status") == "Completed")
        subj["syllabus_units"] = syllabus_units
        subj["syllabus_progress"] = {
            "total_topics": tot_t,
            "completed_topics": comp_t,
            "preparation_pct": round((comp_t / tot_t) * 100, 1) if tot_t > 0 else 0.0,
        }
    return subjects


def link_exam_syllabus(subject_id: str, syllabus_subject: str, allow_duplicate: bool = False) -> Dict[str, Any]:
    """Links (or unlinks) an exam record (e.g. MDM 3 / MDM 4) to a syllabus subject with duplicate guard."""
    all_subs = get_subjects()
    target_exam = next((s for s in all_subs if s["id"] == subject_id), None)
    if not target_exam:
        raise LookupError("Exam subject not found")

    clean_syllabus = (syllabus_subject or "").strip()
    if clean_syllabus and not allow_duplicate:
        for other in all_subs:
            if other["id"] == subject_id:
                continue
            other_link = (other.get("linked_syllabus_subject") or other.get("resolved_syllabus_subject") or "").strip()
            if other_link and other_link.lower() == clean_syllabus.lower():
                raise ValueError(f"DUPLICATE_LINK|{other['id']}|{other['subject_name']}")

    uid = get_effective_user_id()
    _save_mdm_link_to_prefs(subject_id, clean_syllabus, user_id=uid)

    client = get_supabase_client()
    if client:
        try:
            client.table("exam_subjects").update({"linked_syllabus_subject": clean_syllabus}).eq("id", subject_id).eq("user_id", uid).execute()
        except Exception:
            pass
    else:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE exam_subjects SET linked_syllabus_subject = ? WHERE id = ?", (clean_syllabus, subject_id))
        conn.commit()
        conn.close()

    if clean_syllabus:
        try:
            from backend.database import db as core_db
            core_db.ensure_study_subject(clean_syllabus, color=target_exam.get("color") or "#8B5CF6")
        except Exception:
            pass

    return next((s for s in get_subjects() if s["id"] == subject_id), target_exam)


def get_subjects() -> List[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        try:
            uid = get_effective_user_id()
            subs = client.table("exam_subjects").select("*").eq("user_id", uid).order("exam_date").execute().data or []
            all_units = client.table("exam_units").select("*").order("created_at").execute().data or []
            all_pyqs = client.table("exam_pyqs").select("*").order("created_at").execute().data or []
            units_by_sub: Dict[str, List[Dict[str, Any]]] = {}
            for u in all_units:
                units_by_sub.setdefault(u["subject_id"], []).append(u)
            pyqs_by_sub: Dict[str, List[Dict[str, Any]]] = {}
            for p in all_pyqs:
                pyqs_by_sub.setdefault(p["subject_id"], []).append(p)
            return _enrich_exam_subjects(subs, units_by_sub, pyqs_by_sub)
        except Exception:
            pass

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM exam_subjects ORDER BY exam_date ASC")
    subjects = [dict(r) for r in cursor.fetchall()]

    units_by_sub = {}
    pyqs_by_sub = {}
    for subj in subjects:
        sid = subj["id"]
        cursor.execute("SELECT * FROM exam_units WHERE subject_id = ? ORDER BY created_at ASC", (sid,))
        units_by_sub[sid] = [dict(u) for u in cursor.fetchall()]
        cursor.execute("SELECT * FROM exam_pyqs WHERE subject_id = ? ORDER BY created_at ASC", (sid,))
        pyqs_by_sub[sid] = [dict(p) for p in cursor.fetchall()]

    conn.close()
    return _enrich_exam_subjects(subjects, units_by_sub, pyqs_by_sub)


def create_subject(data: Dict[str, Any]) -> Dict[str, Any]:
    norm_name = data["subject_name"].strip().lower()
    norm_date = (data["exam_date"] or "")[:10]
    for ex in get_subjects():
        if ex["subject_name"].strip().lower() == norm_name and (ex.get("exam_date") or "")[:10] == norm_date:
            raise ValueError(f"Exam for '{data['subject_name'].strip()}' on {norm_date} already exists.")

    sid = str(uuid.uuid4())
    uid = get_effective_user_id()
    now_str = datetime.now().isoformat()

    subject = {
        "id": sid,
        "user_id": uid,
        "subject_name": data["subject_name"].strip(),
        "subject_code": (data.get("subject_code") or "").strip(),
        "exam_date": data["exam_date"],
        "exam_time": data.get("exam_time") or "10:00",
        "priority": data.get("priority") or "High",
        "target_hours": float(data.get("target_hours") or 15.0),
        "studied_hours": float(data.get("studied_hours") or 0.0),
        "cheat_sheet": (data.get("cheat_sheet") or "").strip(),
        "color": data.get("color") or "#8B5CF6",
        "created_at": now_str,
    }

    unit_names = data.get("unit_names") or []
    num_units = int(data.get("num_units") or 0)
    if not unit_names and num_units > 0:
        unit_names = [f"Unit {i}" for i in range(1, num_units + 1)]

    client = get_supabase_client()
    if client:
        client.table("exam_subjects").insert(subject).execute()
        for uname in unit_names:
            if uname.strip():
                client.table("exam_units").insert({
                    "id": str(uuid.uuid4()),
                    "subject_id": sid,
                    "unit_name": uname.strip(),
                    "planned_date": None,
                    "reading_done": False,
                    "revision_done": False,
                    "pyq_done": False,
                    "completed": False,
                    "created_at": now_str,
                }).execute()
        return next((s for s in get_subjects() if s["id"] == sid), subject)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO exam_subjects (id, user_id, subject_name, subject_code, exam_date, exam_time, priority, target_hours, studied_hours, cheat_sheet, color, created_at)
    VALUES (:id, :user_id, :subject_name, :subject_code, :exam_date, :exam_time, :priority, :target_hours, :studied_hours, :cheat_sheet, :color, :created_at)
    """, subject)

    for uname in unit_names:
        if uname.strip():
            cursor.execute("""
            INSERT INTO exam_units (id, subject_id, unit_name, planned_date, reading_done, revision_done, pyq_done, completed, created_at)
            VALUES (?, ?, ?, NULL, 0, 0, 0, 0, ?)
            """, (str(uuid.uuid4()), sid, uname.strip(), now_str))

    conn.commit()
    conn.close()
    return next((s for s in get_subjects() if s["id"] == sid), {})


def update_subject(subject_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        existing_res = client.table("exam_subjects").select("*").eq("id", subject_id).eq("user_id", get_effective_user_id()).limit(1).execute()
        if not existing_res.data:
            return None
        existing = existing_res.data[0]
        upd = {
            "subject_name": data.get("subject_name", existing["subject_name"]).strip(),
            "subject_code": data.get("subject_code", existing.get("subject_code") or "").strip(),
            "exam_date": data.get("exam_date", existing["exam_date"]),
            "exam_time": data.get("exam_time", existing.get("exam_time") or "10:00"),
            "priority": data.get("priority", existing.get("priority") or "High"),
            "target_hours": float(data.get("target_hours", existing.get("target_hours") or 15.0)),
            "cheat_sheet": data.get("cheat_sheet", existing.get("cheat_sheet") or ""),
            "color": data.get("color", existing.get("color") or "#8B5CF6"),
        }
        client.table("exam_subjects").update(upd).eq("id", subject_id).execute()
        return next((s for s in get_subjects() if s["id"] == subject_id), None)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM exam_subjects WHERE id = ?", (subject_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    existing = dict(row)

    cursor.execute("""
    UPDATE exam_subjects SET
        subject_name = ?,
        subject_code = ?,
        exam_date = ?,
        exam_time = ?,
        priority = ?,
        target_hours = ?,
        cheat_sheet = ?,
        color = ?
    WHERE id = ?
    """, (
        data.get("subject_name", existing["subject_name"]).strip(),
        data.get("subject_code", existing["subject_code"]).strip(),
        data.get("exam_date", existing["exam_date"]),
        data.get("exam_time", existing["exam_time"]),
        data.get("priority", existing["priority"]),
        float(data.get("target_hours", existing["target_hours"])),
        data.get("cheat_sheet", existing["cheat_sheet"]),
        data.get("color", existing["color"]),
        subject_id
    ))
    conn.commit()
    conn.close()
    return next((s for s in get_subjects() if s["id"] == subject_id), None)


def delete_subject(subject_id: str) -> bool:
    client = get_supabase_client()
    if client:
        client.table("exam_units").delete().eq("subject_id", subject_id).execute()
        client.table("exam_pyqs").delete().eq("subject_id", subject_id).execute()
        client.table("exam_study_logs").delete().eq("subject_id", subject_id).execute()
        res = client.table("exam_subjects").delete().eq("id", subject_id).eq("user_id", get_effective_user_id()).execute()
        return bool(res.data)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM exam_units WHERE subject_id = ?", (subject_id,))
    cursor.execute("DELETE FROM exam_pyqs WHERE subject_id = ?", (subject_id,))
    cursor.execute("DELETE FROM exam_study_logs WHERE subject_id = ?", (subject_id,))
    cursor.execute("DELETE FROM exam_subjects WHERE id = ?", (subject_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def add_unit(subject_id: str, unit_name: str, planned_date: Optional[str] = None) -> Dict[str, Any]:
    uid = str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    unit = {
        "id": uid,
        "subject_id": subject_id,
        "unit_name": unit_name.strip(),
        "planned_date": planned_date,
        "reading_done": False,
        "revision_done": False,
        "pyq_done": False,
        "completed": False,
        "created_at": now_str,
    }
    client = get_supabase_client()
    if client:
        res = client.table("exam_units").insert(unit).execute()
        return res.data[0] if res.data else unit

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO exam_units (id, subject_id, unit_name, planned_date, reading_done, revision_done, pyq_done, completed, created_at)
    VALUES (?, ?, ?, ?, 0, 0, 0, 0, ?)
    """, (uid, subject_id, unit_name.strip(), planned_date, now_str))
    conn.commit()
    cursor.execute("SELECT * FROM exam_units WHERE id = ?", (uid,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


def update_unit(unit_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        existing_res = client.table("exam_units").select("*").eq("id", unit_id).limit(1).execute()
        if not existing_res.data:
            return None
        existing = existing_res.data[0]
        reading = bool(data["reading_done"]) if "reading_done" in data else bool(existing.get("reading_done"))
        revision = bool(data["revision_done"]) if "revision_done" in data else bool(existing.get("revision_done"))
        pyq = bool(data["pyq_done"]) if "pyq_done" in data else bool(existing.get("pyq_done"))
        planned = data["planned_date"] if "planned_date" in data else existing.get("planned_date")
        uname = data.get("unit_name", existing["unit_name"]).strip()
        completed = bool(reading and revision)
        upd = {
            "unit_name": uname,
            "planned_date": planned,
            "reading_done": reading,
            "revision_done": revision,
            "pyq_done": pyq,
            "completed": completed,
        }
        res = client.table("exam_units").update(upd).eq("id", unit_id).execute()
        return res.data[0] if res.data else {**existing, **upd}

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM exam_units WHERE id = ?", (unit_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    existing = dict(row)

    reading = int(data["reading_done"]) if "reading_done" in data else existing["reading_done"]
    revision = int(data["revision_done"]) if "revision_done" in data else existing["revision_done"]
    pyq = int(data["pyq_done"]) if "pyq_done" in data else existing["pyq_done"]
    planned = data["planned_date"] if "planned_date" in data else existing["planned_date"]
    uname = data.get("unit_name", existing["unit_name"]).strip()
    completed = 1 if (reading and revision) else 0

    cursor.execute("""
    UPDATE exam_units SET
        unit_name = ?,
        planned_date = ?,
        reading_done = ?,
        revision_done = ?,
        pyq_done = ?,
        completed = ?
    WHERE id = ?
    """, (uname, planned, reading, revision, pyq, completed, unit_id))
    conn.commit()
    cursor.execute("SELECT * FROM exam_units WHERE id = ?", (unit_id,))
    updated = dict(cursor.fetchone())
    conn.close()
    return updated


def delete_unit(unit_id: str) -> bool:
    client = get_supabase_client()
    if client:
        res = client.table("exam_units").delete().eq("id", unit_id).execute()
        return bool(res.data)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM exam_units WHERE id = ?", (unit_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def add_pyq(subject_id: str, paper_label: str) -> Dict[str, Any]:
    pid = str(uuid.uuid4())
    now_str = datetime.now().isoformat()
    pyq = {
        "id": pid,
        "subject_id": subject_id,
        "paper_label": paper_label.strip(),
        "solved": False,
        "created_at": now_str,
    }
    client = get_supabase_client()
    if client:
        res = client.table("exam_pyqs").insert(pyq).execute()
        return res.data[0] if res.data else pyq

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO exam_pyqs (id, subject_id, paper_label, solved, created_at)
    VALUES (?, ?, ?, 0, ?)
    """, (pid, subject_id, paper_label.strip(), now_str))
    conn.commit()
    cursor.execute("SELECT * FROM exam_pyqs WHERE id = ?", (pid,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


def toggle_pyq(pyq_id: str) -> Optional[Dict[str, Any]]:
    client = get_supabase_client()
    if client:
        existing_res = client.table("exam_pyqs").select("*").eq("id", pyq_id).limit(1).execute()
        if not existing_res.data:
            return None
        row = existing_res.data[0]
        new_val = not bool(row.get("solved"))
        res = client.table("exam_pyqs").update({"solved": new_val}).eq("id", pyq_id).execute()
        return res.data[0] if res.data else {**row, "solved": new_val}

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM exam_pyqs WHERE id = ?", (pyq_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    new_val = 0 if row["solved"] == 1 else 1
    cursor.execute("UPDATE exam_pyqs SET solved = ? WHERE id = ?", (new_val, pyq_id))
    conn.commit()
    cursor.execute("SELECT * FROM exam_pyqs WHERE id = ?", (pyq_id,))
    updated = dict(cursor.fetchone())
    conn.close()
    return updated


def auto_generate_study_plan() -> Dict[str, Any]:
    """Distributes unfinished units evenly across days between today and exam_date - 1."""
    subjects = get_subjects()
    today = ist_today()
    conn = get_connection()
    cursor = conn.cursor()
    scheduled_count = 0

    for subj in subjects:
        try:
            edate = datetime.strptime(subj["exam_date"], "%Y-%m-%d").date()
        except Exception:
            continue

        if edate < today:
            continue

        # Leave 1 day before exam for revision if possible
        last_study_day = edate - timedelta(days=1) if (edate - today).days >= 2 else edate
        available_days = max((last_study_day - today).days + 1, 1)

        pending_units = [u for u in subj["units"] if not u["reading_done"] or not u["revision_done"]]
        for idx, unit in enumerate(pending_units):
            day_offset = int((idx / max(len(pending_units), 1)) * available_days)
            target_dt = (today + timedelta(days=day_offset)).isoformat()
            cursor.execute("UPDATE exam_units SET planned_date = ? WHERE id = ?", (target_dt, unit["id"]))
            scheduled_count += 1

    conn.commit()
    conn.close()
    return {"scheduled_units": scheduled_count}


def shift_missed_units_to_today() -> int:
    """Moves any overdue unfinished units from past dates to today."""
    today_str = date.today().isoformat()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    UPDATE exam_units
    SET planned_date = ?
    WHERE planned_date IS NOT NULL
      AND planned_date < ?
      AND (reading_done = 0 OR revision_done = 0)
    """, (today_str, today_str))
    moved = cursor.rowcount
    conn.commit()
    conn.close()
    return moved


def get_planner() -> Dict[str, Any]:
    """Returns date-wise planned units plus overdue count."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT u.*, s.subject_name, s.subject_code, s.exam_date, s.color
    FROM exam_units u
    JOIN exam_subjects s ON u.subject_id = s.id
    WHERE u.planned_date IS NOT NULL
    ORDER BY u.planned_date ASC, s.exam_date ASC
    """)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()

    today_str = date.today().isoformat()
    overdue = []
    today_items = []
    upcoming_by_date: Dict[str, List[Dict[str, Any]]] = {}

    for r in rows:
        is_done = bool(r["reading_done"] and r["revision_done"])
        pdate = r["planned_date"]
        if pdate < today_str and not is_done:
            overdue.append(r)
        elif pdate == today_str:
            today_items.append(r)
        elif pdate > today_str:
            upcoming_by_date.setdefault(pdate, []).append(r)

    return {
        "today_date": today_str,
        "overdue": overdue,
        "today": today_items,
        "upcoming": [{"date": d, "units": items} for d, items in sorted(upcoming_by_date.items())]
    }


def log_study_hours(subject_id: str, hours: float, log_date: Optional[str] = None, notes: str = "") -> Dict[str, Any]:
    lid = str(uuid.uuid4())
    uid = get_effective_user_id()
    ldate = log_date or date.today().isoformat()
    now_str = datetime.now().isoformat()
    log_row = {
        "id": lid,
        "user_id": uid,
        "subject_id": subject_id,
        "log_date": ldate,
        "hours": float(hours),
        "notes": notes.strip(),
        "created_at": now_str,
    }
    client = get_supabase_client()
    if client:
        client.table("exam_study_logs").insert(log_row).execute()
        sub_res = client.table("exam_subjects").select("studied_hours").eq("id", subject_id).limit(1).execute()
        if sub_res.data:
            new_h = float(sub_res.data[0].get("studied_hours") or 0.0) + float(hours)
            client.table("exam_subjects").update({"studied_hours": new_h}).eq("id", subject_id).execute()
        return {"id": lid, "subject_id": subject_id, "log_date": ldate, "hours": float(hours), "notes": notes}

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO exam_study_logs (id, user_id, subject_id, log_date, hours, notes, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (lid, uid, subject_id, ldate, float(hours), notes.strip(), now_str))

    cursor.execute("""
    UPDATE exam_subjects SET studied_hours = studied_hours + ? WHERE id = ?
    """, (float(hours), subject_id))

    conn.commit()
    conn.close()
    return {"id": lid, "subject_id": subject_id, "log_date": ldate, "hours": float(hours), "notes": notes}


def calculate_exam_streak() -> Dict[str, Any]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT log_date FROM exam_study_logs ORDER BY log_date DESC")
    distinct_dates = set(r[0] for r in cursor.fetchall())
    conn.close()

    today = ist_today()
    today_str = today.isoformat()
    yesterday_str = (today - timedelta(days=1)).isoformat()

    current_streak = 0
    curr = today if today_str in distinct_dates else (today - timedelta(days=1) if yesterday_str in distinct_dates else None)
    if curr:
        while curr.isoformat() in distinct_dates:
            current_streak += 1
            curr -= timedelta(days=1)

    sorted_dates = sorted([datetime.strptime(d, "%Y-%m-%d").date() for d in distinct_dates])
    best_streak = 0
    temp = 0
    prev = None
    for d in sorted_dates:
        temp = temp + 1 if (prev and d == prev + timedelta(days=1)) else 1
        prev = d
        best_streak = max(best_streak, temp)

    start_of_week = today - timedelta(days=today.weekday())
    labels = ["M", "T", "W", "T", "F", "S", "S"]
    week_activity = []
    for i in range(7):
        d_str = (start_of_week + timedelta(days=i)).isoformat()
        week_activity.append({
            "day": labels[i],
            "date": d_str,
            "active": d_str in distinct_dates,
            "is_today": d_str == today_str
        })

    return {
        "current_streak": current_streak,
        "best_streak": best_streak,
        "week_activity": week_activity
    }


def get_exam_heatmap(days_back: int = 90) -> List[Dict[str, Any]]:
    today = ist_today()
    start_date = today - timedelta(days=days_back)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT log_date, SUM(hours) as total_hrs
    FROM exam_study_logs
    WHERE log_date >= ?
    GROUP BY log_date
    """, (start_date.isoformat(),))
    hours_map = {r[0]: round(r[1], 1) for r in cursor.fetchall()}
    conn.close()

    cells = []
    for i in range(days_back + 1):
        d = start_date + timedelta(days=i)
        d_str = d.isoformat()
        hrs = hours_map.get(d_str, 0.0)
        if hrs == 0:
            lvl = 0
        elif hrs < 1.5:
            lvl = 1
        elif hrs < 3.0:
            lvl = 2
        elif hrs < 5.0:
            lvl = 3
        else:
            lvl = 4
        cells.append({
            "date": d_str,
            "hours": hrs,
            "level": lvl,
            "formatted_date": d.strftime("%b %d, %Y")
        })
    return cells


def get_exam_overview() -> Dict[str, Any]:
    subjects = get_subjects()
    streak = calculate_exam_streak()

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COALESCE(SUM(hours), 0) FROM exam_study_logs")
    total_hours = round(cursor.fetchone()[0], 1)
    conn.close()

    upcoming = [s for s in subjects if s["days_left"] >= 0]
    completed_exams = [s for s in subjects if s["days_left"] < 0]
    nearest = upcoming[0] if upcoming else (subjects[0] if subjects else None)

    avg_readiness = round(sum(s["readiness_pct"] for s in subjects) / len(subjects), 1) if subjects else 0.0

    # Dynamic AIRA Exam Insight
    if nearest:
        pending_u = [u["unit_name"] for u in nearest["units"] if not u["reading_done"]]
        focus_unit = pending_u[0] if pending_u else "Full Syllabus Revision & PYQs"
        if nearest["days_left"] == 0:
            urgency_msg = f"Your {nearest['subject_name']} exam is TODAY at {nearest['exam_time']}!"
        elif nearest["days_left"] == 1:
            urgency_msg = f"Your {nearest['subject_name']} exam is TOMORROW ({nearest['readiness_pct']}% ready)."
        else:
            urgency_msg = f"Your nearest exam is {nearest['subject_name']} in {nearest['days_left']} days ({nearest['readiness_pct']}% ready)."

        lowest_subj = min(upcoming, key=lambda x: x["readiness_pct"]) if upcoming else nearest
        rec_msg = f"Focus on {focus_unit} for {nearest['subject_name']} today, and boost {lowest_subj['subject_name']} ({lowest_subj['readiness_pct']}% ready)."
    else:
        urgency_msg = "No exam subjects added yet."
        rec_msg = "Click '+ Add Subject' to enter your semester exam timetable and units."

    return {
        "total_subjects": len(subjects),
        "completed_exams": len(completed_exams),
        "remaining_exams": len(upcoming),
        "overall_readiness": avg_readiness,
        "total_hours_logged": total_hours,
        "nearest_exam": {
            "id": nearest["id"],
            "subject_name": nearest["subject_name"],
            "subject_code": nearest.get("subject_code", ""),
            "days_left": nearest["days_left"],
            "exam_date": nearest["exam_date"],
            "exam_time": nearest.get("exam_time", "10:00"),
            "readiness_pct": nearest["readiness_pct"],
            "prep_status": nearest.get("prep_status", "Not Started"),
        } if nearest else None,
        "upcoming_exams": [
            {
                "id": s["id"],
                "subject_name": s["subject_name"],
                "subject_code": s.get("subject_code", ""),
                "exam_date": s["exam_date"],
                "exam_time": s.get("exam_time", "10:00"),
                "days_left": s["days_left"],
                "readiness_pct": s["readiness_pct"],
                "prep_status": s.get("prep_status", "Not Started"),
                "color": s.get("color", "#8B5CF6"),
            }
            for s in upcoming
        ],
        "streak": streak,
        "insight": {
            "summary": urgency_msg,
            "recommendation": rec_msg
        }
    }


def seed_default_exam_data_if_empty():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM exam_subjects")
    if cursor.fetchone()[0] > 0:
        conn.close()
        return

    today = ist_today()
    uid = get_effective_user_id()
    now_str = datetime.now().isoformat()

    sample_subjects = [
        {
            "id": str(uuid.uuid4()), "name": "Operating Systems", "code": "CS-501",
            "date": (today + timedelta(days=4)).isoformat(), "time": "10:00",
            "priority": "Critical", "target": 18.0, "studied": 11.5, "color": "#8B5CF6",
            "cheat": "Banker's Algorithm: Need = Max - Allocation.\nPage Faults: Belady's anomaly occurs in FIFO, not LRU/Optimal.",
            "units": [
                ("Unit 1: Process Management & Scheduling", 0, 1, 1, 1),
                ("Unit 2: CPU Scheduling & Synchronization", 0, 1, 1, 0),
                ("Unit 3: Deadlocks & Banker's Algorithm", 1, 1, 0, 0),
                ("Unit 4: Virtual Memory & Paging", 2, 0, 0, 0),
                ("Unit 5: Disk Scheduling & File Systems", 3, 0, 0, 0),
            ],
            "pyqs": [("2024 End-Sem Paper", 1), ("2023 End-Sem Paper", 0)]
        },
        {
            "id": str(uuid.uuid4()), "name": "Database Management Systems", "code": "CS-502",
            "date": (today + timedelta(days=8)).isoformat(), "time": "10:00",
            "priority": "High", "target": 16.0, "studied": 8.0, "color": "#22D3EE",
            "cheat": "BCNF: Every determinant is a superkey.\nACID: Atomicity, Consistency, Isolation, Durability. 2PL guarantees conflict serializability.",
            "units": [
                ("Unit 1: ER Model & Relational Algebra", 0, 1, 1, 1),
                ("Unit 2: SQL Queries & Joins", 1, 1, 0, 0),
                ("Unit 3: Normalization (1NF to BCNF)", 2, 0, 0, 0),
                ("Unit 4: Transactions & Concurrency (2PL)", 4, 0, 0, 0),
                ("Unit 5: B+ Trees & Indexing", 6, 0, 0, 0),
            ],
            "pyqs": [("2024 End-Sem Paper", 0), ("2023 End-Sem Paper", 0)]
        },
        {
            "id": str(uuid.uuid4()), "name": "Computer Networks", "code": "CS-503",
            "date": (today + timedelta(days=12)).isoformat(), "time": "14:00",
            "priority": "High", "target": 14.0, "studied": 5.5, "color": "#EC4899",
            "cheat": "OSI 7 Layers: Physical, Data Link, Network, Transport, Session, Presentation, Application.\nTCP 3-Way Handshake: SYN -> SYN-ACK -> ACK.",
            "units": [
                ("Unit 1: OSI & TCP/IP Reference Models", 1, 1, 0, 0),
                ("Unit 2: Data Link Layer & MAC Protocols", 3, 0, 0, 0),
                ("Unit 3: IP Addressing, Subnetting & Routing", 5, 0, 0, 0),
                ("Unit 4: TCP Congestion Control & UDP", 8, 0, 0, 0),
            ],
            "pyqs": [("2024 End-Sem Paper", 0)]
        },
        {
            "id": str(uuid.uuid4()), "name": "Theory of Computation", "code": "CS-504",
            "date": (today + timedelta(days=16)).isoformat(), "time": "10:00",
            "priority": "Medium", "target": 15.0, "studied": 4.0, "color": "#10B981",
            "cheat": "Pumping Lemma is used to prove a language is NOT regular / NOT context-free.\nHalting Problem is undecidable.",
            "units": [
                ("Unit 1: DFA, NFA & Regular Expressions", 2, 1, 0, 0),
                ("Unit 2: Context-Free Grammars & PDA", 6, 0, 0, 0),
                ("Unit 3: Turing Machines & Decidability", 10, 0, 0, 0),
            ],
            "pyqs": [("2024 End-Sem Paper", 0)]
        }
    ]

    for s in sample_subjects:
        cursor.execute("""
        INSERT INTO exam_subjects (id, user_id, subject_name, subject_code, exam_date, exam_time, priority, target_hours, studied_hours, cheat_sheet, color, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (s["id"], uid, s["name"], s["code"], s["date"], s["time"], s["priority"], s["target"], s["studied"], s["cheat"], s["color"], now_str))

        for uname, day_off, r_done, rev_done, p_done in s["units"]:
            pdate = (today + timedelta(days=day_off)).isoformat()
            cursor.execute("""
            INSERT INTO exam_units (id, subject_id, unit_name, planned_date, reading_done, revision_done, pyq_done, completed, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (str(uuid.uuid4()), s["id"], uname, pdate, r_done, rev_done, p_done, 1 if (r_done and rev_done) else 0, now_str))

        for plabel, solved in s["pyqs"]:
            cursor.execute("""
            INSERT INTO exam_pyqs (id, subject_id, paper_label, solved, created_at)
            VALUES (?, ?, ?, ?, ?)
            """, (str(uuid.uuid4()), s["id"], plabel, solved, now_str))

    # Seed 6-day recent study streak logs
    for d_off in range(6):
        ldate = (today - timedelta(days=d_off)).isoformat()
        subj_id = sample_subjects[d_off % len(sample_subjects)]["id"]
        cursor.execute("""
        INSERT INTO exam_study_logs (id, user_id, subject_id, log_date, hours, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (str(uuid.uuid4()), uid, subj_id, ldate, 2.5 if d_off % 2 == 0 else 3.0, "Exam syllabus & PYQ practice", now_str))

    conn.commit()
    conn.close()
    logger.info("Seeded baseline Semester Exam subjects and planner.")
