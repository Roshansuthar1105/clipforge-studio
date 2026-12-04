"""
routers/publish_router.py — FastAPI endpoints for publishing clips and retrieving publish history.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from publisher.models import PublishRequest, BatchPublishRequest
from publisher.jobs import (
    start_publish_job,
    get_publish_job_status,
    start_batch_publish_job,
    get_batch_publish_job_status,
    retry_batch_publish_job,
    retry_single_publish_job,
    list_active_publish_jobs,
    cancel_publish_job,
    pause_publish_job,
    resume_publish_job,
    delete_publish_job_entry,
    clear_completed_publish_jobs,
)
from publisher.history import get_publish_history, delete_publish_record, clear_publish_history

router = APIRouter(prefix="/publish", tags=["Publishing"])


@router.post("")
@router.post("/")
def publish_clip(request: PublishRequest):
    """
    Start an asynchronous multi-target publishing job for a single clip.
    """
    if not request.targets:
        raise HTTPException(status_code=400, detail="At least one target account must be selected")

    try:
        job = start_publish_job(request)
        return job
    except FileNotFoundError as fnf:
        raise HTTPException(status_code=404, detail=str(fnf))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/batch")
@router.post("/batch/")
def publish_batch_clips(request: BatchPublishRequest):
    """
    Start an asynchronous batch publishing job to publish multiple clips across selected targets.
    """
    if not request.clip_paths:
        raise HTTPException(status_code=400, detail="At least one clip must be selected")
    if not request.targets:
        raise HTTPException(status_code=400, detail="At least one target account must be selected")

    try:
        batch_job = start_batch_publish_job(request)
        return batch_job
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/batch/{batch_id}")
@router.get("/batch/{batch_id}/status")
def get_batch_status(batch_id: str):
    """Get live progress for a batch publish job."""
    status = get_batch_publish_job_status(batch_id)
    if not status:
        raise HTTPException(status_code=404, detail="Batch publish job not found")
    return status


class GenerateCaptionRequest(BaseModel):
    title: str = ""
    platform: str = "youtube"
    context: str = ""


@router.post("/generate-caption")
def generate_caption(req: GenerateCaptionRequest):
    """Generate platform-specific hook, description, and 5-10 hashtags using Groq LLM."""
    from services.viral_moment_service import generate_publish_caption_with_ai
    return generate_publish_caption_with_ai(
        title=req.title,
        platform=req.platform,
        context=req.context,
    )


@router.post("/batch/{batch_id}/retry")
def retry_batch_job(batch_id: str):
    """Retry failed part N and resume sequential batch upload."""
    try:
        updated = retry_batch_publish_job(batch_id, skip_failed=False)
        return updated
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/batch/{batch_id}/skip")
def skip_batch_failed_part(batch_id: str):
    """Skip failed part N and proceed to next sequential part N+1."""
    try:
        updated = retry_batch_publish_job(batch_id, skip_failed=True)
        return updated
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/batch/{batch_id}/cancel")
def cancel_batch_job(batch_id: str):
    """Cooperatively cancel an active batch publish job."""
    cancelled = cancel_publish_job(batch_id, is_batch=True)
    if not cancelled:
        raise HTTPException(status_code=404, detail="Batch publish job not found")
    return {"success": True, "job": cancelled}


@router.post("/batch/{batch_id}/pause")
def pause_batch_job(batch_id: str):
    """Cooperatively pause an active batch publish job."""
    try:
        paused = pause_publish_job(batch_id, is_batch=True)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    if not paused:
        raise HTTPException(status_code=404, detail="Batch publish job not found")
    return {"success": True, "job": paused}


@router.post("/batch/{batch_id}/resume")
def resume_batch_job(batch_id: str):
    """Resume a paused batch publish job from its last checkpointed part."""
    try:
        resumed = resume_publish_job(batch_id, is_batch=True)
        return {"success": True, "job": resumed}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/jobs")
@router.get("/jobs/")
def list_publish_jobs():
    """Return active and recent single/batch publish jobs sorted newest-first."""
    return {"jobs": list_active_publish_jobs()}


@router.delete("/jobs/completed")
def clear_completed_publish_entries():
    """Remove completed/cancelled publish jobs from active tracking."""
    removed = clear_completed_publish_jobs()
    return {"success": True, "removed": removed}


@router.delete("/jobs/{job_id}")
def delete_publish_entry(job_id: str):
    """Remove a specific publish or batch publish entry from active tracking."""
    if not delete_publish_job_entry(job_id):
        raise HTTPException(status_code=404, detail="Publish job not found")
    return {"success": True}


@router.post("/{job_id}/cancel")
def cancel_single_publish_job(job_id: str):
    """Cooperatively cancel an active single publish job."""
    cancelled = cancel_publish_job(job_id, is_batch=False)
    if not cancelled:
        raise HTTPException(status_code=404, detail="Publish job not found")
    return {"success": True, "job": cancelled}


@router.post("/{job_id}/pause")
def pause_single_publish_job(job_id: str):
    """Cooperatively pause an active single publish job."""
    try:
        paused = pause_publish_job(job_id, is_batch=False)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    if not paused:
        raise HTTPException(status_code=404, detail="Publish job not found")
    return {"success": True, "job": paused}


@router.post("/{job_id}/resume")
def resume_single_publish_job(job_id: str):
    """Resume a paused single publish job from remaining channels."""
    try:
        resumed = resume_publish_job(job_id, is_batch=False)
        return {"success": True, "job": resumed}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/{job_id}/retry")
def retry_single_publish(job_id: str):
    """Retry failed channels of a single publish job without re-uploading succeeded ones."""
    try:
        retried = retry_single_publish_job(job_id)
        return {"success": True, "job": retried}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/history")
@router.get("/history/")
def list_history():
    """Retrieve full log of past publish jobs and their target URLs."""
    records = get_publish_history()
    return {"records": records, "history": records}


@router.delete("/history")
def clear_all_history():
    """Clear all publish history records."""
    clear_publish_history()
    return {"success": True, "message": "All publish history records cleared"}


@router.delete("/history/{job_id}")
def delete_history_item(job_id: str):
    """Remove a specific publish record from history."""
    deleted = delete_publish_record(job_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Publish record not found")
    return {"success": True, "message": "History entry deleted"}


@router.get("/{job_id}/status")
@router.get("/status/{job_id}")
def get_job_status(job_id: str):
    """Get live progress and target statuses for a publish job."""
    status = get_publish_job_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail="Publish job not found")
    return status


class GenerateCaptionRequest(BaseModel):
    title: str = ""
    platform: str = "youtube"
    context: str = ""


@router.post("/generate-caption")
def generate_caption(req: GenerateCaptionRequest):
    """Generate platform-specific hook, description, and 5-10 hashtags using Groq LLM."""
    from services.viral_moment_service import generate_publish_caption_with_ai
    return generate_publish_caption_with_ai(
        title=req.title,
        platform=req.platform,
        context=req.context,
    )

