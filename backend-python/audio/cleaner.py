"""
Audio Processing Utilities
==========================
Cleaning, normalization, and post-processing for TTS audio.
"""

import numpy as np
import librosa
import soundfile as sf
from pathlib import Path
from typing import Optional, Tuple
from loguru import logger


def trim_silence(
    audio: np.ndarray,
    sr: int,
    top_db: int = 20,
    frame_length: int = 2048,
    hop_length: int = 512,
) -> np.ndarray:
    """
    Trim leading and trailing silence from audio.
    
    Args:
        audio: Audio samples
        sr: Sample rate
        top_db: Threshold below reference to consider as silence
        frame_length: Frame length for analysis
        hop_length: Hop length for analysis
        
    Returns:
        Trimmed audio
    """
    trimmed, _ = librosa.effects.trim(
        audio,
        top_db=top_db,
        frame_length=frame_length,
        hop_length=hop_length,
    )
    return trimmed


def normalize_loudness(
    audio: np.ndarray,
    sr: int,
    target_lufs: float = -16.0,
) -> np.ndarray:
    """
    Normalize audio to target loudness (LUFS).
    
    Uses a simplified RMS-based normalization as a LUFS approximation.
    For broadcast-quality loudness normalization, use a proper LUFS meter.
    
    Args:
        audio: Audio samples
        sr: Sample rate
        target_lufs: Target loudness in LUFS (default -16)
        
    Returns:
        Normalized audio
    """
    # Calculate current RMS (simplified LUFS approximation)
    rms = np.sqrt(np.mean(audio ** 2))
    if rms < 1e-10:
        return audio
    
    # Convert RMS to approximate LUFS
    current_lufs = 20 * np.log10(rms + 1e-10) - 0.691
    
    # Calculate gain
    gain_db = target_lufs - current_lufs
    gain = 10 ** (gain_db / 20)
    
    # Apply gain with soft limiting
    normalized = audio * gain
    
    # Soft clip to prevent harsh clipping
    normalized = np.tanh(normalized * 0.9) / 0.9
    
    return normalized


def apply_noise_gate(
    audio: np.ndarray,
    sr: int,
    threshold_db: float = -40.0,
    attack_ms: float = 10.0,
    release_ms: float = 100.0,
) -> np.ndarray:
    """
    Apply a simple noise gate to reduce background noise.
    
    Args:
        audio: Audio samples
        sr: Sample rate
        threshold_db: Gate threshold in dB
        attack_ms: Attack time in milliseconds
        release_ms: Release time in milliseconds
        
    Returns:
        Gated audio
    """
    # Convert threshold to linear
    threshold = 10 ** (threshold_db / 20)
    
    # Frame-based envelope calculation
    frame_length = int(sr * 0.02)  # 20ms frames
    hop_length = frame_length // 4
    
    # Calculate RMS envelope
    rms = librosa.feature.rms(
        y=audio,
        frame_length=frame_length,
        hop_length=hop_length,
    )[0]
    
    # Create gate signal
    gate = (rms > threshold).astype(float)
    
    # Smooth gate with attack/release
    attack_samples = int(sr * attack_ms / 1000)
    release_samples = int(sr * release_ms / 1000)
    
    # Simple smoothing (not perfect attack/release, but functional)
    from scipy.ndimage import uniform_filter1d
    gate = uniform_filter1d(gate, size=max(1, len(gate) // 50))
    
    # Interpolate gate to audio length
    gate_indices = np.linspace(0, len(gate) - 1, len(audio))
    gate_full = np.interp(gate_indices, np.arange(len(gate)), gate)
    
    return audio * gate_full


def detect_clipping(audio: np.ndarray, threshold: float = 0.99) -> bool:
    """Check if audio has clipping."""
    return np.any(np.abs(audio) > threshold)


def estimate_snr(audio: np.ndarray, sr: int) -> Optional[float]:
    """
    Estimate signal-to-noise ratio (SNR) in dB.
    
    Uses the ratio of high activity RMS to low activity RMS as an estimate.
    
    Args:
        audio: Audio samples
        sr: Sample rate
        
    Returns:
        Estimated SNR in dB, or None if calculation fails
    """
    try:
        # Calculate frame-based RMS
        rms = librosa.feature.rms(
            y=audio,
            frame_length=2048,
            hop_length=512,
        )[0]
        
        if len(rms) < 10:
            return None
        
        # Use percentiles to estimate signal vs noise
        noise_level = np.percentile(rms, 10)
        signal_level = np.percentile(rms, 90)
        
        if noise_level < 1e-10:
            return 60.0  # Very clean signal
        
        snr = 20 * np.log10(signal_level / noise_level)
        return float(snr)
        
    except Exception:
        return None


def calculate_quality_score(audio_path: Path) -> dict:
    """
    Calculate audio quality metrics for a voice sample.
    
    Returns a dict with:
    - duration_seconds
    - sample_rate
    - snr_estimate_db
    - has_clipping
    - quality_score (0.0 - 1.0)
    - recommendations
    """
    recommendations = []
    score = 1.0
    
    try:
        # Load audio
        audio, sr = librosa.load(audio_path, sr=None)
        duration = librosa.get_duration(y=audio, sr=sr)
        
        # Check duration
        if duration < 6:
            recommendations.append("Sample is very short. Aim for at least 6 seconds.")
            score -= 0.3
        elif duration < 15:
            recommendations.append("Consider a longer sample (15-30 seconds) for better results.")
            score -= 0.1
        
        # Check sample rate
        if sr < 16000:
            recommendations.append("Low sample rate. 22050Hz+ recommended.")
            score -= 0.2
        
        # Check SNR
        snr = estimate_snr(audio, sr)
        if snr and snr < 15:
            recommendations.append("High noise detected. Record in a quieter environment.")
            score -= 0.2
        
        # Check clipping
        has_clipping = detect_clipping(audio)
        if has_clipping:
            recommendations.append("Audio clipping detected. Reduce recording volume.")
            score -= 0.2
        
        return {
            "duration_seconds": duration,
            "sample_rate": sr,
            "snr_estimate_db": snr,
            "has_clipping": has_clipping,
            "quality_score": max(0.0, min(1.0, score)),
            "recommendations": recommendations,
        }
        
    except Exception as e:
        return {
            "duration_seconds": 0,
            "sample_rate": 0,
            "snr_estimate_db": None,
            "has_clipping": False,
            "quality_score": 0.0,
            "recommendations": [f"Failed to analyze audio: {str(e)}"],
        }


def clean_audio(
    input_path: Path,
    output_path: Path,
    trim: bool = True,
    normalize: bool = True,
    target_lufs: float = -16.0,
    noise_gate: bool = False,
    noise_gate_threshold_db: float = -40.0,
) -> Path:
    """
    Clean and process audio file.
    
    Args:
        input_path: Input audio file
        output_path: Output audio file
        trim: Trim leading/trailing silence
        normalize: Normalize loudness
        target_lufs: Target loudness level
        noise_gate: Apply noise gate
        noise_gate_threshold_db: Noise gate threshold
        
    Returns:
        Output path
    """
    # Load audio
    audio, sr = librosa.load(input_path, sr=None)
    
    # Process
    if trim:
        audio = trim_silence(audio, sr)
    
    if noise_gate:
        audio = apply_noise_gate(audio, sr, noise_gate_threshold_db)
    
    if normalize:
        audio = normalize_loudness(audio, sr, target_lufs)
    
    # Save
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), audio, sr)
    
    logger.info(f"Cleaned audio saved to {output_path}")
    return output_path


def convert_format(
    input_path: Path,
    output_path: Path,
    format: str = "wav",
    sample_rate: int = 24000,
    bit_depth: int = 16,
) -> Path:
    """
    Convert audio to different format.
    
    Args:
        input_path: Input audio file
        output_path: Output audio file
        format: Output format (wav, mp3, m4a)
        sample_rate: Output sample rate
        bit_depth: Bit depth for PCM formats
        
    Returns:
        Output path
    """
    import subprocess
    
    # Use ffmpeg for conversion
    cmd = [
        "ffmpeg", "-y",
        "-i", str(input_path),
        "-ar", str(sample_rate),
    ]
    
    if format == "wav":
        cmd.extend(["-acodec", f"pcm_s{bit_depth}le"])
    elif format == "mp3":
        cmd.extend(["-acodec", "libmp3lame", "-q:a", "0"])
    elif format == "m4a":
        cmd.extend(["-acodec", "aac", "-b:a", "192k"])
    
    cmd.append(str(output_path))
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg conversion failed: {result.stderr}")
    
    return output_path


def normalize_text(text: str) -> str:
    """
    Clean and normalize text for TTS.
    - Expand symbols ($, %)
    - Fix common abbreviations
    - Handle extra whitespace
    """
    import re
    
    # 1. Basics
    text = text.strip()
    text = re.sub(r'\s+', ' ', text)
    
    # 2. Symbols (Simple expansion)
    text = re.sub(r'\$', ' dollars ', text)
    text = re.sub(r'%', ' percent ', text)
    text = re.sub(r'&', ' and ', text)
    
    # 3. Handle ellipses and multiple punctuation
    text = re.sub(r'\.\.\.+', '...', text)
    
    # 4. Clean up any double spaces from expansions
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text
