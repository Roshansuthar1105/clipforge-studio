"""
publisher/history.py — Manage publish log entries in MongoDB and data/publish_history.json.
"""

import db
from storage import load_history, save_history, append_history_record, delete_history_record


def get_publish_history() -> list[dict]:
    json_records = load_history()
    if db.is_db_connected():
        try:
            db_records = db.db_get_publish_history(limit=100)
            if db_records:
                # Merge any JSON-only records without duplicates
                seen = {r.get("job_id") for r in db_records if r.get("job_id")}
                merged = list(db_records)
                for r in json_records:
                    if r.get("job_id") not in seen:
                        merged.append(r)
                return merged
        except Exception:
            pass
    return json_records


def record_publish_job(record: dict) -> None:
    append_history_record(record)
    if db.is_db_connected():
        try:
            db.db_record_publish_job(record)
        except Exception:
            pass


def delete_publish_record(job_id: str) -> bool:
    deleted_json = delete_history_record(job_id)
    deleted_db = False
    if db.is_db_connected():
        try:
            deleted_db = db.db_delete_publish_record(job_id)
        except Exception:
            pass
    return deleted_json or deleted_db


def clear_publish_history() -> None:
    save_history([])
    if db.is_db_connected():
        try:
            db.db_clear_publish_history()
        except Exception:
            pass
