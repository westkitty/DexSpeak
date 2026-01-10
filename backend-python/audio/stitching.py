"""
Audio Stitching for TTS
=======================
Combines multiple audio chunks with crossfades and normalization.
"""

import os
from pathlib import Path
from typing import List
from pydub import AudioSegment
from loguru import logger

def stitch_chunks(
    chunk_paths: List[Path], 
    output_path: Path, 
    crossfade_ms: int = 100,
    silence_ms: int = 50
) -> bool:
    """
    Stitch multiple audio files into a single output file.
    
    Args:
        chunk_paths: List of paths to audio chunks.
        output_path: Final destination.
        crossfade_ms: Overlap duration for smoother transitions.
        silence_ms: Optional silence gap between chunks.
    """
    if not chunk_paths:
        return False
        
    try:
        combined = AudioSegment.empty()
        silence = AudioSegment.silent(duration=silence_ms) if silence_ms > 0 else None
        
        for i, path in enumerate(chunk_paths):
            chunk = AudioSegment.from_file(str(path))
            
            if i == 0:
                combined = chunk
            else:
                if silence:
                    combined = combined + silence
                
                # Append with crossfade
                combined = combined.append(chunk, crossfade=crossfade_ms)
        
        # Normalize loudness (target -16.0 LUFS or similar, pydub uses relative dBFS)
        # normalize() in pydub brings peak to 0dBFS
        combined = combined.normalize()
        
        # Export
        output_path.parent.mkdir(parents=True, exist_ok=True)
        combined.export(str(output_path), format="wav")
        
        logger.info(f"Stitched {len(chunk_paths)} chunks into {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to stitch chunks: {e}")
        return False
