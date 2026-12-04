"""
services/media_utils.py — Shared path safety, media probing, caching, thumbnail, and parsing utilities.

Centralizes duplicated filesystem, FFprobe, thumbnail, and ID/part parsing helpers
across main.py, routers, services, and publisher modules.
"""

from __future__ import annotations

import logging
import math
import os
import re
import subprocess
import tempfile
import threading
import urllib.parse
import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, urlparse

logger = logging.getLogger("clipforge.media_utils")


class JobPausedError(RuntimeError):
    """Raised when a background job subprocess is cooperatively paused by the user."""


VIDEO_EXTENSIONS = (".mp4", ".mkv", ".webm", ".mov")
IGNORED_CLIP_SUFFIXES = ("_temp_burn.mp4", "_burn_temp.mp4", ".raw.mp4", "_raw.mp4")


def is_ignored_clip_filename(name: str) -> bool:
    """Return True if *name* is an internal temporary or clean-backup clip file."""
    return name.lower().endswith(IGNORED_CLIP_SUFFIXES)
_YT_ID_BRACKET_RE = re.compile(r"\[([a-zA-Z0-9_-]{11})\]")
_YT_ID_SUFFIX_RE = re.compile(r"_([a-zA-Z0-9_-]{11})(?:\.[a-zA-Z0-9]+)?$")
_PART_PATTERNS = (
    re.compile(r"part[_\s\-]*(\d+)", re.IGNORECASE),
    re.compile(r"viral[_\s\-]*#?(\d+)", re.IGNORECASE),
    re.compile(r"[_\s\-](\d+)$"),
    re.compile(r"(\d+)$"),
)

_duration_cache: dict[tuple[str, float, int], float] = {}
_duration_cache_lock = threading.Lock()
_DURATION_CACHE_MAX = 2048


def _is_within_directory(base: Path, target: Path) -> bool:
    """Return True if *target* resolves inside *base* (blocks '..' traversal and symlink escapes)."""
    try:
        base_resolved = base.resolve()
        target_resolved = target.resolve()
        return target_resolved == base_resolved or target_resolved.is_relative_to(base_resolved)
    except Exception:
        return False


def resolve_safe_subpath(directory: Path, raw_path: str) -> Optional[Path]:
    """Resolve a user-supplied relative path safely inside *directory*, or None if it escapes."""
    if not raw_path or not directory.exists():
        return None
    clean = urllib.parse.unquote(str(raw_path)).replace("\\", "/").strip("/")
    if not clean:
        return None
    candidate = directory / clean
    if _is_within_directory(directory, candidate):
        return candidate.resolve()
    return None


def find_file_in_dir(
    directory: Path,
    filename: str,
    allowed_extensions: Optional[tuple[str, ...]] = None,
) -> Optional[Path]:
    """
    Find a file safely within *directory* by relative subpath or basename.
    Never resolves outside *directory* (blocks path traversal).
    """
    if not filename or not directory.exists():
        return None

    unquoted = urllib.parse.unquote(str(filename)).replace("\\", "/").strip("/")
    raw_clean = str(filename).replace("\\", "/").strip("/")

    for rel in (unquoted, raw_clean):
        if not rel:
            continue
        candidate = directory / rel
        if _is_within_directory(directory, candidate) and candidate.is_file():
            if not allowed_extensions or candidate.suffix.lower() in allowed_extensions:
                return candidate

    safe_target = Path(unquoted).name
    raw_target = Path(raw_clean).name
    for target in (safe_target, raw_target):
        if not target or target in (".", ".."):
            continue
        direct = directory / target
        if _is_within_directory(directory, direct) and direct.is_file():
            if not allowed_extensions or direct.suffix.lower() in allowed_extensions:
                return direct

    # Recursive fallback by basename (still enforced within directory)
    targets = {t for t in (safe_target, raw_target) if t and t not in (".", "..")}
    if not targets:
        return None

    for root, _, files in os.walk(directory):
        for fname in files:
            if fname in targets:
                p = Path(root) / fname
                if _is_within_directory(directory, p):
                    if not allowed_extensions or p.suffix.lower() in allowed_extensions:
                        return p
    return None


def extract_video_id(url_or_filename: str) -> Optional[str]:
    """
    Extract an 11-character YouTube video ID from a YouTube URL or filename.
    Returns None if no valid ID is found.
    """
    if not url_or_filename:
        return None
    s = str(url_or_filename).strip()

    bracket_match = _YT_ID_BRACKET_RE.search(s)
    if bracket_match:
        return bracket_match.group(1)
    suffix_match = _YT_ID_SUFFIX_RE.search(s)
    if suffix_match:
        return suffix_match.group(1)

    parsed = urlparse(s)
    host = (parsed.hostname or "").lower()

    if host in ("youtu.be", "www.youtu.be"):
        vid = parsed.path.lstrip("/").split("/")[0].split("?")[0]
        return vid if len(vid) == 11 else None

    if "/shorts/" in parsed.path:
        vid = parsed.path.split("/shorts/")[1].split("/")[0].split("?")[0]
        return vid if len(vid) == 11 else None

    for marker in ("/live/", "/embed/", "/v/"):
        if marker in parsed.path:
            vid = parsed.path.split(marker)[1].split("/")[0].split("?")[0]
            return vid if len(vid) == 11 else None

    vids = parse_qs(parsed.query).get("v", [])
    if vids:
        vid = vids[0]
        return vid if len(vid) == 11 else None

    return None


def extract_part_number(name: str) -> tuple[int, int, str]:
    """Return a natural sort key `(has_no_part_flag, part_int, stem)` for clip filenames."""
    stem = Path(name).stem
    for pattern in _PART_PATTERNS:
        m = pattern.search(stem)
        if m:
            return (0, int(m.group(1)), stem)
    return (1, 0, stem)


def format_duration(seconds: float) -> str:
    """Format seconds into `H:MM:SS` or `MM:SS`."""
    total = max(0, int(seconds))
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def run_subprocess_cancellable(
    command: list[str],
    cancel_event: Optional[threading.Event] = None,
    pause_event: Optional[threading.Event] = None,
) -> str:
    """Execute a CLI command with responsive cancellation and pause support."""
    try:
        proc = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
        )
    except FileNotFoundError as error:
        raise RuntimeError(
            f"Required program was not found: {command[0]}. "
            "Install FFmpeg and make sure ffmpeg and ffprobe are available in PATH."
        ) from error

    stdout, stderr = "", ""
    while proc.poll() is None:
        if cancel_event and cancel_event.is_set():
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            raise RuntimeError("Process cancelled by user")
        if pause_event and pause_event.is_set():
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            raise JobPausedError("Process paused by user")
        try:
            out, err = proc.communicate(timeout=0.2)
            stdout += out or ""
            stderr += err or ""
            break
        except subprocess.TimeoutExpired:
            pass

    if proc.returncode is None:
        proc.poll()
    if proc.returncode is not None and proc.returncode != 0:
        message = (stderr or stdout or "Command failed").strip()
        raise RuntimeError(message[-4000:])

    return (stdout or "").strip()


def probe_duration(video_path: Path) -> float:
    """Probe media duration in seconds using ffprobe."""
    output = run_subprocess_cancellable([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ])
    try:
        duration = float(output)
    except ValueError as error:
        raise RuntimeError(f"Could not read video duration: {video_path.name}") from error

    if not math.isfinite(duration) or duration <= 0:
        raise RuntimeError("The video has an invalid duration.")
    return duration


def get_video_duration_cached(path: Path, stat_result: Optional[os.stat_result] = None) -> float:
    """Probe and cache video duration keyed by `(resolved_path, mtime, size)`."""
    try:
        st = stat_result or path.stat()
        cache_key = (str(path.resolve()), st.st_mtime, st.st_size)
        with _duration_cache_lock:
            cached = _duration_cache.get(cache_key)
        if cached is not None:
            return cached

        dur = probe_duration(path)
        if dur and dur > 0:
            with _duration_cache_lock:
                if len(_duration_cache) >= _DURATION_CACHE_MAX:
                    _duration_cache.clear()
                _duration_cache[cache_key] = dur
            return dur
    except Exception:
        pass
    return 0.0


def has_audio_stream(video_path: Path) -> bool:
    """Check if video file contains at least one audio stream."""
    try:
        output = run_subprocess_cancellable([
            "ffprobe",
            "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_type",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ])
        return bool(output.strip())
    except Exception:
        return True


def ensure_clip_thumbnail(clip_path: Path, force: bool = False) -> Optional[Path]:
    """Generate and cache a 9:16 vertical JPEG thumbnail for a video clip."""
    if not clip_path.exists() or not clip_path.is_file():
        return None
    thumb_path = clip_path.with_name(f"{clip_path.stem}.thumb.jpg")
    if force and thumb_path.exists():
        thumb_path.unlink(missing_ok=True)
    elif thumb_path.exists() and thumb_path.stat().st_size > 0:
        return thumb_path

    vf = "scale=180:320:force_original_aspect_ratio=decrease,pad=180:320:(ow-iw)/2:(oh-ih)/2:black"
    for seek in ("00:00:01", "00:00:00"):
        try:
            cmd = [
                "ffmpeg", "-y", "-ss", seek, "-i", str(clip_path),
                "-vframes", "1", "-vf", vf, "-q:v", "3", str(thumb_path),
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=12)
            if thumb_path.exists() and thumb_path.stat().st_size > 0:
                return thumb_path
        except Exception as exc:
            logger.warning("Could not generate thumbnail for %s: %s", clip_path.name, exc)
            break
    return None


def create_safe_temp_ass_path() -> Path:
    """
    Create a safe ASCII-only temp path for FFmpeg ASS subtitle files.
    Avoids filtergraph parsing bugs when clip titles contain brackets, quotes, or commas.
    """
    return Path(tempfile.gettempdir()) / f"clipforge_sub_{uuid.uuid4().hex}.ass"


def escape_filter_path(path: Path) -> str:
    """Escape a filesystem path for FFmpeg filter option values."""
    return str(path).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
