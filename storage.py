"""
storage.py — Thin JSON flat-file helpers for ClipForge Studio.

All persistent state (accounts, publish history) lives in two JSON files
inside the `data/` directory.  No database, no encryption — keep it simple
and local.
"""

import json
import os
import threading
from pathlib import Path

# ──────────────────────────────────────────────────────────────────────────────
# File paths
# ──────────────────────────────────────────────────────────────────────────────

_DATA_DIR = Path(os.getenv("DATA_DIR", str(Path(__file__).resolve().parent / "data"))).resolve()

ACCOUNTS_FILE = _DATA_DIR / "accounts.json"
HISTORY_FILE  = _DATA_DIR / "publish_history.json"

# ──────────────────────────────────────────────────────────────────────────────
# Low-level helpers
# ──────────────────────────────────────────────────────────────────────────────

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _locks_guard:
        lock = _locks.get(key)
        if lock is None:
            lock = threading.Lock()
            _locks[key] = lock
        return lock


def _read_json_unlocked(path: Path, default: dict | None = None) -> dict:
    if not path.exists():
        return dict(default) if default is not None else {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return dict(default) if default is not None else {}


def _write_json_unlocked(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
    tmp.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    tmp.replace(path)


def read_json(path: Path, default: dict | None = None) -> dict:
    """Read a JSON file and return its content as a dict.
    Returns `default` (or {}) when the file does not exist or is malformed.
    """
    with _lock_for(path):
        return _read_json_unlocked(path, default)


def write_json(path: Path, data: dict) -> None:
    """Atomically write *data* to *path* as pretty-printed JSON."""
    with _lock_for(path):
        _write_json_unlocked(path, data)


def update_json(path: Path, updater, default: dict | None = None):
    """Atomically read, transform, and write *path* under its per-file lock."""
    with _lock_for(path):
        data = _read_json_unlocked(path, default)
        result = updater(data)
        _write_json_unlocked(path, data)
        return result


# ──────────────────────────────────────────────────────────────────────────────
# Accounts helpers
# ──────────────────────────────────────────────────────────────────────────────

def load_accounts(user_id: str | None = None) -> list[dict]:
    try:
        import db
        if db.is_db_connected():
            return db.db_load_accounts(user_id)
    except Exception:
        pass
    return read_json(ACCOUNTS_FILE, {"accounts": []}).get("accounts", [])


def save_accounts(accounts: list[dict]) -> None:
    write_json(ACCOUNTS_FILE, {"accounts": accounts})


def find_account(account_id: str, user_id: str | None = None) -> dict | None:
    try:
        import db
        if db.is_db_connected():
            return db.db_find_account(account_id, user_id)
    except Exception:
        pass
    return next((a for a in load_accounts() if a["id"] == account_id), None)


def upsert_account(account: dict, user_id: str | None = None) -> None:
    try:
        import db
        if db.is_db_connected():
            db.db_upsert_account(account, user_id)
    except Exception:
        pass

    def _apply(data: dict) -> None:
        accounts = data.setdefault("accounts", [])
        for i, existing in enumerate(accounts):
            if existing.get("id") == account.get("id"):
                accounts[i] = account
                return
        accounts.append(account)

    update_json(ACCOUNTS_FILE, _apply, {"accounts": []})


def delete_account(account_id: str, user_id: str | None = None) -> bool:
    db_deleted = False
    try:
        import db
        if db.is_db_connected():
            db_deleted = bool(db.db_delete_account(account_id, user_id))
    except Exception:
        pass

    def _apply(data: dict) -> bool:
        accounts = data.get("accounts", [])
        new_list = [a for a in accounts if a.get("id") != account_id]
        if len(new_list) == len(accounts):
            return False
        data["accounts"] = new_list
        return True

    json_deleted = bool(update_json(ACCOUNTS_FILE, _apply, {"accounts": []}))
    return db_deleted or json_deleted


# ──────────────────────────────────────────────────────────────────────────────
# Publish history helpers
# ──────────────────────────────────────────────────────────────────────────────

def load_history() -> list[dict]:
    return read_json(HISTORY_FILE, {"records": []}).get("records", [])


def save_history(records: list[dict]) -> None:
    write_json(HISTORY_FILE, {"records": records})


def append_history_record(record: dict) -> None:
    def _apply(data: dict) -> None:
        records = data.setdefault("records", [])
        job_id = record.get("job_id")
        for i, existing in enumerate(records):
            if existing.get("job_id") == job_id:
                records[i] = record
                return
        records.insert(0, record)  # newest first

    update_json(HISTORY_FILE, _apply, {"records": []})


def delete_history_record(job_id: str) -> bool:
    def _apply(data: dict) -> bool:
        records = data.get("records", [])
        new_list = [r for r in records if r.get("job_id") != job_id]
        if len(new_list) == len(records):
            return False
        data["records"] = new_list
        return True

    return bool(update_json(HISTORY_FILE, _apply, {"records": []}))
