"""
services/ytdlp_utils.py — Unified yt-dlp downloader configuration and per-user encrypted cookie management.
Handles YouTube bot check bypasses, deployment environment variables, MongoDB encrypted persistence,
and Netscape cookie normalization/validation.
"""

from __future__ import annotations

import os
import re
import json
import time
import base64
import hashlib
import shutil
import logging
import subprocess
import tempfile
import threading
import datetime
import http.cookiejar
from contextlib import contextmanager
from pathlib import Path
from typing import Optional, Dict, Any, List, Iterator
from urllib.parse import urlparse

from cryptography.fernet import Fernet, InvalidToken
import yt_dlp

import db

logger = logging.getLogger("clipforge.ytdlp")

APP_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = Path(os.getenv("DATA_DIR", str(APP_DIR / "data"))).resolve()
DEFAULT_COOKIES_FILE = BASE_DIR / "cookies.txt"
USER_COOKIES_DIR = BASE_DIR / "user_cookies"
KEY_FILE_PATH = BASE_DIR / ".cookie_key"
_cookies_init_lock = threading.Lock()

AUTH_COOKIE_KEYS = (
    "LOGIN_INFO",
    "SID",
    "HSID",
    "SSID",
    "SAPISID",
    "APISID",
    "__Secure-1PSID",
    "__Secure-3PSID",
    "__Secure-1PAPISID",
    "__Secure-3PAPISID",
)

DEFAULT_TEST_YOUTUBE_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
ALLOWED_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


# ------------------------------------------------------------------ #
# Symmetric Encryption Helpers                                       #
# ------------------------------------------------------------------ #

def _derive_fernet_key(secret: str) -> bytes:
    """Derive a valid 32-byte URL-safe base64 Fernet key from any secret string."""
    raw = secret.strip().encode("utf-8")
    try:
        decoded = base64.urlsafe_b64decode(raw)
        if len(decoded) == 32:
            # Verify Fernet accepts it directly
            Fernet(raw)
            return raw
    except Exception:
        pass
    digest = hashlib.sha256(raw).digest()
    return base64.urlsafe_b64encode(digest)


def _get_cookie_cipher() -> Fernet:
    """Return a Fernet cipher initialized from COOKIE_ENCRYPTION_KEY, AUTH_SECRET, or local key file."""
    env_secret = (os.getenv("COOKIE_ENCRYPTION_KEY") or os.getenv("AUTH_SECRET") or "").strip()
    if env_secret:
        return Fernet(_derive_fernet_key(env_secret))

    is_cloud = any(
        os.getenv(flag)
        for flag in ("RENDER", "RAILWAY_ENVIRONMENT", "FLY_APP_NAME", "DYNO", "KUBERNETES_SERVICE_HOST")
    )
    if is_cloud:
        logger.warning(
            "COOKIE_ENCRYPTION_KEY is not set in deployment; falling back to local key file (%s). "
            "Set COOKIE_ENCRYPTION_KEY so encrypted MongoDB cookies survive container restarts.",
            KEY_FILE_PATH,
        )

    KEY_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if KEY_FILE_PATH.exists():
        key_bytes = KEY_FILE_PATH.read_bytes().strip()
        return Fernet(_derive_fernet_key(key_bytes.decode("utf-8", errors="ignore")))

    new_key = Fernet.generate_key()
    KEY_FILE_PATH.write_bytes(new_key)
    try:
        os.chmod(KEY_FILE_PATH, 0o600)
    except Exception:
        pass
    return Fernet(new_key)


def encrypt_cookies_text(plaintext: str) -> str:
    """Encrypt Netscape cookies text for storage at rest."""
    token = _get_cookie_cipher().encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_cookies_text(ciphertext: str) -> str:
    """Decrypt stored Netscape cookies text."""
    try:
        plain = _get_cookie_cipher().decrypt(ciphertext.encode("utf-8"))
        return plain.decode("utf-8")
    except InvalidToken as exc:
        raise ValueError(
            "Stored cookies could not be decrypted. Verify COOKIE_ENCRYPTION_KEY matches the key used when saving."
        ) from exc


# ------------------------------------------------------------------ #
# Netscape Cookie Formatting & Validation                            #
# ------------------------------------------------------------------ #

def _normalize_cookie_line(line: str) -> str:
    """Normalize a single Netscape cookie line, repairing space-collapsed columns from copy-paste."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return stripped

    if "\t" in stripped:
        parts = stripped.split("\t")
        if len(parts) >= 7:
            return "\t".join(parts[:6] + ["\t".join(parts[6:])])
        return stripped

    # Clipboard copy-paste can convert tabs to spaces: domain flag path secure expiry name value
    ws_parts = stripped.split(None, 6)
    if len(ws_parts) == 7:
        flag = ws_parts[1].upper()
        secure = ws_parts[3].upper()
        expiry = ws_parts[4]
        if flag in ("TRUE", "FALSE") and secure in ("TRUE", "FALSE") and expiry.isdigit():
            ws_parts[1] = flag
            ws_parts[3] = secure
            return "\t".join(ws_parts)

    return stripped


def ensure_netscape_cookie_format(text: str) -> str:
    """
    Ensure the cookies string strictly begins with the Netscape HTTP Cookie File header
    and uses tab-delimited Netscape rows.
    Python's MozillaCookieJar rejects any file whose first line does not match `# Netscape HTTP Cookie File`.
    """
    cleaned = (
        text.strip()
        .strip('"\'')
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\\n", "\n")
        .replace("\\t", "\t")
    )
    if not cleaned:
        return ""

    raw_lines = cleaned.splitlines()
    normalized_lines = [_normalize_cookie_line(line) for line in raw_lines]
    cleaned_body = "\n".join(normalized_lines).strip()

    first_non_empty = next((line.strip() for line in normalized_lines if line.strip()), "")
    if not (
        first_non_empty.startswith("# Netscape HTTP Cookie File")
        or first_non_empty.startswith("# HTTP Cookie File")
    ):
        header = (
            "# Netscape HTTP Cookie File\n"
            "# https://curl.haxx.se/rfc/cookie_spec.html\n"
            "# This is a generated file! Do not edit.\n\n"
        )
        cleaned_body = header + cleaned_body

    return cleaned_body + "\n"


def parse_and_validate_cookies(text: str) -> Dict[str, Any]:
    """
    Normalize, parse via MozillaCookieJar, and validate YouTube cookie presence and expiry.
    Returns normalized text and non-sensitive diagnostics; raises ValueError on invalid input.
    """
    if not text or not text.strip():
        raise ValueError("Cookies content cannot be empty.")

    normalized = ensure_netscape_cookie_format(text)
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".txt",
            prefix="cf_val_",
            delete=False,
        ) as tmp:
            tmp.write(normalized)
            tmp_path = Path(tmp.name)

        cj = http.cookiejar.MozillaCookieJar(str(tmp_path))
        cj.load(ignore_discard=True, ignore_expires=True)
    except Exception as exc:
        raise ValueError(
            "Invalid Netscape cookies format. Export cookies using 'Get cookies.txt LOCALLY' "
            "or ensure lines use 7 tab-separated Netscape columns."
        ) from exc
    finally:
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass

    cookies_list = list(cj)
    if not cookies_list:
        raise ValueError("No valid cookies were found in the provided text.")

    yt_cookies = [c for c in cookies_list if "youtube.com" in (c.domain or "").lower()]
    if not yt_cookies:
        raise ValueError("No '.youtube.com' cookies detected. Please export cookies while signed into YouTube.")

    now_ts = time.time()
    present_names = {c.name for c in yt_cookies}
    auth_cookie_names = [name for name in AUTH_COOKIE_KEYS if name in present_names]
    has_youtube_auth = bool(auth_cookie_names)

    auth_expiries = [
        int(c.expires)
        for c in yt_cookies
        if c.name in AUTH_COOKIE_KEYS and c.expires and int(c.expires) > 0
    ]
    all_expiries = [int(c.expires) for c in yt_cookies if c.expires and int(c.expires) > 0]
    candidate_expiries = auth_expiries or all_expiries

    earliest_expiry: Optional[str] = None
    if candidate_expiries:
        min_exp = min(candidate_expiries)
        earliest_expiry = datetime.datetime.fromtimestamp(min_exp, tz=datetime.timezone.utc).isoformat()

    expired_auth_cookies = [
        c.name
        for c in yt_cookies
        if c.name in AUTH_COOKIE_KEYS and c.expires and 0 < int(c.expires) < now_ts
    ]

    return {
        "normalized": normalized,
        "cookie_count": len(cookies_list),
        "youtube_cookie_count": len(yt_cookies),
        "has_youtube_auth": has_youtube_auth,
        "has_login_info": "LOGIN_INFO" in present_names,
        "auth_cookie_names": auth_cookie_names,
        "earliest_expiry": earliest_expiry,
        "expired_auth_cookies": expired_auth_cookies,
    }


def is_valid_cookie_file(file_path: Path, auto_repair: bool = True) -> bool:
    """
    Verify whether the given file is a valid Netscape cookies file readable by MozillaCookieJar.
    If auto_repair is True and the file lacks the magic header or has collapsed whitespace, repair in-place.
    """
    if not file_path.exists() or not file_path.is_file() or file_path.stat().st_size < 10:
        return False

    try:
        cj = http.cookiejar.MozillaCookieJar(str(file_path))
        cj.load(ignore_discard=True, ignore_expires=True)
        return len(cj) > 0
    except Exception:
        if not auto_repair:
            return False
        try:
            raw = file_path.read_text(encoding="utf-8", errors="ignore")
            if not raw.strip():
                return False
            fixed = ensure_netscape_cookie_format(raw)
            file_path.write_text(fixed, encoding="utf-8")
            cj = http.cookiejar.MozillaCookieJar(str(file_path))
            cj.load(ignore_discard=True, ignore_expires=True)
            logger.info("Automatically repaired Netscape cookie file format at %s", file_path)
            return len(cj) > 0
        except Exception as repair_err:
            logger.warning("Cookie file at %s is invalid and could not be repaired: %s", file_path, repair_err)
            return False


# ------------------------------------------------------------------ #
# Per-User Persistent Cookie Storage (MongoDB + Local Fallback)      #
# ------------------------------------------------------------------ #

def _is_authenticated_user(user_id: Optional[str]) -> bool:
    return bool(user_id and user_id not in ("guest", "global"))


def _user_fallback_file(user_id: str) -> Path:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", user_id)[:64] or "user"
    return USER_COOKIES_DIR / f"{safe_id}.json"


def _load_user_cookie_record(user_id: str) -> Optional[Dict[str, Any]]:
    if not _is_authenticated_user(user_id):
        return None
    if db.is_db_connected():
        doc = db.db_get_user_youtube_cookies(user_id)
        if doc:
            return doc

    fallback_path = _user_fallback_file(user_id)
    if fallback_path.exists():
        try:
            return json.loads(fallback_path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _save_user_cookie_record(user_id: str, doc: Dict[str, Any]) -> None:
    if db.is_db_connected():
        db.db_save_user_youtube_cookies(user_id, doc)
        return

    USER_COOKIES_DIR.mkdir(parents=True, exist_ok=True)
    fallback_path = _user_fallback_file(user_id)
    fallback_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    try:
        os.chmod(fallback_path, 0o600)
    except Exception:
        pass


def _update_user_cookie_test_record(user_id: str, ok: bool, message: str, tested_at: str) -> None:
    if db.is_db_connected():
        db.db_update_user_youtube_cookies_test(user_id, ok=ok, message=message, tested_at=tested_at)
        return

    fallback_path = _user_fallback_file(user_id)
    if fallback_path.exists():
        try:
            doc = json.loads(fallback_path.read_text(encoding="utf-8"))
            doc["last_tested_at"] = tested_at
            doc["last_test_ok"] = bool(ok)
            doc["last_test_message"] = message
            fallback_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        except Exception:
            pass


def save_user_cookies(user_id: str, raw_cookies: str) -> Dict[str, Any]:
    """Validate, encrypt, and persist YouTube cookies scoped to an authenticated user."""
    if not _is_authenticated_user(user_id):
        raise ValueError("Authentication required to save personal YouTube cookies.")

    parsed = parse_and_validate_cookies(raw_cookies)
    encrypted = encrypt_cookies_text(parsed["normalized"])
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

    doc = {
        "user_id": user_id,
        "encrypted_cookies": encrypted,
        "cookie_count": parsed["cookie_count"],
        "youtube_cookie_count": parsed["youtube_cookie_count"],
        "has_youtube_auth": parsed["has_youtube_auth"],
        "auth_cookie_names": parsed["auth_cookie_names"],
        "earliest_expiry": parsed["earliest_expiry"],
        "expired_auth_cookies": parsed["expired_auth_cookies"],
        "updated_at": now_iso,
        "last_tested_at": None,
        "last_test_ok": None,
        "last_test_message": None,
    }
    _save_user_cookie_record(user_id, doc)
    logger.info(
        "Saved encrypted YouTube cookies for user=%s (%d cookies, auth=%s)",
        user_id,
        parsed["cookie_count"],
        parsed["has_youtube_auth"],
    )
    return get_user_cookies_status(user_id)


def delete_user_cookies(user_id: str) -> bool:
    """Delete personal YouTube cookies from MongoDB and local encrypted fallback."""
    if not _is_authenticated_user(user_id):
        return False

    deleted = False
    if db.is_db_connected():
        deleted = db.db_delete_user_youtube_cookies(user_id)

    fallback_path = _user_fallback_file(user_id)
    if fallback_path.exists():
        try:
            fallback_path.unlink()
            deleted = True
        except OSError:
            pass

    return deleted


def get_decrypted_user_cookies(user_id: Optional[str]) -> Optional[str]:
    """Load and decrypt personal YouTube cookies for an authenticated user, or None."""
    if not _is_authenticated_user(user_id):
        return None
    doc = _load_user_cookie_record(user_id)  # type: ignore[arg-type]
    if not doc or not doc.get("encrypted_cookies"):
        return None
    try:
        return decrypt_cookies_text(doc["encrypted_cookies"])
    except Exception as exc:
        logger.warning("Failed to decrypt cookies for user=%s: %s", user_id, exc)
        return None


# ------------------------------------------------------------------ #
# Server-Level Environment & Secret-File Cookie Fallback             #
# ------------------------------------------------------------------ #

def _decode_cookies_base64(b64_text: str) -> str:
    """Decode COOKIES_BASE64 robustly, tolerating whitespace, missing padding, and URL-safe alphabet."""
    compact = re.sub(r"\s+", "", b64_text.strip().strip('"\''))
    if not compact:
        return ""
    padded = compact + ("=" * ((-len(compact)) % 4))
    try:
        return base64.b64decode(padded, validate=True).decode("utf-8", errors="ignore").strip()
    except Exception:
        normalized = padded.replace("-", "+").replace("_", "/")
        return base64.b64decode(normalized).decode("utf-8", errors="ignore").strip()


def init_cookies_from_env() -> Optional[Path]:
    """
    Check if YouTube cookies are passed via server environment variables
    (YOUTUBE_COOKIES, COOKIES_CONTENT, COOKIES_TEXT, YTDLP_COOKIES_TEXT, COOKIES_BASE64)
    and write them to DEFAULT_COOKIES_FILE for fallback usage.
    """
    try:
        raw_cookies = (
            os.getenv("YOUTUBE_COOKIES")
            or os.getenv("COOKIES_CONTENT")
            or os.getenv("COOKIES_TEXT")
            or os.getenv("YTDLP_COOKIES_TEXT")
            or ""
        ).strip()

        b64_cookies = os.getenv("COOKIES_BASE64", "").strip()
        if not raw_cookies and b64_cookies:
            try:
                raw_cookies = _decode_cookies_base64(b64_cookies)
            except Exception as exc:
                logger.warning("Failed to decode COOKIES_BASE64: %s", exc)

        if raw_cookies:
            cleaned = ensure_netscape_cookie_format(raw_cookies)
            with _cookies_init_lock:
                DEFAULT_COOKIES_FILE.parent.mkdir(parents=True, exist_ok=True)
                if DEFAULT_COOKIES_FILE.exists():
                    try:
                        if DEFAULT_COOKIES_FILE.read_text(encoding="utf-8") == cleaned:
                            return DEFAULT_COOKIES_FILE
                    except Exception:
                        pass
                tmp_path = DEFAULT_COOKIES_FILE.with_name(f".{DEFAULT_COOKIES_FILE.name}.{os.getpid()}.{threading.get_ident()}.tmp")
                tmp_path.write_text(cleaned, encoding="utf-8")
                try:
                    os.chmod(tmp_path, 0o600)
                except Exception:
                    pass
                tmp_path.replace(DEFAULT_COOKIES_FILE)
            logger.info("Initialized fallback YouTube cookies from environment variable")
            return DEFAULT_COOKIES_FILE
    except Exception as exc:
        logger.warning("Error initializing cookies from environment: %s", exc)

    return None


def find_cookies_file() -> Optional[Path]:
    """Discover server-level fallback cookies.txt across deployment and local paths."""
    env_file = init_cookies_from_env()
    if env_file and is_valid_cookie_file(env_file, auto_repair=True):
        return env_file

    candidates = [
        os.getenv("COOKIES_FILE"),
        os.getenv("YTDLP_COOKIES"),
        os.getenv("YOUTUBE_COOKIES_FILE"),
        DEFAULT_COOKIES_FILE,
        BASE_DIR / "cookies.txt",
        BASE_DIR / "www.youtube.com_cookies.txt",
        APP_DIR / "cookies.txt",
        APP_DIR / "www.youtube.com_cookies.txt",
        Path("cookies.txt"),
        Path("www.youtube.com_cookies.txt"),
        Path("/etc/secrets/cookies.txt"),
        Path("/app/cookies.txt"),
        Path.home() / "cookies.txt",
    ]

    for cand in candidates:
        if not cand:
            continue
        try:
            cand_p = Path(cand).resolve()
            if is_valid_cookie_file(cand_p, auto_repair=True):
                return cand_p
        except Exception:
            continue

    return None


def _get_fallback_status() -> Dict[str, Any]:
    """Inspect server-level cookie fallback without exposing host filesystem paths."""
    browser_env = os.getenv("COOKIES_FROM_BROWSER", "").strip()
    if browser_env:
        return {
            "available": True,
            "source": "server_browser",
            "has_youtube_auth": True,
            "cookie_count": -1,
            "auth_cookie_names": [],
            "message": f"Server fallback active via local browser '{browser_env}'",
        }

    cookie_path = find_cookies_file()
    if not cookie_path:
        return {
            "available": False,
            "source": "none",
            "has_youtube_auth": False,
            "cookie_count": 0,
            "auth_cookie_names": [],
            "message": "No cookies configured. Bot check may trigger on cloud deployment servers.",
        }

    try:
        content = cookie_path.read_text(encoding="utf-8", errors="ignore")
        parsed = parse_and_validate_cookies(content)
        return {
            "available": True,
            "source": "server_env",
            "has_youtube_auth": parsed["has_youtube_auth"],
            "cookie_count": parsed["cookie_count"],
            "auth_cookie_names": parsed["auth_cookie_names"],
            "earliest_expiry": parsed["earliest_expiry"],
            "message": (
                "Server fallback YouTube cookies active"
                if parsed["has_youtube_auth"]
                else "Server fallback cookies loaded (auth tokens not detected)"
            ),
        }
    except Exception:
        return {
            "available": False,
            "source": "error",
            "has_youtube_auth": False,
            "cookie_count": 0,
            "auth_cookie_names": [],
            "message": "Server fallback cookies file could not be parsed.",
        }


def get_user_cookies_status(user_id: Optional[str]) -> Dict[str, Any]:
    """
    Return safe, non-secret diagnostics for the given user (or server fallback for guests).
    Never returns raw cookie values or internal server filesystem paths.
    """
    is_auth_user = _is_authenticated_user(user_id)
    fallback = _get_fallback_status()

    if is_auth_user:
        doc = _load_user_cookie_record(user_id)  # type: ignore[arg-type]
        if doc and doc.get("encrypted_cookies"):
            decryption_ok = True
            try:
                decrypt_cookies_text(doc["encrypted_cookies"])
            except ValueError:
                decryption_ok = False

            if not decryption_ok:
                return {
                    "authenticated_user": True,
                    "configured": False,
                    "source": "user_db",
                    "has_youtube_auth": False,
                    "cookie_count": int(doc.get("cookie_count") or 0),
                    "auth_cookie_names": list(doc.get("auth_cookie_names") or []),
                    "earliest_expiry": doc.get("earliest_expiry"),
                    "updated_at": doc.get("updated_at"),
                    "last_tested_at": doc.get("last_tested_at"),
                    "last_test_ok": False,
                    "last_test_message": "Decryption key mismatch on server.",
                    "fallback_available": fallback["available"],
                    "message": (
                        "Saved personal cookies could not be decrypted because COOKIE_ENCRYPTION_KEY "
                        "is missing or changed across server restarts. Set a persistent COOKIE_ENCRYPTION_KEY "
                        "in your deployment environment and re-save your cookies."
                    ),
                }

            has_auth = bool(doc.get("has_youtube_auth"))
            expired_list = doc.get("expired_auth_cookies") or []
            if expired_list:
                msg = f"Personal cookies saved, but expired tokens detected ({', '.join(expired_list[:3])}). Re-export fresh cookies."
            elif has_auth:
                msg = "Encrypted personal YouTube cookies active."
            else:
                msg = "Personal cookies saved, but YouTube auth tokens (LOGIN_INFO/SID) were not detected."

            return {
                "authenticated_user": True,
                "configured": True,
                "source": "user_db",
                "has_youtube_auth": has_auth,
                "cookie_count": int(doc.get("cookie_count") or 0),
                "auth_cookie_names": list(doc.get("auth_cookie_names") or []),
                "earliest_expiry": doc.get("earliest_expiry"),
                "updated_at": doc.get("updated_at"),
                "last_tested_at": doc.get("last_tested_at"),
                "last_test_ok": doc.get("last_test_ok"),
                "last_test_message": doc.get("last_test_message"),
                "fallback_available": fallback["available"],
                "message": msg,
            }

        if fallback["available"]:
            return {
                "authenticated_user": True,
                "configured": True,
                "source": fallback["source"],
                "has_youtube_auth": fallback["has_youtube_auth"],
                "cookie_count": fallback["cookie_count"],
                "auth_cookie_names": fallback.get("auth_cookie_names", []),
                "earliest_expiry": fallback.get("earliest_expiry"),
                "updated_at": None,
                "last_tested_at": None,
                "last_test_ok": None,
                "last_test_message": None,
                "fallback_available": True,
                "message": "Using server fallback cookies. Upload personal cookies to isolate your own YouTube session.",
            }

        return {
            "authenticated_user": True,
            "configured": False,
            "source": "none",
            "has_youtube_auth": False,
            "cookie_count": 0,
            "auth_cookie_names": [],
            "earliest_expiry": None,
            "updated_at": None,
            "last_tested_at": None,
            "last_test_ok": None,
            "last_test_message": None,
            "fallback_available": False,
            "message": "No personal YouTube cookies configured. Paste or upload cookies.txt to bypass deployment bot checks.",
        }

    # Unauthenticated visitor / guest
    return {
        "authenticated_user": False,
        "configured": fallback["available"],
        "source": fallback["source"],
        "has_youtube_auth": fallback["has_youtube_auth"],
        "cookie_count": fallback["cookie_count"],
        "auth_cookie_names": fallback.get("auth_cookie_names", []),
        "earliest_expiry": fallback.get("earliest_expiry"),
        "updated_at": None,
        "last_tested_at": None,
        "last_test_ok": None,
        "last_test_message": None,
        "fallback_available": fallback["available"],
        "message": (
            "Log in to manage personal YouTube cookies (server fallback is currently active)."
            if fallback["available"]
            else "Log in to save personal YouTube cookies for deployment authentication."
        ),
    }


def get_cookies_status() -> Dict[str, Any]:
    """Backwards-compatible status helper returning guest/server diagnostics."""
    return get_user_cookies_status(None)


def save_cookies_text(text: str) -> Path:
    """Legacy helper to save server-level cookies.txt directly to disk."""
    parsed = parse_and_validate_cookies(text)
    DEFAULT_COOKIES_FILE.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_COOKIES_FILE.write_text(parsed["normalized"], encoding="utf-8")
    try:
        os.chmod(DEFAULT_COOKIES_FILE, 0o600)
    except Exception:
        pass
    logger.info("Saved %d bytes of cookies to %s", len(parsed["normalized"]), DEFAULT_COOKIES_FILE)
    return DEFAULT_COOKIES_FILE


# ------------------------------------------------------------------ #
# yt-dlp Options Builder & Ephemeral Cookie Context                  #
# ------------------------------------------------------------------ #

def get_youtube_client_chains(has_cookies: Optional[bool] = None) -> list[Optional[list[str]]]:
    """
    Return ordered yt-dlp YouTube player_client fallback chains (None = yt-dlp default).
    Avoids clients known to return 403s (e.g. android_vr 1.65.10) or non-cookie clients when authenticated.
    """
    if has_cookies is True:
        return [
            None,
            ["tv", "web_safari", "web"],
            ["tv_downgraded", "mweb"],
        ]
    if has_cookies is False:
        return [
            None,
            ["tv_simply", "tv", "web_safari"],
            ["tv_downgraded", "mweb"],
            ["android", "ios"],
        ]
    return [
        None,
        ["tv", "web_safari", "web"],
        ["tv_downgraded", "mweb"],
        ["android", "ios"],
    ]


def has_configured_cookies(user_id: Optional[str] = None) -> bool:
    """Return True if personal cookies for user_id or server fallback cookies/browser are configured."""
    if get_decrypted_user_cookies(user_id):
        return True
    if os.getenv("COOKIES_FROM_BROWSER", "").strip():
        return True
    return find_cookies_file() is not None


def get_youtube_attempt_plan(
    user_id: Optional[str] = None,
) -> list[tuple[Optional[str], bool, list[Optional[list[str]]]]]:
    """
    Build ordered (attempt_user_id, allow_env_fallback, client_chains) attempts.
    Tries cookie-authenticated clients first when cookies exist, then falls back to cookieless once.
    When no cookies exist, avoids duplicating the identical cookieless loop twice.
    """
    if has_configured_cookies(user_id):
        return [
            (user_id, True, get_youtube_client_chains(has_cookies=True)),
            (None, False, get_youtube_client_chains(has_cookies=False)),
        ]
    return [
        (user_id, True, get_youtube_client_chains(has_cookies=False)),
    ]


def unwrap_ytdlp_info(info: Any) -> Optional[Dict[str, Any]]:
    """Unwrap playlist/wrapper dicts returned by yt-dlp extract_info into a single video dict."""
    if not isinstance(info, dict):
        return None
    entries = info.get("entries")
    if isinstance(entries, list):
        for entry in entries:
            if isinstance(entry, dict) and (entry.get("title") or entry.get("id")):
                return entry
        return None
    return info


def pick_most_relevant_ytdlp_error(
    errors: List[Exception],
    default_msg: str = "Unknown yt-dlp failure",
) -> Exception | str:
    """Select the most actionable error from multiple yt-dlp client/auth fallback attempts."""
    if not errors:
        return default_msg

    def _priority(err: Exception) -> int:
        msg = str(err).lower()
        if "no player clients have been requested" in msg:
            return 0
        if "bot" in msg or "sign in" in msg or "cookies" in msg:
            return 4
        if "private" in msg or "unavailable" in msg or "age" in msg or "blocked" in msg:
            return 3
        if "403" in msg or "format" in msg:
            return 2
        return 1

    return max(errors, key=_priority)


def _write_ephemeral_cookie_file(content: str) -> Path:
    """Write cookie text to a 0600 temporary file so yt-dlp never mutates or fails on read-only cookie files."""
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        suffix=".txt",
        prefix="cf_yt_",
        delete=False,
    ) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        os.chmod(tmp_path, 0o600)
    except Exception:
        pass
    return tmp_path


def _detect_supported_js_runtimes() -> Dict[str, Dict[str, Any]]:
    """
    Detect supported JavaScript runtimes for yt-dlp EJS challenge solving.
    Avoids replacing yt-dlp's default `deno` with an unsupported old `node` (< v22).
    """
    runtimes: Dict[str, Dict[str, Any]] = {}
    if shutil.which("deno"):
        runtimes["deno"] = {}
    if shutil.which("bun"):
        runtimes["bun"] = {}
    if shutil.which("qjs"):
        runtimes["quickjs"] = {}

    node_path = shutil.which("node")
    if node_path:
        try:
            proc = subprocess.run(
                [node_path, "--version"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            m = re.search(r"v?(\d+)\.", (proc.stdout or proc.stderr or "").strip())
            if m and int(m.group(1)) >= 22:
                runtimes["node"] = {}
        except Exception:
            pass

    return runtimes


def _build_yt_dlp_opts(
    cookiefile_path: Optional[Path],
    browser_env: str,
    extra_opts: Optional[dict] = None,
    player_clients: Optional[list[str]] = None,
) -> dict:
    opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "retries": 3,
        "fragment_retries": 3,
        "subtitleslangs": ["hi-Latn", "hi", "hi-.*"],
        "http_headers": {
            "Accept-Language": "hi-IN,hi;q=0.9,en;q=0.1",
        },
        "remote_components": ["ejs:github"],
    }

    youtube_args: dict[str, Any] = {}
    if player_clients:
        youtube_args["player_client"] = player_clients

    if cookiefile_path:
        opts["cookiefile"] = str(cookiefile_path)
    elif browser_env:
        opts["cookiesfrombrowser"] = (browser_env, None, None, None)

    po_token = os.getenv("YOUTUBE_PO_TOKEN", "").strip()
    if po_token:
        tokens = [t.strip() for t in po_token.split(",") if t.strip()]
        if tokens:
            youtube_args["po_token"] = tokens

    if youtube_args:
        opts["extractor_args"] = {"youtube": youtube_args}

    proxy_url = (os.getenv("YTDLP_PROXY") or os.getenv("YOUTUBE_PROXY") or "").strip()
    if proxy_url:
        opts["proxy"] = proxy_url

    js_runtimes = _detect_supported_js_runtimes()
    if js_runtimes:
        opts["js_runtimes"] = js_runtimes

    if extra_opts:
        opts.update(extra_opts)

    return opts


@contextmanager
def yt_dlp_options_context(
    extra_opts: Optional[dict] = None,
    player_clients: Optional[list[str]] = None,
    user_id: Optional[str] = None,
    allow_env_fallback: bool = True,
) -> Iterator[dict]:
    """
    Context manager that builds yt-dlp options scoped to `user_id`.
    Copies any resolved cookies (user DB or server fallback) to an ephemeral 0600 temp file
    so yt-dlp never overwrites shared/read-only cookie files, and guarantees deletion on exit.
    """
    tmp_cookie_path: Optional[Path] = None
    browser_env = os.getenv("COOKIES_FROM_BROWSER", "").strip()

    try:
        decrypted_user_cookies = get_decrypted_user_cookies(user_id)
        if decrypted_user_cookies:
            tmp_cookie_path = _write_ephemeral_cookie_file(decrypted_user_cookies)
            yield _build_yt_dlp_opts(tmp_cookie_path, "", extra_opts, player_clients)
            return

        fallback_path = find_cookies_file() if allow_env_fallback else None
        if fallback_path and fallback_path.exists():
            try:
                raw_fallback = fallback_path.read_text(encoding="utf-8", errors="ignore")
                if raw_fallback.strip():
                    tmp_cookie_path = _write_ephemeral_cookie_file(raw_fallback)
                    yield _build_yt_dlp_opts(tmp_cookie_path, "", extra_opts, player_clients)
                    return
            except OSError as exc:
                logger.warning("Could not copy fallback cookie file %s: %s", fallback_path, exc)

        yield _build_yt_dlp_opts(fallback_path, browser_env if allow_env_fallback else "", extra_opts, player_clients)
    finally:
        if tmp_cookie_path and tmp_cookie_path.exists():
            try:
                tmp_cookie_path.unlink()
            except OSError:
                pass


def get_yt_dlp_options(
    extra_opts: Optional[dict] = None,
    player_clients: Optional[list[str]] = None,
) -> dict:
    """
    Build yt-dlp options using server-level cookies configuration.
    Prefer `yt_dlp_options_context(..., user_id=...)` for user-scoped requests.
    """
    cookies_path = find_cookies_file()
    valid_cookies = bool(cookies_path and is_valid_cookie_file(cookies_path, auto_repair=True))
    browser_env = os.getenv("COOKIES_FROM_BROWSER", "").strip()
    return _build_yt_dlp_opts(
        cookies_path if valid_cookies else None,
        browser_env,
        extra_opts=extra_opts,
        player_clients=player_clients,
    )


def verify_user_cookies_live(
    user_id: str,
    test_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Verify an authenticated user's personal YouTube cookies live against YouTube via yt-dlp.
    Does not fall back to server env cookies so the user's own session is genuinely tested.
    """
    if not _is_authenticated_user(user_id):
        raise ValueError("Authentication required to test personal YouTube cookies.")

    decrypted = get_decrypted_user_cookies(user_id)
    if not decrypted:
        raise ValueError("No personal YouTube cookies saved for your account yet.")

    target_url = (test_url or DEFAULT_TEST_YOUTUBE_URL).strip()
    parsed = urlparse(target_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or host not in ALLOWED_YOUTUBE_HOSTS:
        raise ValueError("Please provide a valid YouTube URL for live cookie verification.")

    tested_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    errors: List[Exception] = []
    info: Optional[Dict[str, Any]] = None

    for clients in get_youtube_client_chains(has_cookies=True):
        try:
            with yt_dlp_options_context(
                extra_opts={
                    "skip_download": True,
                    "ignore_no_formats_error": True,
                    "noplaylist": True,
                    "socket_timeout": 15,
                    "retries": 1,
                    "extractor_retries": 1,
                },
                player_clients=clients,
                user_id=user_id,
                allow_env_fallback=False,
            ) as opts:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    extracted = unwrap_ytdlp_info(ydl.extract_info(target_url, download=False))
                    if extracted and extracted.get("title"):
                        info = extracted
                        break
        except Exception as exc:
            errors.append(exc)
            continue

    if info:
        title = str(info.get("title") or "YouTube Video")[:100]
        msg = f"Live verification passed (loaded '{title}')."
        _update_user_cookie_test_record(user_id, ok=True, message=msg, tested_at=tested_at)
        return {
            "valid": True,
            "tested_at": tested_at,
            "video_title": title,
            "message": msg,
            "status": get_user_cookies_status(user_id),
        }

    err_text = clean_ytdlp_error(pick_most_relevant_ytdlp_error(errors, "Verification failed"), cookies_were_used=True)
    short_err = err_text.splitlines()[0][:240]
    _update_user_cookie_test_record(user_id, ok=False, message=short_err, tested_at=tested_at)
    return {
        "valid": False,
        "tested_at": tested_at,
        "video_title": None,
        "message": short_err,
        "status": get_user_cookies_status(user_id),
    }


def clean_ytdlp_error(err: Exception | str, cookies_were_used: Optional[bool] = None) -> str:
    """Format yt-dlp error message with clear, actionable deployment instructions."""
    raw = str(err)
    clean = re.sub(r"\x1b\[[0-9;]*m", "", raw)
    clean = clean.replace("ERROR: ", "").strip()

    if "bot" in clean.lower() or "sign in" in clean.lower():
        if cookies_were_used:
            clean = (
                f"{clean}\n\n"
                "[YouTube Bot Check Triggered in Deployment (Cookies Rejected or Expired)]\n"
                "Cookies were sent to YouTube, but YouTube still triggered bot verification.\n"
                "How to fix:\n"
                "1. Export fresh cookies from an Incognito/Private browser window (sign into YouTube, export with 'Get cookies.txt LOCALLY', then close the incognito window immediately so YouTube does not rotate/invalidate the session).\n"
                "2. Update cookies in Accounts -> Cookies (Bot Bypass) (ensure COOKIE_ENCRYPTION_KEY is set on Render), or update 'YOUTUBE_COOKIES' / 'COOKIES_BASE64' / '/etc/secrets/cookies.txt'.\n"
                "3. Optionally set 'YTDLP_PROXY' (residential proxy) or 'YOUTUBE_PO_TOKEN' in Render Environment Variables."
            )
        else:
            clean = (
                f"{clean}\n\n"
                "[YouTube Bot Check Triggered in Deployment]\n"
                "Cloud hosts (Render, Railway, AWS, Docker) have datacenter IPs that require authentication.\n"
                "To fix this, configure your YouTube cookies:\n"
                "1. Log in to ClipForge Studio and open Accounts -> Cookies (Bot Bypass) to save encrypted personal cookies (set COOKIE_ENCRYPTION_KEY in Render so they persist across restarts).\n"
                "2. Or set the 'YOUTUBE_COOKIES' / 'COOKIES_BASE64' environment variable in your deployment dashboard.\n"
                "3. Or mount cookies.txt at /etc/secrets/cookies.txt (Render Secret Files), or set 'YTDLP_PROXY' / 'YOUTUBE_PO_TOKEN'.\n"
                "Tip: Export cookies from an Incognito window using 'Get cookies.txt LOCALLY' and close it immediately after exporting."
            )

    return clean
