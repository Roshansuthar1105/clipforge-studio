"""
publisher/jobs.py — Background multi-account publisher orchestrator and live status tracker.
"""

import copy
import os
import random
import re
import uuid
import datetime
import threading
import urllib.parse
from pathlib import Path
from typing import Optional, List, Dict, Any
from urllib.parse import quote
from dotenv import load_dotenv

from storage import find_account
from services.media_utils import extract_part_number, find_file_in_dir
from services.url_utils import get_public_base_url, is_local_url
from publisher.models import PublishRequest, BatchPublishRequest, PublishTarget, TargetStatus
from publisher.youtube_publisher import upload_to_youtube, normalize_youtube_publish_at
from publisher.instagram_publisher import publish_to_instagram_reel
from publisher.history import record_publish_job
from services.facebook_publisher import validate_facebook_schedule_timestamp

_publish_jobs: dict[str, dict] = {}
_batch_publish_jobs: dict[str, dict] = {}
_publish_cancel_events: dict[str, threading.Event] = {}
_publish_pause_events: dict[str, threading.Event] = {}
_jobs_lock = threading.Lock()


def _snapshot_public_job(job: dict) -> dict:
    """Return a thread-safe deep copy without internal keys like `_request`."""
    snap = copy.deepcopy({k: v for k, v in job.items() if k != "_request"})
    return snap


def _get_or_create_cancel_event(job_id: str) -> threading.Event:
    with _jobs_lock:
        ev = _publish_cancel_events.get(job_id)
        if ev is None:
            ev = threading.Event()
            _publish_cancel_events[job_id] = ev
        return ev


def _get_or_create_pause_event(job_id: str) -> threading.Event:
    with _jobs_lock:
        ev = _publish_pause_events.get(job_id)
        if ev is None:
            ev = threading.Event()
            _publish_pause_events[job_id] = ev
        return ev


def _mark_pending_targets_cancelled(targets: list[dict], reason: str = "Cancelled by user") -> None:
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for t in targets:
        if t.get("status") in ("queued", "uploading", "held", "waiting", "pending", "paused"):
            t["status"] = "cancelled"
            t["stage"] = reason
            t["error"] = reason
            t["finished_at"] = now_iso


def _mark_pending_targets_paused(targets: list[dict], reason: str = "Paused by user") -> None:
    for t in targets:
        if t.get("status") in ("queued", "held", "waiting", "pending"):
            t["status"] = "paused"
            t["stage"] = reason


def list_active_publish_jobs() -> list[dict]:
    """Return active and recent single & batch publish jobs formatted cleanly for JobsView."""
    with _jobs_lock:
        items: list[dict] = []
        for jid, job in _publish_jobs.items():
            snap = _snapshot_public_job(job)
            targets = snap.get("targets", [])
            avg_pct = (
                int(round(sum(t.get("progress", 0) for t in targets) / max(1, len(targets))))
                if targets
                else 0
            )
            if snap.get("all_done") and snap.get("status") in ("completed", "partial"):
                avg_pct = 100
            active_tgt = next((t for t in targets if t.get("status") == "uploading"), None)
            stage_msg = (
                (active_tgt.get("stage") if active_tgt else None)
                or snap.get("error")
                or (f"Publishing \"{snap.get('clip_name')}\"..." if not snap.get("all_done") else f"Publish {snap.get('status', 'done')}")
            )
            items.append({
                "id": jid,
                "job_id": jid,
                "is_batch": False,
                "kind": "publish",
                "status": snap.get("status", "uploading"),
                "progress": avg_pct,
                "current_clip": 1,
                "total_clips": 1,
                "current_clip_name": snap.get("clip_name"),
                "title": snap.get("title") or snap.get("clip_name") or "Publish Reel",
                "stage_msg": stage_msg,
                "message": stage_msg,
                "last_stage": snap.get("last_stage") or "uploading",
                "failed_stage": snap.get("failed_stage"),
                "error": snap.get("error"),
                "targets": targets,
                "created_at": snap.get("started_at", ""),
                "clips_count": 1,
            })

        for bid, batch in _batch_publish_jobs.items():
            snap = _snapshot_public_job(batch)
            cur_idx = snap.get("current_clip_index", 0) or 0
            clips = snap.get("clips", [])
            cur_targets = clips[cur_idx].get("targets", []) if 0 <= cur_idx < len(clips) else []
            items.append({
                "id": bid,
                "job_id": bid,
                "batch_id": bid,
                "is_batch": True,
                "kind": "publish",
                "status": snap.get("status", "running"),
                "progress": snap.get("progress", 0),
                "stage_progress": snap.get("current_clip_progress", 0),
                "current_clip": snap.get("current_clip_number", cur_idx + 1),
                "total_clips": snap.get("total_clips", len(clips)),
                "current_clip_name": snap.get("current_clip_name"),
                "title": f"Batch Publish ({snap.get('total_clips', len(clips))} clips)",
                "stage_msg": snap.get("stage_msg") or snap.get("message") or "",
                "message": snap.get("message") or snap.get("stage_msg") or "",
                "last_stage": snap.get("last_stage") or f"clip_{cur_idx + 1}",
                "failed_stage": snap.get("failed_stage"),
                "failed_clip_index": snap.get("failed_clip_index"),
                "error": snap.get("error_message"),
                "targets": cur_targets,
                "created_at": snap.get("started_at", ""),
                "clips_count": snap.get("total_clips", len(clips)),
            })

    items.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    return items


def cancel_publish_job(job_id: str, is_batch: Optional[bool] = None) -> dict | None:
    """Cooperatively cancel a single or batch publish job and mark pending targets cancelled."""
    ev = _get_or_create_cancel_event(job_id)
    ev.set()

    with _jobs_lock:
        if is_batch is True or (is_batch is None and job_id in _batch_publish_jobs):
            batch = _batch_publish_jobs.get(job_id)
            if not batch:
                return None
            batch["status"] = "cancelled"
            batch["all_done"] = True
            batch["error_message"] = "Batch publishing cancelled by user."
            batch["message"] = "Batch publishing cancelled by user."
            batch["stage_msg"] = "Batch publishing cancelled by user."
            for clip_entry in batch.get("clips", []):
                _mark_pending_targets_cancelled(clip_entry.get("targets", []))
            return _snapshot_public_job(batch)

        job = _publish_jobs.get(job_id)
        if not job:
            return None
        job["status"] = "cancelled"
        job["all_done"] = True
        job["error"] = "Publishing cancelled by user."
        job["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        _mark_pending_targets_cancelled(job.get("targets", []))
        return _snapshot_public_job(job)


def delete_publish_job_entry(job_id: str) -> bool:
    """Remove a publish or batch publish entry from in-memory tracking."""
    with _jobs_lock:
        removed = False
        if job_id in _publish_jobs:
            del _publish_jobs[job_id]
            removed = True
        if job_id in _batch_publish_jobs:
            del _batch_publish_jobs[job_id]
            removed = True
        if removed:
            _publish_cancel_events.pop(job_id, None)
            _publish_pause_events.pop(job_id, None)
        return removed


def pause_publish_job(job_id: str, is_batch: Optional[bool] = None) -> dict | None:
    """Cooperatively pause a single or batch publish job at its current stage."""
    ev = _get_or_create_pause_event(job_id)
    ev.set()

    with _jobs_lock:
        if is_batch is True or (is_batch is None and job_id in _batch_publish_jobs):
            batch = _batch_publish_jobs.get(job_id)
            if not batch:
                return None
            if batch.get("status") in ("completed", "cancelled"):
                raise ValueError(f"Cannot pause batch publish in '{batch.get('status')}' state")
            cur_idx = batch.get("current_clip_index", 0) or 0
            batch["status"] = "paused"
            batch["all_done"] = False
            batch["paused_clip_index"] = cur_idx
            batch["last_stage"] = f"clip_{cur_idx + 1}"
            batch["message"] = f"Paused at Part {cur_idx + 1} ({batch.get('current_clip_name') or 'clip'})"
            batch["stage_msg"] = batch["message"]
            for clip_entry in batch.get("clips", []):
                _mark_pending_targets_paused(clip_entry.get("targets", []))
            return _snapshot_public_job(batch)

        job = _publish_jobs.get(job_id)
        if not job:
            return None
        if job.get("status") in ("completed", "cancelled"):
            raise ValueError(f"Cannot pause publish job in '{job.get('status')}' state")
        job["status"] = "paused"
        job["all_done"] = False
        job["last_stage"] = job.get("last_stage") or "uploading"
        _mark_pending_targets_paused(job.get("targets", []))
        return _snapshot_public_job(job)


def clear_completed_publish_jobs() -> int:
    """Remove finished/cancelled publish jobs from in-memory tracking."""
    done_statuses = {"completed", "failed", "partial", "cancelled", "error"}
    removed = 0
    with _jobs_lock:
        for map_ref in (_publish_jobs, _batch_publish_jobs):
            to_del = [k for k, v in map_ref.items() if v.get("all_done") or v.get("status") in done_statuses]
            for k in to_del:
                del map_ref[k]
                _publish_cancel_events.pop(k, None)
                _publish_pause_events.pop(k, None)
                removed += 1
    return removed


def resolve_clip_file(clip_path_str: str) -> Path:
    """Find the clip file safely on disk given a relative path, media URL, or filename."""
    unquoted = urllib.parse.unquote(clip_path_str)
    project_root = Path(__file__).resolve().parent.parent
    data_dir = Path(os.getenv("DATA_DIR", str(project_root / "data"))).resolve()
    clips_dir = (data_dir / "clips").resolve()

    clean_sub = unquoted.replace("\\", "/").strip("/")
    for prefix in ("media/clips/", "clips/"):
        if clean_sub.startswith(prefix):
            clean_sub = clean_sub[len(prefix):]

    found = find_file_in_dir(clips_dir, clean_sub)
    if found:
        return found.resolve()

    # Check direct absolute/relative path ONLY if inside project's data directory
    for raw_cand in (Path(unquoted), Path(clip_path_str), project_root / unquoted, project_root / clip_path_str):
        try:
            resolved = raw_cand.resolve()
            if resolved.is_file() and (resolved.is_relative_to(data_dir)):
                return resolved
        except Exception:
            continue

    found_data = find_file_in_dir(data_dir, clean_sub)
    if found_data:
        return found_data.resolve()

    raise FileNotFoundError(f"Clip file could not be found: '{clip_path_str}'")


def _parse_iso_utc(ts_str: str) -> datetime.datetime:
    """Parse an ISO 8601 timestamp string into a UTC-aware datetime."""
    raw = (ts_str or "").strip()
    if not raw:
        raise ValueError("Scheduled timestamp cannot be empty")
    dt = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(datetime.timezone.utc)


def _format_iso_utc(dt: datetime.datetime) -> str:
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _apply_offset_iso(iso_str: Optional[str], offset_minutes: int) -> Optional[str]:
    if not iso_str:
        return None
    if not offset_minutes:
        return _format_iso_utc(_parse_iso_utc(iso_str))
    dt = _parse_iso_utc(iso_str) + datetime.timedelta(minutes=int(offset_minutes))
    return _format_iso_utc(dt)


def compute_native_schedule_times(request: BatchPublishRequest) -> List[Dict[str, Any]]:
    """
    Resolve per-clip native schedule timestamps and optional title/caption overrides
    for same_time, interval, daily_slots, custom, or immediate modes.
    """
    clip_paths = request.clip_paths or []
    override_by_key: Dict[str, Any] = {}
    for ov in request.clip_schedules or []:
        override_by_key[ov.clip_path] = ov
        override_by_key[Path(ov.clip_path).name] = ov

    mode = (request.schedule_mode or "immediate").lower()
    if mode == "immediate" and not request.scheduled_publish_at and not override_by_key:
        return [{"scheduled_publish_at": None, "title": None, "caption": None} for _ in clip_paths]

    base_dt: Optional[datetime.datetime] = None
    if request.scheduled_publish_at:
        base_dt = _parse_iso_utc(request.scheduled_publish_at)

    # Pre-build daily slots generator in user local time if needed
    local_slot_dts: List[datetime.datetime] = []
    if mode == "daily_slots":
        if base_dt is None:
            raise ValueError("Start date/time is required for daily_slots scheduling mode")
        raw_slots = sorted({s.strip() for s in (request.daily_slots or []) if s and ":" in s})
        if not raw_slots:
            raise ValueError("At least one daily time slot (HH:MM) is required")
        parsed_slots: List[tuple[int, int]] = []
        for s in raw_slots:
            hh_str, mm_str = s.split(":", 1)
            hh, mm = int(hh_str), int(mm_str)
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                raise ValueError(f"Invalid daily slot time: '{s}'")
            parsed_slots.append((hh, mm))
        parsed_slots.sort()

        offset_td = datetime.timedelta(minutes=int(request.utc_offset_minutes or 0))
        local_start = (base_dt + offset_td).replace(tzinfo=None)
        cur_date = local_start.date()
        while len(local_slot_dts) < len(clip_paths):
            for hh, mm in parsed_slots:
                cand_local = datetime.datetime.combine(cur_date, datetime.time(hour=hh, minute=mm))
                if cand_local >= local_start:
                    cand_utc = (cand_local - offset_td).replace(tzinfo=datetime.timezone.utc)
                    local_slot_dts.append(cand_utc)
                    if len(local_slot_dts) >= len(clip_paths):
                        break
            cur_date += datetime.timedelta(days=1)

    interval_delta: Optional[datetime.timedelta] = None
    if mode == "interval":
        if base_dt is None:
            raise ValueError("Start date/time is required for interval scheduling mode")
        val = int(request.interval_value or 0)
        if val <= 0:
            raise ValueError("Interval value must be greater than 0")
        unit = (request.interval_unit or "hours").lower()
        if unit == "minutes":
            interval_delta = datetime.timedelta(minutes=val)
        elif unit == "days":
            interval_delta = datetime.timedelta(days=val)
        else:
            interval_delta = datetime.timedelta(hours=val)

    has_facebook = any((t.platform or "").lower() == "facebook" for t in (request.targets or []))
    min_allowed_dt = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
        minutes=10 if has_facebook else 1,
        seconds=15,
    )

    resolved: List[Dict[str, Any]] = []
    for idx, cpath in enumerate(clip_paths):
        ov = override_by_key.get(cpath) or override_by_key.get(Path(cpath).name)
        explicit_iso = ov.scheduled_publish_at if ov and ov.scheduled_publish_at else None

        dt_utc: Optional[datetime.datetime] = None
        if explicit_iso:
            dt_utc = _parse_iso_utc(explicit_iso)
        elif mode == "same_time":
            if base_dt is None:
                raise ValueError("Target scheduled_publish_at is required for same_time mode")
            dt_utc = base_dt
        elif mode == "interval":
            assert base_dt is not None and interval_delta is not None
            dt_utc = base_dt + (interval_delta * idx)
        elif mode == "daily_slots":
            dt_utc = local_slot_dts[idx]
        elif mode == "custom":
            if base_dt is None:
                raise ValueError(f"Missing scheduled timestamp for clip '{Path(cpath).name}'")
            dt_utc = base_dt

        if dt_utc is not None and not explicit_iso and mode in ("same_time", "interval", "daily_slots"):
            jitter = int(request.jitter_minutes or 0)
            if jitter > 0:
                delta_min = random.randint(-jitter, jitter)
                cand = dt_utc + datetime.timedelta(minutes=delta_min)
                dt_utc = cand if cand >= min_allowed_dt else dt_utc

        resolved.append({
            "scheduled_publish_at": _format_iso_utc(dt_utc) if dt_utc else None,
            "title": ov.title if ov else None,
            "caption": ov.caption if ov else None,
        })

    return resolved


def validate_native_schedule_targets(
    targets: List[PublishTarget],
    base_times_iso: List[Optional[str]],
    platform_offsets_minutes: Optional[Dict[str, int]] = None,
) -> None:
    """Validate native schedule timestamps upfront before starting any upload job."""
    offsets = {k.lower(): int(v) for k, v in (platform_offsets_minutes or {}).items()}
    for base_iso in base_times_iso:
        for t in targets:
            plat = (t.platform or "").lower()
            raw_iso = t.scheduled_publish_at or base_iso
            if not raw_iso:
                continue
            eff_iso = raw_iso if t.scheduled_publish_at else _apply_offset_iso(raw_iso, offsets.get(plat, 0))
            if not eff_iso:
                continue

            if plat == "instagram":
                raise ValueError(
                    "Instagram Graph API does not support native platform scheduling. "
                    "Please deselect Instagram when scheduling natively, or use 'Publish Immediately'."
                )
            elif plat == "youtube":
                normalize_youtube_publish_at(eff_iso)
            elif plat == "facebook":
                as_reel = t.facebook_config.as_reel if t.facebook_config is not None else True
                ts = int(_parse_iso_utc(eff_iso).timestamp())
                validate_facebook_schedule_timestamp(ts, as_reel=as_reel)


def _run_publish_job(job_id: str, request: PublishRequest, clip_file: Path) -> None:
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    cancel_event = _get_or_create_cancel_event(job_id)
    pause_event = _get_or_create_pause_event(job_id)

    with _jobs_lock:
        job = _publish_jobs.get(job_id)
        if not job:
            return

    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)
    public_base = get_public_base_url()

    for i, target in enumerate(request.targets):
        if cancel_event.is_set():
            with _jobs_lock:
                _mark_pending_targets_cancelled(job.get("targets", [])[i:])
            break
        if pause_event.is_set():
            with _jobs_lock:
                job["status"] = "paused"
                job["all_done"] = False
                job["last_stage"] = f"target_{i}_{target.platform}"
                _mark_pending_targets_paused(job.get("targets", [])[i:])
            return

        with _jobs_lock:
            if job["targets"][i].get("status") == "success":
                continue
            job["last_stage"] = f"target_{i}_{target.platform}"

        account = find_account(target.account_id)
        if not account:
            with _jobs_lock:
                job["targets"][i]["status"] = "failed"
                job["targets"][i]["error"] = f"Account '{target.account_id}' not found in storage"
                job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            continue

        alias = account.get("alias", target.platform)
        avatar_url = account.get("avatar_url")
        with _jobs_lock:
            job["targets"][i]["account_alias"] = alias
            job["targets"][i]["avatar_url"] = avatar_url
            job["targets"][i]["status"] = "uploading"
            job["targets"][i]["stage"] = f"Connecting to {alias}..."
            job["targets"][i]["progress"] = 5

        # Execute upload for this target
        platform = target.platform.lower()
        target_sched_iso = target.scheduled_publish_at or request.scheduled_publish_at
        if target_sched_iso:
            target_sched_iso = _format_iso_utc(_parse_iso_utc(target_sched_iso))

        if platform == "youtube":
            def yt_progress(pct: int):
                with _jobs_lock:
                    job["targets"][i]["progress"] = pct
                    job["targets"][i]["stage"] = (
                        f"Uploading & scheduling on YouTube... ({pct}%)"
                        if target_sched_iso
                        else f"Uploading to YouTube... ({pct}%)"
                    )

            yt_cfg = target.youtube_config
            raw_single_title = (
                (yt_cfg.title if yt_cfg and yt_cfg.title else None)
                or request.title
                or clip_file.stem
            )
            video_title = (raw_single_title or "ClipForge Short").replace("_", " ").strip()
            video_desc = (yt_cfg.description if yt_cfg else "") or request.caption or ""
            video_tags = (yt_cfg.tags if yt_cfg else []) or ["ClipForge", "Shorts"]
            privacy = (yt_cfg.privacy if yt_cfg else None) or request.privacy or "public"
            kids = yt_cfg.made_for_kids if yt_cfg else False
            cat_id = yt_cfg.category_id if yt_cfg else "22"

            try:
                res = upload_to_youtube(
                    account=account,
                    video_path=clip_file,
                    title=video_title,
                    description=video_desc,
                    tags=video_tags,
                    category_id=cat_id,
                    privacy_status=privacy,
                    made_for_kids=kids,
                    progress_callback=yt_progress,
                    publish_at=target_sched_iso,
                )
                with _jobs_lock:
                    job["targets"][i]["status"] = "success"
                    job["targets"][i]["stage"] = (
                        f"Scheduled on YouTube Shorts ({res.get('scheduled_publish_at') or target_sched_iso})"
                        if target_sched_iso
                        else "Published to YouTube Shorts!"
                    )
                    job["targets"][i]["progress"] = 100
                    job["targets"][i]["url"] = res.get("shorts_url") or res.get("url")
                    job["targets"][i]["scheduled_for"] = res.get("scheduled_publish_at") or target_sched_iso
                    job["targets"][i]["scheduling_mode"] = "native_platform" if target_sched_iso else "immediate"
                    job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            except Exception as exc:
                with _jobs_lock:
                    job["targets"][i]["status"] = "failed"
                    job["targets"][i]["stage"] = f"Upload failed: {exc}"
                    job["targets"][i]["progress"] = 0
                    job["targets"][i]["error"] = str(exc)
                    job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

        elif platform == "instagram":
            if target_sched_iso:
                with _jobs_lock:
                    job["targets"][i]["status"] = "failed"
                    job["targets"][i]["stage"] = "Native scheduling unsupported by Instagram API"
                    job["targets"][i]["progress"] = 0
                    job["targets"][i]["error"] = "Instagram Graph API does not support native platform scheduling."
                    job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                continue

            def ig_progress(pct: int, msg: str = ""):
                with _jobs_lock:
                    job["targets"][i]["progress"] = pct

            ig_cfg = target.instagram_config
            caption = (
                (ig_cfg.caption if ig_cfg and ig_cfg.caption else None)
                or request.caption
                or request.title
                or clip_file.stem
            )
            share_feed = ig_cfg.share_to_feed if ig_cfg else True

            # Try direct resumable binary upload first (no public URL required)
            ig_token = account.get("access_token")
            ig_uid = account.get("channel_id")
            published = False

            if ig_token and ig_uid:
                try:
                    import asyncio
                    from services.instagram_publisher import publish_instagram_reel as publish_ig_direct
                    ig_progress(20, "Uploading binary bytes to Meta...")
                    res = asyncio.run(
                        publish_ig_direct(
                            video_path=clip_file,
                            caption=caption,
                            share_to_feed=share_feed,
                            ig_user_id=ig_uid,
                            page_access_token=ig_token,
                        )
                    )
                    if res.status.value == "published":
                        with _jobs_lock:
                            job["targets"][i]["status"] = "success"
                            job["targets"][i]["progress"] = 100
                            job["targets"][i]["url"] = f"https://www.instagram.com/reel/{res.media_id}/" if res.media_id else "https://www.instagram.com"
                            job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                        published = True
                    else:
                        raise Exception(res.error_message or "Instagram direct upload failed")
                except Exception as direct_err:
                    err_msg = str(direct_err)
                    print(f"[Instagram Publisher] Direct binary upload error: {err_msg}")
                    if is_local_url(public_base):
                        with _jobs_lock:
                            job["targets"][i]["status"] = "failed"
                            job["targets"][i]["progress"] = 0
                            job["targets"][i]["error"] = err_msg
                            job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                        published = True

            if not published:
                # Formulate public URL fallback
                rel_clip_name = clip_file.name
                video_public_url = f"{public_base}/media/clips/{quote(rel_clip_name)}"

                try:
                    res = publish_to_instagram_reel(
                        account=account,
                        video_public_url=video_public_url,
                        caption=caption,
                        share_to_feed=share_feed,
                        progress_callback=ig_progress,
                    )
                    with _jobs_lock:
                        job["targets"][i]["status"] = "success"
                        job["targets"][i]["progress"] = 100
                        job["targets"][i]["url"] = res.get("permalink") or res.get("url")
                        job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                except Exception as exc:
                    with _jobs_lock:
                        job["targets"][i]["status"] = "failed"
                        job["targets"][i]["progress"] = 0
                        job["targets"][i]["error"] = str(exc)
                        job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

        elif platform == "facebook":
            def fb_progress(pct: int):
                with _jobs_lock:
                    job["targets"][i]["progress"] = pct

            fb_cfg = target.facebook_config
            video_title = (
                (fb_cfg.title if fb_cfg and fb_cfg.title else None)
                or request.title
                or clip_file.stem
            )
            caption = (
                (fb_cfg.description if fb_cfg and fb_cfg.description else None)
                or request.caption
                or request.title
                or clip_file.stem
            )
            as_reel = fb_cfg.as_reel if fb_cfg is not None else True

            page_id = account.get("channel_id")
            token = account.get("access_token")
            sched_unix_ts = int(_parse_iso_utc(target_sched_iso).timestamp()) if target_sched_iso else None

            try:
                import asyncio
                from services.facebook_publisher import publish_facebook_reel, publish_facebook_video

                fb_progress(20)
                if as_reel:
                    res = asyncio.run(
                        publish_facebook_reel(
                            video_path=clip_file,
                            caption=caption,
                            title=video_title,
                            page_id=page_id,
                            page_access_token=token,
                            scheduled_publish_time=sched_unix_ts,
                        )
                    )
                else:
                    res = asyncio.run(
                        publish_facebook_video(
                            video_path=clip_file,
                            title=video_title,
                            description=caption,
                            page_id=page_id,
                            page_access_token=token,
                            scheduled_publish_time=sched_unix_ts,
                        )
                    )

                if res.status.value == "published":
                    with _jobs_lock:
                        job["targets"][i]["status"] = "success"
                        if sched_unix_ts is not None:
                            job["targets"][i]["stage"] = "Scheduled Facebook Reel!" if as_reel else "Scheduled Facebook Video!"
                        else:
                            job["targets"][i]["stage"] = "Published to Facebook Reel!" if as_reel else "Published to Facebook Video!"
                        job["targets"][i]["progress"] = 100
                        vid = res.media_id
                        permalink = res.details.get("permalink_url") if res.details else None
                        if permalink:
                            fb_url = f"https://www.facebook.com{permalink}" if permalink.startswith("/") else permalink
                        elif as_reel:
                            fb_url = f"https://www.facebook.com/reel/{vid}/" if vid else f"https://www.facebook.com/{page_id}"
                        else:
                            fb_url = f"https://www.facebook.com/watch/?v={vid}" if vid else f"https://www.facebook.com/{page_id}"
                        job["targets"][i]["url"] = fb_url
                        job["targets"][i]["scheduled_for"] = target_sched_iso
                        job["targets"][i]["scheduling_mode"] = "native_platform" if target_sched_iso else "immediate"
                        job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                else:
                    raise Exception(res.error_message or "Facebook publish failed")
            except Exception as exc:
                with _jobs_lock:
                    job["targets"][i]["status"] = "failed"
                    job["targets"][i]["stage"] = f"Upload failed: {exc}"
                    job["targets"][i]["progress"] = 0
                    job["targets"][i]["error"] = str(exc)
                    job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

        else:
            with _jobs_lock:
                job["targets"][i]["status"] = "failed"
                job["targets"][i]["stage"] = f"Unsupported platform: {platform}"
                job["targets"][i]["error"] = f"Unsupported platform: {platform}"
                job["targets"][i]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

    with _jobs_lock:
        if pause_event.is_set() or job.get("status") == "paused":
            job["status"] = "paused"
            job["all_done"] = False
            _mark_pending_targets_paused(job.get("targets", []))
            return
        job["all_done"] = True
        if cancel_event.is_set() or job.get("status") == "cancelled":
            job["status"] = "cancelled"
            job["error"] = job.get("error") or "Publishing cancelled by user."
            _mark_pending_targets_cancelled(job.get("targets", []))
        else:
            all_success = all(t.get("status") == "success" for t in job.get("targets", []))
            any_success = any(t.get("status") == "success" for t in job.get("targets", []))
            all_failed = all(t.get("status") == "failed" for t in job.get("targets", []))

            if all_success:
                job["status"] = "completed"
                job["failed_stage"] = None
                job["error"] = None
            elif all_failed:
                job["status"] = "failed"
                first_fail = next((t for t in job.get("targets", []) if t.get("status") == "failed"), None)
                job["failed_stage"] = f"target_{first_fail.get('platform', 'upload')}" if first_fail else "uploading"
                job["error"] = (first_fail or {}).get("error") or "Upload failed"
            elif any_success:
                job["status"] = "partial"
                first_fail = next((t for t in job.get("targets", []) if t.get("status") == "failed"), None)
                job["failed_stage"] = f"target_{first_fail.get('platform', 'upload')}" if first_fail else "uploading"
                job["error"] = (first_fail or {}).get("error") or "Some channels failed"
            else:
                job["status"] = "completed"

        job["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        job_copy = _snapshot_public_job(job)

    # Persist the finished run to data/publish_history.json
    try:
        record_publish_job(job_copy)
    except Exception as exc:
        print(f"[Warning] Failed to write publish history: {exc}")


def start_publish_job(request: PublishRequest) -> dict:
    """Validate clip file and native schedule params, create job record, and dispatch background thread."""
    clip_file = resolve_clip_file(request.clip_path)
    targets_list = request.targets or []
    validate_native_schedule_targets(
        targets_list,
        [request.scheduled_publish_at] if request.scheduled_publish_at else [None],
    )

    job_id = uuid.uuid4().hex
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    targets_status = []
    for t in targets_list:
        acc = find_account(t.account_id)
        alias = acc.get("alias", t.platform) if acc else t.account_id
        avatar_url = acc.get("avatar_url") if acc else None
        eff_sched = t.scheduled_publish_at or request.scheduled_publish_at
        targets_status.append({
            "account_id": t.account_id,
            "account_alias": alias,
            "avatar_url": avatar_url,
            "platform": t.platform,
            "status": "queued",
            "stage": "Waiting in upload queue...",
            "progress": 0,
            "url": None,
            "error": None,
            "finished_at": None,
            "scheduled_for": eff_sched,
            "scheduling_mode": "native_platform" if eff_sched else "immediate",
        })

    job_entry = {
        "job_id": job_id,
        "clip_path": str(clip_file),
        "clip_name": clip_file.name,
        "title": request.title or clip_file.stem.replace("_", " "),
        "caption": request.caption or "",
        "privacy": request.privacy or "public",
        "scheduled_for": request.scheduled_publish_at,
        "started_at": now,
        "status": "uploading",
        "last_stage": "uploading",
        "failed_stage": None,
        "targets": targets_status,
        "all_done": False,
        "_request": request,
    }

    with _jobs_lock:
        _publish_cancel_events[job_id] = threading.Event()
        _publish_pause_events[job_id] = threading.Event()
        _publish_jobs[job_id] = job_entry

    thread = threading.Thread(
        target=_run_publish_job,
        args=(job_id, request, clip_file),
        daemon=True,
    )
    thread.start()

    return _snapshot_public_job(job_entry)


def get_publish_job_status(job_id: str) -> dict | None:
    with _jobs_lock:
        job = _publish_jobs.get(job_id)
        if job:
            return _snapshot_public_job(job)

    # If not in active memory, check history file
    from publisher.history import get_publish_history
    history = get_publish_history()
    for rec in history:
        if rec.get("job_id") == job_id:
            return rec

    return None


def _run_batch_publish_job(batch_id: str, request: BatchPublishRequest, start_index: int = 0) -> None:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)
    public_base = get_public_base_url()
    cancel_event = _get_or_create_cancel_event(batch_id)
    pause_event = _get_or_create_pause_event(batch_id)
    with _jobs_lock:
        batch = _batch_publish_jobs.get(batch_id)
        if not batch:
            return
        batch["status"] = "running"
        batch["error_message"] = None

    MAX_RETRIES = 3

    for clip_idx in range(start_index, len(request.clip_paths)):
        if cancel_event.is_set():
            with _jobs_lock:
                batch["status"] = "cancelled"
                batch["all_done"] = True
                batch["error_message"] = "Batch publishing cancelled by user."
                batch["message"] = "Batch publishing cancelled by user."
                batch["stage_msg"] = "Batch publishing cancelled by user."
                for rem_idx in range(clip_idx, len(request.clip_paths)):
                    _mark_pending_targets_cancelled(batch["clips"][rem_idx]["targets"])
            return
        if pause_event.is_set():
            with _jobs_lock:
                batch["status"] = "paused"
                batch["all_done"] = False
                batch["paused_clip_index"] = clip_idx
                batch["last_stage"] = f"clip_{clip_idx + 1}"
                batch["message"] = f"Paused at Part {clip_idx + 1}"
                batch["stage_msg"] = batch["message"]
                for rem_idx in range(clip_idx, len(request.clip_paths)):
                    _mark_pending_targets_paused(batch["clips"][rem_idx]["targets"])
            return

        clip_path_str = request.clip_paths[clip_idx]
        try:
            clip_file = resolve_clip_file(clip_path_str)
        except Exception as exc:
            with _jobs_lock:
                for target_status in batch["clips"][clip_idx]["targets"]:
                    target_status["status"] = "failed"
                    target_status["error"] = f"Clip file not found: {exc}"
                batch["status"] = "paused_on_failure"
                batch["failed_clip_index"] = clip_idx
                batch["failed_clip_name"] = Path(clip_path_str).name
                batch["error_message"] = f"Sequence stopped at Part {clip_idx + 1}: Clip file not found."
                # Hold remaining parts
                for rem_idx in range(clip_idx + 1, len(request.clip_paths)):
                    for rem_t in batch["clips"][rem_idx]["targets"]:
                        rem_t["status"] = "held"
                        rem_t["error"] = f"Held: Waiting for Part {clip_idx + 1} to be resolved"
            return

        # Determine actual part number of this clip (fallback to clip_idx + 1)
        _, extracted_part, _ = extract_part_number(clip_file.name)
        actual_part_num = extracted_part if extracted_part > 0 else (clip_idx + 1)

        raw_prefix = request.title_prefix or request.title
        if raw_prefix:
            clean_prefix = raw_prefix.replace("_", " ").strip()
            # If user didn't supply an explicit {part} or {n} placeholder, strip accidental trailing part numbers
            if "{part}" not in clean_prefix.lower() and "{n}" not in clean_prefix.lower():
                clean_prefix = re.sub(r"[\s\-_]+(part|viral)[\s\-_]*\d*$", "", clean_prefix, flags=re.IGNORECASE).strip()
                clean_prefix = re.sub(r"[\s\-_]+\d+$", "", clean_prefix).strip()
        else:
            stem_clean = clip_file.stem.replace("_", " ").strip()
            stem_clean = re.sub(r"[\s\-_]+(part|viral)[\s\-_]*\d*$", "", stem_clean, flags=re.IGNORECASE).strip()
            stem_clean = re.sub(r"[\s\-_]+\d+$", "", stem_clean).strip()
            clean_prefix = stem_clean or "Video"

        # Format title cleanly (check per-clip override first)
        resolved_sched_list = batch.get("clip_schedules_resolved") or []
        clip_sched_entry = resolved_sched_list[clip_idx] if clip_idx < len(resolved_sched_list) else {}
        clip_base_sched_iso = clip_sched_entry.get("scheduled_publish_at")

        if clip_sched_entry.get("title"):
            clip_title = str(clip_sched_entry["title"]).strip()
        elif "{part}" in clean_prefix.lower():
            clip_title = re.sub(r"\{part\}", str(actual_part_num), clean_prefix, flags=re.IGNORECASE)
        elif "{n}" in clean_prefix.lower():
            clip_title = re.sub(r"\{n\}", str(actual_part_num), clean_prefix, flags=re.IGNORECASE)
        elif len(request.clip_paths) > 1:
            clip_title = f"{clean_prefix} - Part {actual_part_num}"
        else:
            clip_title = clean_prefix

        clip_caption = (clip_sched_entry.get("caption") or request.caption or clip_title)
        if "{part}" in clip_caption.lower():
            clip_caption = re.sub(r"\{part\}", str(actual_part_num), clip_caption, flags=re.IGNORECASE)
        if "{n}" in clip_caption.lower():
            clip_caption = re.sub(r"\{n\}", str(actual_part_num), clip_caption, flags=re.IGNORECASE)

        with _jobs_lock:
            batch["current_clip_index"] = clip_idx
            batch["current_clip_number"] = clip_idx + 1
            batch["current_clip_name"] = clip_file.name
            batch["total_clips"] = len(request.clip_paths)
            overall_start = int((clip_idx / max(1, len(request.clip_paths))) * 100)
            batch["progress"] = max(batch.get("progress", 0), overall_start)
            batch["current_clip_progress"] = 0
            batch["message"] = f"Posting files {clip_idx + 1}/{len(request.clip_paths)}: {clip_file.name}..."
            batch["stage_msg"] = batch["message"]

        def _update_batch_target_progress(t_idx: int, t_pct: int, t_alias: str):
            with _jobs_lock:
                batch["clips"][clip_idx]["targets"][t_idx]["progress"] = t_pct
                batch["current_clip_index"] = clip_idx
                batch["current_clip_number"] = clip_idx + 1
                batch["current_clip_name"] = clip_file.name
                batch["total_clips"] = len(request.clip_paths)

                targets_arr = batch["clips"][clip_idx]["targets"]
                clip_avg = sum(t.get("progress", 0) for t in targets_arr) / max(1, len(targets_arr))
                overall_p = int(((clip_idx + (clip_avg / 100.0)) / max(1, len(request.clip_paths))) * 100)
                batch["progress"] = min(99, max(1, overall_p))
                batch["current_clip_progress"] = int(clip_avg)
                msg = f"Posting files {clip_idx + 1}/{len(request.clip_paths)} ({clip_file.name}) • {t_alias}: {t_pct}% • Overall {overall_p}%"
                batch["message"] = msg
                batch["stage_msg"] = msg

        # Upload for each selected target with retry capability (up to 3 attempts)
        for target_idx, target in enumerate(request.targets):
            if cancel_event.is_set():
                with _jobs_lock:
                    _mark_pending_targets_cancelled(batch["clips"][clip_idx]["targets"][target_idx:])
                break
            if pause_event.is_set():
                with _jobs_lock:
                    batch["status"] = "paused"
                    batch["all_done"] = False
                    batch["paused_clip_index"] = clip_idx
                    batch["last_stage"] = f"clip_{clip_idx + 1}_target_{target_idx}"
                    batch["message"] = f"Paused at Part {clip_idx + 1} ({clip_file.name})"
                    batch["stage_msg"] = batch["message"]
                    for rem_idx in range(clip_idx, len(request.clip_paths)):
                        slice_start = target_idx if rem_idx == clip_idx else 0
                        _mark_pending_targets_paused(batch["clips"][rem_idx]["targets"][slice_start:])
                return

            with _jobs_lock:
                if batch["clips"][clip_idx]["targets"][target_idx].get("status") == "success":
                    continue
                batch["last_stage"] = f"clip_{clip_idx + 1}_{target.platform}"

            account = find_account(target.account_id)
            if not account:
                with _jobs_lock:
                    batch["clips"][clip_idx]["targets"][target_idx]["status"] = "failed"
                    batch["clips"][clip_idx]["targets"][target_idx]["error"] = "Account not found in storage"
                continue

            platform = target.platform.lower()
            platform_offsets = {k.lower(): int(v) for k, v in (request.platform_offsets_minutes or {}).items()}
            eff_sched_iso = (
                target.scheduled_publish_at
                or _apply_offset_iso(clip_base_sched_iso, platform_offsets.get(platform, 0))
            )
            upload_succeeded = False
            last_target_err = ""

            for attempt in range(1, MAX_RETRIES + 1):
                if cancel_event.is_set() or pause_event.is_set():
                    break
                with _jobs_lock:
                    batch["clips"][clip_idx]["targets"][target_idx]["status"] = "uploading"
                    batch["clips"][clip_idx]["targets"][target_idx]["progress"] = 10 if attempt == 1 else 15
                    if attempt > 1:
                        batch["clips"][clip_idx]["targets"][target_idx]["error"] = f"Retry attempt {attempt}/{MAX_RETRIES}..."

                try:
                    if platform == "youtube":
                        def yt_progress(pct: int):
                            _update_batch_target_progress(target_idx, pct, account.get("alias", "YouTube"))

                        yt_cfg = target.youtube_config
                        yt_tags = (yt_cfg.tags if yt_cfg and yt_cfg.tags else None) or ["ClipForge", "Shorts"]
                        yt_privacy = (yt_cfg.privacy if yt_cfg else None) or request.privacy or "public"
                        yt_kids = yt_cfg.made_for_kids if yt_cfg else False
                        yt_cat = yt_cfg.category_id if yt_cfg else "22"

                        res = upload_to_youtube(
                            account=account,
                            video_path=clip_file,
                            title=clip_title,
                            description=clip_caption,
                            tags=yt_tags,
                            category_id=yt_cat,
                            privacy_status=yt_privacy,
                            made_for_kids=yt_kids,
                            progress_callback=yt_progress,
                            publish_at=eff_sched_iso,
                        )
                        with _jobs_lock:
                            batch["clips"][clip_idx]["targets"][target_idx]["status"] = "success"
                            batch["clips"][clip_idx]["targets"][target_idx]["progress"] = 100
                            batch["clips"][clip_idx]["targets"][target_idx]["url"] = res.get("shorts_url") or res.get("url")
                            batch["clips"][clip_idx]["targets"][target_idx]["scheduled_for"] = res.get("scheduled_publish_at") or eff_sched_iso
                            batch["clips"][clip_idx]["targets"][target_idx]["scheduling_mode"] = "native_platform" if eff_sched_iso else "immediate"
                            batch["clips"][clip_idx]["targets"][target_idx]["stage"] = (
                                f"Scheduled on YouTube ({eff_sched_iso})" if eff_sched_iso else "Published to YouTube Shorts!"
                            )
                            batch["clips"][clip_idx]["targets"][target_idx]["error"] = None
                            batch["clips"][clip_idx]["targets"][target_idx]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                        _update_batch_target_progress(target_idx, 100, account.get("alias", "YouTube"))
                        upload_succeeded = True
                        break

                    elif platform == "instagram":
                        if eff_sched_iso:
                            raise ValueError("Instagram Graph API does not support native platform scheduling.")
                        def ig_progress(pct: int, msg: str = ""):
                            _update_batch_target_progress(target_idx, pct, account.get("alias", "Instagram"))

                        ig_token = account.get("access_token")
                        ig_uid = account.get("channel_id")
                        batch_published = False

                        if ig_token and ig_uid:
                            try:
                                import asyncio
                                from services.instagram_publisher import publish_instagram_reel as publish_ig_direct
                                ig_progress(25)
                                res = asyncio.run(
                                    publish_ig_direct(
                                        video_path=clip_file,
                                        caption=clip_caption,
                                        share_to_feed=True,
                                        ig_user_id=ig_uid,
                                        page_access_token=ig_token,
                                    )
                                )
                                if res.status.value == "published":
                                    with _jobs_lock:
                                        batch["clips"][clip_idx]["targets"][target_idx]["status"] = "success"
                                        batch["clips"][clip_idx]["targets"][target_idx]["progress"] = 100
                                        batch["clips"][clip_idx]["targets"][target_idx]["url"] = f"https://www.instagram.com/reel/{res.media_id}/" if res.media_id else "https://www.instagram.com"
                                        batch["clips"][clip_idx]["targets"][target_idx]["error"] = None
                                        batch["clips"][clip_idx]["targets"][target_idx]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                                    _update_batch_target_progress(target_idx, 100, account.get("alias", "Instagram"))
                                    batch_published = True
                                    upload_succeeded = True
                                    break
                                else:
                                    raise Exception(res.error_message or "Instagram direct upload failed")
                            except Exception as direct_err:
                                err_msg = str(direct_err)
                                print(f"[Batch Instagram] Direct binary upload error (attempt {attempt}): {err_msg}")
                                if is_local_url(public_base):
                                    raise Exception(err_msg)

                        if not batch_published:
                            video_public_url = f"{public_base}/media/clips/{quote(clip_file.name)}"
                            res = publish_to_instagram_reel(
                                account=account,
                                video_public_url=video_public_url,
                                caption=clip_caption,
                                share_to_feed=True,
                                progress_callback=ig_progress,
                            )
                            with _jobs_lock:
                                batch["clips"][clip_idx]["targets"][target_idx]["status"] = "success"
                                batch["clips"][clip_idx]["targets"][target_idx]["progress"] = 100
                                batch["clips"][clip_idx]["targets"][target_idx]["url"] = res.get("permalink") or res.get("url")
                                batch["clips"][clip_idx]["targets"][target_idx]["error"] = None
                                batch["clips"][clip_idx]["targets"][target_idx]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                            _update_batch_target_progress(target_idx, 100, account.get("alias", "Instagram"))
                            upload_succeeded = True
                            break

                    elif platform == "facebook":
                        def fb_batch_progress(pct: int):
                            _update_batch_target_progress(target_idx, pct, account.get("alias", "Facebook"))

                        fb_cfg = target.facebook_config
                        as_reel = fb_cfg.as_reel if fb_cfg is not None else True
                        page_id = account.get("channel_id")
                        token = account.get("access_token")
                        sched_unix_ts = int(_parse_iso_utc(eff_sched_iso).timestamp()) if eff_sched_iso else None

                        import asyncio
                        from services.facebook_publisher import publish_facebook_reel, publish_facebook_video

                        fb_batch_progress(20)
                        if as_reel:
                            res = asyncio.run(
                                publish_facebook_reel(
                                    video_path=clip_file,
                                    caption=clip_caption,
                                    title=clip_title,
                                    page_id=page_id,
                                    page_access_token=token,
                                    scheduled_publish_time=sched_unix_ts,
                                )
                            )
                        else:
                            res = asyncio.run(
                                publish_facebook_video(
                                    video_path=clip_file,
                                    title=clip_title,
                                    description=clip_caption,
                                    page_id=page_id,
                                    page_access_token=token,
                                    scheduled_publish_time=sched_unix_ts,
                                )
                            )

                        if res.status.value == "published":
                            with _jobs_lock:
                                batch["clips"][clip_idx]["targets"][target_idx]["status"] = "success"
                                batch["clips"][clip_idx]["targets"][target_idx]["progress"] = 100
                                vid = res.media_id
                                permalink = res.details.get("permalink_url") if res.details else None
                                if permalink:
                                    fb_url = f"https://www.facebook.com{permalink}" if permalink.startswith("/") else permalink
                                elif as_reel:
                                    fb_url = f"https://www.facebook.com/reel/{vid}/" if vid else f"https://www.facebook.com/{page_id}"
                                else:
                                    fb_url = f"https://www.facebook.com/watch/?v={vid}" if vid else f"https://www.facebook.com/{page_id}"
                                batch["clips"][clip_idx]["targets"][target_idx]["url"] = fb_url
                                batch["clips"][clip_idx]["targets"][target_idx]["scheduled_for"] = eff_sched_iso
                                batch["clips"][clip_idx]["targets"][target_idx]["scheduling_mode"] = "native_platform" if eff_sched_iso else "immediate"
                                batch["clips"][clip_idx]["targets"][target_idx]["stage"] = (
                                    ("Scheduled Facebook Reel!" if as_reel else "Scheduled Facebook Video!")
                                    if eff_sched_iso
                                    else ("Published to Facebook Reel!" if as_reel else "Published to Facebook Video!")
                                )
                                batch["clips"][clip_idx]["targets"][target_idx]["error"] = None
                                batch["clips"][clip_idx]["targets"][target_idx]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                            _update_batch_target_progress(target_idx, 100, account.get("alias", "Facebook"))
                            upload_succeeded = True
                            break
                        else:
                            raise Exception(res.error_message or "Facebook publish failed")

                except Exception as exc:
                    last_target_err = str(exc)
                    if cancel_event.is_set() or pause_event.is_set():
                        break
                    if attempt < MAX_RETRIES:
                        waited = 0.0
                        while waited < 3 * attempt:
                            if cancel_event.is_set() or pause_event.is_set():
                                break
                            cancel_event.wait(0.25)
                            waited += 0.25
                        if cancel_event.is_set() or pause_event.is_set():
                            break
                    else:
                        with _jobs_lock:
                            batch["clips"][clip_idx]["targets"][target_idx]["status"] = "failed"
                            batch["clips"][clip_idx]["targets"][target_idx]["progress"] = 0
                            batch["clips"][clip_idx]["targets"][target_idx]["error"] = f"Failed after {MAX_RETRIES} attempts: {last_target_err}"
                            batch["clips"][clip_idx]["targets"][target_idx]["finished_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

        if pause_event.is_set():
            with _jobs_lock:
                batch["status"] = "paused"
                batch["all_done"] = False
                batch["paused_clip_index"] = clip_idx
                batch["last_stage"] = f"clip_{clip_idx + 1}"
                batch["message"] = f"Paused at Part {clip_idx + 1} ({clip_file.name})"
                batch["stage_msg"] = batch["message"]
                for rem_idx in range(clip_idx, len(request.clip_paths)):
                    _mark_pending_targets_paused(batch["clips"][rem_idx]["targets"])
            return

        if cancel_event.is_set():
            with _jobs_lock:
                batch["status"] = "cancelled"
                batch["all_done"] = True
                batch["error_message"] = "Batch publishing cancelled by user."
                batch["message"] = "Batch publishing cancelled by user."
                batch["stage_msg"] = "Batch publishing cancelled by user."
                for rem_idx in range(clip_idx, len(request.clip_paths)):
                    _mark_pending_targets_cancelled(batch["clips"][rem_idx]["targets"])
            return

        # Save completed clip record to history
        with _jobs_lock:
            targets_copy = [dict(t) for t in batch["clips"][clip_idx]["targets"]]
            all_s = all(t.get("status") == "success" for t in targets_copy)
            any_s = any(t.get("status") == "success" for t in targets_copy)
            all_f = all(t.get("status") == "failed" for t in targets_copy)
            clip_status = "completed" if all_s else ("failed" if all_f else ("partial" if any_s else "completed"))

            clip_record = {
                "job_id": batch["clips"][clip_idx]["job_id"],
                "batch_id": batch_id,
                "clip_path": str(clip_file),
                "clip_name": clip_file.name,
                "title": clip_title,
                "caption": clip_caption,
                "scheduled_for": clip_base_sched_iso,
                "schedule_mode": request.schedule_mode,
                "status": clip_status,
                "started_at": batch["started_at"],
                "finished_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "targets": targets_copy,
                "all_done": True,
            }
        try:
            record_publish_job(clip_record)
        except Exception:
            pass

        # Sequential check: If any target on this clip failed, HALT AND DO NOT PROCEED TO NEXT PART!
        with _jobs_lock:
            has_failed_targets = any(
                t.get("status") == "failed"
                for t in batch["clips"][clip_idx]["targets"]
            )
            if has_failed_targets:
                batch["status"] = "paused_on_failure"
                batch["failed_clip_index"] = clip_idx
                batch["failed_clip_name"] = clip_file.name
                batch["error_message"] = (
                    f"Sequential publishing halted at Part {clip_idx + 1} ({clip_file.name}). "
                    f"Subsequent parts are held to maintain narrative continuity. Please retry or resolve Part {clip_idx + 1}."
                )
                for rem_idx in range(clip_idx + 1, len(request.clip_paths)):
                    for rem_t in batch["clips"][rem_idx]["targets"]:
                        rem_t["status"] = "held"
                        rem_t["error"] = f"Held: Waiting for Part {clip_idx + 1} to be resolved"
                batch["all_done"] = False
                return

    with _jobs_lock:
        batch["status"] = "completed"
        batch["all_done"] = True
        batch["progress"] = 100
        batch["current_clip_progress"] = 100
        batch["current_clip_number"] = len(request.clip_paths)
        batch["message"] = f"Successfully posted all {len(request.clip_paths)} files!"
        batch["stage_msg"] = batch["message"]


def start_batch_publish_job(request: BatchPublishRequest) -> dict:
    batch_id = uuid.uuid4().hex
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    if request.clip_paths and len(request.clip_paths) > 1 and not request.preserve_order:
        request.clip_paths = sorted(request.clip_paths, key=extract_part_number)

    resolved_schedules = compute_native_schedule_times(request)
    validate_native_schedule_targets(
        request.targets or [],
        [item.get("scheduled_publish_at") for item in resolved_schedules],
        platform_offsets_minutes=request.platform_offsets_minutes,
    )

    platform_offsets = {k.lower(): int(v) for k, v in (request.platform_offsets_minutes or {}).items()}
    clips_list = []
    for clip_idx, clip_path in enumerate(request.clip_paths or []):
        job_id = uuid.uuid4().hex
        try:
            resolved = resolve_clip_file(clip_path)
            c_name = resolved.name
        except Exception:
            c_name = Path(clip_path).name

        clip_sched_iso = resolved_schedules[clip_idx].get("scheduled_publish_at") if clip_idx < len(resolved_schedules) else None
        targets_status = []
        for t in request.targets or []:
            acc = find_account(t.account_id)
            alias = acc.get("alias", t.platform) if acc else t.account_id
            plat = (t.platform or "").lower()
            eff_sched = t.scheduled_publish_at or _apply_offset_iso(clip_sched_iso, platform_offsets.get(plat, 0))
            targets_status.append({
                "account_id": t.account_id,
                "account_alias": alias,
                "platform": t.platform,
                "status": "queued",
                "progress": 0,
                "url": None,
                "error": None,
                "finished_at": None,
                "scheduled_for": eff_sched,
                "scheduling_mode": "native_platform" if eff_sched else "immediate",
            })

        clips_list.append({
            "job_id": job_id,
            "clip_path": clip_path,
            "clip_name": c_name,
            "scheduled_for": clip_sched_iso,
            "targets": targets_status,
        })

    batch_entry = {
        "batch_id": batch_id,
        "started_at": now,
        "schedule_mode": request.schedule_mode,
        "clip_schedules_resolved": resolved_schedules,
        "total_clips": len(request.clip_paths or []),
        "current_clip_index": 0,
        "current_clip_number": 1,
        "current_clip_name": clips_list[0]["clip_name"] if clips_list else "",
        "current_clip_progress": 0,
        "progress": 0,
        "message": f"Queued {len(request.clip_paths or [])} files for posting...",
        "stage_msg": f"Queued {len(request.clip_paths or [])} files for posting...",
        "clips": clips_list,
        "all_done": False,
        "status": "running",
        "failed_clip_index": None,
        "failed_clip_name": None,
        "error_message": None,
        "_request": request,
    }

    with _jobs_lock:
        _publish_cancel_events[batch_id] = threading.Event()
        _publish_pause_events[batch_id] = threading.Event()
        _batch_publish_jobs[batch_id] = batch_entry

    thread = threading.Thread(
        target=_run_batch_publish_job,
        args=(batch_id, request, 0),
        daemon=True,
    )
    thread.start()

    with _jobs_lock:
        return _snapshot_public_job(batch_entry)


def retry_batch_publish_job(batch_id: str, skip_failed: bool = False) -> dict:
    """
    Retry a halted sequential batch job:
    - skip_failed=False: Retries the failed Part N again with full retries.
    - skip_failed=True: Skips Part N and resumes publishing from Part N+1.
    """
    with _jobs_lock:
        batch = _batch_publish_jobs.get(batch_id)
        if not batch:
            raise ValueError(f"Batch publish job '{batch_id}' not found")

        request = batch.get("_request")
        if not request:
            raise ValueError("Original batch request configuration not found")

        failed_idx = batch.get("failed_clip_index")
        if failed_idx is None:
            failed_idx = batch.get("paused_clip_index")
        if failed_idx is None:
            failed_idx = batch.get("current_clip_index", 0) or 0
        start_idx = failed_idx + 1 if skip_failed else failed_idx

        if start_idx >= len(request.clip_paths):
            batch["status"] = "completed"
            batch["all_done"] = True
            batch["error_message"] = None
            return _snapshot_public_job(batch)

        # Reset non-succeeded targets starting from start_idx (preserves already-published targets!)
        for idx in range(start_idx, len(request.clip_paths)):
            for t in batch["clips"][idx]["targets"]:
                if t.get("status") != "success":
                    t["status"] = "queued"
                    t["progress"] = 0
                    t["error"] = None
                    t["finished_at"] = None

        _publish_cancel_events[batch_id] = threading.Event()
        _publish_pause_events[batch_id] = threading.Event()
        batch["status"] = "running"
        batch["all_done"] = False
        batch["failed_clip_index"] = None
        batch["paused_clip_index"] = None
        batch["failed_clip_name"] = None
        batch["error_message"] = None
        snapshot = _snapshot_public_job(batch)

    thread = threading.Thread(
        target=_run_batch_publish_job,
        args=(batch_id, request, start_idx),
        daemon=True,
    )
    thread.start()

    return snapshot


def resume_publish_job(job_id: str, is_batch: Optional[bool] = None) -> dict:
    """Resume a paused single or batch publish job from its last checkpointed stage."""
    with _jobs_lock:
        if is_batch is True or (is_batch is None and job_id in _batch_publish_jobs):
            batch = _batch_publish_jobs.get(job_id)
            if not batch:
                raise ValueError(f"Batch publish job '{job_id}' not found")
            if batch.get("status") != "paused":
                raise ValueError(f"Cannot resume batch publish in '{batch.get('status')}' state")
            request = batch.get("_request")
            if not request:
                raise ValueError("Original batch request configuration not found")

            start_idx = batch.get("paused_clip_index")
            if start_idx is None:
                start_idx = batch.get("current_clip_index", 0) or 0
            for idx in range(start_idx, len(request.clip_paths)):
                for t in batch["clips"][idx]["targets"]:
                    if t.get("status") != "success":
                        t["status"] = "queued"
                        t["progress"] = 0
                        t["error"] = None

            _publish_cancel_events[job_id] = threading.Event()
            _publish_pause_events[job_id] = threading.Event()
            batch["status"] = "running"
            batch["all_done"] = False
            batch["paused_clip_index"] = None
            batch["error_message"] = None
            snapshot = _snapshot_public_job(batch)

            thread = threading.Thread(
                target=_run_batch_publish_job,
                args=(job_id, request, start_idx),
                daemon=True,
            )
            thread.start()
            return snapshot

        job = _publish_jobs.get(job_id)
        if not job:
            raise ValueError(f"Publish job '{job_id}' not found")
        if job.get("status") != "paused":
            raise ValueError(f"Cannot resume publish job in '{job.get('status')}' state")
        request = job.get("_request")
        if not request:
            raise ValueError("Original publish request configuration not found")
        clip_file = Path(job["clip_path"])
        for t in job.get("targets", []):
            if t.get("status") != "success":
                t["status"] = "queued"
                t["progress"] = 0
                t["error"] = None
        _publish_cancel_events[job_id] = threading.Event()
        _publish_pause_events[job_id] = threading.Event()
        job["status"] = "uploading"
        job["all_done"] = False
        job["error"] = None
        snapshot = _snapshot_public_job(job)

    thread = threading.Thread(
        target=_run_publish_job,
        args=(job_id, request, clip_file),
        daemon=True,
    )
    thread.start()
    return snapshot


def retry_single_publish_job(job_id: str) -> dict:
    """Retry failed/partial targets of a single publish job without re-uploading succeeded targets."""
    with _jobs_lock:
        job = _publish_jobs.get(job_id)
        if not job:
            raise ValueError(f"Publish job '{job_id}' not found")
        if job.get("status") not in ("failed", "partial", "error", "paused"):
            raise ValueError(f"Cannot retry publish job in '{job.get('status')}' state")
        request = job.get("_request")
        if not request:
            raise ValueError("Original publish request configuration not found")
        clip_file = Path(job["clip_path"])
        for t in job.get("targets", []):
            if t.get("status") != "success":
                t["status"] = "queued"
                t["progress"] = 0
                t["stage"] = "Retrying upload..."
                t["error"] = None
                t["finished_at"] = None
        _publish_cancel_events[job_id] = threading.Event()
        _publish_pause_events[job_id] = threading.Event()
        job["status"] = "uploading"
        job["all_done"] = False
        job["failed_stage"] = None
        job["error"] = None
        snapshot = _snapshot_public_job(job)

    thread = threading.Thread(
        target=_run_publish_job,
        args=(job_id, request, clip_file),
        daemon=True,
    )
    thread.start()
    return snapshot


def get_batch_publish_job_status(batch_id: str) -> dict | None:
    with _jobs_lock:
        job = _batch_publish_jobs.get(batch_id)
        if job:
            return _snapshot_public_job(job)
    return None
