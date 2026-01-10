"""
Voice Management Routes
=======================
Endpoints for listing, creating, and managing voice profiles.
"""

import os
import json
import uuid
import shutil
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

router = APIRouter()


# ============================================================================
# Models
# ============================================================================

class VoiceProfile(BaseModel):
    """Voice profile metadata."""
    id: str
    name: str
    type: str  # "system", "custom", "cloud"
    provider: str  # "system", "xtts", "sopro"
    created_at: str
    sample_duration_seconds: Optional[float] = None
    quality_score: Optional[float] = None
    sample_path: Optional[str] = None  # Legacy support for single sample
    reference_clips: List[str] = Field(default_factory=list) # Multi-clip support
    preferred_clip_id: Optional[str] = None
    embedding_path: Optional[str] = None
    description: Optional[str] = None
    consent_confirmed: bool = False
    provider_params: Dict[str, Any] = Field(default_factory=dict) # Sopro/XTTS specific tweaks


class VoiceListResponse(BaseModel):
    """Response for listing voices."""
    voices: List[VoiceProfile]
    total: int


class CreateVoiceRequest(BaseModel):
    """Request to create a custom voice."""
    name: str = Field(..., min_length=1, max_length=100)
    provider: str = Field("sopro") # Default to Sopro as requested
    description: Optional[str] = None
    consent_confirmed: bool = Field(..., description="User must confirm they have rights to the voice sample")
    params: Dict[str, Any] = Field(default_factory=dict)


class VoiceQualityReport(BaseModel):
    """Audio quality analysis for a voice sample."""
    duration_seconds: float
    sample_rate: int
    is_stereo: bool
    snr_estimate_db: Optional[float] = None
    has_clipping: bool = False
    loudness_lufs: Optional[float] = None
    quality_score: float  # 0.0 - 1.0
    recommendations: List[str] = []


# ============================================================================
# Helpers
# ============================================================================

def get_voices_dir() -> Path:
    """Get the voices directory from settings."""
    # Import here to avoid circular import
    from main import settings
    return settings.get_voices_path()


def load_voice_index() -> dict:
    """Load the voice index file."""
    index_path = get_voices_dir() / "index.json"
    if index_path.exists():
        with open(index_path, "r") as f:
            return json.load(f)
    return {"voices": {}}


def save_voice_index(index: dict):
    """Save the voice index file."""
    index_path = get_voices_dir() / "index.json"
    with open(index_path, "w") as f:
        json.dump(index, f, indent=2)


def analyze_audio_quality(audio_path: Path) -> VoiceQualityReport:
    """Analyze audio file quality for voice cloning suitability."""
    import librosa
    import numpy as np
    
    recommendations = []
    
    # Load audio
    y, sr = librosa.load(audio_path, sr=None)
    duration = librosa.get_duration(y=y, sr=sr)
    
    # Check if stereo (will be mono after librosa.load by default)
    # Re-read to check channels
    import soundfile as sf
    info = sf.info(audio_path)
    is_stereo = info.channels > 1
    
    # Duration recommendations
    if duration < 6:
        recommendations.append("Sample is very short. Aim for at least 6 seconds for basic cloning.")
    elif duration < 15:
        recommendations.append("Consider using a longer sample (15-30 seconds) for better results.")
    elif duration > 180:
        recommendations.append("Sample is quite long. First 60 seconds will be used for embedding.")
    
    # Sample rate
    if sr < 16000:
        recommendations.append("Low sample rate detected. 22050Hz or higher recommended.")
    
    # SNR estimation (simple method using silent portions)
    snr_db = None
    try:
        # Find quiet portions
        rms = librosa.feature.rms(y=y)[0]
        noise_floor = np.percentile(rms, 10)
        signal_level = np.percentile(rms, 90)
        if noise_floor > 0:
            snr_db = 20 * np.log10(signal_level / noise_floor)
            if snr_db < 15:
                recommendations.append("High noise detected. Record in a quieter environment.")
    except Exception:
        pass
    
    # Clipping detection
    has_clipping = np.any(np.abs(y) > 0.99)
    if has_clipping:
        recommendations.append("Audio clipping detected. Reduce recording volume.")
    
    # Loudness estimation (simplified)
    loudness_lufs = None
    try:
        rms_mean = np.sqrt(np.mean(y**2))
        # Rough LUFS approximation
        loudness_lufs = 20 * np.log10(rms_mean + 1e-10) - 0.691
    except Exception:
        pass
    
    # Calculate overall quality score
    score = 1.0
    if duration < 6:
        score -= 0.3
    elif duration < 15:
        score -= 0.1
    if sr < 16000:
        score -= 0.2
    if snr_db and snr_db < 15:
        score -= 0.2
    if has_clipping:
        score -= 0.2
    score = max(0.0, min(1.0, score))
    
    return VoiceQualityReport(
        duration_seconds=duration,
        sample_rate=sr,
        is_stereo=is_stereo,
        snr_estimate_db=snr_db,
        has_clipping=has_clipping,
        loudness_lufs=loudness_lufs,
        quality_score=score,
        recommendations=recommendations,
    )


# ============================================================================
# Routes
# ============================================================================

@router.get("/list", response_model=VoiceListResponse)
async def list_voices():
    """List all available voices."""
    index = load_voice_index()
    voices = [VoiceProfile(**v) for v in index.get("voices", {}).values()]
    
    # Add system voices
    # TODO: Probe system for available voices
    system_voices = [
        VoiceProfile(
            id="system-samantha",
            name="Samantha",
            type="system",
            provider="system",
            created_at=datetime.utcnow().isoformat() + "Z",
            description="Default macOS voice",
            consent_confirmed=True,
        ),
        VoiceProfile(
            id="system-alex",
            name="Alex",
            type="system", 
            provider="system",
            created_at=datetime.utcnow().isoformat() + "Z",
            description="Enhanced macOS voice",
            consent_confirmed=True,
        ),
    ]
    
    all_voices = system_voices + voices
    return VoiceListResponse(voices=all_voices, total=len(all_voices))


@router.get("/{voice_id}", response_model=VoiceProfile)
async def get_voice(voice_id: str):
    """Get details for a specific voice."""
    # Check for system voice
    if voice_id.startswith("system-"):
        name = voice_id.replace("system-", "").title()
        return VoiceProfile(
            id=voice_id,
            name=name,
            type="system",
            provider="system",
            created_at=datetime.utcnow().isoformat() + "Z",
            consent_confirmed=True,
        )
    
    index = load_voice_index()
    if voice_id not in index.get("voices", {}):
        raise HTTPException(status_code=404, detail="Voice not found")
    
    return VoiceProfile(**index["voices"][voice_id])


@router.post("/clone", response_model=VoiceProfile)
async def create_custom_voice(
    background_tasks: BackgroundTasks,
    name: str = Form(...),
    description: Optional[str] = Form(None),
    provider: str = Form("sopro"),
    params_json: Optional[str] = Form(None),
    consent_confirmed: bool = Form(...),
    audio_file: UploadFile = File(...),
):
    """
    Create a custom voice from an audio sample.
    
    The audio file should be:
    - At least 6 seconds (15-30 recommended)
    - WAV, MP3, or M4A format
    - Clear speech with minimal background noise
    
    Consent confirmation is REQUIRED.
    """
    if not consent_confirmed:
        raise HTTPException(
            status_code=400,
            detail="You must confirm that you have rights to use this voice sample."
        )
    
    # Validate file type
    allowed_extensions = {".wav", ".mp3", ".m4a", ".flac", ".ogg"}
    ext = Path(audio_file.filename or "").suffix.lower()
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Generate voice ID
    voice_id = f"custom-{uuid.uuid4().hex[:12]}"
    voice_dir = get_voices_dir() / voice_id
    voice_dir.mkdir(parents=True, exist_ok=True)
    
    # Save uploaded file
    sample_path = voice_dir / f"sample{ext}"
    with open(sample_path, "wb") as f:
        content = await audio_file.read()
        f.write(content)
    
    # Analyze audio quality
    try:
        quality_report = analyze_audio_quality(sample_path)
    except Exception as e:
        # Clean up on error
        shutil.rmtree(voice_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"Failed to analyze audio: {str(e)}")
    
    # Check minimum duration
    if quality_report.duration_seconds < 3:
        shutil.rmtree(voice_dir, ignore_errors=True)
        raise HTTPException(
            status_code=400,
            detail="Audio sample is too short. Minimum 3 seconds required, 6+ recommended."
        )
    
    # Parse params
    extra_params = {}
    if params_json:
        try:
            extra_params = json.loads(params_json)
        except Exception:
            pass

    # Create voice profile
    voice = VoiceProfile(
        id=voice_id,
        name=name,
        type="custom",
        provider=provider,
        created_at=datetime.utcnow().isoformat() + "Z",
        sample_duration_seconds=quality_report.duration_seconds,
        quality_score=quality_report.quality_score,
        sample_path=str(sample_path),
        reference_clips=[str(sample_path)],
        description=description,
        consent_confirmed=consent_confirmed,
        provider_params=extra_params,
    )
    
    # Save to index
    index = load_voice_index()
    index.setdefault("voices", {})[voice_id] = voice.model_dump()
    save_voice_index(index)
    
    # TODO: Background task to extract speaker embedding
    # background_tasks.add_task(extract_speaker_embedding, voice_id)
    
    return voice


@router.delete("/{voice_id}")
async def delete_voice(voice_id: str):
    """Delete a custom voice."""
    if voice_id.startswith("system-"):
        raise HTTPException(status_code=400, detail="Cannot delete system voices")
    
    index = load_voice_index()
    if voice_id not in index.get("voices", {}):
        raise HTTPException(status_code=404, detail="Voice not found")
    
    # Remove from index
    del index["voices"][voice_id]
    save_voice_index(index)
    
    # Remove files
    voice_dir = get_voices_dir() / voice_id
    if voice_dir.exists():
        shutil.rmtree(voice_dir)
    
    return {"deleted": True, "voice_id": voice_id}


@router.post("/{voice_id}/analyze", response_model=VoiceQualityReport)
async def analyze_voice_quality(voice_id: str):
    """Re-analyze the quality of a voice's sample."""
    if voice_id.startswith("system-"):
        raise HTTPException(status_code=400, detail="Cannot analyze system voices")
    
    index = load_voice_index()
    if voice_id not in index.get("voices", {}):
        raise HTTPException(status_code=404, detail="Voice not found")
    
    voice = index["voices"][voice_id]
    sample_path = voice.get("sample_path")
    if not sample_path or not Path(sample_path).exists():
        raise HTTPException(status_code=400, detail="Voice sample not found")
    
    return analyze_audio_quality(Path(sample_path))


@router.get("/{voice_id}/sample")
async def get_voice_sample(voice_id: str):
    """Download the voice sample audio file."""
    if voice_id.startswith("system-"):
        raise HTTPException(status_code=400, detail="System voices don't have sample files")
    
    index = load_voice_index()
    if voice_id not in index.get("voices", {}):
        raise HTTPException(status_code=404, detail="Voice not found")
    
    voice = index["voices"][voice_id]
    sample_path = voice.get("sample_path")
    if not sample_path or not Path(sample_path).exists():
        raise HTTPException(status_code=404, detail="Voice sample not found")
    
    return FileResponse(sample_path)
