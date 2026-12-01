import uuid
from datetime import datetime, date, timedelta, timezone
from typing import List, Dict, Any, Optional
try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))

from backend.database.db import get_connection
from backend.database import exam_db
from backend.database.supabase_client import get_supabase_client
from backend.database.syllabus_seed import SEMESTER_SYLLABUS
from backend.database.auth_context import get_effective_user_id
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
    _hydrate_from_supabase_prefs()
    seed_syllabus_topics()


def _hydrate_from_supabase_prefs(user_id: Optional[str] = None):
    """Restores study planner records from Supabase user_preferences when local SQLite is empty (e.g. Vercel cold start)."""
    uid = get_effective_user_id(user_id)
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM study_topics")
        if cur.fetchone()[0] > 0:
            conn.close()
            return
        prefs = settings_db.get_preferences(uid)
        snap = (prefs.get("appearance") or {}).get("study_planner_snapshot")
        if not snap:
            conn.close()
            return
        for t in snap.get("topics") or []:
            cur.execute("""
            INSERT OR IGNORE INTO study_topics (id, user_id, subject_name, unit_name, chapter_title, difficulty, status, notes, important_questions, learned_date, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (t["id"], t.get("user_id") or uid, t["subject_name"], t.get("unit_name", "Unit 1"), t["chapter_title"], t.get("difficulty", "Medium"), t.get("status", "Not Started"), t.get("notes", ""), t.get("important_questions", ""), t.get("learned_date"), t.get("created_at") or ist_now_iso()))
        for r in snap.get("revisions") or []:
            cur.execute("""
            INSERT OR IGNORE INTO study_revisions (id, user_id, topic_id, subject_name, chapter_title, revision_number, label, due_date, status, completed_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (r["id"], r.get("user_id") or uid, r["topic_id"], r["subject_name"], r["chapter_title"], r["revision_number"], r["label"], r["due_date"], r.get("status", "Pending"), r.get("completed_at"), r.get("created_at") or ist_now_iso()))
        for p in snap.get("plans") or []:
            cur.execute("""
            INSERT OR IGNORE INTO study_plans (id, user_id, subject_name, unit_name, chapter_title, planned_date, planned_time, target_minutes, actual_minutes, notes, completed, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (p["id"], p.get("user_id") or uid, p["subject_name"], p.get("unit_name", ""), p["chapter_title"], p["planned_date"], p.get("planned_time", "16:00"), p.get("target_minutes", 60), p.get("actual_minutes", 0), p.get("notes", ""), p.get("completed", 0), p.get("created_at") or ist_now_iso()))
        for m in snap.get("mock_tests") or []:
            cur.execute("""
            INSERT OR IGNORE INTO mock_tests (id, user_id, subject_name, unit_name, test_date, total_marks, obtained_marks, mistakes, weak_topics, improvement_notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (m["id"], m.get("user_id") or uid, m["subject_name"], m.get("unit_name", ""), m["test_date"], m["total_marks"], m["obtained_marks"], m.get("mistakes", ""), m.get("weak_topics", ""), m.get("improvement_notes", ""), m.get("created_at") or ist_now_iso()))
        conn.commit()
        conn.close()
    except Exception:
        pass


def seed_syllabus_topics(user_id: Optional[str] = None):
    """Seeds all 7 subjects, 33 units, and 261 exact syllabus topics idempotently without overwriting."""
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()

    sb = _sb_ready("study_topics")
    if sb:
        rows = sb.table("study_topics").select("subject_name, unit_name, chapter_title").eq("user_id", uid).execute().data or []
        existing = {(r["subject_name"].strip().lower(), r["unit_name"].strip().lower(), r["chapter_title"].strip().lower()) for r in rows}
        to_insert = []
        for subj in SEMESTER_SYLLABUS:
            sname = subj["subject_name"]
            for unit_name, topics in subj["units"]:
                for t_title in topics:
                    key = (sname.lower(), unit_name.lower(), t_title.lower())
                    if key in existing:
                        continue
                    to_insert.append({
                        "id": str(uuid.uuid4()),
                        "user_id": uid,
                        "subject_name": sname,
                        "unit_name": unit_name,
                        "chapter_title": t_title,
                        "difficulty": "Medium",
                        "status": "Not Started",
                        "notes": "",
                        "important_questions": "",
                        "learned_date": None,
                        "created_at": now_iso,
                    })
                    existing.add(key)
        for i in range(0, len(to_insert), 100):
            sb.table("study_topics").insert(to_insert[i : i + 100]).execute()
        return

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT subject_name, unit_name, chapter_title FROM study_topics WHERE user_id = ?", (uid,))
    existing = {(r["subject_name"].strip().lower(), r["unit_name"].strip().lower(), r["chapter_title"].strip().lower()) for r in cur.fetchall()}

    for subj in SEMESTER_SYLLABUS:
        sname = subj["subject_name"]
        for unit_name, topics in subj["units"]:
            for t_title in topics:
                key = (sname.lower(), unit_name.lower(), t_title.lower())
                if key in existing:
                    continue
                cur.execute("""
                INSERT INTO study_topics (id, user_id, subject_name, unit_name, chapter_title, difficulty, status, notes, important_questions, learned_date, created_at)
                VALUES (?, ?, ?, ?, ?, 'Medium', 'Not Started', '', '', NULL, ?)
                """, (str(uuid.uuid4()), uid, sname, unit_name, t_title, now_iso))
                existing.add(key)
    conn.commit()
    conn.close()


def _sync_to_supabase_prefs(user_id: Optional[str] = None):
    """Deprecated no-op: Phase 3 uses dedicated Supabase tables instead of user_preferences."""
    return


def _sb_ready(tbl: str):
    """Returns Supabase client if dedicated table exists, else None (graceful SQLite fallback)."""
    client = get_supabase_client()
    if not client:
        return None
    try:
        client.table(tbl).select("id").limit(1).execute()
        return client
    except Exception:
        return None


# --- TOPICS & AUTOMATIC REVISION GENERATION ---

def get_topics(user_id: Optional[str] = None, subject_name: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_topics")
    if sb:
        q = sb.table("study_topics").select("*").eq("user_id", uid)
        if subject_name:
            q = q.eq("subject_name", subject_name)
        return q.order("created_at", desc=True).execute().data or []

    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    if subject_name:
        cur.execute("SELECT * FROM study_topics WHERE user_id = ? AND subject_name = ? ORDER BY created_at DESC", (uid, subject_name))
    else:
        cur.execute("SELECT * FROM study_topics WHERE user_id = ? ORDER BY created_at DESC", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def create_topic(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    tid = str(uuid.uuid4())
    uid = get_effective_user_id(user_id)
    now_iso = ist_now_iso()
    status = data.get("status") or "Not Started"
    learned_date = ist_today().isoformat() if status == "Completed" else None
    row_obj = {
        "id": tid,
        "user_id": uid,
        "subject_name": data["subject_name"].strip(),
        "unit_name": (data.get("unit_name") or "Unit 1").strip(),
        "chapter_title": data["chapter_title"].strip(),
        "difficulty": data.get("difficulty") or "Medium",
        "status": status,
        "notes": (data.get("notes") or "").strip(),
        "important_questions": (data.get("important_questions") or "").strip(),
        "learned_date": learned_date,
        "created_at": now_iso,
    }

    sb = _sb_ready("study_topics")
    if sb:
        sb.table("study_topics").insert(row_obj).execute()
        if status == "Completed":
            generate_revisions_for_topic(tid, uid)
        return get_topic_by_id(tid, uid) or row_obj

    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO study_topics (id, user_id, subject_name, unit_name, chapter_title, difficulty, status, notes, important_questions, learned_date, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        tid, uid, row_obj["subject_name"], row_obj["unit_name"],
        row_obj["chapter_title"], row_obj["difficulty"], status,
        row_obj["notes"], row_obj["important_questions"],
        learned_date, now_iso
    ))
    conn.commit()
    conn.close()

    if status == "Completed":
        generate_revisions_for_topic(tid, uid)
    return get_topic_by_id(tid, uid)


def get_topic_by_id(topic_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_topics")
    if sb:
        res = sb.table("study_topics").select("*").eq("id", topic_id).eq("user_id", uid).limit(1).execute().data
        return res[0] if res else None
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM study_topics WHERE id = ? AND user_id = ?", (topic_id, uid))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def update_topic(topic_id: str, updates: Dict[str, Any], user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    existing = get_topic_by_id(topic_id, uid)
    if not existing:
        return None
    allowed = ["subject_name", "unit_name", "chapter_title", "difficulty", "status", "notes", "important_questions"]
    fields = {k: updates[k] for k in allowed if k in updates and updates[k] is not None}
    if fields.get("status") == "Completed" and not existing.get("learned_date"):
        fields["learned_date"] = ist_today().isoformat()

    sb = _sb_ready("study_topics")
    if sb:
        if fields:
            fields["updated_at"] = ist_now_iso()
            sb.table("study_topics").update(fields).eq("id", topic_id).eq("user_id", uid).execute()
        if fields.get("status") == "Completed":
            generate_revisions_for_topic(topic_id, uid)
        return get_topic_by_id(topic_id, uid)

    if fields:
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(f"UPDATE study_topics SET {set_clause} WHERE id = ? AND user_id = ?", (*fields.values(), topic_id, uid))
        conn.commit()
        conn.close()

    if fields.get("status") == "Completed":
        generate_revisions_for_topic(topic_id, uid)
    return get_topic_by_id(topic_id, uid)


def delete_topic(topic_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_topics")
    if sb:
        sb.table("study_revisions").delete().eq("topic_id", topic_id).eq("user_id", uid).execute()
        res = sb.table("study_topics").delete().eq("id", topic_id).eq("user_id", uid).execute()
        return len(res.data or []) > 0
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM study_revisions WHERE topic_id = ? AND user_id = ?", (topic_id, uid))
    cur.execute("DELETE FROM study_topics WHERE id = ? AND user_id = ?", (topic_id, uid))
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def generate_revisions_for_topic(topic_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Generates 5 spaced revisions without duplicates:
    1: Same day, 2: +1 day, 3: +3 days, 4: +7 days, 5: Final Revision (1 day before exam or exam date).
    """
    topic = get_topic_by_id(topic_id)
    if not topic:
        return []
    uid = get_effective_user_id(user_id)
    base_date = ist_today()
    if topic.get("learned_date"):
        try:
            base_date = datetime.strptime(topic["learned_date"][:10], "%Y-%m-%d").date()
        except Exception:
            pass

    # Find exam date for subject (direct match or linked MDM syllabus subject)
    final_date = base_date + timedelta(days=14)
    topic_sub_low = topic["subject_name"].strip().lower()
    for ex in exam_db.get_subjects():
        ex_names = {
            (ex.get("subject_name") or "").strip().lower(),
            (ex.get("linked_syllabus_subject") or "").strip().lower(),
            (ex.get("resolved_syllabus_subject") or "").strip().lower(),
        }
        if topic_sub_low in ex_names:
            try:
                ed = datetime.strptime(ex["exam_date"][:10], "%Y-%m-%d").date()
                final_date = ed - timedelta(days=1) if ed > base_date else ed
            except Exception:
                pass
            break

    from backend.database import settings_db
    prefs = settings_db.get_preferences(uid) or {}
    raw_intervals = prefs.get("revision_intervals")
    if isinstance(raw_intervals, list) and len(raw_intervals) >= 1:
        intervals = [max(0, int(x)) for x in raw_intervals[:6]]
    else:
        intervals = [0, 1, 3, 7]

    schedule = []
    for idx_i, d_off in enumerate(intervals, start=1):
        lbl = f"Revision {idx_i} (Same Day)" if d_off == 0 else f"Revision {idx_i} (+{d_off} Day{'s' if d_off != 1 else ''})"
        schedule.append((idx_i, lbl, (base_date + timedelta(days=d_off)).isoformat()))
    schedule.append((len(intervals) + 1, "Final Revision (Pre-Exam)", final_date.isoformat()))

    sb = _sb_ready("study_revisions")
    now_iso = ist_now_iso()
    if sb:
        existing_nums = {
            r["revision_number"]
            for r in (sb.table("study_revisions").select("revision_number").eq("topic_id", topic_id).eq("user_id", uid).execute().data or [])
        }
        to_insert = [
            {
                "id": str(uuid.uuid4()),
                "user_id": uid,
                "topic_id": topic_id,
                "subject_name": topic["subject_name"],
                "chapter_title": topic["chapter_title"],
                "revision_number": rev_num,
                "label": label,
                "due_date": due_str,
                "status": "Pending",
                "created_at": now_iso,
            }
            for rev_num, label, due_str in schedule
            if rev_num not in existing_nums
        ]
        if to_insert:
            sb.table("study_revisions").insert(to_insert).execute()
        return get_revisions_grouped(uid)["all"]

    conn = get_connection()
    cur = conn.cursor()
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
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_revisions")
    if sb:
        return sb.table("study_revisions").select("*").eq("user_id", uid).order("due_date").order("revision_number").execute().data or []
    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM study_revisions WHERE user_id = ? ORDER BY due_date ASC, revision_number ASC", (uid,))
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
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_revisions")
    if sb:
        res = sb.table("study_revisions").update({"status": "Completed", "completed_at": ist_now_iso(), "updated_at": ist_now_iso()}).eq("id", rev_id).eq("user_id", uid).execute()
        return res.data[0] if res.data else None
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE study_revisions SET status = 'Completed', completed_at = ? WHERE id = ? AND user_id = ?", (ist_now_iso(), rev_id, uid))
    if cur.rowcount == 0:
        conn.close()
        return None
    conn.commit()
    cur.execute("SELECT * FROM study_revisions WHERE id = ?", (rev_id,))
    row = dict(cur.fetchone())
    conn.close()
    return row


def reschedule_revision(rev_id: str, new_date: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_revisions")
    if sb:
        res = sb.table("study_revisions").update({"due_date": new_date[:10], "status": "Pending", "updated_at": ist_now_iso()}).eq("id", rev_id).eq("user_id", uid).execute()
        return res.data[0] if res.data else None
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE study_revisions SET due_date = ?, status = 'Pending' WHERE id = ? AND user_id = ?", (new_date[:10], rev_id, uid))
    if cur.rowcount == 0:
        conn.close()
        return None
    conn.commit()
    cur.execute("SELECT * FROM study_revisions WHERE id = ?", (rev_id,))
    row = dict(cur.fetchone())
    conn.close()
    return row


# --- DAILY STUDY PLANS ---

def get_study_plans(user_id: Optional[str] = None, planned_date: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_plans")
    if sb:
        q = sb.table("study_plans").select("*").eq("user_id", uid)
        if planned_date:
            q = q.eq("planned_date", planned_date)
        return q.order("planned_date").order("planned_time").execute().data or []
    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    if planned_date:
        cur.execute("SELECT * FROM study_plans WHERE user_id = ? AND planned_date = ? ORDER BY planned_time ASC", (uid, planned_date))
    else:
        cur.execute("SELECT * FROM study_plans WHERE user_id = ? ORDER BY planned_date ASC, planned_time ASC", (uid,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def create_study_plan(data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    pid = str(uuid.uuid4())
    uid = get_effective_user_id(user_id)
    row_obj = {
        "id": pid,
        "user_id": uid,
        "subject_name": data["subject_name"].strip(),
        "unit_name": (data.get("unit_name") or "").strip(),
        "chapter_title": data["chapter_title"].strip(),
        "planned_date": data.get("planned_date") or ist_today().isoformat(),
        "planned_time": data.get("planned_time") or "16:00",
        "target_minutes": int(data.get("target_minutes") or 60),
        "actual_minutes": int(data.get("actual_minutes") or 0),
        "notes": (data.get("notes") or "").strip(),
        "completed": False,
        "created_at": ist_now_iso(),
    }
    sb = _sb_ready("study_plans")
    if sb:
        res = sb.table("study_plans").insert(row_obj).execute()
        return res.data[0] if res.data else row_obj

    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO study_plans (id, user_id, subject_name, unit_name, chapter_title, planned_date, planned_time, target_minutes, actual_minutes, notes, completed, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
    """, (
        pid, uid, row_obj["subject_name"], row_obj["unit_name"],
        row_obj["chapter_title"], row_obj["planned_date"],
        row_obj["planned_time"], row_obj["target_minutes"],
        row_obj["actual_minutes"], row_obj["notes"], row_obj["created_at"]
    ))
    conn.commit()
    cur.execute("SELECT * FROM study_plans WHERE id = ?", (pid,))
    row = dict(cur.fetchone())
    conn.close()
    return row


def toggle_study_plan(plan_id: str, actual_minutes: Optional[int] = None, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_plans")
    if sb:
        existing = sb.table("study_plans").select("*").eq("id", plan_id).eq("user_id", uid).limit(1).execute().data
        if not existing:
            return None
        row = existing[0]
        new_comp = not bool(row.get("completed"))
        mins = actual_minutes if actual_minutes is not None else (row.get("target_minutes", 60) if new_comp else row.get("actual_minutes", 0))
        res = sb.table("study_plans").update({"completed": new_comp, "actual_minutes": mins, "updated_at": ist_now_iso()}).eq("id", plan_id).eq("user_id", uid).execute()
        return res.data[0] if res.data else None

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM study_plans WHERE id = ? AND user_id = ?", (plan_id, uid))
    row = cur.fetchone()
    if not row:
        conn.close()
        return None
    new_comp = 0 if row["completed"] else 1
    mins = actual_minutes if actual_minutes is not None else (row["target_minutes"] if new_comp else row["actual_minutes"])
    cur.execute("UPDATE study_plans SET completed = ?, actual_minutes = ? WHERE id = ? AND user_id = ?", (new_comp, mins, plan_id, uid))
    conn.commit()
    cur.execute("SELECT * FROM study_plans WHERE id = ?", (plan_id,))
    updated = dict(cur.fetchone())
    conn.close()
    return updated


def delete_study_plan(plan_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_plans")
    if sb:
        res = sb.table("study_plans").delete().eq("id", plan_id).eq("user_id", uid).execute()
        return len(res.data or []) > 0
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM study_plans WHERE id = ? AND user_id = ?", (plan_id, uid))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


THEORY_EXAM_STUDY_PLAN_SEED = [
    # 2-6 December: OE Preparation (Exam 7 Dec)
    ("2026-12-02", "Industrial Robotics and Automation", "Unit 1", "Unit 1: Automation, CNC and NC concepts", "09:00", 90),
    ("2026-12-03", "Industrial Robotics and Automation", "Unit 2", "Unit 2: Robot anatomy, configurations, sensors and drive systems", "09:00", 90),
    ("2026-12-04", "Industrial Robotics and Automation", "Unit 3", "Unit 3: Industrial robot applications", "09:00", 90),
    ("2026-12-05", "Industrial Robotics and Automation", "Units 1 & 2", "Revise Units 1 and 2 + Practise important questions and diagrams", "09:00", 90),
    ("2026-12-06", "Industrial Robotics and Automation", "Unit 3 & Mock", "Revise Unit 3 + Complete mock test", "09:00", 90),
    # 8-13 December: DBMS and CD + alternate-day short CAO & DSS sessions
    ("2026-12-08", "DBMS", "Unit 1", "DBMS Unit 1", "09:00", 60),
    ("2026-12-08", "Compiler Design", "Unit 1", "CD Unit 1", "20:45", 60),
    ("2026-12-08", "CAO", "Intro", "CAO Short Prep Session", "21:45", 30),
    ("2026-12-09", "DBMS", "Unit 2", "DBMS Unit 2", "09:00", 60),
    ("2026-12-09", "Compiler Design", "Unit 2", "CD Unit 2", "20:45", 60),
    ("2026-12-09", "DSS", "Intro", "DSS Short Prep Session", "21:45", 30),
    ("2026-12-10", "DBMS", "Unit 3", "DBMS Unit 3", "09:00", 60),
    ("2026-12-10", "Compiler Design", "Unit 3", "CD Unit 3", "20:45", 60),
    ("2026-12-10", "CAO", "Unit 2", "CAO Short Prep Session", "21:45", 30),
    ("2026-12-11", "DBMS", "Unit 4", "DBMS Unit 4", "09:00", 60),
    ("2026-12-11", "Compiler Design", "Unit 4", "CD Unit 4", "20:45", 60),
    ("2026-12-11", "DSS", "Unit 2", "DSS Short Prep Session", "21:45", 30),
    ("2026-12-12", "DBMS", "Unit 5", "DBMS Unit 5", "09:00", 60),
    ("2026-12-12", "Compiler Design", "Unit 5", "CD Unit 5", "20:45", 60),
    ("2026-12-12", "CAO", "Unit 3", "CAO Short Prep Session", "21:45", 30),
    ("2026-12-13", "DBMS", "Unit 6", "DBMS Unit 6", "09:00", 60),
    ("2026-12-13", "Compiler Design", "Unit 6", "CD Unit 6", "20:45", 60),
    ("2026-12-13", "DSS", "Unit 3", "DSS Short Prep Session", "21:45", 30),
]


def seed_theory_exam_plan(user_id: Optional[str] = None) -> int:
    """Idempotently seeds the 2-13 Dec theory exam plan without overwriting existing plans."""
    uid = get_effective_user_id(user_id)
    existing = get_study_plans(user_id=uid)
    existing_keys = {
        ((p.get("planned_date") or "")[:10], (p.get("subject_name") or "").strip().lower(), (p.get("chapter_title") or "").strip().lower())
        for p in existing
    }
    created = 0
    for pdate, subj, unit, chap, ptime, mins in THEORY_EXAM_STUDY_PLAN_SEED:
        key = (pdate, subj.lower(), chap.lower())
        if key in existing_keys:
            continue
        create_study_plan({
            "subject_name": subj,
            "unit_name": unit,
            "chapter_title": chap,
            "planned_date": pdate,
            "planned_time": ptime,
            "target_minutes": mins,
            "notes": "Theory Exam Study Plan",
        }, user_id=uid)
        created += 1
    return created


def update_revision_notes(rev_id: str, notes: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_revisions")
    if sb:
        try:
            res = sb.table("study_revisions").update({"notes": notes}).eq("id", rev_id).eq("user_id", uid).execute()
            return res.data[0] if res.data else None
        except Exception:
            pass
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(study_revisions)")
    cols = {r[1] for r in cur.fetchall()}
    if "notes" not in cols:
        cur.execute("ALTER TABLE study_revisions ADD COLUMN notes TEXT DEFAULT ''")
    cur.execute("UPDATE study_revisions SET notes = ? WHERE id = ? AND user_id = ?", (notes, rev_id, uid))
    conn.commit()
    cur.execute("SELECT * FROM study_revisions WHERE id = ?", (rev_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


# --- MOCK TESTS ---

def get_mock_tests(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("mock_tests")
    if sb:
        rows = sb.table("mock_tests").select("*").eq("user_id", uid).order("test_date", desc=True).order("created_at", desc=True).execute().data or []
        for d in rows:
            tot = float(d.get("total_marks") or 1)
            obt = float(d.get("obtained_marks") or 0)
            d["percentage"] = round((obt / tot) * 100, 1) if tot > 0 else 0.0
        return rows
    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM mock_tests WHERE user_id = ? ORDER BY test_date DESC, created_at DESC", (uid,))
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
    mid = str(uuid.uuid4())
    uid = get_effective_user_id(user_id)
    row_obj = {
        "id": mid,
        "user_id": uid,
        "subject_name": data["subject_name"].strip(),
        "unit_name": (data.get("unit_name") or "").strip(),
        "test_date": data.get("test_date") or ist_today().isoformat(),
        "total_marks": float(data["total_marks"]),
        "obtained_marks": float(data["obtained_marks"]),
        "mistakes": (data.get("mistakes") or "").strip(),
        "weak_topics": (data.get("weak_topics") or "").strip(),
        "improvement_notes": (data.get("improvement_notes") or "").strip(),
        "created_at": ist_now_iso(),
    }
    sb = _sb_ready("mock_tests")
    if sb:
        sb.table("mock_tests").insert(row_obj).execute()
        return next(t for t in get_mock_tests(uid) if t["id"] == mid)

    init_study_planner_tables()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO mock_tests (id, user_id, subject_name, unit_name, test_date, total_marks, obtained_marks, mistakes, weak_topics, improvement_notes, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        mid, uid, row_obj["subject_name"], row_obj["unit_name"],
        row_obj["test_date"], row_obj["total_marks"],
        row_obj["obtained_marks"], row_obj["mistakes"],
        row_obj["weak_topics"], row_obj["improvement_notes"],
        row_obj["created_at"]
    ))
    conn.commit()
    conn.close()
    return next(t for t in get_mock_tests(uid) if t["id"] == mid)


def delete_mock_test(test_id: str, user_id: Optional[str] = None) -> bool:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("mock_tests")
    if sb:
        res = sb.table("mock_tests").delete().eq("id", test_id).eq("user_id", uid).execute()
        return len(res.data or []) > 0
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM mock_tests WHERE id = ? AND user_id = ?", (test_id, uid))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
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
        target_name = (s.get("linked_syllabus_subject") or s.get("resolved_syllabus_subject") or sname).strip()
        sub_topics = [t for t in topics if t["subject_name"].lower() == target_name.lower() and t["status"] != "Completed"]
        sub_revs = [r for r in pending_revs if r["subject_name"].lower() == target_name.lower()]
        days_left = max(1, s.get("days_left", 1))
        hard_count = sum(1 for t in sub_topics if t.get("difficulty") == "Hard")
        priority_score = round((100.0 / days_left) + len(sub_topics) * 3 + hard_count * 4 + len(sub_revs) * 5 + (100 - s.get("readiness_pct", 0)) * 0.2, 1)

        if sub_revs:
            chapter = f"Revise: {sub_revs[0]['chapter_title']} ({sub_revs[0]['label']})"
        elif sub_topics:
            chapter = f"Study: {sub_topics[0]['chapter_title']} ({sub_topics[0]['unit_name']})"
        else:
            chapter = f"{target_name} Unit & PYQ Practice"

        suggestions.append({
            "subject_name": target_name,
            "exam_name": sname,
            "exam_date": s["exam_date"],
            "days_left": s.get("days_left", 0),
            "chapter_title": chapter,
            "target_minutes": 60 if s.get("days_left", 99) <= 7 else 45,
            "priority_score": priority_score,
            "reason": f"Exam in {s.get('days_left', 0)}d • {len(sub_revs)} due revisions • {s.get('readiness_pct', 0)}% ready",
        })

    suggestions.sort(key=lambda x: x["priority_score"], reverse=True)
    return suggestions[:5]


def get_subject_progress_summary() -> List[Dict[str, Any]]:
    topics = get_topics()
    revs = _get_all_revisions_raw()
    exams = exam_db.get_subjects()
    exam_map = {}
    linked_map = {}
    for ex in exams:
        exam_map[ex["subject_name"].strip().lower()] = ex
        for lk in (ex.get("linked_syllabus_subject"), ex.get("resolved_syllabus_subject")):
            if lk:
                linked_map[lk.strip().lower()] = ex

    alias_map = {s["subject_name"]: s.get("exam_alias") for s in SEMESTER_SYLLABUS}
    seeded_names = {s["subject_name"].strip().lower() for s in SEMESTER_SYLLABUS}

    # Group topics by subject -> unit
    by_subj: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for s in SEMESTER_SYLLABUS:
        by_subj[s["subject_name"]] = {}
    for t in topics:
        sn = t["subject_name"]
        by_subj.setdefault(sn, {})
        un = t.get("unit_name") or "Unit 1"
        by_subj[sn].setdefault(un, []).append(t)

    result = []
    for sname, units_dict in by_subj.items():
        all_t = [t for ulist in units_dict.values() for t in ulist]
        total_topics = len(all_t)
        completed_topics = sum(1 for t in all_t if t.get("status") == "Completed")
        pending_topics = total_topics - completed_topics

        unit_bars = []
        completed_units = 0
        for uname, ulist in units_dict.items():
            utot = len(ulist)
            ucomp = sum(1 for t in ulist if t.get("status") == "Completed")
            upct = round((ucomp / utot) * 100, 1) if utot > 0 else 0.0
            if utot > 0 and ucomp == utot:
                completed_units += 1
            unit_bars.append({"unit_name": uname, "total": utot, "completed": ucomp, "pct": upct})

        s_revs = [r for r in revs if r["subject_name"].lower() == sname.lower()]
        rev_comp = sum(1 for r in s_revs if r.get("status") == "Completed")
        rev_pct = round((rev_comp / len(s_revs)) * 100, 1) if s_revs else 0.0
        prep_pct = round((completed_topics / total_topics) * 100, 1) if total_topics > 0 else 0.0

        alias = alias_map.get(sname)
        linked_exam = (
            linked_map.get(sname.lower())
            or exam_map.get(sname.lower())
            or (exam_map.get(alias.lower()) if alias else None)
        )

        result.append({
            "subject_name": sname,
            "exam_alias": alias,
            "linked_exam_id": linked_exam["id"] if linked_exam else None,
            "linked_exam_name": linked_exam["subject_name"] if linked_exam else None,
            "exam_date": linked_exam["exam_date"] if linked_exam else None,
            "days_left": linked_exam.get("days_left") if linked_exam else None,
            "is_custom": sname.strip().lower() not in seeded_names,
            "total_units": len(unit_bars),
            "completed_units": completed_units,
            "total_topics": total_topics,
            "completed_topics": completed_topics,
            "pending_topics": pending_topics,
            "revision_completion_pct": rev_pct,
            "preparation_pct": prep_pct,
            "units": unit_bars,
        })
    return result


def auto_schedule_daily_plans(daily_hours: float = 3.0, user_id: Optional[str] = None) -> Dict[str, Any]:
    """Distributes incomplete topics across upcoming days before exams without overwriting manual plans."""
    uid = get_effective_user_id(user_id)
    today = ist_today()
    existing_plans = get_study_plans(uid)
    existing_keys = {(p["subject_name"].lower(), p["chapter_title"].lower()) for p in existing_plans}
    day_minutes: Dict[str, int] = {}
    for p in existing_plans:
        d = p["planned_date"]
        day_minutes[d] = day_minutes.get(d, 0) + int(p.get("target_minutes") or 45)

    max_mins_per_day = max(60, int(daily_hours * 60))
    prog = get_subject_progress_summary()
    prog.sort(key=lambda s: (s["days_left"] if s["days_left"] is not None and s["days_left"] >= 0 else 999))

    topics = get_topics(uid)
    created_count = 0
    for subj in prog:
        sname = subj["subject_name"]
        pending = [t for t in topics if t["subject_name"] == sname and t.get("status") != "Completed"]
        offset = 0
        for t in pending:
            if (sname.lower(), t["chapter_title"].lower()) in existing_keys:
                continue
            # Find next day that isn't overloaded
            while True:
                target_d = (today + timedelta(days=offset)).isoformat()
                if day_minutes.get(target_d, 0) + 45 <= max_mins_per_day or offset > 60:
                    break
                offset += 1
            create_study_plan({
                "subject_name": sname,
                "unit_name": t.get("unit_name", ""),
                "chapter_title": t["chapter_title"],
                "planned_date": target_d,
                "planned_time": "16:00",
                "target_minutes": 45,
                "notes": "Auto-scheduled by Exam Planner",
            }, uid)
            day_minutes[target_d] = day_minutes.get(target_d, 0) + 45
            existing_keys.add((sname.lower(), t["chapter_title"].lower()))
            created_count += 1
            if created_count >= 21:  # schedule up to next ~3 weeks cleanly per run
                return {"scheduled_count": created_count}
    return {"scheduled_count": created_count}


def reset_study_plans(user_id: Optional[str] = None) -> int:
    uid = get_effective_user_id(user_id)
    sb = _sb_ready("study_plans")
    if sb:
        res = sb.table("study_plans").delete().eq("user_id", uid).execute()
        return len(res.data or [])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM study_plans WHERE user_id = ?", (uid,))
    cnt = cur.rowcount
    conn.commit()
    conn.close()
    return cnt


def get_study_planner_overview() -> Dict[str, Any]:
    today_str = ist_today().isoformat()
    exams = exam_db.get_subjects()
    topics = get_topics()
    revs = get_revisions_grouped()
    plans_today = get_study_plans(planned_date=today_str)
    mocks = get_mock_tests()
    subj_progress = get_subject_progress_summary()

    weak_topics = []
    for m in mocks:
        if m.get("weak_topics"):
            weak_topics.extend([w.strip() for w in m["weak_topics"].split(",") if w.strip()])
        elif m.get("percentage", 100) < 60:
            weak_topics.append(f"{m['subject_name']} ({m.get('unit_name') or 'General'})")

    total_chapters = len(topics)
    completed_chapters = sum(1 for t in topics if t.get("status") == "Completed")
    pending_chapters = total_chapters - completed_chapters
    total_units = sum(s["total_units"] for s in subj_progress)

    if total_chapters > 0:
        overall_prep = round((completed_chapters / total_chapters) * 100, 1)
    elif exams:
        overall_prep = round(sum(e.get("readiness_pct", 0) for e in exams) / len(exams), 1)
    else:
        overall_prep = 0.0

    return {
        "today_date": today_str,
        "total_subjects": len(subj_progress),
        "total_units": total_units,
        "subject_progress": subj_progress,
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


def save_custom_subject_syllabus(
    subject_name: str,
    units: List[Dict[str, Any]],
    exam_date: Optional[str] = None,
    exam_time: str = "14:00",
    link_exam_id: Optional[str] = None,
    previous_subject_name: Optional[str] = None,
    allow_duplicate: bool = False,
    update_exam_date: bool = False,
) -> Dict[str, Any]:
    """Creates or updates a custom subject's syllabus, preserves topic progress, and links exam/Study Mode."""
    clean_name = (subject_name or "").strip()
    if not clean_name:
        raise ValueError("Subject name is required")

    prev_name = (previous_subject_name or clean_name).strip()
    existing_topics = [
        t for t in get_topics()
        if (t.get("subject_name") or "").strip().lower() in {clean_name.lower(), prev_name.lower()}
    ]
    existing_by_key = {
        ((t.get("unit_name") or "").strip().lower(), (t.get("chapter_title") or "").strip().lower()): t
        for t in existing_topics
    }

    desired_keys = set()
    created_count = 0
    updated_count = 0
    for u_idx, u in enumerate(units or []):
        uname = (u.get("unit_name") or f"Unit {u_idx + 1}").strip()
        if not uname:
            continue
        for ch in (u.get("topics") or []):
            if isinstance(ch, str):
                ctitle = ch.strip()
                diff = "Medium"
            else:
                ctitle = (ch.get("chapter_title") or ch.get("title") or "").strip()
                diff = ch.get("difficulty") or "Medium"
            if not ctitle:
                continue
            key = (uname.lower(), ctitle.lower())
            desired_keys.add(key)
            if key in existing_by_key:
                old_t = existing_by_key[key]
                upd_fields: Dict[str, Any] = {}
                if old_t.get("subject_name") != clean_name:
                    upd_fields["subject_name"] = clean_name
                if old_t.get("difficulty") != diff:
                    upd_fields["difficulty"] = diff
                if upd_fields:
                    update_topic(old_t["id"], upd_fields)
                    updated_count += 1
            else:
                create_topic({
                    "subject_name": clean_name,
                    "unit_name": uname,
                    "chapter_title": ctitle,
                    "difficulty": diff,
                    "status": "Not Started",
                })
                created_count += 1

    # Remove topics deleted from syllabus during editing
    deleted_count = 0
    for key, old_t in existing_by_key.items():
        if key not in desired_keys:
            if delete_topic(old_t["id"]):
                deleted_count += 1

    # Link to an existing exam (e.g. MDM 3 / MDM 4) or create/update an exam record if exam_date provided
    linked_exam = None
    if link_exam_id:
        linked_exam = exam_db.link_exam_syllabus(link_exam_id, clean_name, allow_duplicate=allow_duplicate)
        if update_exam_date and exam_date:
            exam_db.update_subject(link_exam_id, {"exam_date": exam_date[:10], "exam_time": exam_time or "14:00"})
            linked_exam = next((s for s in exam_db.get_subjects() if s["id"] == link_exam_id), linked_exam)
    elif exam_date:
        all_exams = exam_db.get_subjects()
        match_exam = next(
            (
                e for e in all_exams
                if (e.get("linked_syllabus_subject") or "").strip().lower() in {clean_name.lower(), prev_name.lower()}
                or (e.get("subject_name") or "").strip().lower() in {clean_name.lower(), prev_name.lower()}
            ),
            None,
        )
        if match_exam:
            exam_db.update_subject(match_exam["id"], {
                "subject_name": clean_name,
                "exam_date": exam_date[:10],
                "exam_time": exam_time or match_exam.get("exam_time") or "14:00",
            })
            linked_exam = exam_db.link_exam_syllabus(match_exam["id"], clean_name, allow_duplicate=True)
        else:
            unit_names = [(u.get("unit_name") or f"Unit {i + 1}").strip() for i, u in enumerate(units or []) if (u.get("unit_name") or "").strip()]
            created_exam = exam_db.create_subject({
                "subject_name": clean_name,
                "subject_code": "CUSTOM",
                "exam_date": exam_date[:10],
                "exam_time": exam_time or "14:00",
                "priority": "High",
                "target_hours": max(6.0, float(len(unit_names) * 3)),
                "color": "#22D3EE",
                "unit_names": unit_names or ["Unit 1"],
            })
            linked_exam = exam_db.link_exam_syllabus(created_exam["id"], clean_name, allow_duplicate=True)

    try:
        from backend.database import db as core_db
        core_db.ensure_study_subject(clean_name, color=(linked_exam or {}).get("color") or "#22D3EE")
    except Exception:
        pass

    return {
        "success": True,
        "subject_name": clean_name,
        "created_topics": created_count,
        "updated_topics": updated_count,
        "deleted_topics": deleted_count,
        "linked_exam": linked_exam,
    }
