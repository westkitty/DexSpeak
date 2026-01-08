"""
Batch Export Routes
===================
Export entire projects as single audio files with chapter markers.
"""

import os
import json
import uuid
import asyncio
from pathlib import Path
from typing import Optional, List
from datetime import datetime
from enum import Enum

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from loguru import logger

router = APIRouter()


# ============================================================================
# Models
# ============================================================================

class ExportFormat(str, Enum):
    WAV = "wav"
    MP3 = "mp3"
    M4A = "m4a"


class ExportPreset(str, Enum):
    NARRATION = "narration"
    PODCAST = "podcast"
    AUDIOBOOK = "audiobook"
    BROADCAST = "broadcast"


class ChapterMarker(BaseModel):
    """Chapter marker for audiobook export."""
    title: str
    start_seconds: float
    end_seconds: Optional[float] = None


class BatchExportRequest(BaseModel):
    """Request to export multiple items."""
    name: str = Field(..., description="Export bundle name")
    items: List[dict] = Field(..., description="List of items to export (job_ids or text blocks)")
    
    # Format options
    formats: List[ExportFormat] = [ExportFormat.WAV]
    preset: ExportPreset = ExportPreset.NARRATION
    
    # Audio settings
    sample_rate: int = Field(48000, ge=8000, le=96000)
    normalize_loudness: bool = True
    target_loudness_lufs: float = Field(-16.0, ge=-30.0, le=-6.0)
    
    # Chapter markers
    include_chapters: bool = True
    
    # Silence between items (ms)
    gap_between_items_ms: int = Field(500, ge=0, le=5000)


class BatchExportStatus(BaseModel):
    """Status of a batch export job."""
    export_id: str
    status: str  # queued, processing, stitching, encoding, complete, failed
    progress_percent: float = 0.0
    items_completed: int = 0
    items_total: int = 0
    current_item: Optional[str] = None
    
    output_files: List[str] = []
    chapters: List[ChapterMarker] = []
    
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None


# Active exports
_active_exports: dict[str, BatchExportStatus] = {}


# ============================================================================
# Helpers
# ============================================================================

def get_export_path() -> Path:
    """Get the export directory."""
    from main import settings
    return settings.get_cache_path() / "exports"


def get_preset_settings(preset: ExportPreset) -> dict:
    """Get export settings for a preset."""
    presets = {
        ExportPreset.NARRATION: {
            "sample_rate": 48000,
            "bit_depth": 24,
            "loudness_lufs": -16.0,
        },
        ExportPreset.PODCAST: {
            "sample_rate": 44100,
            "bit_rate": 192,
            "loudness_lufs": -16.0,
            "format": "mp3",
        },
        ExportPreset.AUDIOBOOK: {
            "sample_rate": 44100,
            "bit_rate": 128,
            "loudness_lufs": -18.0,
            "format": "m4a",
            "include_chapters": True,
        },
        ExportPreset.BROADCAST: {
            "sample_rate": 48000,
            "bit_rate": 320,
            "loudness_lufs": -14.0,
        },
    }
    return presets.get(preset, presets[ExportPreset.NARRATION])


async def process_batch_export(export_id: str, request: BatchExportRequest):
    """Background task to process batch export."""
    import numpy as np
    import soundfile as sf
    
    status = _active_exports[export_id]
    status.status = "processing"
    status.started_at = datetime.now().isoformat()
    status.items_total = len(request.items)
    
    export_dir = get_export_path() / export_id
    export_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        # Collect audio segments
        segments = []
        chapters = []
        current_position = 0.0
        
        for i, item in enumerate(request.items):
            status.items_completed = i
            status.current_item = item.get("title", f"Item {i+1}")
            status.progress_percent = (i / len(request.items)) * 80
            
            # Get audio data
            audio_data = None
            item_sr = request.sample_rate
            
            if "job_id" in item:
                # Load from completed job
                from main import settings
                cache_dir = settings.get_cache_path()
                
                job_audio = cache_dir / "jobs" / item["job_id"] / "output.wav"
                if job_audio.exists():
                    audio_data, item_sr = sf.read(job_audio)
                
                # Also check system TTS
                if audio_data is None:
                    sys_audio = cache_dir / "system_tts" / f"{item['job_id']}.wav"
                    if sys_audio.exists():
                        audio_data, item_sr = sf.read(sys_audio)
            
            elif "audio_path" in item:
                # Load from file path
                if Path(item["audio_path"]).exists():
                    audio_data, item_sr = sf.read(item["audio_path"])
            
            if audio_data is None:
                logger.warning(f"Could not load audio for item {i}")
                continue
            
            # Resample if needed
            if item_sr != request.sample_rate:
                import librosa
                audio_data = librosa.resample(
                    audio_data, 
                    orig_sr=item_sr, 
                    target_sr=request.sample_rate
                )
            
            # Create chapter marker
            if request.include_chapters:
                chapter = ChapterMarker(
                    title=item.get("title", f"Chapter {len(chapters)+1}"),
                    start_seconds=current_position,
                )
                chapters.append(chapter)
            
            # Add segment
            segments.append(audio_data)
            current_position += len(audio_data) / request.sample_rate
            
            # Add gap
            if i < len(request.items) - 1 and request.gap_between_items_ms > 0:
                gap_samples = int(request.sample_rate * request.gap_between_items_ms / 1000)
                segments.append(np.zeros(gap_samples, dtype=np.float32))
                current_position += request.gap_between_items_ms / 1000
        
        # Update chapter end times
        for i, chapter in enumerate(chapters):
            if i < len(chapters) - 1:
                chapter.end_seconds = chapters[i + 1].start_seconds
            else:
                chapter.end_seconds = current_position
        
        status.chapters = chapters
        status.status = "stitching"
        status.progress_percent = 85
        
        # Stitch segments
        if segments:
            final_audio = np.concatenate(segments)
        else:
            raise ValueError("No audio segments to export")
        
        # Normalize loudness
        if request.normalize_loudness:
            from audio.cleaner import normalize_loudness
            final_audio = normalize_loudness(
                final_audio, 
                request.sample_rate, 
                request.target_loudness_lufs
            )
        
        status.status = "encoding"
        status.progress_percent = 90
        
        # Export to each requested format
        output_files = []
        
        for fmt in request.formats:
            output_name = f"{request.name}.{fmt.value}"
            output_path = export_dir / output_name
            
            if fmt == ExportFormat.WAV:
                sf.write(output_path, final_audio, request.sample_rate)
            
            elif fmt == ExportFormat.MP3:
                # Write temp WAV then convert
                temp_wav = export_dir / "_temp.wav"
                sf.write(temp_wav, final_audio, request.sample_rate)
                
                import subprocess
                subprocess.run([
                    "ffmpeg", "-y", "-i", str(temp_wav),
                    "-codec:a", "libmp3lame", "-qscale:a", "0",
                    str(output_path)
                ], capture_output=True)
                temp_wav.unlink(missing_ok=True)
            
            elif fmt == ExportFormat.M4A:
                temp_wav = export_dir / "_temp.wav"
                sf.write(temp_wav, final_audio, request.sample_rate)
                
                import subprocess
                subprocess.run([
                    "ffmpeg", "-y", "-i", str(temp_wav),
                    "-codec:a", "aac", "-b:a", "192k",
                    str(output_path)
                ], capture_output=True)
                temp_wav.unlink(missing_ok=True)
            
            if output_path.exists():
                output_files.append(str(output_path))
        
        # Write chapters file (for audiobook players)
        if chapters:
            chapters_file = export_dir / f"{request.name}_chapters.json"
            with open(chapters_file, "w") as f:
                json.dump([c.model_dump() for c in chapters], f, indent=2)
            output_files.append(str(chapters_file))
        
        status.status = "complete"
        status.progress_percent = 100
        status.items_completed = len(request.items)
        status.completed_at = datetime.now().isoformat()
        status.output_files = output_files
        
        logger.info(f"Batch export complete: {export_id} ({len(output_files)} files)")
        
    except Exception as e:
        status.status = "failed"
        status.error = str(e)
        logger.error(f"Batch export failed: {e}")


# ============================================================================
# Routes
# ============================================================================

@router.post("/start", response_model=BatchExportStatus)
async def start_batch_export(
    request: BatchExportRequest,
    background_tasks: BackgroundTasks,
):
    """Start a batch export job."""
    export_id = f"export-{uuid.uuid4().hex[:8]}"
    
    status = BatchExportStatus(
        export_id=export_id,
        status="queued",
        items_total=len(request.items),
    )
    
    _active_exports[export_id] = status
    
    # Start background processing
    background_tasks.add_task(process_batch_export, export_id, request)
    
    return status


@router.get("/status/{export_id}", response_model=BatchExportStatus)
async def get_export_status(export_id: str):
    """Get the status of a batch export job."""
    if export_id not in _active_exports:
        raise HTTPException(status_code=404, detail="Export not found")
    
    return _active_exports[export_id]


@router.get("/download/{export_id}/{filename}")
async def download_export(export_id: str, filename: str):
    """Download an exported file."""
    from fastapi.responses import FileResponse
    
    export_dir = get_export_path() / export_id
    file_path = export_dir / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(file_path, filename=filename)


@router.delete("/{export_id}")
async def cleanup_export(export_id: str):
    """Clean up export files."""
    import shutil
    
    export_dir = get_export_path() / export_id
    if export_dir.exists():
        shutil.rmtree(export_dir)
    
    if export_id in _active_exports:
        del _active_exports[export_id]
    
    return {"status": "cleaned up", "export_id": export_id}


@router.get("/presets")
async def list_presets():
    """List available export presets."""
    return {
        "presets": [
            {
                "id": "narration",
                "name": "Narration",
                "description": "High quality WAV for post-production",
                "formats": ["wav"],
                "sample_rate": 48000,
                "loudness_lufs": -16.0,
            },
            {
                "id": "podcast",
                "name": "Podcast",
                "description": "Optimized MP3 for podcast distribution",
                "formats": ["mp3"],
                "sample_rate": 44100,
                "loudness_lufs": -16.0,
            },
            {
                "id": "audiobook",
                "name": "Audiobook",
                "description": "M4A with chapter markers",
                "formats": ["m4a"],
                "sample_rate": 44100,
                "loudness_lufs": -18.0,
            },
            {
                "id": "broadcast",
                "name": "Broadcast",
                "description": "Broadcast-ready with higher loudness",
                "formats": ["mp3", "wav"],
                "sample_rate": 48000,
                "loudness_lufs": -14.0,
            },
        ]
    }
