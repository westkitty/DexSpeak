"""
TTS Synthesis Routes
====================
Text-to-speech generation endpoints.
"""

import os
import uuid
import asyncio
from pathlib import Path
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

router = APIRouter()


# ============================================================================
# Models
# ============================================================================

class TTSRequest(BaseModel):
    """Request to synthesize speech."""
    text: str = Field(..., min_length=1, max_length=10000)
    voice_id: str
    
    # Optional parameters
    speed: float = Field(1.0, ge=0.5, le=2.0)
    pitch: float = Field(0.0, ge=-12.0, le=12.0)  # semitones
    
    # Output settings
    output_format: str = Field("wav", pattern="^(wav|mp3|m4a)$")
    sample_rate: int = Field(24000, ge=8000, le=48000)
    
    # Processing
    normalize_loudness: bool = True
    target_loudness_lufs: float = Field(-16.0, ge=-30.0, le=-6.0)
    add_watermark: bool = True


class TTSResponse(BaseModel):
    """Response from TTS synthesis."""
    job_id: str
    status: str  # "queued", "processing", "completed", "failed"
    audio_url: Optional[str] = None
    duration_seconds: Optional[float] = None
    error: Optional[str] = None


class TTSChunk(BaseModel):
    """A chunk of text to synthesize."""
    text: str
    index: int
    audio_path: Optional[str] = None


class TTSJob(BaseModel):
    """A TTS synthesis job."""
    id: str
    voice_id: str
    text: str
    chunks: List[TTSChunk]
    status: str
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    output_path: Optional[str] = None
    error: Optional[str] = None
    params: dict


# ============================================================================
# Helpers
# ============================================================================

def get_cache_dir() -> Path:
    """Get the cache directory."""
    from main import settings
    return settings.get_cache_path()


def chunk_text(text: str, max_chars: int = 200) -> List[str]:
    """
    Split text into chunks suitable for TTS processing.
    
    Tries to split on sentence boundaries, then clause boundaries,
    then word boundaries as a last resort.
    """
    import re
    
    if len(text) <= max_chars:
        return [text.strip()]
    
    chunks = []
    remaining = text.strip()
    
    # Sentence-ending patterns
    sentence_pattern = re.compile(r'([.!?]+)\s+')
    # Clause patterns (comma, semicolon, colon, em-dash)
    clause_pattern = re.compile(r'([,;:—])\s+')
    
    while remaining:
        if len(remaining) <= max_chars:
            chunks.append(remaining)
            break
        
        chunk = remaining[:max_chars]
        
        # Try to find a sentence boundary
        sentence_match = None
        for match in sentence_pattern.finditer(chunk):
            sentence_match = match
        
        if sentence_match and sentence_match.end() > max_chars * 0.4:
            # Use sentence boundary
            split_point = sentence_match.end()
        else:
            # Try clause boundary
            clause_match = None
            for match in clause_pattern.finditer(chunk):
                clause_match = match
            
            if clause_match and clause_match.end() > max_chars * 0.5:
                split_point = clause_match.end()
            else:
                # Fall back to word boundary
                last_space = chunk.rfind(' ')
                if last_space > max_chars * 0.5:
                    split_point = last_space + 1
                else:
                    # Hard split (shouldn't happen often with reasonable text)
                    split_point = max_chars
        
        chunks.append(remaining[:split_point].strip())
        remaining = remaining[split_point:].strip()
    
    return chunks


def parse_inline_tags(text: str) -> List[dict]:
    """
    Parse inline SSML-like tags from text.
    
    Supported tags:
    - [pause=500] - pause in milliseconds
    - [rate=1.2] - speech rate multiplier
    - [pitch=+2] - pitch adjustment in semitones
    
    Returns segments with text and optional parameters.
    """
    import re
    
    segments = []
    tag_pattern = re.compile(r'\[(pause|rate|pitch)=([+-]?\d+\.?\d*)\]')
    
    pos = 0
    current_params = {}
    
    for match in tag_pattern.finditer(text):
        # Add text before this tag
        if match.start() > pos:
            text_segment = text[pos:match.start()].strip()
            if text_segment:
                segments.append({
                    "text": text_segment,
                    **current_params,
                })
        
        # Process tag
        tag_name = match.group(1)
        tag_value = match.group(2)
        
        if tag_name == "pause":
            # Add a pause segment
            segments.append({
                "pause_ms": int(float(tag_value)),
            })
        else:
            # Update current parameters
            current_params[tag_name] = float(tag_value)
        
        pos = match.end()
    
    # Add remaining text
    if pos < len(text):
        text_segment = text[pos:].strip()
        if text_segment:
            segments.append({
                "text": text_segment,
                **current_params,
            })
    
    return segments if segments else [{"text": text}]


# ============================================================================
# Routes
# ============================================================================

@router.post("/synthesize", response_model=TTSResponse)
async def synthesize_speech(request: TTSRequest, background_tasks: BackgroundTasks):
    """
    Synthesize speech from text.
    
    For short text (< 500 chars), returns audio directly.
    For longer text, queues the job and returns a job ID.
    """
    from main import app_state
    
    # Validate voice exists
    from api.routes.voices import load_voice_index
    
    if not request.voice_id.startswith("system-"):
        index = load_voice_index()
        if request.voice_id not in index.get("voices", {}):
            raise HTTPException(status_code=404, detail="Voice not found")
    
    # Generate job ID
    job_id = f"tts-{uuid.uuid4().hex[:12]}"
    
    # Chunk the text
    chunks = chunk_text(request.text, max_chars=200)
    
    # Create job
    job = TTSJob(
        id=job_id,
        voice_id=request.voice_id,
        text=request.text,
        chunks=[TTSChunk(text=c, index=i) for i, c in enumerate(chunks)],
        status="queued",
        created_at=datetime.now().isoformat(),
        params={
            "speed": request.speed,
            "pitch": request.pitch,
            "output_format": request.output_format,
            "sample_rate": request.sample_rate,
            "normalize_loudness": request.normalize_loudness,
            "target_loudness_lufs": request.target_loudness_lufs,
            "add_watermark": request.add_watermark,
        }
    )
    
    # Queue the job
    if app_state.queue_manager:
        await app_state.queue_manager.enqueue(job.model_dump())
    
    return TTSResponse(
        job_id=job_id,
        status="queued",
    )


@router.post("/system", response_model=TTSResponse)
async def synthesize_system_voice(request: TTSRequest):
    """
    Synthesize speech using macOS system voice.
    
    This uses the 'say' command as a backend, which is simple but reliable.
    For production, the Swift app handles system voices directly.
    """
    import subprocess
    import tempfile
    
    if not request.voice_id.startswith("system-"):
        raise HTTPException(
            status_code=400,
            detail="This endpoint is for system voices only. Use /synthesize for custom voices."
        )
    
    voice_name = request.voice_id.replace("system-", "").title()
    
    # Generate output path
    job_id = f"sys-{uuid.uuid4().hex[:8]}"
    output_dir = get_cache_dir() / "system_tts"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    aiff_path = output_dir / f"{job_id}.aiff"
    wav_path = output_dir / f"{job_id}.wav"
    
    try:
        # Generate speech using 'say'
        rate_wpm = int(180 * request.speed)  # Base rate is ~180 WPM
        
        result = subprocess.run(
            [
                "say",
                "-v", voice_name,
                "-r", str(rate_wpm),
                "-o", str(aiff_path),
                request.text,
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        
        if result.returncode != 0:
            raise HTTPException(
                status_code=500,
                detail=f"System voice synthesis failed: {result.stderr}"
            )
        
        # Convert to WAV using ffmpeg (or afconvert)
        result = subprocess.run(
            ["afconvert", "-f", "WAVE", "-d", "LEI16", str(aiff_path), str(wav_path)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        
        if result.returncode != 0:
            # Try ffmpeg as fallback
            result = subprocess.run(
                ["ffmpeg", "-y", "-i", str(aiff_path), str(wav_path)],
                capture_output=True,
                text=True,
                timeout=30,
            )
        
        # Clean up AIFF
        aiff_path.unlink(missing_ok=True)
        
        if not wav_path.exists():
            raise HTTPException(status_code=500, detail="Audio conversion failed")
        
        return TTSResponse(
            job_id=job_id,
            status="completed",
            audio_url=f"/tts/audio/{job_id}",
        )
        
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Synthesis timed out")
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=f"Required tool not found: {e}")


@router.get("/audio/{job_id}")
async def get_audio(job_id: str):
    """Download generated audio file."""
    # Check cache directories
    cache_dir = get_cache_dir()
    
    # Check system TTS cache
    system_path = cache_dir / "system_tts" / f"{job_id}.wav"
    if system_path.exists():
        return FileResponse(system_path, media_type="audio/wav")
    
    # Check job output
    job_path = cache_dir / "jobs" / job_id / "output.wav"
    if job_path.exists():
        return FileResponse(job_path, media_type="audio/wav")
    
    raise HTTPException(status_code=404, detail="Audio not found")


@router.get("/preview")
async def preview_text(text: str, voice_id: str):
    """
    Quick preview of short text (< 100 chars).
    Returns audio stream directly for immediate playback.
    """
    if len(text) > 100:
        raise HTTPException(
            status_code=400,
            detail="Text too long for preview. Use /synthesize for longer text."
        )
    
    # For system voices, use quick synthesis
    if voice_id.startswith("system-"):
        request = TTSRequest(
            text=text,
            voice_id=voice_id,
            output_format="wav",
        )
        response = await synthesize_system_voice(request)
        
        if response.status == "completed" and response.audio_url:
            job_id = response.job_id
            audio_path = get_cache_dir() / "system_tts" / f"{job_id}.wav"
            if audio_path.exists():
                return FileResponse(audio_path, media_type="audio/wav")
    
    raise HTTPException(status_code=501, detail="Preview not yet implemented for this voice type")
