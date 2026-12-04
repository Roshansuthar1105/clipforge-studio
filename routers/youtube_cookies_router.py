"""
routers/youtube_cookies_router.py — Authenticated endpoints for per-user YouTube cookies management.
"""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from routers.auth_router import get_current_user_optional
from services.ytdlp_utils import (
    delete_user_cookies,
    get_user_cookies_status,
    save_user_cookies,
    verify_user_cookies_live,
)

router = APIRouter(prefix="/api/youtube/cookies", tags=["YouTube Cookies"])


class CookieUploadRequest(BaseModel):
    cookies: str
    verify_live: bool = False


class CookieTestRequest(BaseModel):
    test_url: Optional[str] = None


def _require_authenticated_user(authorization: Optional[str]) -> dict:
    user = get_current_user_optional(authorization)
    if not user or not user.get("id"):
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Please log in to manage personal YouTube cookies.",
        )
    return user


@router.get("/status")
def youtube_cookies_status_endpoint(authorization: Optional[str] = Header(None)):
    """Return non-sensitive YouTube cookie diagnostics scoped to the current user (or guest fallback)."""
    user = get_current_user_optional(authorization)
    user_id = user["id"] if user else None
    return get_user_cookies_status(user_id)


@router.post("")
def youtube_cookies_upload_endpoint(
    payload: CookieUploadRequest,
    authorization: Optional[str] = Header(None),
):
    """Validate, encrypt, and save Netscape YouTube cookies scoped to the logged-in user."""
    user = _require_authenticated_user(authorization)
    try:
        status = save_user_cookies(user["id"], payload.cookies)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    verification = None
    if payload.verify_live:
        try:
            verification = verify_user_cookies_live(user["id"])
            status = verification.get("status") or status
        except Exception as exc:
            verification = {"valid": False, "message": str(exc)}

    return {
        "success": True,
        "message": "YouTube cookies encrypted and saved to your account.",
        "status": status,
        "verification": verification,
    }


@router.post("/test")
def youtube_cookies_test_endpoint(
    payload: Optional[CookieTestRequest] = None,
    authorization: Optional[str] = Header(None),
):
    """Run a live yt-dlp metadata extraction using the user's saved cookies (no server fallback)."""
    user = _require_authenticated_user(authorization)
    test_url = payload.test_url if payload else None
    try:
        result = verify_user_cookies_live(user["id"], test_url=test_url)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("")
def youtube_cookies_delete_endpoint(authorization: Optional[str] = Header(None)):
    """Remove stored personal YouTube cookies for the logged-in user."""
    user = _require_authenticated_user(authorization)
    deleted = delete_user_cookies(user["id"])
    return {
        "success": True,
        "deleted": deleted,
        "message": "Personal YouTube cookies removed." if deleted else "No personal cookies were stored.",
        "status": get_user_cookies_status(user["id"]),
    }
