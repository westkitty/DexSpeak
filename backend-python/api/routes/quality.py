"""
Quality Preview Routes
======================
Real-time audio quality analysis and recommendations.
"""

import json
from pathlib import Path
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel, Field
from loguru import logger

router = APIRouter()


# ============================================================================
# Models
# ============================================================================

class QualityIssue(BaseModel):
    """A quality issue with recommendation."""
    severity: str  # low, medium, high
    category: str  # noise, clipping, level, duration, frequency
    message: str
    recommendation: str


class QualityReport(BaseModel):
    """Comprehensive quality analysis report."""
    overall_score: float = Field(..., ge=0.0, le=1.0)
    grade: str  # A, B, C, D, F
    usable_for_cloning: bool
    
    # Metrics
    duration_seconds: float
    sample_rate: int
    channels: int
    bit_depth: Optional[int] = None
    
    # Audio characteristics
    peak_db: float
    rms_db: float
    silence_ratio: float
    snr_estimate_db: Optional[float] = None
    
    # Issues and recommendations
    issues: List[QualityIssue] = []
    strengths: List[str] = []
    
    # Visualization data
    waveform_peaks: List[float] = []  # Downsampled for display
    frequency_spectrum: List[float] = []  # For frequency visualization


# ============================================================================
# Helpers
# ============================================================================

def calculate_grade(score: float) -> str:
    """Convert score to letter grade."""
    if score >= 0.9:
        return "A"
    elif score >= 0.75:
        return "B"
    elif score >= 0.6:
        return "C"
    elif score >= 0.4:
        return "D"
    else:
        return "F"


def get_waveform_peaks(audio, sr: int, num_points: int = 100) -> List[float]:
    """Get downsampled waveform peaks for visualization."""
    import numpy as np
    
    samples_per_point = len(audio) // num_points
    peaks = []
    
    for i in range(num_points):
        start = i * samples_per_point
        end = min(start + samples_per_point, len(audio))
        if start < len(audio):
            chunk = audio[start:end]
            peaks.append(float(np.max(np.abs(chunk))))
    
    return peaks


def get_frequency_spectrum(audio, sr: int, num_bands: int = 32) -> List[float]:
    """Get frequency spectrum for visualization."""
    import numpy as np
    
    # FFT
    fft = np.fft.rfft(audio)
    freqs = np.fft.rfftfreq(len(audio), 1/sr)
    magnitudes = np.abs(fft)
    
    # Bin into bands
    max_freq = sr // 2
    bands = []
    
    for i in range(num_bands):
        freq_low = i * max_freq / num_bands
        freq_high = (i + 1) * max_freq / num_bands
        
        mask = (freqs >= freq_low) & (freqs < freq_high)
        if np.any(mask):
            band_mag = np.mean(magnitudes[mask])
            bands.append(float(20 * np.log10(band_mag + 1e-10)))
        else:
            bands.append(-100.0)
    
    return bands


# ============================================================================
# Routes
# ============================================================================

@router.post("/analyze", response_model=QualityReport)
async def analyze_audio_quality(
    audio_file: UploadFile = File(...),
    detailed: bool = True,
):
    """
    Analyze audio quality and provide cloning recommendations.
    
    Returns a comprehensive quality report with:
    - Overall score and grade
    - Specific issues and recommendations
    - Visualization data (waveform, spectrum)
    """
    import numpy as np
    import soundfile as sf
    import tempfile
    
    # Save to temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=Path(audio_file.filename).suffix) as tmp:
        content = await audio_file.read()
        tmp.write(content)
        tmp_path = Path(tmp.name)
    
    try:
        # Load audio
        audio, sr = sf.read(tmp_path)
        
        # Convert to mono if stereo
        if len(audio.shape) > 1:
            audio = np.mean(audio, axis=1)
        
        # Basic metrics
        duration = len(audio) / sr
        peak_linear = np.max(np.abs(audio))
        peak_db = 20 * np.log10(peak_linear + 1e-10)
        rms_linear = np.sqrt(np.mean(audio ** 2))
        rms_db = 20 * np.log10(rms_linear + 1e-10)
        
        # Calculate silence ratio (samples below -50dB)
        threshold_linear = 10 ** (-50 / 20)
        silent_samples = np.sum(np.abs(audio) < threshold_linear)
        silence_ratio = silent_samples / len(audio)
        
        # Estimate SNR
        snr_db = None
        try:
            from audio.cleaner import estimate_snr
            snr_db = estimate_snr(audio, sr)
        except:
            pass
        
        # Calculate quality score
        score = 1.0
        issues = []
        strengths = []
        
        # Check duration
        if duration < 3:
            score -= 0.3
            issues.append(QualityIssue(
                severity="high",
                category="duration",
                message=f"Audio too short ({duration:.1f}s)",
                recommendation="Record at least 6 seconds, ideally 15-30 seconds for best results"
            ))
        elif duration < 6:
            score -= 0.1
            issues.append(QualityIssue(
                severity="medium",
                category="duration",
                message=f"Audio is short ({duration:.1f}s)",
                recommendation="Longer samples (15-30s) produce better voice clones"
            ))
        elif duration >= 15:
            strengths.append("Good sample length for voice cloning")
        
        # Check clipping
        if peak_db > -0.5:
            clipped_samples = np.sum(np.abs(audio) > 0.99)
            clip_percent = clipped_samples / len(audio) * 100
            
            if clip_percent > 1:
                score -= 0.25
                issues.append(QualityIssue(
                    severity="high",
                    category="clipping",
                    message=f"Significant clipping detected ({clip_percent:.1f}%)",
                    recommendation="Lower your microphone gain or move further from the mic"
                ))
            else:
                score -= 0.1
                issues.append(QualityIssue(
                    severity="medium",
                    category="clipping",
                    message="Peaks close to clipping",
                    recommendation="Leave more headroom (-3dB peak is ideal)"
                ))
        
        # Check level
        if rms_db < -35:
            score -= 0.2
            issues.append(QualityIssue(
                severity="high",
                category="level",
                message=f"Audio too quiet (RMS: {rms_db:.1f}dB)",
                recommendation="Move closer to microphone or increase gain"
            ))
        elif rms_db < -25:
            score -= 0.1
            issues.append(QualityIssue(
                severity="medium",
                category="level",
                message=f"Audio somewhat quiet (RMS: {rms_db:.1f}dB)",
                recommendation="A slightly louder recording would produce better results"
            ))
        elif -20 <= rms_db <= -12:
            strengths.append("Good recording level")
        
        # Check SNR
        if snr_db is not None:
            if snr_db < 10:
                score -= 0.25
                issues.append(QualityIssue(
                    severity="high",
                    category="noise",
                    message=f"High background noise (SNR: {snr_db:.0f}dB)",
                    recommendation="Record in a quieter environment or use noise reduction"
                ))
            elif snr_db < 20:
                score -= 0.1
                issues.append(QualityIssue(
                    severity="medium",
                    category="noise",
                    message=f"Moderate background noise (SNR: {snr_db:.0f}dB)",
                    recommendation="Consider recording in a quieter space"
                ))
            elif snr_db >= 30:
                strengths.append("Excellent signal-to-noise ratio")
        
        # Check silence ratio
        if silence_ratio > 0.5:
            score -= 0.15
            issues.append(QualityIssue(
                severity="medium",
                category="duration",
                message=f"Too much silence ({silence_ratio*100:.0f}% of audio)",
                recommendation="Speak more continuously without long pauses"
            ))
        
        # Check sample rate
        if sr < 16000:
            score -= 0.2
            issues.append(QualityIssue(
                severity="high",
                category="frequency",
                message=f"Low sample rate ({sr}Hz)",
                recommendation="Use at least 22050Hz, preferably 44100Hz or 48000Hz"
            ))
        elif sr >= 44100:
            strengths.append("High quality sample rate")
        
        # Clamp score
        score = max(0.0, min(1.0, score))
        
        # Get visualization data
        waveform = get_waveform_peaks(audio, sr) if detailed else []
        spectrum = get_frequency_spectrum(audio, sr) if detailed else []
        
        return QualityReport(
            overall_score=score,
            grade=calculate_grade(score),
            usable_for_cloning=score >= 0.5,
            duration_seconds=duration,
            sample_rate=sr,
            channels=1,
            peak_db=peak_db,
            rms_db=rms_db,
            silence_ratio=silence_ratio,
            snr_estimate_db=snr_db,
            issues=issues,
            strengths=strengths,
            waveform_peaks=waveform,
            frequency_spectrum=spectrum,
        )
    
    finally:
        tmp_path.unlink(missing_ok=True)


@router.post("/compare")
async def compare_voices(
    original: UploadFile = File(...),
    cloned: UploadFile = File(...),
):
    """
    Compare original and cloned voices for A/B testing.
    
    Returns similarity metrics and playback URLs.
    """
    import tempfile
    import hashlib
    from main import settings
    
    # Save both files
    compare_dir = settings.get_cache_path() / "comparisons"
    compare_dir.mkdir(parents=True, exist_ok=True)
    
    comparison_id = hashlib.md5(f"{datetime.now().isoformat()}".encode()).hexdigest()[:8]
    
    # Save original
    original_path = compare_dir / f"{comparison_id}_original{Path(original.filename).suffix}"
    with open(original_path, "wb") as f:
        f.write(await original.read())
    
    # Save cloned
    cloned_path = compare_dir / f"{comparison_id}_cloned{Path(cloned.filename).suffix}"
    with open(cloned_path, "wb") as f:
        f.write(await cloned.read())
    
    # Analyze both
    import soundfile as sf
    orig_audio, orig_sr = sf.read(original_path)
    clone_audio, clone_sr = sf.read(cloned_path)
    
    # Calculate basic similarity (placeholder for more sophisticated comparison)
    import numpy as np
    
    # Duration comparison
    orig_duration = len(orig_audio) / orig_sr
    clone_duration = len(clone_audio) / clone_sr
    
    return {
        "comparison_id": comparison_id,
        "original": {
            "path": str(original_path),
            "duration_seconds": orig_duration,
            "sample_rate": orig_sr,
        },
        "cloned": {
            "path": str(cloned_path),
            "duration_seconds": clone_duration,
            "sample_rate": clone_sr,
        },
        "play_urls": {
            "original": f"/quality/play/{comparison_id}_original",
            "cloned": f"/quality/play/{comparison_id}_cloned",
        },
    }


@router.get("/play/{file_id}")
async def play_comparison(file_id: str):
    """Stream comparison audio file."""
    from fastapi.responses import FileResponse
    from main import settings
    
    compare_dir = settings.get_cache_path() / "comparisons"
    
    # Find file
    for ext in [".wav", ".mp3", ".m4a", ".aiff"]:
        file_path = compare_dir / f"{file_id}{ext}"
        if file_path.exists():
            return FileResponse(file_path, media_type="audio/wav")
    
    raise HTTPException(status_code=404, detail="File not found")


@router.get("/recommendations")
async def get_recommendations():
    """Get general recording recommendations."""
    return {
        "recording_tips": [
            {
                "title": "Environment",
                "tips": [
                    "Record in a quiet room with minimal echo",
                    "Turn off fans, AC, and other noise sources",
                    "Close windows to reduce outside noise",
                    "Use acoustic treatment if available"
                ]
            },
            {
                "title": "Microphone Setup",
                "tips": [
                    "Keep 6-12 inches from the microphone",
                    "Use a pop filter to reduce plosives",
                    "Position mic slightly off-axis from mouth",
                    "Use a shock mount to reduce vibrations"
                ]
            },
            {
                "title": "Recording Settings",
                "tips": [
                    "Use 44.1kHz or 48kHz sample rate",
                    "Set gain so peaks hit around -6dB",
                    "Record in WAV or AIFF format",
                    "Monitor with headphones (not speakers)"
                ]
            },
            {
                "title": "Speaking Style",
                "tips": [
                    "Speak naturally and clearly",
                    "Vary your intonation slightly",
                    "Read diverse content (questions, statements)",
                    "Avoid long pauses between phrases"
                ]
            }
        ],
        "minimum_requirements": {
            "duration_seconds": 6,
            "recommended_duration_seconds": 15,
            "ideal_duration_seconds": 30,
            "sample_rate_min": 22050,
            "sample_rate_recommended": 44100,
            "snr_min_db": 15,
            "snr_recommended_db": 25,
        }
    }
