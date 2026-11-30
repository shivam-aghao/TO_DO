import csv
import io
import re
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Tuple, Optional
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

    # Handle ISO datetime strings like 2026-11-30T10:00:00
    if len(val) >= 10 and val[4:5] == "-" and val[7:8] == "-":
        try:
            return date.fromisoformat(val[:10]).isoformat()
        except Exception:
            pass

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

def normalize_time(val: str) -> Optional[str]:
    val = (val or "").strip()
    if not val:
        return None
    # Try parsing 12h or 24h formats: 10:00, 10:00 AM, 2:30pm, 14:00
    for fmt in ["%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p", "%I %p", "%I%p"]:
        try:
            dt = datetime.strptime(val.upper(), fmt)
            return dt.strftime("%H:%M")
        except Exception:
            pass
    return None

def _detect_csv_dialect(content_str: str):
    """Detect CSV delimiter (, ; \\t |) with safe fallback to standard comma."""
    sample = "\n".join(content_str.splitlines()[:10])
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except Exception:
        return csv.excel

def _map_csv_headers(row: List[str]) -> Dict[str, int]:
    """Map normalized CSV header names to task fields without 'task_*' collisions."""
    headers = [h.lstrip("\ufeff").strip().lower() for h in row]
    header_map: Dict[str, int] = {}

    for col_idx, col in enumerate(headers):
        norm = re.sub(r"[\s\-]+", "_", col)
        if not norm:
            continue
        if any(k in norm for k in ["description", "desc", "detail"]):
            header_map.setdefault("description", col_idx)
        elif any(k in norm for k in ["start_time", "start", "from"]):
            header_map.setdefault("start_time", col_idx)
        elif any(k in norm for k in ["end_time", "end", "until"]):
            header_map.setdefault("end_time", col_idx)
        elif any(k in norm for k in ["date", "due"]):
            header_map.setdefault("task_date", col_idx)
        elif any(k in norm for k in ["priority", "prio"]):
            header_map.setdefault("priority", col_idx)
        elif any(k in norm for k in ["category", "tag", "project", "subject"]):
            header_map.setdefault("category", col_idx)
        elif any(k in norm for k in ["notes", "note", "comment", "remark"]):
            header_map.setdefault("notes", col_idx)
        elif any(k in norm for k in ["complete", "done"]):
            header_map["completed_flag"] = col_idx
        elif "status" in norm:
            header_map.setdefault("status", col_idx)
        elif norm in ["title", "task", "name", "todo", "item"] or any(
            k in norm for k in ["title", "task_name", "task_title", "todo", "item"]
        ):
            header_map.setdefault("title", col_idx)

    return header_map

def import_tasks_from_csv(content_str: str) -> Tuple[int, int, List[str], List[Dict[str, Any]]]:
    """
    Parses a CSV string and inserts tasks into the database.
    Returns (imported_count, skipped_count, errors_list, sample_tasks)
    """
    imported = 0
    skipped = 0
    errors = []
    created_tasks = []

    cleaned = (content_str or "").lstrip("\ufeff")
    dialect = _detect_csv_dialect(cleaned)
    f = io.StringIO(cleaned, newline="")
    reader = csv.reader(f, dialect=dialect)

    rows = [r for r in reader if r and any(field.strip() for field in r)]
    if not rows:
        return 0, 0, ["CSV file contains no rows."], []

    header_map = _map_csv_headers(rows[0])
    if header_map:
        if "title" not in header_map:
            header_map["title"] = 0
        data_rows = rows[1:]
        row_offset = 2
    else:
        # Headerless CSV: treat row 0 as data with column 0 as title
        header_map = {"title": 0}
        data_rows = rows
        row_offset = 1

    for idx, row in enumerate(data_rows):
        row_num = idx + row_offset
        try:
            def get_col(field_name: str, default: str = "") -> str:
                col_i = header_map.get(field_name)
                if col_i is not None and col_i < len(row):
                    return row[col_i].strip()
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

            completed_val = (get_col("completed_flag") or get_col("status")).lower()
            is_completed = completed_val in ["1", "true", "yes", "completed", "done", "checked"]

            task_payload = {
                "title": title,
                "description": desc,
                "task_date": task_date,
                "due_date": task_date,
                "start_time": start_time,
                "end_time": end_time,
                "priority": priority,
                "category": category.strip() or "Personal",
                "status": "completed" if is_completed else "pending",
                "completed": is_completed,
                "notes": notes
            }

            created = db.create_task(task_payload)
            created_tasks.append(created)
            imported += 1
        except Exception as e:
            skipped += 1
            errors.append(f"Row {row_num}: {str(e)}")

    return imported, skipped, errors, created_tasks[:10]

def export_tasks_as_csv() -> str:
    """Exports all tasks to CSV format."""
    tasks = db.get_tasks(sort_by="created")
    output = io.StringIO(newline="")
    writer = csv.writer(output)

    writer.writerow([
        "Title", "Description", "Date", "Start Time", "End Time",
        "Priority", "Category", "Status", "Completed", "Notes"
    ])
    for t in tasks:
        writer.writerow([
            t.get("title") or "",
            t.get("description") or "",
            t.get("task_date") or "",
            t.get("start_time") or "",
            t.get("end_time") or "",
            t.get("priority") or "Medium",
            t.get("category") or "Personal",
            t.get("status") or "pending",
            "Yes" if t.get("completed") else "No",
            t.get("notes") or ""
        ])
    return output.getvalue()

