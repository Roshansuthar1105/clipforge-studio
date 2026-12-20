"""
publisher/youtube_publisher.py — Upload video clips to YouTube via Data API v3.
"""

import os
import datetime
from pathlib import Path
from typing import Callable, Optional
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

from accounts.youtube_oauth import get_youtube_service
from storage import upsert_account


def normalize_youtube_publish_at(publish_at: str) -> str:
    """Validate and normalize an ISO 8601 timestamp into UTC (`YYYY-MM-DDTHH:MM:SSZ`) for YouTube `status.publishAt`."""
    raw = (publish_at or "").strip()
    if not raw:
        raise ValueError("Scheduled publish_at timestamp cannot be empty")
    dt = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    dt_utc = dt.astimezone(datetime.timezone.utc)
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    if dt_utc <= now_utc + datetime.timedelta(seconds=30):
        raise ValueError("YouTube scheduled publishAt time must be in the future")
    return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def upload_to_youtube(
    account: dict,
    video_path: Path,
    title: str,
    description: str = "",
    tags: list[str] | None = None,
    category_id: str = "22",
    privacy_status: str = "public",
    made_for_kids: bool = False,
    progress_callback: Optional[Callable[[int], None]] = None,
    publish_at: Optional[str] = None,
) -> dict:
    """
    Perform resumable chunked upload to YouTube for the given account.
    When `publish_at` is set, uploads as private with `status.publishAt` so YouTube auto-publishes natively.
    Returns: {"video_id": str, "url": str, "shorts_url": str, ...}
    """
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found at: {video_path}")

    normalized_publish_at: Optional[str] = None
    if publish_at:
        normalized_publish_at = normalize_youtube_publish_at(publish_at)

    # Build service and get refreshed account if token was refreshed
    youtube, refreshed_account = get_youtube_service(account)
    upsert_account(refreshed_account)

    safe_title = (title or "ClipForge Short")[:100]
    effective_privacy = (
        "private"
        if normalized_publish_at
        else (privacy_status.lower() if privacy_status.lower() in ("public", "private", "unlisted") else "public")
    )
    status_body: dict = {
        "privacyStatus": effective_privacy,
        "selfDeclaredMadeForKids": bool(made_for_kids),
    }
    if normalized_publish_at:
        status_body["publishAt"] = normalized_publish_at

    body = {
        "snippet": {
            "title": safe_title,
            "description": description or "",
            "tags": tags or ["Shorts", "ClipForge"],
            "categoryId": category_id or "22",
        },
        "status": status_body,
    }

    # Use 5MB chunks for reliable resumable upload
    chunk_size = 5 * 1024 * 1024
    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        chunksize=chunk_size,
        resumable=True,
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        try:
            status, response = request.next_chunk()
            if status and progress_callback:
                progress_percent = int(status.progress() * 100)
                progress_callback(min(progress_percent, 99))
        except HttpError as err:
            reason = getattr(err, "reason", str(err))
            status_code = getattr(err.resp, "status", "403") if hasattr(err, "resp") else "403"
            if "quota" in reason.lower() or "upload" in reason.lower():
                raise RuntimeError(
                    "YouTube daily upload quota exceeded (free tier limit is ~6 video uploads/day per Google Cloud project). "
                    "Resets at 12:00 AM PST (approx. 12:30 PM / 1:30 PM IST). You can still publish to Facebook and Instagram!"
                ) from err
            raise RuntimeError(f"YouTube upload HTTP error: {reason} ({status_code})") from err

    video_id = response.get("id")
    if not video_id:
        raise RuntimeError("YouTube upload succeeded but no video ID was returned")

    if progress_callback:
        progress_callback(100)

    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "shorts_url": f"https://www.youtube.com/shorts/{video_id}",
    }
