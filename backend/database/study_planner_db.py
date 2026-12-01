import uuid
from datetime import datetime, date, timedelta, timezone
from typing import List, Dict, Any, Optional
try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))

from backend.database.db import get_connection
from backend.database import exam_db, settings_db
from backend.config import settings


def ist_today() -> date:
    try:
        return datetime.now(IST_TZ).date()
    except Exception:
        return (datetime.utcnow() + timedelta(hours=5, minutes=30)).date()


def ist_now_iso() -> str:
    return datetime.now(IST_TZ).isoformat()


def init_study_planner_tables():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS study_topics (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        subject_name TEXT NOT NULL,
        unit_name TEXT DEFAULT 'Unit 1',
        chapter_title TEXT NOT NULL,
        difficulty TEXT DEFAULT 'Medium',
        status TEXT DEFAULT 'Not Started',
        notes TEXT DEFAULT '',
        important_questions TEXT DEFAULT '',
        learned_date TEXT,
        created_at TEXT NOT NULL
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS study_revisions (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        topic_id TEXT NOT NULL,
        subject_name TEXT NOT NULL,
        chapter_title TEXT NOT NULL,
        revision_number INTEGER NOT NULL,
        label TEXT NOT NULL,
        due_date TEXT NOT NULL,
        status TEXT DEFAULT 'Pending',
        completed_at TEXT,
        created_at TEXT NOT NULL,
        UNIQUE(topic_id, revision_number)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS study_plans (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        subject_name TEXT NOT NULL,
        unit_name TEXT DEFAULT '',
        chapter_title TEXT NOT NULL,
        planned_date TEXT NOT NULL,
        planned_time TEXT DEFAULT '16:00',
        target_minutes INTEGER DEFAULT 60,
        actual_minutes INTEGER DEFAULT 0,
        notes TEXT DEFAULT '',
        completed INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS mock_tests (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        subject_name TEXT NOT NULL,
        unit_name TEXT DEFAULT '',
        test_date TEXT NOT NULL,
        total_marks REAL NOT NULL,
        obtained_marks REAL NOT NULL,
        mistakes TEXT DEFAULT '',
        weak_topics TEXT DEFAULT '',
        improvement_notes TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """)
    conn.commit()
    conn.close()


def _sync_to_supabase_prefs(user_id: Optional[str] = None):
    """Mirrors study planner snapshot into user_preferences in Supabase for durable cloud persistence."""
    uid = user_id or settings.DEFAULT_USER_ID
    try:
        prefs = settings_db.get_preferences(uid)
        appearance = dict(prefs.get("appearance") or {})
        appearance["study_planner_snapshot"] = {
            "topics": get_topics(uid),
            "revisions": _get_all_revisions_raw(uid),
            "plans": get_study_plans(uid),
            "mock_tests": get_mock_tests(uid),
        }
        settings_db.save_preferences({"appearance": appearance}, uid)
    except Exception:
        pass


# --- TOPICS & AUTOMATIC REVISION GENERATION ---

def get_topics(user_id: Optional[str] = None, subject_name: Optional[str] = None) -> List[Dict[str, Any]]:
    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    if subject_name:
        cur.execute("SELECT * FROM study_topics WHERE subject_name = ? ORDER BY created_at DESC", (subject_name,))
    else:
        cur.execute("SELECT * FROM study_topics ORDER BY created_at DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def create_topic(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    init_study_planner_tables()
    tid = str(uuid.uuid4())
    uid = user_id or settings.DEFAULT_USER_ID
    now_iso = ist_now_iso()
    status = data.get("status") or "Not Started"
    learned_date = ist_today().isoformat() if status == "Completed" else None

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO study_topics (id, user_id, subject_name, unit_name, chapter_title, difficulty, status, notes, important_questions, learned_date, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        tid, uid, data["subject_name"].strip(), (data.get("unit_name") or "Unit 1").strip(),
        data["chapter_title"].strip(), data.get("difficulty") or "Medium", status,
        (data.get("notes") or "").strip(), (data.get("important_questions") or "").strip(),
        learned_date, now_iso
    ))
    conn.commit()
    conn.close()

    if status == "Completed":
        generate_revisions_for_topic(tid, uid)

    _sync_to_supabase_prefs(uid)
    return get_topic_by_id(tid)


def get_topic_by_id(topic_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM study_topics WHERE id = ?", (topic_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def update_topic(topic_id: str, updates: Dict[str, Any], user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    existing = get_topic_by_id(topic_id)
    if not existing:
        return None
    uid = user_id or settings.DEFAULT_USER_ID
    allowed = ["subject_name", "unit_name", "chapter_title", "difficulty", "status", "notes", "important_questions"]
    fields = {k: updates[k] for k in allowed if k in updates and updates[k] is not None}
    if fields.get("status") == "Completed" and not existing.get("learned_date"):
        fields["learned_date"] = ist_today().isoformat()

    if fields:
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(f"UPDATE study_topics SET {set_clause} WHERE id = ?", (*fields.values(), topic_id))
        conn.commit()
        conn.close()

    if fields.get("status") == "Completed":
        generate_revisions_for_topic(topic_id, uid)

    _sync_to_supabase_prefs(uid)
    return get_topic_by_id(topic_id)


def delete_topic(topic_id: str, user_id: Optional[str] = None) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM study_revisions WHERE topic_id = ?", (topic_id,))
    cur.execute("DELETE FROM study_topics WHERE id = ?", (topic_id,))
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    if deleted:
        _sync_to_supabase_prefs(user_id)
    return deleted


def generate_revisions_for_topic(topic_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Generates 5 spaced revisions without duplicates:
    1: Same day, 2: +1 day, 3: +3 days, 4: +7 days, 5: Final Revision (1 day before exam or exam date).
    """
    topic = get_topic_by_id(topic_id)
    if not topic:
        return []
    uid = user_id or settings.DEFAULT_USER_ID
    base_date = ist_today()
    if topic.get("learned_date"):
        try:
            base_date = datetime.strptime(topic["learned_date"][:10], "%Y-%m-%d").date()
        except Exception:
            pass

    # Find exam date for subject
    final_date = base_date + timedelta(days=14)
    for ex in exam_db.get_subjects():
        if ex["subject_name"].strip().lower() == topic["subject_name"].strip().lower():
            try:
                ed = datetime.strptime(ex["exam_date"][:10], "%Y-%m-%d").date()
                final_date = ed - timedelta(days=1) if ed > base_date else ed
            except Exception:
                pass
            break

    schedule = [
        (1, "Revision 1 (Same Day)", base_date.isoformat()),
        (2, "Revision 2 (+1 Day)", (base_date + timedelta(days=1)).isoformat()),
        (3, "Revision 3 (+3 Days)", (base_date + timedelta(days=3)).isoformat()),
        (4, "Revision 4 (+7 Days)", (base_date + timedelta(days=7)).isoformat()),
        (5, "Final Revision (Pre-Exam)", final_date.isoformat()),
    ]

    conn = get_connection()
    cur = conn.cursor()
    now_iso = ist_now_iso()
    for rev_num, label, due_str in schedule:
        cur.execute("SELECT id FROM study_revisions WHERE topic_id = ? AND revision_number = ?", (topic_id, rev_num))
        if cur.fetchone():
            continue
        cur.execute("""
        INSERT INTO study_revisions (id, user_id, topic_id, subject_name, chapter_title, revision_number, label, due_date, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
        """, (str(uuid.uuid4()), uid, topic_id, topic["subject_name"], topic["chapter_title"], rev_num, label, due_str, now_iso))
    conn.commit()
    conn.close()
    return get_revisions_grouped(uid)["all"]


# --- REVISION MANAGER ---

def _get_all_revisions_raw(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM study_revisions ORDER BY due_date ASC, revision_number ASC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_revisions_grouped(user_id: Optional[str] = None) -> Dict[str, List[Dict[str, Any]]]:
    today_str = ist_today().isoformat()
    all_revs = _get_all_revisions_raw(user_id)
    today_list, overdue_list, upcoming_list, completed_list = [], [], [], []
    for r in all_revs:
        if r.get("status") == "Completed":
            completed_list.append(r)
        elif r["due_date"] < today_str:
            overdue_list.append(r)
        elif r["due_date"] == today_str:
            today_list.append(r)
        else:
            upcoming_list.append(r)
    return {
        "today": today_list,
        "overdue": overdue_list,
        "upcoming": upcoming_list,
        "completed": completed_list,
        "all": all_revs,
    }


def complete_revision(rev_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE study_revisions SET status = 'Completed', completed_at = ? WHERE id = ?", (ist_now_iso(), rev_id))
    if cur.rowcount == 0:
        conn.close()
        return None
    conn.commit()
    cur.execute("SELECT * FROM study_revisions WHERE id = ?", (rev_id,))
    row = dict(cur.fetchone())
    conn.close()
    _sync_to_supabase_prefs(user_id)
    return row


def reschedule_revision(rev_id: str, new_date: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE study_revisions SET due_date = ?, status = 'Pending' WHERE id = ?", (new_date[:10], rev_id))
    if cur.rowcount == 0:
        conn.close()
        return None
    conn.commit()
    cur.execute("SELECT * FROM study_revisions WHERE id = ?", (rev_id,))
    row = dict(cur.fetchone())
    conn.close()
    _sync_to_supabase_prefs(user_id)
    return row


# --- DAILY STUDY PLANS ---

def get_study_plans(user_id: Optional[str] = None, planned_date: Optional[str] = None) -> List[Dict[str, Any]]:
    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    if planned_date:
        cur.execute("SELECT * FROM study_plans WHERE planned_date = ? ORDER BY planned_time ASC", (planned_date,))
    else:
        cur.execute("SELECT * FROM study_plans ORDER BY planned_date ASC, planned_time ASC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def create_study_plan(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    init_study_planner_tables()
    pid = str(uuid.uuid4())
    uid = user_id or settings.DEFAULT_USER_ID
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO study_plans (id, user_id, subject_name, unit_name, chapter_title, planned_date, planned_time, target_minutes, actual_minutes, notes, completed, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
    """, (
        pid, uid, data["subject_name"].strip(), (data.get("unit_name") or "").strip(),
        data["chapter_title"].strip(), data.get("planned_date") or ist_today().isoformat(),
        data.get("planned_time") or "16:00", int(data.get("target_minutes") or 60),
        int(data.get("actual_minutes") or 0), (data.get("notes") or "").strip(), ist_now_iso()
    ))
    conn.commit()
    cur.execute("SELECT * FROM study_plans WHERE id = ?", (pid,))
    row = dict(cur.fetchone())
    conn.close()
    _sync_to_supabase_prefs(uid)
    return row


def toggle_study_plan(plan_id: str, actual_minutes: Optional[int] = None, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM study_plans WHERE id = ?", (plan_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return None
    new_comp = 0 if row["completed"] else 1
    mins = actual_minutes if actual_minutes is not None else (row["target_minutes"] if new_comp else row["actual_minutes"])
    cur.execute("UPDATE study_plans SET completed = ?, actual_minutes = ? WHERE id = ?", (new_comp, mins, plan_id))
    conn.commit()
    cur.execute("SELECT * FROM study_plans WHERE id = ?", (plan_id,))
    updated = dict(cur.fetchone())
    conn.close()
    _sync_to_supabase_prefs(user_id)
    return updated


def delete_study_plan(plan_id: str, user_id: Optional[str] = None) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM study_plans WHERE id = ?", (plan_id,))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    if ok:
        _sync_to_supabase_prefs(user_id)
    return ok


# --- MOCK TESTS ---

def get_mock_tests(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM mock_tests ORDER BY test_date DESC, created_at DESC")
    rows = []
    for r in cur.fetchall():
        d = dict(r)
        tot = float(d.get("total_marks") or 1)
        obt = float(d.get("obtained_marks") or 0)
        d["percentage"] = round((obt / tot) * 100, 1) if tot > 0 else 0.0
        rows.append(d)
    conn.close()
    return rows


def create_mock_test(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    init_study_planner_tables()
    mid = str(uuid.uuid4())
    uid = user_id or settings.DEFAULT_USER_ID
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO mock_tests (id, user_id, subject_name, unit_name, test_date, total_marks, obtained_marks, mistakes, weak_topics, improvement_notes, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        mid, uid, data["subject_name"].strip(), (data.get("unit_name") or "").strip(),
        data.get("test_date") or ist_today().isoformat(), float(data["total_marks"]),
        float(data["obtained_marks"]), (data.get("mistakes") or "").strip(),
        (data.get("weak_topics") or "").strip(), (data.get("improvement_notes") or "").strip(),
        ist_now_iso()
    ))
    conn.commit()
    conn.close()
    _sync_to_supabase_prefs(uid)
    return next(t for t in get_mock_tests(uid) if t["id"] == mid)


def delete_mock_test(test_id: str, user_id: Optional[str] = None) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM mock_tests WHERE id = ?", (test_id,))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    if ok:
        _sync_to_supabase_prefs(user_id)
    return ok


# --- EXAM-BASED STUDY SUGGESTIONS & OVERVIEW ---

def get_exam_study_suggestions() -> List[Dict[str, Any]]:
    """Prioritizes subjects by exam proximity, remaining topics, difficulty, and pending revisions."""
    subjects = exam_db.get_subjects()
    topics = get_topics()
    revs = get_revisions_grouped()
    pending_revs = revs["overdue"] + revs["today"]

    suggestions = []
    for s in subjects:
        if s.get("days_left", 0) < 0:
            continue
        sname = s["subject_name"]
        sub_topics = [t for t in topics if t["subject_name"].lower() == sname.lower() and t["status"] != "Completed"]
        sub_revs = [r for r in pending_revs if r["subject_name"].lower() == sname.lower()]
        days_left = max(1, s.get("days_left", 1))
        hard_count = sum(1 for t in sub_topics if t.get("difficulty") == "Hard")
        priority_score = round((100.0 / days_left) + len(sub_topics) * 3 + hard_count * 4 + len(sub_revs) * 5 + (100 - s.get("readiness_pct", 0)) * 0.2, 1)

        if sub_revs:
            chapter = f"Revise: {sub_revs[0]['chapter_title']} ({sub_revs[0]['label']})"
        elif sub_topics:
            chapter = f"Study: {sub_topics[0]['chapter_title']} ({sub_topics[0]['unit_name']})"
        else:
            chapter = f"{sname} Unit & PYQ Practice"

        suggestions.append({
            "subject_name": sname,
            "exam_date": s["exam_date"],
            "days_left": s.get("days_left", 0),
            "chapter_title": chapter,
            "target_minutes": 60 if s.get("days_left", 99) <= 7 else 45,
            "priority_score": priority_score,
            "reason": f"Exam in {s.get('days_left', 0)}d • {len(sub_revs)} due revisions • {s.get('readiness_pct', 0)}% ready",
        })

    suggestions.sort(key=lambda x: x["priority_score"], reverse=True)
    return suggestions[:5]


def get_study_planner_overview() -> Dict[str, Any]:
    today_str = ist_today().isoformat()
    exams = exam_db.get_subjects()
    topics = get_topics()
    revs = get_revisions_grouped()
    plans_today = get_study_plans(planned_date=today_str)
    mocks = get_mock_tests()

    weak_topics = []
    for m in mocks:
        if m.get("weak_topics"):
            weak_topics.extend([w.strip() for w in m["weak_topics"].split(",") if w.strip()])
        elif m.get("percentage", 100) < 60:
            weak_topics.append(f"{m['subject_name']} ({m.get('unit_name') or 'General'})")

    total_chapters = len(topics)
    completed_chapters = sum(1 for t in topics if t.get("status") == "Completed")
    pending_chapters = total_chapters - completed_chapters

    # Overall preparation: combine exam unit readiness & topic completion
    if exams:
        overall_prep = round(sum(e.get("readiness_pct", 0) for e in exams) / len(exams), 1)
    elif total_chapters > 0:
        overall_prep = round((completed_chapters / total_chapters) * 100, 1)
    else:
        overall_prep = 0.0

    return {
        "today_date": today_str,
        "today_plans": plans_today,
        "today_revisions": revs["today"],
        "overdue_revisions": revs["overdue"],
        "upcoming_revisions": revs["upcoming"][:10],
        "completed_revisions_count": len(revs["completed"]),
        "total_chapters": total_chapters,
        "completed_chapters": completed_chapters,
        "pending_chapters": pending_chapters,
        "overall_preparation_pct": overall_prep,
        "weak_topics": list(dict.fromkeys(weak_topics))[:6],
        "suggestions": get_exam_study_suggestions(),
    }
