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
    
    # Mode
    mode: str = Field("final", pattern="^(preview_stream|final)$")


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

def validate_output_wav(path: Path, min_bytes: int = 1024) -> None:
    """Raise HTTPException if the WAV output is empty or invalid."""
    if not path.exists():
        raise HTTPException(status_code=500, detail="Audio output was not created")
    size = path.stat().st_size
    if size <= 44 or size < min_bytes:
        raise HTTPException(status_code=500, detail=f"Audio output too small ({size} bytes)")
    try:
        import wave
        with wave.open(str(path), "rb") as wav_file:
            if wav_file.getnframes() == 0:
                raise HTTPException(status_code=500, detail="Audio output contains no frames")
    except wave.Error as exc:
        raise HTTPException(status_code=500, detail=f"Audio output invalid: {exc}")


def chunk_text(text: str, max_chars: int = 200) -> List[str]:
    """
    Split text into chunks suitable for TTS processing.
    
    Tries to split on sentence boundaries, then clause boundaries,
    then word boundaries as a last resort.
    """
    import re

    def adjust_for_tags(value: str, split_point: int) -> int:
        open_idx = value.rfind("[", 0, split_point)
        close_idx = value.rfind("]", 0, split_point)
        if open_idx > close_idx:
            end_idx = value.find("]", split_point)
            if end_idx != -1:
                return end_idx + 1
            return open_idx
        return split_point
    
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
        split_point = adjust_for_tags(remaining, split_point)
        if split_point <= 0:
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

@router.post("/render", response_model=TTSResponse)
async def render_tts(request: TTSRequest, background_tasks: BackgroundTasks):
    """
    Unified render endpoint.
    Routes to the appropriate provider based on the voice profile.
    Supports 'preview_stream' mode for real-time playback.
    """
    from main import app_state
    from api.routes.voices import load_voice_index
    from audio.cleaner import normalize_text
    
    # 0. Normalize text
    clean_text = normalize_text(request.text)
    
    # 1. Get voice profile
    voice = None
    if request.voice_id.startswith("system-"):
        voice = {
            "id": request.voice_id,
            "provider": "system",
            "type": "system"
        }
    else:
        index = load_voice_index()
        voice = index.get("voices", {}).get(request.voice_id)
        
    if not voice:
        raise HTTPException(status_code=404, detail="Voice not found")
        
    # 2. Determine provider
    provider_name = voice.get("provider", "xtts")
    
    render_mode = getattr(request, "mode", "final")

    # 3. Handle System provider
    if provider_name == "system":
        if render_mode == "preview_stream":
            return await synthesize_system_voice(request)
        if not app_state.queue_manager:
            raise HTTPException(status_code=503, detail="Queue manager not initialized")
        
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        chunks = [TTSChunk(text=clean_text, index=0)]
        job = TTSJob(
            id=job_id,
            voice_id=request.voice_id,
            text=clean_text,
            chunks=chunks,
            status="queued",
            created_at=datetime.utcnow().isoformat() + "Z",
            params=request.model_dump()
        )
        job_payload = job.model_dump()
        job_payload["chunk_count"] = len(chunks)
        job_payload["chunks_completed"] = 0
        await app_state.queue_manager.enqueue(job_payload)
        
        return TTSResponse(
            job_id=job_id,
            status="queued",
        )
        
    # 4. Handle Sopro/XTTS via ProviderRegistry
    if not app_state.provider_registry:
        raise HTTPException(status_code=500, detail="Provider registry not initialized")
        
    provider = app_state.provider_registry.get_provider(provider_name)
    if not provider:
        # Fallback to XTTS if Sopro fails health check (as per selection rules)
        provider = app_state.provider_registry.get_provider("xtts")
        
    # 5. Handle Streaming Preview
    if render_mode == "preview_stream":
        if not (await provider.list_capabilities()).get("streaming"):
            raise HTTPException(status_code=400, detail=f"Provider {provider_name} does not support streaming")
            
        return StreamingResponse(
            provider.stream(clean_text, voice, request.model_dump()),
            media_type="audio/wav"
        )
    
    # 6. Queue Final Render
    job_id = f"job-{uuid.uuid4().hex[:12]}"
    
    # Use chunking if it's Sopro (Phase D)
    chunks = []
    if provider_name == "sopro":
        # Import chunking logic (Phase D)
        from audio.chunking import chunk_text
        text_chunks = chunk_text(clean_text, max_chars=200)
        chunks = [TTSChunk(text=c, index=i) for i, c in enumerate(text_chunks)]
    else:
        chunks = [TTSChunk(text=clean_text, index=0)]
        
    job = TTSJob(
        id=job_id,
        voice_id=request.voice_id,
        text=clean_text,
        chunks=chunks,
        status="queued",
        created_at=datetime.utcnow().isoformat() + "Z",
        params=request.model_dump()
    )
    
    if not app_state.queue_manager:
        raise HTTPException(status_code=503, detail="Queue manager not initialized")
    job_payload = job.model_dump()
    job_payload["chunk_count"] = len(chunks)
    job_payload["chunks_completed"] = 0
    await app_state.queue_manager.enqueue(job_payload)
        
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
    import numpy as np
    import soundfile as sf
    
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
        if os.getenv("DEXSPEAK_TEST_MODE") == "1":
            output_dir.mkdir(parents=True, exist_ok=True)
            duration = 0.3
            sr = request.sample_rate
            t = np.linspace(0, duration, int(sr * duration), endpoint=False)
            tone = 0.1 * np.sin(2 * np.pi * 440.0 * t)
            sf.write(str(wav_path), tone, sr)
            validate_output_wav(wav_path)
            return TTSResponse(
                job_id=job_id,
                status="completed",
                audio_url=f"/tts/audio/{job_id}",
            )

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
        
        validate_output_wav(wav_path)
        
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
