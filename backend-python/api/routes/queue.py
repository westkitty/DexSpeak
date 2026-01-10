"""
Queue Management Routes
=======================
Job queue endpoints for batch TTS processing.
"""

import json
from pathlib import Path
from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

router = APIRouter()


# ============================================================================
# Models
# ============================================================================

class JobStatus(BaseModel):
    """Status of a single job."""
    id: str
    status: str  # "pending", "processing", "completed", "failed", "cancelled"
    voice_id: str
    text_preview: str  # First 100 chars
    text_length: int
    chunk_count: int
    chunks_completed: int = 0
    progress_percent: float = 0.0
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    estimated_seconds_remaining: Optional[float] = None
    error: Optional[str] = None
    output_path: Optional[str] = None


class QueueStatus(BaseModel):
    """Overall queue status."""
    pending: int
    processing: int
    completed: int
    failed: int
    jobs: List[JobStatus]


class EnqueueRequest(BaseModel):
    """Request to add a job to the queue."""
    text: str = Field(..., min_length=1, max_length=100000)
    voice_id: str
    
    # Optional parameters
    speed: float = Field(1.0, ge=0.5, le=2.0)
    pitch: float = Field(0.0, ge=-12.0, le=12.0)
    output_format: str = Field("wav", pattern="^(wav|mp3|m4a)$")
    sample_rate: int = Field(24000, ge=8000, le=48000)
    normalize_loudness: bool = True
    target_loudness_lufs: float = Field(-16.0, ge=-30.0, le=-6.0)
    add_watermark: bool = True
    
    # Queue options
    priority: int = Field(0, ge=0, le=10)  # Higher = more urgent


class EnqueueResponse(BaseModel):
    """Response from enqueue request."""
    job_id: str
    position: int
    estimated_seconds: Optional[float] = None


# ============================================================================
# Routes
# ============================================================================

@router.get("/status", response_model=QueueStatus)
async def get_queue_status():
    """Get the current queue status."""
    from main import app_state
    
    if not app_state.queue_manager:
        return QueueStatus(
            pending=0,
            processing=0,
            completed=0,
            failed=0,
            jobs=[],
        )
    
    return await app_state.queue_manager.get_status()


@router.post("/enqueue", response_model=EnqueueResponse)
async def enqueue_job(request: EnqueueRequest):
    """Add a TTS job to the queue."""
    from main import app_state
    from api.routes.tts import chunk_text
    import uuid
    
    if not app_state.queue_manager:
        raise HTTPException(status_code=503, detail="Queue manager not initialized")
    
    # Validate voice exists
    from api.routes.voices import load_voice_index
    
    if not request.voice_id.startswith("system-"):
        index = load_voice_index()
        if request.voice_id not in index.get("voices", {}):
            raise HTTPException(status_code=404, detail="Voice not found")
    
    # Create job
    job_id = f"job-{uuid.uuid4().hex[:12]}"
    chunks = chunk_text(request.text, max_chars=200)
    
    job = {
        "id": job_id,
        "voice_id": request.voice_id,
        "text": request.text,
        "text_preview": request.text[:100],
        "text_length": len(request.text),
        "chunks": [{"text": c, "index": i} for i, c in enumerate(chunks)],
        "chunk_count": len(chunks),
        "chunks_completed": 0,
        "status": "pending",
        "priority": request.priority,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "params": {
            "speed": request.speed,
            "pitch": request.pitch,
            "output_format": request.output_format,
            "sample_rate": request.sample_rate,
            "normalize_loudness": request.normalize_loudness,
            "target_loudness_lufs": request.target_loudness_lufs,
            "add_watermark": request.add_watermark,
        }
    }
    
    position = await app_state.queue_manager.enqueue(job)
    
    # Estimate time (rough: 3 seconds per chunk for XTTS)
    if request.voice_id.startswith("system-"):
        estimated = len(chunks) * 0.5  # System voices are fast
    else:
        estimated = len(chunks) * 3.0  # XTTS is slower
    
    return EnqueueResponse(
        job_id=job_id,
        position=position,
        estimated_seconds=estimated,
    )


@router.get("/jobs/{job_id}", response_model=JobStatus)
async def get_job_status(job_id: str):
    """Get status of a specific job."""
    from main import app_state
    
    if not app_state.queue_manager:
        raise HTTPException(status_code=503, detail="Queue manager not initialized")
    
    job = await app_state.queue_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return JobStatus(**job)


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: str):
    """Cancel a pending or processing job."""
    from main import app_state
    
    if not app_state.queue_manager:
        raise HTTPException(status_code=503, detail="Queue manager not initialized")
    
    success = await app_state.queue_manager.cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Could not cancel job (may already be completed)")
    
    return {"cancelled": True, "job_id": job_id}


@router.post("/jobs/{job_id}/retry")
async def retry_job(job_id: str):
    """Retry a failed job."""
    from main import app_state
    
    if not app_state.queue_manager:
        raise HTTPException(status_code=503, detail="Queue manager not initialized")
    
    success = await app_state.queue_manager.retry_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Could not retry job (must be in failed state)")
    
    return {"retried": True, "job_id": job_id}


@router.get("/jobs/{job_id}/audio")
async def get_job_audio(job_id: str):
    """Download the audio output of a completed job."""
    from main import app_state, settings
    
    if not app_state.queue_manager:
        raise HTTPException(status_code=503, detail="Queue manager not initialized")
    
    job = await app_state.queue_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.get("status") != "completed":
        raise HTTPException(status_code=400, detail=f"Job not completed (status: {job.get('status')})")
    
    output_path = job.get("output_path")
    if not output_path or not Path(output_path).exists():
        raise HTTPException(status_code=404, detail="Audio file not found")
    
    return FileResponse(output_path, media_type="audio/wav")


@router.get("/jobs/{job_id}/log")
async def get_job_log(job_id: str):
    """Get the processing log for a job."""
    from main import settings
    
    log_path = settings.get_logs_path() / "jobs" / f"{job_id}.log"
    
    if not log_path.exists():
        return {"log": "", "message": "No log file found"}
    
    with open(log_path, "r") as f:
        content = f.read()
    
    # Limit to last 10KB
    if len(content) > 10240:
        content = "...(truncated)...\n" + content[-10240:]
    
    return {"log": content}


@router.delete("/clear")
async def clear_completed_jobs():
    """Clear all completed and failed jobs from the queue."""
    from main import app_state
    
    if not app_state.queue_manager:
        raise HTTPException(status_code=503, detail="Queue manager not initialized")
    
    cleared = await app_state.queue_manager.clear_finished()
    return {"cleared": cleared}
