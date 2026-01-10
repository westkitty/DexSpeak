"""
Audio Validation for Voice Cloning
==================================
Check audio samples for quality and compatibility.
"""

import numpy as np
from pathlib import Path
from typing import Dict, Any, Tuple
from pydub import AudioSegment
from loguru import logger

def validate_audio_sample(
    file_path: Path, 
    min_duration: float = 5.0,
    max_duration: float = 60.0
) -> Dict[str, Any]:
    """
    Perform deep validation of an audio sample.
    
    Returns:
        Dict with "valid" (bool), "reason" (str), and "metrics" (dict).
    """
    if not file_path.exists():
        return {"valid": False, "reason": "File does not exist", "metrics": {}}
        
    try:
        audio = AudioSegment.from_file(str(file_path))
        duration = len(audio) / 1000.0 # ms to s
        
        # 1. Duration check
        if duration < min_duration:
            return {
                "valid": False, 
                "reason": f"Sample too short ({duration:.1f}s), minimum is {min_duration}s",
                "metrics": {"duration": duration}
            }
        
        if duration > max_duration:
            return {
                "valid": False, 
                "reason": f"Sample too long ({duration:.1f}s), maximum is {max_duration}s",
                "metrics": {"duration": duration}
            }
            
        # 2. RMS Energy check (Loudness)
        # dBFS is relative to full scale
        rms_db = audio.dBFS
        if rms_db < -50:
            return {
                "valid": False,
                "reason": "Audio is too quiet or silent",
                "metrics": {"duration": duration, "rms_db": rms_db}
            }
            
        # 3. Peak check (Clipping)
        peak_db = audio.max_dBFS
        clipping = peak_db >= -0.1
        
        # 4. Signal-to-noise estimation (Very basic: compare RMS of middle vs ends)
        # This is a placeholder for more advanced VAD logic
        
        return {
            "valid": True,
            "reason": None,
            "metrics": {
                "duration": duration,
                "rms_db": rms_db,
                "peak_db": peak_db,
                "clipping": clipping,
                "channels": audio.channels,
                "sample_rate": audio.frame_rate
            }
        }
        
    except Exception as e:
        logger.error(f"Validation error: {e}")
        return {"valid": False, "reason": f"Failed to process audio: {str(e)}", "metrics": {}}

def normalize_audio(file_path: Path, target_db: float = -20.0) -> bool:
    """Normalize audio level to a target dBFS."""
    try:
        audio = AudioSegment.from_file(str(file_path))
        change_in_db = target_db - audio.dBFS
        normalized = audio.apply_gain(change_in_db)
        normalized.export(str(file_path), format="wav")
        return True
    except Exception as e:
        logger.error(f"Normalization failed: {e}")
        return False
