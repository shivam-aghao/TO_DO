import json
import os
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import requests

from backend.config import settings
from backend.database.auth_context import get_effective_user_id
from backend.database import db, exam_db, settings_db, study_planner_db, courses_db, productivity_db

try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))

logger = logging.getLogger("taskflow.ai_coach")

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

STUDY_COACH_KEYWORDS = (
    "study", "revise", "revision", "exam", "syllabus", "topic", "topics",
    "subject", "subjects", "mock", "weak", "plan", "schedule", "prepare",
    "preparation", "mdm", "dbms", "compiler", "cao", "dss", "microprocessor",
    "microcontroller", "coach", "recommend", "focus", "hours", "today"
)


def is_study_coach_prompt(command: str, mode: Optional[str] = None) -> bool:
    if mode == "study_coach":
        return True
    low = (command or "").strip().lower()
    # Explicit task-creation shorthands remain handled by fast local parser unless study_coach mode
    if low.startswith(("add task ", "create task ", "clear completed", "mark ")):
        return False
    return any(kw in low for kw in STUDY_COACH_KEYWORDS)


def _ist_today_str() -> str:
    try:
        return datetime.now(IST_TZ).date().isoformat()
    except Exception:
        return (datetime.utcnow() + timedelta(hours=5, minutes=30)).date().isoformat()


def build_user_study_context(user_id: Optional[str] = None, daily_hours: Optional[float] = None) -> Dict[str, Any]:
    """
    Collects ONLY the authenticated user's study, exam, revision, mock test, and availability data.
    Never reads or exposes any other user's records.
    """
    uid = get_effective_user_id(user_id)
    today_str = _ist_today_str()

    exams = exam_db.get_subjects()
    subj_progress = study_planner_db.get_subject_progress_summary()
    topics = study_planner_db.get_topics(user_id=uid)
    revs = study_planner_db.get_revisions_grouped(user_id=uid)
    plans = study_planner_db.get_study_plans(user_id=uid)
    mock_tests = study_planner_db.get_mock_tests(user_id=uid)
    sessions = db.get_study_sessions(limit=40)
    prefs = settings_db.get_preferences(user_id=uid) or {}
    all_tasks = db.get_tasks()
    course_dash = courses_db.get_courses_dashboard(user_id=uid)
    habits = productivity_db.get_habits()

    avail_hours = daily_hours
    if avail_hours is None:
        avail_hours = float((prefs.get("productivity") or {}).get("daily_study_hours") or 3.0)

    total_study_minutes = sum(int(s.get("duration_minutes") or 0) for s in sessions)

    upcoming_exams = [
        {
            "subject_name": e.get("subject_name"),
            "linked_subject": e.get("linked_syllabus_subject") or e.get("resolved_syllabus_subject") or "",
            "exam_date": e.get("exam_date"),
            "exam_time": e.get("exam_time"),
            "days_left": e.get("days_left"),
            "readiness_pct": e.get("readiness_pct", 0),
        }
        for e in exams
        if (e.get("days_left") or 0) >= 0
    ]

    subject_summary = [
        {
            "subject_name": s.get("subject_name"),
            "linked_exam": s.get("linked_exam_name"),
            "exam_date": s.get("exam_date"),
            "days_left": s.get("days_left"),
            "total_units": s.get("total_units", 0),
            "completed_units": s.get("completed_units", 0),
            "total_topics": s.get("total_topics", 0),
            "completed_topics": s.get("completed_topics", 0),
            "preparation_pct": s.get("preparation_pct", 0),
            "revision_completion_pct": s.get("revision_completion_pct", 0),
        }
        for s in subj_progress
    ]

    pending_topics_sample = [
        {
            "subject_name": t.get("subject_name"),
            "unit_name": t.get("unit_name"),
            "chapter_title": t.get("chapter_title"),
            "difficulty": t.get("difficulty", "Medium"),
            "status": t.get("status", "Not Started"),
        }
        for t in topics
        if t.get("status") != "Completed"
    ][:60]

    completed_topics_count = sum(1 for t in topics if t.get("status") == "Completed")

    weak_topics = []
    for m in mock_tests:
        if m.get("weak_topics"):
            weak_topics.append(f"{m.get('subject_name')}: {m.get('weak_topics')}")
    for t in topics:
        if t.get("status") != "Completed" and t.get("difficulty") == "Hard":
            weak_topics.append(f"{t.get('subject_name')} - {t.get('chapter_title')} (Hard)")

    mock_summary = [
        {
            "subject_name": m.get("subject_name"),
            "unit_name": m.get("unit_name"),
            "test_date": m.get("test_date"),
            "obtained_marks": m.get("obtained_marks"),
            "total_marks": m.get("total_marks"),
            "pct": round((m["obtained_marks"] / m["total_marks"]) * 100, 1) if m.get("total_marks") else 0,
            "weak_topics": m.get("weak_topics", ""),
            "mistakes": m.get("mistakes", ""),
        }
        for m in mock_tests[:15]
    ]

    existing_pending_plans = [
        {
            "subject_name": p.get("subject_name"),
            "chapter_title": p.get("chapter_title"),
            "planned_date": p.get("planned_date"),
            "target_minutes": p.get("target_minutes"),
        }
        for p in plans
        if not p.get("completed")
    ][:25]

    overdue_tasks = [
        {
            "title": t.get("title"),
            "task_date": t.get("task_date"),
            "priority": t.get("priority", "Medium"),
            "category": t.get("category", "Personal"),
        }
        for t in all_tasks
        if not t.get("completed") and t.get("task_date") and str(t.get("task_date"))[:10] < today_str
    ][:15]

    today_tasks = [
        {
            "title": t.get("title"),
            "priority": t.get("priority", "Medium"),
            "category": t.get("category", "Personal"),
            "completed": bool(t.get("completed")),
        }
        for t in all_tasks
        if (t.get("task_date") or "")[:10] == today_str
    ][:20]

    week_ago_str = (datetime.strptime(today_str, "%Y-%m-%d").date() - timedelta(days=6)).isoformat()
    tasks_done_7d = sum(
        1 for t in all_tasks
        if t.get("completed") and ((t.get("completed_at") or t.get("task_date") or "")[:10] >= week_ago_str)
    )
    study_mins_7d = sum(
        int(s.get("duration_minutes") or 0)
        for s in sessions
        if ((s.get("start_time") or s.get("created_at") or "")[:10] >= week_ago_str)
    )

    courses_summary = [
        {
            "name": c.get("name"),
            "completed_lectures": c.get("completed_lectures", 0),
            "total_lectures": c.get("total_lectures", 0),
            "progress_pct": c.get("progress_pct", 0),
            "target_date": c.get("target_date"),
            "status": c.get("status"),
        }
        for c in (course_dash.get("courses") or [])
    ]

    habits_summary = [
        {
            "title": h.get("title"),
            "streak": h.get("streak", 0),
            "completed_today": bool(h.get("completed_today")),
            "weekly_completion_pct": h.get("completion_rate", 0),
        }
        for h in (habits or [])
    ]

    return {
        "user_id": uid,
        "today_date_ist": today_str,
        "daily_study_availability_hours": avail_hours,
        "recent_study_hours_logged": round(total_study_minutes / 60.0, 1),
        "overdue_tasks": overdue_tasks,
        "today_tasks": today_tasks,
        "courses_summary": courses_summary,
        "continue_course_lecture": course_dash.get("continue_lecture"),
        "habits_summary": habits_summary,
        "weekly_summary": {
            "tasks_completed_last_7_days": tasks_done_7d,
            "study_hours_last_7_days": round(study_mins_7d / 60.0, 1),
            "overall_course_progress_pct": course_dash.get("overall_completion_pct", 0),
        },
        "upcoming_exams": upcoming_exams,
        "subject_progress": subject_summary,
        "completed_topics_count": completed_topics_count,
        "total_topics_count": len(topics),
        "pending_topics_sample": pending_topics_sample,
        "overdue_revisions": [
            {"subject_name": r.get("subject_name"), "chapter_title": r.get("chapter_title"), "due_date": r.get("due_date"), "label": r.get("label")}
            for r in (revs.get("overdue") or [])[:20]
        ],
        "today_revisions": [
            {"subject_name": r.get("subject_name"), "chapter_title": r.get("chapter_title"), "due_date": r.get("due_date"), "label": r.get("label")}
            for r in (revs.get("today") or [])[:20]
        ],
        "upcoming_revisions": [
            {"subject_name": r.get("subject_name"), "chapter_title": r.get("chapter_title"), "due_date": r.get("due_date"), "label": r.get("label")}
            for r in (revs.get("upcoming") or [])[:20]
        ],
        "weak_topics": list(dict.fromkeys(weak_topics))[:20],
        "mock_tests": mock_summary,
        "existing_pending_plans": existing_pending_plans,
    }


def _call_gemini_json(prompt_text: str, system_instruction: str, api_key: str, model: str) -> Dict[str, Any]:
    """
    Calls the Gemini API using the official `google-genai` SDK when installed,
    falling back to the official Gemini REST `generateContent` endpoint.
    """
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents=prompt_text,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
            ),
        )
        raw_text = response.text or "{}"
        usage_meta = getattr(response, "usage_metadata", None)
        usage = {
            "model": model,
            "prompt_tokens": getattr(usage_meta, "prompt_token_count", None) if usage_meta else None,
            "candidates_tokens": getattr(usage_meta, "candidates_token_count", None) if usage_meta else None,
            "total_tokens": getattr(usage_meta, "total_token_count", None) if usage_meta else None,
        }
        return {"text": raw_text, "usage": usage}
    except ImportError:
        pass

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": prompt_text}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    resp = requests.post(
        url,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        json=payload,
        timeout=30,
    )
    if resp.status_code >= 400:
        detail = ""
        try:
            detail = resp.json().get("error", {}).get("message", resp.text)
        except Exception:
            detail = resp.text
        raise RuntimeError(f"Gemini API error ({resp.status_code}): {detail[:300]}")

    data = resp.json()
    candidates = data.get("candidates") or []
    parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
    raw_text = parts[0].get("text", "{}") if parts else "{}"
    um = data.get("usageMetadata") or {}
    usage = {
        "model": model,
        "prompt_tokens": um.get("promptTokenCount"),
        "candidates_tokens": um.get("candidatesTokenCount"),
        "total_tokens": um.get("totalTokenCount"),
    }
    return {"text": raw_text, "usage": usage}


def _parse_coach_json(raw_text: str) -> Dict[str, Any]:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Gemini response was not a JSON object")
    return parsed


def run_ai_study_coach(
    command: str,
    user_id: Optional[str] = None,
    daily_hours: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Executes an authenticated AI Study Coach query using Gemini API and the user's real AIRA data.
    Never auto-writes study plans; returns previewable suggestions marked `ai_generated=True`.
    """
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        return {
            "success": False,
            "ai_configured": False,
            "action": "ai_not_configured",
            "reply": "Gemini AI Study Coach requires GEMINI_API_KEY to be set in your server/Vercel environment variables.",
            "error": "GEMINI_API_KEY is not configured on the server.",
            "tasks": [],
            "count": 0,
            "recommended_plans": [],
            "weak_topic_recommendations": [],
            "mock_test_suggestions": [],
            "strategy": "",
            "usage": None,
        }

    ctx = build_user_study_context(user_id=user_id, daily_hours=daily_hours)
    today_str = ctx["today_date_ist"]

    system_instruction = (
        "You are AIRA AI Productivity & Study Coach, an analytical personal productivity strategist. "
        "Use ONLY the authenticated user's JSON data provided in the prompt (tasks, overdue_tasks, courses_summary, habits_summary, weekly_summary, exams, syllabus, revisions, mock tests, and focus sessions). "
        "Never fabricate tasks, exam dates, course lectures, or scores not present in the JSON. Explain every recommendation clearly using real counts and dates.\n"
        "Return a valid JSON object with these exact keys:\n"
        "- summary (string): Clear, direct answer to the user's question citing their real overdue tasks, courses, exams, revisions, habits, or weekly productivity.\n"
        "- strategy (string): Concise prioritization strategy across tasks, courses, and exams.\n"
        "- weak_topic_recommendations (array of strings): Specific overdue tasks, weak-topic, or due-revision recommendations.\n"
        "- mock_test_suggestions (array of strings): Specific mock test or lecture practice suggestions.\n"
        "- recommended_plans (array of objects): 1 to 6 concrete actionable items for the user to preview and accept/edit/reject (never auto-saved). "
        "Each object must have: kind ('study_plan' or 'revision'), subject_name (string), unit_name (string), chapter_title (string), "
        f"planned_date (YYYY-MM-DD, starting from {today_str}), planned_time (HH:MM 24h), target_minutes (int 15..180), priority ('Urgent'|'High'|'Medium'), reason (string)."
    )

    prompt_payload = {
        "student_question": command.strip(),
        "student_data": {k: v for k, v in ctx.items() if k != "user_id"},
    }

    try:
        res = _call_gemini_json(
            prompt_text=json.dumps(prompt_payload, ensure_ascii=False),
            system_instruction=system_instruction,
            api_key=api_key,
            model=DEFAULT_GEMINI_MODEL,
        )
        parsed = _parse_coach_json(res["text"])
    except Exception as exc:
        logger.warning(f"Gemini AI Study Coach error: {exc}")
        return {
            "success": False,
            "ai_configured": True,
            "action": "ai_error",
            "reply": f"AI Study Coach could not generate a response right now: {exc}",
            "error": str(exc),
            "tasks": [],
            "count": 0,
            "recommended_plans": [],
            "weak_topic_recommendations": [],
            "mock_test_suggestions": [],
            "strategy": "",
            "usage": None,
        }

    raw_recs = parsed.get("recommended_plans") or []
    clean_recs: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_recs[:8]):
        if not isinstance(item, dict):
            continue
        title = str(item.get("chapter_title") or item.get("title") or "").strip()
        subj = str(item.get("subject_name") or "General Study").strip()
        if not title:
            continue
        clean_recs.append({
            "suggestion_id": f"ai_sug_{idx + 1}",
            "kind": item.get("kind") or "study_plan",
            "subject_name": subj,
            "unit_name": str(item.get("unit_name") or "").strip(),
            "chapter_title": title,
            "planned_date": str(item.get("planned_date") or today_str)[:10],
            "planned_time": str(item.get("planned_time") or "17:00")[:5],
            "target_minutes": max(15, min(240, int(item.get("target_minutes") or 45))),
            "priority": str(item.get("priority") or "High"),
            "reason": str(item.get("reason") or "").strip(),
            "ai_generated": True,
        })

    return {
        "success": True,
        "ai_configured": True,
        "action": "study_coach_plan",
        "reply": str(parsed.get("summary") or "Here is your personalized AI study recommendation.").strip(),
        "strategy": str(parsed.get("strategy") or "").strip(),
        "weak_topic_recommendations": [str(x) for x in (parsed.get("weak_topic_recommendations") or [])[:6]],
        "mock_test_suggestions": [str(x) for x in (parsed.get("mock_test_suggestions") or [])[:6]],
        "recommended_plans": clean_recs,
        "tasks": [],
        "count": len(clean_recs),
        "usage": res.get("usage"),
    }
