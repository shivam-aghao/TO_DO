import uuid
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from backend.database import courses_db, db, settings_db, study_planner_db
from backend.database.auth_context import get_effective_user_id

try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))

logger = logging.getLogger("taskflow.smart_sync")

# Suggested semantic mappings: (lecture title substring, suggested DBMS label, unit keyword, DBMS topic keyword)
SUGGESTED_OVERLAP_RULES: List[Tuple[str, str, str, str]] = [
    ("starting with sql", "Introduction to SQL", "sql", "sql"),
    ("sql (part 2)", "SQL Queries, Functions, Joins", "sql", "join"),
    ("node with sql", "SQL Operations and Database Connectivity", "sql", "sql"),
    ("installation of mongodb", "NoSQL Database", "nosql", "nosql"),
    ("mongodb (part 1)", "MongoDB Fundamentals", "nosql", "mongodb"),
    ("mongodb (part 2)", "MongoDB CRUD Operations", "nosql", "crud"),
    ("mongodb with express", "MongoDB Integration", "nosql", "mongodb"),
    ("database relationships", "Relational Database Design", "relational", "normalization"),
    ("project - phase", "Practical Database Application", "sql", "transaction"),
]


def _ist_now_iso() -> str:
    try:
        return datetime.now(IST_TZ).isoformat()
    except Exception:
        return (datetime.utcnow() + timedelta(hours=5, minutes=30)).isoformat()


def _ist_today_str() -> str:
    try:
        return datetime.now(IST_TZ).date().isoformat()
    except Exception:
        return (datetime.utcnow() + timedelta(hours=5, minutes=30)).date().isoformat()


def _get_saved_links(uid: str) -> List[Dict[str, Any]]:
    prefs = settings_db.get_preferences(uid) or {}
    raw = prefs.get("course_syllabus_links")
    return list(raw) if isinstance(raw, list) else []


def _save_links(uid: str, links: List[Dict[str, Any]]) -> None:
    settings_db.save_preferences({"course_syllabus_links": links}, user_id=uid)


def _find_matching_dbms_topic(dbms_topics: List[Dict[str, Any]], unit_kw: str, topic_kw: str, fallback_label: str) -> Optional[Dict[str, Any]]:
    for t in dbms_topics:
        ct = (t.get("chapter_title") or "").lower()
        un = (t.get("unit_name") or "").lower()
        if topic_kw in ct:
            return t
        if unit_kw in un and topic_kw in (ct + " " + un):
            return t
    for t in dbms_topics:
        if unit_kw in (t.get("unit_name") or "").lower():
            return t
    return dbms_topics[0] if dbms_topics else None


def get_smart_combined_dashboard(user_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Computes Smart Combined Learning matches, analytics (without double-counting sessions),
    and combined study planner recommendations strictly for the authenticated user.
    """
    uid = get_effective_user_id(user_id)
    user_courses = courses_db.get_courses(user_id=uid)
    user_lectures = courses_db._get_all_lectures_raw(uid)
    dbms_topics = study_planner_db.get_topics(user_id=uid, subject_name="DBMS")
    saved_links = _get_saved_links(uid)

    lec_by_id = {l["id"]: l for l in user_lectures}
    topic_by_id = {t["id"]: t for t in dbms_topics}
    course_by_id = {c["id"]: c for c in user_courses}

    saved_by_lec: Dict[str, Dict[str, Any]] = {}
    for lk in saved_links:
        if lk.get("lecture_id"):
            saved_by_lec[lk["lecture_id"]] = lk

    matches: List[Dict[str, Any]] = []
    seen_lec_ids = set()

    # 1. Include user's saved/confirmed/removed links first
    for lk in saved_links:
        lid = lk.get("lecture_id")
        if lk.get("match_status") == "Removed":
            seen_lec_ids.add(lid)
            continue
        lec = lec_by_id.get(lid)
        if not lec:
            continue
        seen_lec_ids.add(lid)
        t = topic_by_id.get(lk.get("topic_id"))
        c = course_by_id.get(lec.get("course_id"))
        matches.append({
            "id": lk["id"],
            "course_id": lec.get("course_id"),
            "course_name": c["name"] if c else (lec.get("course_name") or "Course"),
            "lecture_id": lid,
            "lecture_number": lec.get("lecture_number"),
            "lecture_title": lec.get("title"),
            "lecture_status": lec.get("status", "Pending"),
            "topic_id": lk.get("topic_id"),
            "subject_name": lk.get("subject_name", "DBMS"),
            "unit_name": (t.get("unit_name") if t else lk.get("unit_name")) or "DBMS",
            "syllabus_topic_title": (t.get("chapter_title") if t else lk.get("syllabus_topic_title")) or "",
            "topic_status": t.get("status", "Not Started") if t else "Not Started",
            "match_status": lk.get("match_status", "Confirmed"),
            "saved_minutes": int(lk.get("saved_minutes") or 0),
            "estimated_time_saved_minutes": int(lec.get("estimated_minutes") or 75),
            "notes": lk.get("notes", ""),
            "is_suggested": False,
        })

    # 2. Auto-detect suggested overlapping topics for this user's own lectures (never auto-confirmed)
    for lec in user_lectures:
        if lec["id"] in seen_lec_ids:
            continue
        title_low = (lec.get("title") or "").strip().lower()
        for pat, label, ukw, tkw in SUGGESTED_OVERLAP_RULES:
            if pat in title_low:
                matched_t = _find_matching_dbms_topic(dbms_topics, ukw, tkw, label)
                c = course_by_id.get(lec.get("course_id"))
                matches.append({
                    "id": f"sug_{lec['id']}",
                    "course_id": lec.get("course_id"),
                    "course_name": c["name"] if c else (lec.get("course_name") or "Course"),
                    "lecture_id": lec["id"],
                    "lecture_number": lec.get("lecture_number"),
                    "lecture_title": lec.get("title"),
                    "lecture_status": lec.get("status", "Pending"),
                    "topic_id": matched_t["id"] if matched_t else None,
                    "subject_name": "DBMS",
                    "unit_name": matched_t.get("unit_name", "DBMS") if matched_t else "DBMS",
                    "syllabus_topic_title": label if not matched_t else f"{label} ({matched_t['chapter_title']})",
                    "topic_status": matched_t.get("status", "Not Started") if matched_t else "Not Started",
                    "match_status": "Suggested",
                    "saved_minutes": 0,
                    "estimated_time_saved_minutes": int(lec.get("estimated_minutes") or 75),
                    "notes": "",
                    "is_suggested": True,
                })
                break

    # 3. Analytics (single-counted study sessions!)
    sessions = db.get_study_sessions(limit=200)
    total_study_mins = sum(int(s.get("duration_minutes") or 0) for s in sessions)
    duplicate_avoided_mins = sum(int(m.get("saved_minutes") or 0) for m in matches)
    est_potential_saved_mins = sum(int(m.get("estimated_time_saved_minutes") or 0) for m in matches)

    total_course_lecs = len(user_lectures)
    comp_course_lecs = sum(1 for l in user_lectures if l.get("status") == "Completed")
    course_pct = round((comp_course_lecs / total_course_lecs) * 100, 1) if total_course_lecs > 0 else 0.0

    total_dbms = len(dbms_topics)
    comp_dbms = sum(1 for t in dbms_topics if t.get("status") == "Completed")
    dbms_pct = round((comp_dbms / total_dbms) * 100, 1) if total_dbms > 0 else 0.0

    covered_topic_ids = {m["topic_id"] for m in matches if m.get("topic_id") and m.get("match_status") in ("Confirmed", "Completed")}
    uncovered_dbms = [
        {
            "id": t["id"],
            "unit_name": t.get("unit_name"),
            "chapter_title": t.get("chapter_title"),
            "status": t.get("status", "Not Started"),
            "difficulty": t.get("difficulty", "Medium"),
            "needs_exam_revision": True,
        }
        for t in dbms_topics
        if t.get("status") != "Completed" and t["id"] not in covered_topic_ids
    ]

    # 4. Combined Study Planner blocks (one block for overlaps + separate blocks for uncovered DBMS subtopics)
    combined_planner = []
    for m in matches:
        if m.get("lecture_status") != "Completed":
            combined_planner.append({
                "kind": "combined_overlap",
                "title": f"{m['course_name']} #{m['lecture_number']} ({m['lecture_title']}) + DBMS: {m['syllabus_topic_title']}",
                "estimated_minutes": m["estimated_time_saved_minutes"],
                "match_status": m["match_status"],
            })
    for u in uncovered_dbms[:8]:
        combined_planner.append({
            "kind": "dbms_only",
            "title": f"DBMS Exam Focus: {u['chapter_title']} ({u['unit_name']})",
            "estimated_minutes": 45,
            "match_status": u["status"],
        })

    return {
        "matches": matches,
        "analytics": {
            "total_combined_study_hours": round(total_study_mins / 60.0, 1),
            "course_progress_pct": course_pct,
            "dbms_coverage_pct": dbms_pct,
            "duplicate_time_avoided_minutes": duplicate_avoided_mins,
            "estimated_time_saved_hours": round(est_potential_saved_mins / 60.0, 1),
            "remaining_uncovered_dbms_count": len(uncovered_dbms),
        },
        "uncovered_dbms_topics": uncovered_dbms[:25],
        "combined_planner_blocks": combined_planner[:15],
        "dbms_topics": [{"id": t["id"], "unit_name": t["unit_name"], "chapter_title": t["chapter_title"], "status": t["status"]} for t in dbms_topics],
        "user_lectures": [{"id": l["id"], "course_id": l.get("course_id"), "lecture_number": l.get("lecture_number"), "title": l.get("title")} for l in user_lectures],
    }


def upsert_smart_link(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = get_effective_user_id(user_id)
    lid = data["lecture_id"]
    lecs = courses_db._get_all_lectures_raw(uid)
    lec = next((l for l in lecs if l["id"] == lid), None)
    if not lec:
        raise LookupError("Lecture not found in your account")

    topic_id = data.get("topic_id") or None
    unit_name = data.get("unit_name") or ""
    topic_title = (data.get("syllabus_topic_title") or "").strip()
    if topic_id:
        t = study_planner_db.get_topic_by_id(topic_id, user_id=uid)
        if not t:
            raise LookupError("DBMS topic not found in your account")
        unit_name = t.get("unit_name") or unit_name
        if not topic_title:
            topic_title = t.get("chapter_title") or ""

    links = _get_saved_links(uid)
    now_iso = _ist_now_iso()
    existing_idx = next((i for i, lk in enumerate(links) if lk.get("lecture_id") == lid), None)
    obj = {
        "id": links[existing_idx]["id"] if existing_idx is not None else str(uuid.uuid4()),
        "user_id": uid,
        "course_id": lec.get("course_id"),
        "lecture_id": lid,
        "topic_id": topic_id,
        "subject_name": data.get("subject_name") or "DBMS",
        "unit_name": unit_name,
        "syllabus_topic_title": topic_title or "DBMS Overlapping Topic",
        "match_status": data.get("match_status") or "Confirmed",
        "saved_minutes": int(links[existing_idx].get("saved_minutes", 0)) if existing_idx is not None else 0,
        "notes": (data.get("notes") or "").strip(),
        "updated_at": now_iso,
    }
    if existing_idx is not None:
        links[existing_idx] = obj
    else:
        links.append(obj)
    _save_links(uid, links)
    return obj


def remove_smart_link(link_or_lecture_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    links = _get_saved_links(uid)
    now_iso = _ist_now_iso()

    # If it's a suggested id (`sug_<lecture_id>`), store a Removed tombstone so it stays dismissed
    if link_or_lecture_id.startswith("sug_"):
        lid = link_or_lecture_id[4:]
        lecs = courses_db._get_all_lectures_raw(uid)
        if not any(l["id"] == lid for l in lecs):
            return False
        links = [lk for lk in links if lk.get("lecture_id") != lid]
        links.append({
            "id": str(uuid.uuid4()),
            "user_id": uid,
            "lecture_id": lid,
            "match_status": "Removed",
            "updated_at": now_iso,
        })
        _save_links(uid, links)
        return True

    for i, lk in enumerate(links):
        if lk.get("id") == link_or_lecture_id or lk.get("lecture_id") == link_or_lecture_id:
            links[i]["match_status"] = "Removed"
            links[i]["updated_at"] = now_iso
            _save_links(uid, links)
            return True
    return False


def log_combined_study_session(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Logs ONE shared study session (never double-counted), and updates both
    the course lecture and the linked DBMS syllabus topic progress.
    """
    uid = get_effective_user_id(user_id)
    lid = data["lecture_id"]
    mins = max(5, min(600, int(data.get("duration_minutes") or 60)))
    lecs = courses_db._get_all_lectures_raw(uid)
    lec = next((l for l in lecs if l["id"] == lid), None)
    if not lec:
        raise LookupError("Lecture not found in your account")

    topic_id = data.get("topic_id") or None
    if topic_id:
        t = study_planner_db.get_topic_by_id(topic_id, user_id=uid)
        if not t:
            raise LookupError("DBMS topic not found in your account")

    # 1. Create ONE study session (so total study time is counted once!)
    session = db.create_study_session({
        "user_id": uid,
        "duration_minutes": mins,
        "session_type": "pomodoro",
        "session_date": _ist_today_str(),
        "completed": True,
        "notes": f"[Combined] {lec.get('title')} + DBMS: {data.get('syllabus_topic_title') or 'Related Topic'}",
    })

    # 2. Update course lecture (duration + optional completion)
    new_dur = int(lec.get("actual_duration_minutes") or 0) + mins
    lec_patch: Dict[str, Any] = {"actual_duration_minutes": new_dur}
    if data.get("complete_lecture", True):
        lec_patch["status"] = "Completed"
    updated_lec = courses_db.update_lecture_full(lid, lec_patch, user_id=uid)

    # 3. Update DBMS topic coverage (never auto-completes entire DBMS unit!)
    coverage = data.get("dbms_coverage_status") or "Partially Covered"
    updated_topic = None
    if topic_id:
        topic_status = "Completed" if coverage == "Completed" else "In Progress"
        updated_topic = study_planner_db.update_topic(topic_id, {"status": topic_status}, user_id=uid)

    # 4. Save/update smart link & record duplicate study time avoided
    links = _get_saved_links(uid)
    existing_idx = next((i for i, lk in enumerate(links) if lk.get("lecture_id") == lid), None)
    saved_before = int(links[existing_idx].get("saved_minutes", 0)) if existing_idx is not None else 0
    link_obj = upsert_smart_link({
        "lecture_id": lid,
        "topic_id": topic_id,
        "subject_name": "DBMS",
        "syllabus_topic_title": data.get("syllabus_topic_title") or "",
        "match_status": coverage if coverage in ("Partially Covered", "Completed") else "Confirmed",
        "notes": data.get("notes") or "",
    }, user_id=uid)
    links = _get_saved_links(uid)
    for lk in links:
        if lk["id"] == link_obj["id"]:
            lk["saved_minutes"] = saved_before + mins
    _save_links(uid, links)

    return {
        "success": True,
        "session": session,
        "counted_minutes": mins,
        "avoided_duplicate_minutes": mins,
        "updated_lecture": updated_lec,
        "updated_topic": updated_topic,
    }
