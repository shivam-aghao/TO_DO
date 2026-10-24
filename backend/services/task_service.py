import csv
import io
import re
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Tuple
from backend.database import db

def parse_date_string(val: str) -> str:
    """Robust date parsing for various formats."""
    val = (val or "").strip()
    if not val:
        return date.today().isoformat()
    
    val_lower = val.lower()
    today = date.today()
    if val_lower == "today":
        return today.isoformat()
    if val_lower == "tomorrow":
        return (today + timedelta(days=1)).isoformat()
    if val_lower == "yesterday":
        return (today - timedelta(days=1)).isoformat()

    formats = [
        "%Y-%m-%d", "%d-%m-%Y", "%m-%d-%Y",
        "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y",
        "%Y.%m.%d", "%d.%m.%Y",
        "%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y"
    ]
    for fmt in formats:
        try:
            return datetime.strptime(val, fmt).date().isoformat()
        except Exception:
            pass

    return date.today().isoformat()

def normalize_priority(val: str) -> str:
    val = (val or "").strip().lower()
    if val in ["urgent", "p1", "critical", "4"]:
        return "Urgent"
    if val in ["high", "p2", "3"]:
        return "High"
    if val in ["medium", "med", "p3", "2", "normal"]:
        return "Medium"
    if val in ["low", "p4", "1"]:
        return "Low"
    return "Medium"

def normalize_time(val: str) -> str:
    val = (val or "").strip()
    if not val:
        return ""
    # Try parsing 12h or 24h formats: 10:00, 10:00 AM, 2:30pm, 14:00
    for fmt in ["%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p", "%I %p"]:
        try:
            dt = datetime.strptime(val.upper(), fmt)
            return dt.strftime("%H:%M")
        except Exception:
            pass
    return val

def import_tasks_from_csv(content_str: str) -> Tuple[int, int, List[str], List[Dict[str, Any]]]:
    """
    Parses a CSV string and inserts tasks into the database.
    Returns (imported_count, skipped_count, errors_list, sample_tasks)
    """
    imported = 0
    skipped = 0
    errors = []
    created_tasks = []

    f = io.StringIO(content_str)
    reader = csv.reader(f)

    headers = None
    header_map = {}

    for row_idx, row in enumerate(reader):
        if not row or not any(field.strip() for field in row):
            continue

        if headers is None:
            # First row is headers
            headers = [h.strip().lower() for h in row]
            for col_idx, col in enumerate(headers):
                if any(k in col for k in ["title", "task", "name", "todo", "item"]):
                    header_map["title"] = col_idx
                elif any(k in col for k in ["description", "desc", "detail"]):
                    header_map["description"] = col_idx
                elif any(k in col for k in ["date", "due"]):
                    header_map["task_date"] = col_idx
                elif any(k in col for k in ["start", "start_time"]):
                    header_map["start_time"] = col_idx
                elif any(k in col for k in ["end", "end_time"]):
                    header_map["end_time"] = col_idx
                elif any(k in col for k in ["priority", "prio"]):
                    header_map["priority"] = col_idx
                elif any(k in col for k in ["category", "tag", "project"]):
                    header_map["category"] = col_idx
                elif any(k in col for k in ["notes", "note", "comment"]):
                    header_map["notes"] = col_idx
                elif any(k in col for k in ["complete", "status", "done"]):
                    header_map["status"] = col_idx

            if "title" not in header_map:
                # Default first column as title
                header_map["title"] = 0
            continue

        # Extract values
        try:
            def get_col(field_name, default=""):
                if field_name in header_map and header_map[field_name] < len(row):
                    return row[header_map[field_name]].strip()
                return default

            title = get_col("title")
            if not title:
                skipped += 1
                continue

            desc = get_col("description")
            date_raw = get_col("task_date")
            task_date = parse_date_string(date_raw)
            start_time = normalize_time(get_col("start_time"))
            end_time = normalize_time(get_col("end_time"))
            priority = normalize_priority(get_col("priority"))
            category = get_col("category") or "Personal"
            notes = get_col("notes")
            
            status_val = get_col("status").lower()
            is_completed = status_val in ["1", "true", "yes", "completed", "done", "checked"]

            task_payload = {
                "title": title,
                "description": desc,
                "task_date": task_date,
                "due_date": task_date,
                "start_time": start_time or None,
                "end_time": end_time or None,
                "priority": priority,
                "category": category.capitalize() if category else "Personal",
                "status": "completed" if is_completed else "pending",
                "completed": is_completed,
                "notes": notes
            }

            created = db.create_task(task_payload)
            created_tasks.append(created)
            imported += 1
        except Exception as e:
            skipped += 1
            errors.append(f"Row {row_idx + 1}: {str(e)}")

    return imported, skipped, errors, created_tasks[:10]

def export_tasks_as_csv() -> str:
    """Exports all tasks to CSV format."""
    tasks = db.get_tasks(sort_by="created")
    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow([
        "Title", "Description", "Date", "Start Time", "End Time",
        "Priority", "Category", "Status", "Completed", "Notes"
    ])
    for t in tasks:
        writer.writerow([
            t.get("title", ""),
            t.get("description", ""),
            t.get("task_date", ""),
            t.get("start_time", ""),
            t.get("end_time", ""),
            t.get("priority", "Medium"),
            t.get("category", "Personal"),
            t.get("status", "pending"),
            "Yes" if t.get("completed") else "No",
            t.get("notes", "")
        ])
    return output.getvalue()

