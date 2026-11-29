import re
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from backend.database import db

# Expanded category dictionary covering 250+ everyday actions & concepts
CATEGORY_KEYWORDS = {
    "Coding": [
        "code", "coding", "leetcode", "python", "java", "javascript", "js", "typescript", "ts",
        "react", "nextjs", "vue", "node", "fastapi", "express", "backend", "frontend", "fullstack",
        "api", "endpoint", "rest", "graphql", "bug", "debug", "fix bug", "pr", "pull request",
        "git", "github", "commit", "merge", "branch", "repo", "database", "sql", "postgres",
        "supabase", "mongodb", "redis", "docker", "deploy", "deployment", "aws", "cloud",
        "unit test", "algorithm", "data structure", "compiler", "terminal", "bash", "shell", "script"
    ],
    "Study": [
        "study", "read", "book", "chapter", "reading", "learn", "notes", "revise", "revision",
        "dsa", "exam", "test", "quiz", "midterm", "final", "syllabus", "paper", "research",
        "lecture", "tutorial", "course", "udemy", "coursera", "youtube lecture", "homework",
        "theory", "automata", "os", "operating system", "dbms", "computer networks", "networking",
        "math", "mathematics", "calculus", "algebra", "probability", "statistics", "physics",
        "chemistry", "formula", "assignment", "summary", "flashcards", "anki"
    ],
    "Gym": [
        "gym", "workout", "exercise", "training", "train", "fitness", "cardio", "run", "running",
        "jog", "jogging", "walk", "walking", "steps", "hiit", "stretch", "stretching", "yoga",
        "bench", "bench press", "chest", "chest day", "back", "back day", "shoulder", "shoulders",
        "bicep", "biceps", "tricep", "triceps", "arms", "legs", "leg day", "squat", "squats",
        "deadlift", "deadlifts", "pullup", "pullups", "pushup", "pushups", "abs", "core",
        "swim", "swimming", "cycle", "cycling", "protein", "preworkout"
    ],
    "College": [
        "college", "university", "campus", "professor", "prof", "teacher", "sir", "faculty",
        "hod", "class", "lecture hall", "attendance", "lab", "lab manual", "practical", "viva",
        "seminar", "presentation", "slides", "submission", "submit", "portal", "semester", "sem",
        "cgpa", "marks", "fee", "fees", "id card", "department", "hall ticket"
    ],
    "Project": [
        "project", "capstone", "client", "customer", "sprint", "backlog", "jira", "trello",
        "design", "figma", "wireframe", "ui", "ux", "prototype", "mockup", "mvp", "feature",
        "release", "launch", "roadmap", "meeting", "sync", "standup", "demo", "pitch", "deck"
    ],
    "Personal": [
        "buy", "purchase", "groceries", "grocery", "milk", "vegetables", "fruits", "eggs",
        "bread", "clean", "cleaning", "room", "laundry", "wash", "clothes", "haircut", "barber",
        "doctor", "dentist", "appointment", "medicine", "tablets", "pharmacy", "bill", "bills",
        "wifi", "rent", "recharge", "pay", "payment", "bank", "atm", "cash", "cook", "cooking",
        "dinner", "lunch", "breakfast", "meal", "water", "drink water", "hydrate", "sleep", "nap",
        "meditate", "meditation", "mom", "dad", "mother", "father", "parents", "call", "phone",
        "friend", "meet", "travel", "flight", "train", "pack", "bag", "movie", "relax"
    ]
}

CONVERSATIONAL_PREFIXES = [
    r'^(?:hey\s+|hi\s+|hello\s+)?(?:aira|assistant|bot)?\s*,?\s*',
    r'^(?:please\s+)?(?:can\s+you\s+|could\s+you\s+|would\s+you\s+)?(?:please\s+)?',
    r'^(?:i\s+need\s+to|i\s+have\s+to|i\s+want\s+to|i\s+got\s+to|i\s+gotta|i\s+must|i\s+should)\s+',
    r'^(?:need\s+to|have\s+to|want\s+to|got\s+to|gotta|must)\s+',
    r'^(?:remind\s+me\s+to|don\'?t\s+forget\s+to|remember\s+to)\s+',
    r'^(?:create\s+a\s+task\s+to|create\s+task\s+to|create\s+task|create\s+a\s+task|create)\s+',
    r'^(?:add\s+a\s+task\s+to|add\s+task\s+to|add\s+task|add\s+a\s+task|add)\s+',
    r'^(?:schedule\s+a\s+task\s+to|schedule\s+task\s+to|schedule\s+task|schedule\s+a\s+task|schedule)\s+',
    r'^(?:set\s+a\s+reminder\s+to|set\s+reminder\s+to|set\s+reminder|put\s+down|log)\s+',
    r'^(?:new\s+task:?|todo:?|task:?)\s*'
]

def infer_category(title: str, text: str = "") -> str:
    combined = f"{title} {text}".lower()
    
    # Check each category against keywords
    matched_scores = {}
    for cat, words in CATEGORY_KEYWORDS.items():
        score = sum(1 for w in words if re.search(rf'\b{re.escape(w)}\b', combined))
        if score > 0:
            matched_scores[cat] = score

    if matched_scores:
        # Return category with highest score
        return max(matched_scores, key=matched_scores.get)

    return "Personal"

def parse_priority(text: str) -> Tuple[str, str]:
    lower = text.lower()
    clean = text
    prio = "Medium"

    urgent_patterns = [
        r'\b(p1|urgent|asap|critical|emergency|super urgent|highest priority|right now|immediately)\b',
        r'!\s*urgent\b', r'!1\b'
    ]
    high_patterns = [
        r'\b(p2|high priority|high|important|must do|top priority)\b',
        r'!2\b'
    ]
    low_patterns = [
        r'\b(p4|low priority|low|minor|whenever|someday|chill|casual)\b',
        r'!4\b'
    ]

    for pat in urgent_patterns:
        if re.search(pat, lower):
            clean = re.sub(pat, '', clean, flags=re.I).strip()
            return "Urgent", clean

    for pat in high_patterns:
        if re.search(pat, lower):
            clean = re.sub(pat, '', clean, flags=re.I).strip()
            return "High", clean

    for pat in low_patterns:
        if re.search(pat, lower):
            clean = re.sub(pat, '', clean, flags=re.I).strip()
            return "Low", clean

    # Clean medium markers
    clean = re.sub(r'\b(p3|medium priority|medium|normal priority|normal)\b', '', clean, flags=re.I).strip()
    return prio, clean

def parse_time(text: str) -> Tuple[Optional[str], Optional[str], str]:
    clean = text

    # 1. Range: "from 2pm to 4pm", "10am - 12pm", "10:00 to 11:30"
    range_match = re.search(r'\b(?:from\s+)?(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)\s*(?:to|-)\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b', clean, re.I)
    if range_match:
        s_raw, e_raw = range_match.group(1), range_match.group(2)
        st = format_single_time(s_raw)
        et = format_single_time(e_raw)
        clean = clean[:range_match.start()] + clean[range_match.end():]
        return st, et, clean.strip()

    # 2. Time with am/pm: "at 5pm", "by 6:30pm", "9am", "11:45 pm"
    ampm_match = re.search(r'\b(?:at\s+|by\s+|around\s+|before\s+)?(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b', clean, re.I)
    if ampm_match:
        st = format_single_time(ampm_match.group(1))
        clean = clean[:ampm_match.start()] + clean[ampm_match.end():]
        return st, None, clean.strip()

    # 3. 24h format: "at 14:00", "18:30"
    h24_match = re.search(r'\b(?:at\s+|by\s+|around\s+)?(\d{1,2}:\d{2})\b', clean, re.I)
    if h24_match:
        st = format_single_time(h24_match.group(1))
        clean = clean[:h24_match.start()] + clean[h24_match.end():]
        return st, None, clean.strip()

    # 4. Bare hour with preposition: "at 7", "by 5", "around 3"
    bare_match = re.search(r'\b(?:at|by|before|around)\s+(\d{1,2})\b', clean, re.I)
    if bare_match:
        h = int(bare_match.group(1))
        # Contextual heuristic: if 1..6, usually afternoon/evening (13..18)
        if 1 <= h <= 6:
            h += 12
        clean = clean[:bare_match.start()] + clean[bare_match.end():]
        return f"{h:02d}:00", None, clean.strip()

    # 5. Natural named times
    natural_times = [
        (r'\b(?:in the\s+|every\s+)?early morning\b', '06:30'),
        (r'\b(?:in the\s+|every\s+)?morning\b', '09:00'),
        (r'\b(?:at\s+)?(?:noon|midday)\b', '12:00'),
        (r'\b(?:in the\s+|every\s+)?afternoon\b', '14:00'),
        (r'\b(?:in the\s+|every\s+)?evening\b', '18:00'),
        (r'\b(?:every\s+)?tonight\b', '20:00'),
        (r'\bafter dinner\b', '20:30'),
        (r'\bbefore bed\b', '22:00'),
        (r'\b(?:at\s+|every\s+)?night\b', '21:00'),
        (r'\b(?:at\s+)?midnight\b', '00:00'),
    ]
    for pattern, val in natural_times:
        if re.search(pattern, clean, re.I):
            clean = re.sub(pattern, '', clean, flags=re.I).strip()
            return val, None, clean

    return None, None, clean.strip()

def format_single_time(raw: str) -> Optional[str]:
    raw = raw.strip().lower().replace(" ", "")
    try:
        if "am" in raw or "pm" in raw:
            is_pm = "pm" in raw
            clean_digits = raw.replace("am", "").replace("pm", "")
            parts = clean_digits.split(":")
            h = int(parts[0])
            m = int(parts[1]) if len(parts) > 1 else 0
            if is_pm and h < 12:
                h += 12
            if not is_pm and h == 12:
                h = 0
            return f"{h:02d}:{m:02d}"
        elif ":" in raw:
            parts = raw.split(":")
            return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
    except Exception:
        pass
    return None

def parse_date(text: str) -> Tuple[str, str]:
    today = date.today()
    clean = text
    lower = text.lower()

    # 1. Day of month with ordinal or month name: "28th", "oct 28", "28 oct", "28th of october"
    m_ordinal = re.search(r'\b(?:on\s+)?(\d{1,2})(?:st|nd|rd|th)\b', clean, re.I)
    if m_ordinal and int(m_ordinal.group(1)) <= 31:
        day_num = int(m_ordinal.group(1))
        try:
            target = date(today.year, today.month, day_num)
            if target < today:
                next_month = today.month + 1 if today.month < 12 else 1
                next_year = today.year if today.month < 12 else today.year + 1
                target = date(next_year, next_month, day_num)
            clean = clean[:m_ordinal.start()] + clean[m_ordinal.end():]
            return target.isoformat(), clean.strip()
        except Exception:
            pass

    months = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
    m_month = re.search(r'\b(?:on\s+)?(\d{1,2})\s*(?:of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s*(\d{1,2})\b', clean, re.I)
    if m_month:
        day_num = int(m_month.group(1) or m_month.group(4))
        mon_str = (m_month.group(2) or m_month.group(3))[:3].lower()
        mon_num = months.get(mon_str, today.month)
        try:
            target = date(today.year, mon_num, day_num)
            if target < today:
                target = date(today.year + 1, mon_num, day_num)
            clean = clean[:m_month.start()] + clean[m_month.end():]
            return target.isoformat(), clean.strip()
        except Exception:
            pass

    # 2. ISO date: 2026-10-28
    iso_match = re.search(r'\b\d{4}-\d{2}-\d{2}\b', clean)
    if iso_match:
        target_str = iso_match.group(0)
        clean = clean[:iso_match.start()] + clean[iso_match.end():]
        return target_str, clean.strip()

    # 3. Relative days: "in 2 days", "in 3 days"
    in_days_match = re.search(r'\bin\s+(\d+)\s+days?\b', lower)
    if in_days_match:
        days_ahead = int(in_days_match.group(1))
        target = today + timedelta(days=days_ahead)
        clean = re.sub(r'\bin\s+(\d+)\s+days?\b', '', clean, flags=re.I)
        return target.isoformat(), clean.strip()

    # 4. Relative words
    if re.search(r'\bday after tomorrow\b|\bday after tmrw\b', lower):
        clean = re.sub(r'\bday after tomorrow\b|\bday after tmrw\b', '', clean, flags=re.I)
        return (today + timedelta(days=2)).isoformat(), clean.strip()
    elif re.search(r'\b(?:tomorrow|tmrw|tom)\b', lower):
        clean = re.sub(r'\b(?:tomorrow|tmrw|tom)\b', '', clean, flags=re.I)
        return (today + timedelta(days=1)).isoformat(), clean.strip()
    elif re.search(r'\btoday\b', lower):
        clean = re.sub(r'\btoday\b', '', clean, flags=re.I)
        return today.isoformat(), clean.strip()
    elif re.search(r'\byesterday\b', lower):
        clean = re.sub(r'\byesterday\b', '', clean, flags=re.I)
        return (today - timedelta(days=1)).isoformat(), clean.strip()

    # 5. Weekdays (mon, monday, etc.)
    days_map = {
        'monday': 0, 'mon': 0, 'tuesday': 1, 'tue': 1, 'wednesday': 2, 'wed': 2,
        'thursday': 3, 'thu': 3, 'friday': 4, 'fri': 4, 'saturday': 5, 'sat': 5,
        'sunday': 6, 'sun': 6
    }
    for dname, didx in days_map.items():
        pat = rf'\b(?:on\s+|next\s+|this\s+)?{dname}\b'
        if re.search(pat, lower):
            days_ahead = didx - today.weekday()
            if days_ahead <= 0:
                days_ahead += 7
            target = today + timedelta(days=days_ahead)
            clean = re.sub(pat, '', clean, flags=re.I)
            return target.isoformat(), clean.strip()

    return today.isoformat(), clean.strip()

def clean_command_phrase(text: str) -> str:
    curr = text.strip()
    for prefix in CONVERSATIONAL_PREFIXES:
        curr = re.sub(prefix, '', curr, flags=re.I).strip()
    
    # Strip trailing punctuation, prepositions like "at", "on", "by", "for", "every", "each"
    curr = re.sub(r'\s+(?:at|on|by|for|in|due|every|each|daily)$', '', curr, flags=re.I)
    curr = re.sub(r'^(?:at|on|by|for|in|due)\s+', '', curr, flags=re.I)
    curr = re.sub(r'\s+', ' ', curr).strip(' :,-.!?')
    return curr

def parse_single_task_instruction(text: str) -> Dict[str, Any]:
    original = text
    prio, text_prio = parse_priority(text)
    task_date, text_date = parse_date(text_prio)
    start_time, end_time, text_time = parse_time(text_date)
    
    title = clean_command_phrase(text_time)
    if not title:
        title = original.strip(' ,.-!?')
    
    # If title is still empty, give a clean fallback
    if not title:
        title = "New Task"

    # Capitalize cleanly
    title = title[0].upper() + title[1:]

    cat = infer_category(title, original)

    return {
        "title": title,
        "description": "Created automatically by AIRA AI Assistant",
        "task_date": task_date,
        "due_date": task_date,
        "start_time": start_time,
        "end_time": end_time,
        "priority": prio,
        "category": cat,
        "status": "pending",
        "completed": False,
        "is_focus": (prio in ["Urgent", "High"])
    }

def process_ai_command(command: str) -> Dict[str, Any]:
    cmd = command.strip()
    if not cmd:
        return {
            "success": False,
            "action": "none",
            "reply": "Please tell me what task you would like to schedule!",
            "tasks": []
        }

    lower_cmd = cmd.lower().strip()

    # Conversational small talk
    if lower_cmd in ["hi", "hello", "hey", "hola", "yo", "good morning", "good evening"]:
        return {
            "success": True,
            "action": "greeting",
            "reply": "Hello Shivam! 👋 Just tell me what you need to do—like 'gym at 7', 'buy milk', or 'study DSA tomorrow 2pm'—and I'll organize and schedule it automatically!",
            "tasks": []
        }

    if any(lower_cmd == q for q in ["who are you", "what can you do", "help"]):
        return {
            "success": True,
            "action": "help",
            "reply": "I am AIRA, your smart AI productivity assistant. You don't need any special commands! Just type or speak naturally: 'read 20 pages tonight', 'exam on 28th', 'groceries, laundry, haircut', or 'clear completed tasks'.",
            "tasks": []
        }

    if lower_cmd in ["thanks", "thank you", "great", "awesome", "perfect"]:
        return {
            "success": True,
            "action": "courtesy",
            "reply": "You're very welcome! Keep up the momentum and stay consistent! 🚀",
            "tasks": []
        }

    # 1. Action: Clear completed tasks
    if any(k in lower_cmd for k in ["clear completed", "delete completed", "remove completed", "clean completed", "clear done"]):
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT count(*) FROM tasks WHERE completed = 1")
        count = cursor.fetchone()[0]
        cursor.execute("DELETE FROM tasks WHERE completed = 1")
        conn.commit()
        conn.close()
        return {
            "success": True,
            "action": "cleared_tasks",
            "reply": f"Cleaned up {count} completed mission(s) from your schedule.",
            "tasks": [],
            "count": count
        }

    # 2. Action: List/Query today's tasks
    if any(k in lower_cmd for k in ["what are my tasks", "show tasks", "list tasks", "my missions", "what do i have today", "show my schedule", "what's for today"]):
        today_str = date.today().isoformat()
        all_tasks = db.get_tasks()
        today_tasks = [t for t in all_tasks if (t.get("task_date") == today_str or t.get("due_date") == today_str) and not t.get("completed")]
        
        if not today_tasks:
            reply = "You have no pending tasks scheduled for today. You're completely caught up! 🎉"
        else:
            task_list_str = "\n• " + "\n• ".join([f"{t['title']} ({t.get('category', 'Personal')} • {t.get('priority', 'Medium')}, {t.get('start_time') or 'Anytime'})" for t in today_tasks[:6]])
            reply = f"You have {len(today_tasks)} pending mission(s) today:{task_list_str}"
            
        return {
            "success": True,
            "action": "queried_tasks",
            "reply": reply,
            "tasks": today_tasks,
            "count": len(today_tasks)
        }

    # 3. Multi-task detection
    # Handles:
    # - Bulleted or numbered items: 1. A 2. B 3. C
    # - "then" sequences: A then B then C
    # - Comma / "and" lists: milk, eggs, bread / buy milk and call mom and workout
    raw_sub_tasks = []

    # Strip multi-prefix like "Add 3 tasks:" or "Schedule tasks: A, B, and C"
    multi_prefix_match = re.search(r'^(?:please\s+)?(?:add|create|schedule)?\s*(?:\d+)?\s*(?:tasks|missions|items)?:?\s*(.+)$', cmd, re.I | re.DOTALL)
    candidate_body = multi_prefix_match.group(1) if multi_prefix_match else cmd

    # Numbered / bulleted lines
    numbered_split = [l.strip() for l in re.split(r'\n|(?<=\d)\.\s+|(?<=;)\s*', candidate_body) if l.strip()]
    if len(numbered_split) > 1 and any(re.match(r'^(?:[•\-\*]|\d+[\.\)])\s*', l) for l in numbered_split):
        for line in numbered_split:
            sub = re.sub(r'^(?:[•\-\*]|\d+[\.\)])\s*', '', line).strip()
            if sub and not re.match(r'^(?:tasks|missions|todo|here are):?$', sub, re.I):
                raw_sub_tasks.append(sub)
    elif " then " in candidate_body.lower():
        # e.g., "gym then study then sleep"
        raw_sub_tasks = [p.strip() for p in re.split(r'\s+then\s+', candidate_body, flags=re.I) if p.strip()]
    elif "," in candidate_body:
        # e.g., "buy milk, laundry, haircut"
        parts = [p.strip() for p in re.split(r',\s*(?:and\s+)?|\s+and\s+', candidate_body, flags=re.I) if p.strip()]
        if len(parts) >= 2 and all(len(p) >= 2 for p in parts):
            raw_sub_tasks = parts
    elif " and " in candidate_body.lower():
        parts = [p.strip() for p in re.split(r'\s+and\s+', candidate_body, flags=re.I) if p.strip()]
        # Verify both parts look like tasks
        if len(parts) >= 2 and all(len(p) >= 3 for p in parts):
            raw_sub_tasks = parts

    created_tasks = []

    if len(raw_sub_tasks) > 1:
        for sub_text in raw_sub_tasks:
            parsed = parse_single_task_instruction(sub_text)
            if parsed["title"]:
                task_record = db.create_task(parsed)
                created_tasks.append(task_record)
        
        reply = f"Scheduled {len(created_tasks)} tasks for you!"
    else:
        # Single task creation (handles ANY arbitrary phrase, even 1 word!)
        parsed = parse_single_task_instruction(cmd)
        task_record = db.create_task(parsed)
        created_tasks.append(task_record)
        
        time_part = f" at {parsed['start_time']}" if parsed['start_time'] else ""
        date_part = f" on {parsed['task_date']}"
        reply = f"Added '{parsed['title']}' ({parsed['category']} • {parsed['priority']}){time_part}{date_part}!"

    return {
        "success": True,
        "action": "created_tasks",
        "reply": reply,
        "tasks": created_tasks,
        "count": len(created_tasks)
    }
