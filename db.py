"""
db.py — MongoDB Database layer for ClipForge Studio.

Provides persistence for:
  - Users & Authentication (Signup, Login, Sessions)
  - User-scoped Connected Social Accounts (YouTube, Instagram, Facebook)
  - Background Video Processing Jobs & History
  - Publishing History
"""

import os
import secrets
import hashlib
import datetime
import logging
import threading
from typing import Optional, Dict, Any, List
from pathlib import Path
from dotenv import load_dotenv
import pymongo
from pymongo.errors import ConnectionFailure, PyMongoError

load_dotenv()

logger = logging.getLogger("clipforge.db")

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/clipforge")

_client: Optional[pymongo.MongoClient] = None
_db = None
_db_lock = threading.Lock()


def get_db():
    global _client, _db
    if _db is not None:
        return _db
    with _db_lock:
        if _db is not None:
            return _db
        try:
            _client = pymongo.MongoClient(MONGODB_URI, serverSelectionTimeoutMS=2000)
            # Verify connection
            _client.admin.command("ping")
            # Extract database name from URI, default to 'clipforge'
            parsed_db_name = pymongo.uri_parser.parse_uri(MONGODB_URI).get("database") or "clipforge"
            _db = _client[parsed_db_name]
            logger.info("Connected to MongoDB successfully: %s", parsed_db_name)

            # Ensure indexes
            _db.users.create_index("username", unique=True)
            try:
                existing_idx = _db.users.index_information().get("email_1")
                if existing_idx and not existing_idx.get("sparse"):
                    _db.users.drop_index("email_1")
            except Exception:
                pass
            _db.users.create_index("email", unique=True, sparse=True)
            _db.sessions.create_index("token", unique=True)
            _db.sessions.create_index("expires_at", expireAfterSeconds=0)
            _db.accounts.create_index([("user_id", pymongo.ASCENDING), ("id", pymongo.ASCENDING)])
            _db.jobs.create_index([("user_id", pymongo.ASCENDING), ("created_at", pymongo.DESCENDING)])
            _db.jobs.create_index("id", unique=True)
            _db.youtube_cookies.create_index("user_id", unique=True)
            return _db
        except Exception as exc:
            logger.warning("MongoDB connection failed (%s); fallback mode enabled.", exc)
            return None


def is_db_connected() -> bool:
    try:
        db = get_db()
        return db is not None
    except Exception:
        return False


# ──────────────────────────────────────────────────────────────────────────────
# Password & Auth Utilities
# ──────────────────────────────────────────────────────────────────────────────

def _hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    if not salt:
        salt = secrets.token_hex(16)
    hashed = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return hashed, salt


def _verify_password(password: str, hashed: str, salt: str) -> bool:
    expected, _ = _hash_password(password, salt)
    return secrets.compare_digest(expected, hashed)


# ──────────────────────────────────────────────────────────────────────────────
# User Management
# ──────────────────────────────────────────────────────────────────────────────

def create_user(username: str, email: str, password: str, name: str = "") -> Dict[str, Any]:
    db = get_db()
    if db is None:
        raise RuntimeError("MongoDB is not connected")

    username = username.strip().lower()
    email = (email or "").strip().lower()

    if not username or not password:
        raise ValueError("Username and password are required")

    if db.users.find_one({"username": username}):
        raise ValueError("Username is already taken")

    if email and db.users.find_one({"email": email}):
        raise ValueError("Email is already registered")

    pwd_hash, salt = _hash_password(password)
    user_id = secrets.token_hex(12)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    user_doc = {
        "_id": user_id,
        "id": user_id,
        "username": username,
        "name": name.strip() or username.capitalize(),
        "password_hash": pwd_hash,
        "salt": salt,
        "created_at": now,
    }
    if email:
        user_doc["email"] = email

    db.users.insert_one(user_doc)
    return {
        "id": user_id,
        "username": username,
        "email": email,
        "name": user_doc["name"],
        "created_at": now,
    }


def authenticate_user(username_or_email: str, password: str) -> Optional[Dict[str, Any]]:
    db = get_db()
    if db is None:
        return None

    query = (username_or_email or "").strip().lower()
    if not query:
        return None
    user = db.users.find_one({"$or": [{"username": query}, {"email": query}]})
    if not user:
        return None

    if not _verify_password(password, user.get("password_hash", ""), user.get("salt", "")):
        return None

    return {
        "id": user["id"],
        "username": user["username"],
        "email": user.get("email") or "",
        "name": user.get("name", user["username"]),
        "created_at": user.get("created_at"),
    }


def create_session(user_id: str, days_valid: int = 30) -> str:
    db = get_db()
    token = secrets.token_urlsafe(32)
    now = datetime.datetime.now(datetime.timezone.utc)
    expires = now + datetime.timedelta(days=days_valid)

    if db is not None:
        db.sessions.insert_one({
            "token": token,
            "user_id": user_id,
            "created_at": now,
            "expires_at": expires,
        })
    return token


def get_user_by_token(token: str) -> Optional[Dict[str, Any]]:
    db = get_db()
    if db is None or not token:
        return None

    session = db.sessions.find_one({"token": token})
    if not session:
        return None

    # Check expiration
    if session.get("expires_at"):
        exp = session["expires_at"]
        if isinstance(exp, str):
            exp = datetime.datetime.fromisoformat(exp)
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=datetime.timezone.utc)
        if exp < datetime.datetime.now(datetime.timezone.utc):
            db.sessions.delete_one({"token": token})
            return None

    user = db.users.find_one({"id": session["user_id"]})
    if not user:
        return None

    return {
        "id": user["id"],
        "username": user["username"],
        "email": user.get("email") or "",
        "name": user.get("name", user["username"]),
        "created_at": user.get("created_at"),
    }


def revoke_session(token: str) -> bool:
    db = get_db()
    if db is not None and token:
        res = db.sessions.delete_one({"token": token})
        return res.deleted_count > 0
    return False


# ──────────────────────────────────────────────────────────────────────────────
# User-scoped Connected Accounts
# ──────────────────────────────────────────────────────────────────────────────

def db_load_accounts(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    db = get_db()
    if db is None:
        # Fallback to local file if mongo not available
        import storage
        return storage.load_accounts(user_id)

    if user_id and user_id != "global":
        query = {"$or": [{"user_id": user_id}, {"user_id": "global"}]}
    else:
        query = {"user_id": "global"}

    cursor = db.accounts.find(query)
    results = []
    for doc in cursor:
        doc.pop("_id", None)
        results.append(doc)
    return results


def db_find_account(account_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    db = get_db()
    if db is None:
        import storage
        return storage.find_account(account_id, user_id)

    query: dict[str, Any] = {"id": account_id}
    if user_id and user_id != "global":
        query["$or"] = [{"user_id": user_id}, {"user_id": "global"}]

    doc = db.accounts.find_one(query)
    if doc:
        doc.pop("_id", None)
    return doc


def db_upsert_account(account: Dict[str, Any], user_id: Optional[str] = None) -> None:
    db = get_db()
    if user_id:
        account["user_id"] = user_id
    elif "user_id" not in account or not account["user_id"]:
        account["user_id"] = "global"

    if db is None:
        import storage
        storage.upsert_account(account, user_id)
        return

    doc = dict(account)
    db.accounts.replace_one(
        {"id": account["id"], "user_id": doc["user_id"]},
        doc,
        upsert=True,
    )


def db_delete_account(account_id: str, user_id: Optional[str] = None) -> bool:
    db = get_db()
    if db is None:
        import storage
        return storage.delete_account(account_id, user_id)

    query: dict[str, Any] = {"id": account_id}
    if user_id and user_id != "global":
        query["$or"] = [{"user_id": user_id}, {"user_id": "global"}]

    res = db.accounts.delete_one(query)
    return res.deleted_count > 0


# ──────────────────────────────────────────────────────────────────────────────
# Video Processing Jobs Tracking
# ──────────────────────────────────────────────────────────────────────────────

def db_save_job(job_data: Dict[str, Any]) -> None:
    db = get_db()
    if db is None:
        return

    job_id = job_data.get("id") or job_data.get("job_id")
    if not job_id:
        return

    doc = dict(job_data)
    doc["_id"] = job_id
    doc["id"] = job_id
    if "updated_at" not in doc:
        doc["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

    db.jobs.replace_one({"id": job_id}, doc, upsert=True)


def db_get_job(job_id: str) -> Optional[Dict[str, Any]]:
    db = get_db()
    if db is None:
        return None

    doc = db.jobs.find_one({"id": job_id})
    if doc:
        doc.pop("_id", None)
    return doc


def db_list_jobs(user_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    db = get_db()
    if db is None:
        return []

    query = {}
    if user_id and user_id != "global":
        query["$or"] = [{"user_id": user_id}, {"user_id": "guest"}, {"user_id": "global"}, {"user_id": {"$exists": False}}]

    cursor = db.jobs.find(query).sort("created_at", pymongo.DESCENDING).limit(limit)
    jobs = []
    for doc in cursor:
        doc.pop("_id", None)
        jobs.append(doc)
    return jobs


def db_delete_job(job_id: str, user_id: Optional[str] = None) -> bool:
    db = get_db()
    if db is None:
        return False
    query: dict[str, Any] = {"id": job_id}
    if user_id and user_id != "global":
        query["$or"] = [{"user_id": user_id}, {"user_id": "guest"}, {"user_id": "global"}]
    res = db.jobs.delete_one(query)
    return res.deleted_count > 0


def db_clear_completed_jobs(user_id: Optional[str] = None) -> int:
    """Clear completed or cancelled jobs for a user."""
    db = get_db()
    if db is None:
        return 0
    query: dict[str, Any] = {"status": {"$in": ["completed", "cancelled", "failed"]}}
    if user_id and user_id != "global":
        query["$or"] = [{"user_id": user_id}, {"user_id": "guest"}, {"user_id": "global"}]
    res = db.jobs.delete_many(query)
    return res.deleted_count


def db_cleanup_stale_jobs() -> int:
    """Mark any jobs left in 'queued', 'downloading', or 'processing' as 'failed' (interrupted) on server restart."""
    db = get_db()
    if db is None:
        return 0
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    res = db.jobs.update_many(
        {"status": {"$in": ["queued", "downloading", "processing"]}},
        {"$set": {"status": "failed", "message": "Job interrupted (server restarted)", "updated_at": now}}
    )
    return res.modified_count


# ──────────────────────────────────────────────────────────────────────────────
# Publish History
# ──────────────────────────────────────────────────────────────────────────────

def db_record_publish_job(job: Dict[str, Any]) -> None:
    db = get_db()
    if db is None:
        import storage
        storage.append_history_record(job)
        return

    doc = dict(job)
    job_id = job.get("job_id") or secrets.token_hex(8)
    doc["_id"] = job_id
    db.publish_history.replace_one({"_id": job_id}, doc, upsert=True)


def db_get_publish_history(user_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    db = get_db()
    if db is None:
        import storage
        return storage.load_history()[:limit]

    query = {}
    if user_id:
        query["user_id"] = user_id

    cursor = db.publish_history.find(query).sort("started_at", pymongo.DESCENDING).limit(limit)
    items = []
    for doc in cursor:
        doc.pop("_id", None)
        items.append(doc)
    return items


def db_delete_publish_record(job_id: str) -> bool:
    db = get_db()
    if db is None:
        return False
    res = db.publish_history.delete_one({"$or": [{"_id": job_id}, {"job_id": job_id}]})
    return res.deleted_count > 0


def db_clear_publish_history(user_id: Optional[str] = None) -> int:
    db = get_db()
    if db is None:
        return 0
    query = {"user_id": user_id} if user_id else {}
    res = db.publish_history.delete_many(query)
    return res.deleted_count


# ------------------------------------------------------------------ #
# Transcripts & Clip Metadata Persistence                            #
# ------------------------------------------------------------------ #

def db_save_transcript(video_id: str, transcript_data: Dict[str, Any]) -> None:
    """Save full video transcription in MongoDB."""
    db = get_db()
    if db is None:
        return
    doc = dict(transcript_data)
    doc["video_id"] = video_id
    doc["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    db.transcripts.replace_one({"video_id": video_id}, doc, upsert=True)


def db_get_transcript(video_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve full video transcription by video_id."""
    db = get_db()
    if db is None:
        return None
    doc = db.transcripts.find_one({"video_id": video_id})
    if doc:
        doc.pop("_id", None)
    return doc


def db_save_clip_metadata(clip_name: str, meta: Dict[str, Any]) -> None:
    """Save clip time bounds and source metadata."""
    db = get_db()
    if db is None:
        return
    doc = dict(meta)
    doc["clip_name"] = clip_name
    doc["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    db.clip_metadata.replace_one({"clip_name": clip_name}, doc, upsert=True)


def db_get_clip_metadata(clip_name: str) -> Optional[Dict[str, Any]]:
    """Retrieve clip metadata (start_time, end_time, source_video_id)."""
    db = get_db()
    if db is None:
        return None
    doc = db.clip_metadata.find_one({"clip_name": clip_name})
    if doc:
        doc.pop("_id", None)
    return doc


# ------------------------------------------------------------------ #
# Per-User Encrypted YouTube Cookies Persistence                     #
# ------------------------------------------------------------------ #

def db_save_user_youtube_cookies(user_id: str, cookie_doc: Dict[str, Any]) -> None:
    """Persist encrypted YouTube cookies and diagnostics scoped to a user_id."""
    db = get_db()
    if db is None or not user_id:
        return
    doc = dict(cookie_doc)
    doc["user_id"] = user_id
    doc["updated_at"] = doc.get("updated_at") or datetime.datetime.now(datetime.timezone.utc).isoformat()
    db.youtube_cookies.replace_one({"user_id": user_id}, doc, upsert=True)


def db_get_user_youtube_cookies(user_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve encrypted YouTube cookies record for a specific user_id."""
    db = get_db()
    if db is None or not user_id:
        return None
    doc = db.youtube_cookies.find_one({"user_id": user_id})
    if doc:
        doc.pop("_id", None)
    return doc


def db_update_user_youtube_cookies_test(
    user_id: str,
    ok: bool,
    message: str,
    tested_at: Optional[str] = None,
) -> None:
    """Record the latest live YouTube verification result on a user's cookie document."""
    db = get_db()
    if db is None or not user_id:
        return
    ts = tested_at or datetime.datetime.now(datetime.timezone.utc).isoformat()
    db.youtube_cookies.update_one(
        {"user_id": user_id},
        {
            "$set": {
                "last_tested_at": ts,
                "last_test_ok": bool(ok),
                "last_test_message": message,
            }
        },
    )


def db_delete_user_youtube_cookies(user_id: str) -> bool:
    """Delete stored YouTube cookies for a specific user_id."""
    db = get_db()
    if db is None or not user_id:
        return False
    res = db.youtube_cookies.delete_one({"user_id": user_id})
    return res.deleted_count > 0

