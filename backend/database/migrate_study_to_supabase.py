"""
Safe, idempotent migration script: SQLite -> Dedicated Supabase Tables
(study_topics, study_revisions, study_plans, mock_tests).
Never deletes SQLite records before verification.
"""
import shutil
from pathlib import Path
from backend.database.db import DB_FILE, get_connection
from backend.database.supabase_client import get_supabase_client


def backup_sqlite() -> Path:
    bak = DB_FILE.with_suffix(".db.bak_phase3")
    if DB_FILE.exists():
        shutil.copy2(DB_FILE, bak)
    return bak


def migrate_all(batch_size: int = 100):
    bak = backup_sqlite()
    print(f"SQLite backup saved at: {bak}")

    sb = get_supabase_client()
    if not sb:
        print("ERROR: Supabase client not initialized.")
        return False

    tables = ["study_topics", "study_revisions", "study_plans", "mock_tests"]
    for tbl in tables:
        try:
            sb.table(tbl).select("id").limit(1).execute()
        except Exception as e:
            print(f"BLOCKED: Table public.{tbl} not found in Supabase yet ({e}).")
            print("Please run the PHASE 3 SQL block in backend/database/schema.sql inside Supabase SQL Editor, then re-run this script.")
            return False

    conn = get_connection()
    cur = conn.cursor()

    for tbl in tables:
        rows = [dict(r) for r in cur.execute(f"SELECT * FROM {tbl}").fetchall()]
        # Skip rows without valid user_id (never guess ownership)
        valid_rows = [r for r in rows if r.get("user_id")]
        skipped = len(rows) - len(valid_rows)
        if skipped:
            print(f"WARNING: Skipped {skipped} row(s) in {tbl} with missing user_id.")

        if tbl == "study_plans":
            for r in valid_rows:
                r["completed"] = bool(r.get("completed"))

        for i in range(0, len(valid_rows), batch_size):
            chunk = valid_rows[i : i + batch_size]
            sb.table(tbl).upsert(chunk, on_conflict="id").execute()

        supa_cnt = sb.table(tbl).select("id", count="exact").limit(1).execute().count
        print(f"MIGRATED {tbl}: sqlite={len(valid_rows)}, supabase={supa_cnt}")

    conn.close()
    print("MIGRATION_COMPLETE")
    return True


if __name__ == "__main__":
    migrate_all()
