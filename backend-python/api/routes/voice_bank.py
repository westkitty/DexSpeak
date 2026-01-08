"""
Voice Bank Routes
=================
Cached voice embeddings for instant voice switching.
"""

import os
import json
import uuid
import shutil
from pathlib import Path
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from loguru import logger

router = APIRouter()


# ============================================================================
# Models
# ============================================================================

class VoiceBankEntry(BaseModel):
    """A cached voice profile with embedding."""
    id: str
    name: str
    description: Optional[str] = None
    created_at: str
    updated_at: Optional[str] = None
    
    # Source info
    source_audio_duration: Optional[float] = None
    source_sample_rate: Optional[int] = None
    
    # Embedding info
    embedding_version: str = "xtts-v2"
    embedding_size_bytes: Optional[int] = None
    
    # Quality metrics
    quality_score: Optional[float] = None
    snr_db: Optional[float] = None
    
    # Versions
    versions: List[str] = []
    current_version: Optional[str] = None


class VoiceBankIndex(BaseModel):
    """Index of all cached voices."""
    voices: dict[str, VoiceBankEntry] = {}
    last_updated: str = ""


class VoiceExportPackage(BaseModel):
    """Exportable voice package metadata."""
    voice_id: str
    name: str
    created_at: str
    embedding_version: str
    quality_score: Optional[float] = None


# ============================================================================
# Helpers
# ============================================================================

def get_voice_bank_path() -> Path:
    """Get the voice bank directory."""
    from main import settings
    return settings.get_voices_path() / "bank"


def load_bank_index() -> VoiceBankIndex:
    """Load the voice bank index."""
    bank_path = get_voice_bank_path()
    index_path = bank_path / "index.json"
    
    if index_path.exists():
        with open(index_path) as f:
            data = json.load(f)
        return VoiceBankIndex(**data)
    
    return VoiceBankIndex(last_updated=datetime.now().isoformat())


def save_bank_index(index: VoiceBankIndex):
    """Save the voice bank index."""
    bank_path = get_voice_bank_path()
    bank_path.mkdir(parents=True, exist_ok=True)
    
    index.last_updated = datetime.now().isoformat()
    
    index_path = bank_path / "index.json"
    with open(index_path, "w") as f:
        json.dump(index.model_dump(), f, indent=2)


def get_voice_dir(voice_id: str) -> Path:
    """Get directory for a specific voice."""
    return get_voice_bank_path() / voice_id


# ============================================================================
# Routes
# ============================================================================

@router.get("/list")
async def list_voice_bank():
    """List all cached voice profiles."""
    index = load_bank_index()
    
    return {
        "voices": list(index.voices.values()),
        "total": len(index.voices),
        "last_updated": index.last_updated,
    }


@router.get("/{voice_id}")
async def get_voice_entry(voice_id: str):
    """Get a specific voice profile."""
    index = load_bank_index()
    
    if voice_id not in index.voices:
        raise HTTPException(status_code=404, detail="Voice not found in bank")
    
    return index.voices[voice_id]


@router.post("/cache")
async def cache_voice(
    voice_id: str = Form(...),
    name: str = Form(...),
    description: Optional[str] = Form(None),
    audio_file: UploadFile = File(...),
):
    """
    Cache a voice by extracting and storing its embedding.
    
    This pre-computes the speaker embedding for instant switching later.
    """
    from audio.cleaner import calculate_quality_score
    
    bank_path = get_voice_bank_path()
    voice_dir = get_voice_dir(voice_id)
    voice_dir.mkdir(parents=True, exist_ok=True)
    
    # Save audio sample
    audio_path = voice_dir / f"sample{Path(audio_file.filename).suffix}"
    with open(audio_path, "wb") as f:
        content = await audio_file.read()
        f.write(content)
    
    # Calculate quality
    quality_info = calculate_quality_score(audio_path)
    
    # Extract embedding (placeholder - actual XTTS extraction would go here)
    embedding_path = voice_dir / "embedding.pth"
    embedding_size = 0
    
    try:
        # Try to extract real embedding if XTTS is available
        from providers.xtts_provider import get_xtts_provider
        from main import settings
        
        provider = get_xtts_provider(settings)
        embedding = await provider.extract_speaker_embedding(
            audio_path,
            save_path=voice_dir / "embedding.json",
        )
        
        if embedding:
            embedding_size = (voice_dir / "embedding.json").stat().st_size
    except Exception as e:
        logger.warning(f"Could not extract XTTS embedding: {e}")
        # Create placeholder embedding info
        embedding_info = {
            "voice_id": voice_id,
            "source_audio": str(audio_path),
            "placeholder": True,
            "created_at": datetime.now().isoformat(),
        }
        with open(voice_dir / "embedding.json", "w") as f:
            json.dump(embedding_info, f)
        embedding_size = (voice_dir / "embedding.json").stat().st_size
    
    # Create version
    version_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Create bank entry
    entry = VoiceBankEntry(
        id=voice_id,
        name=name,
        description=description,
        created_at=datetime.now().isoformat(),
        source_audio_duration=quality_info.get("duration_seconds"),
        source_sample_rate=quality_info.get("sample_rate"),
        embedding_version="xtts-v2",
        embedding_size_bytes=embedding_size,
        quality_score=quality_info.get("quality_score"),
        snr_db=quality_info.get("snr_estimate_db"),
        versions=[version_id],
        current_version=version_id,
    )
    
    # Update index
    index = load_bank_index()
    index.voices[voice_id] = entry
    save_bank_index(index)
    
    logger.info(f"Cached voice: {voice_id} ({name})")
    
    return {
        "voice_id": voice_id,
        "status": "cached",
        "quality_score": entry.quality_score,
        "embedding_size_bytes": embedding_size,
    }


@router.delete("/{voice_id}")
async def remove_from_bank(voice_id: str):
    """Remove a voice from the bank."""
    index = load_bank_index()
    
    if voice_id not in index.voices:
        raise HTTPException(status_code=404, detail="Voice not found in bank")
    
    # Remove directory
    voice_dir = get_voice_dir(voice_id)
    if voice_dir.exists():
        shutil.rmtree(voice_dir)
    
    # Update index
    del index.voices[voice_id]
    save_bank_index(index)
    
    return {"status": "removed", "voice_id": voice_id}


@router.post("/{voice_id}/version")
async def create_version(
    voice_id: str,
    audio_file: UploadFile = File(...),
):
    """Create a new version of a cached voice."""
    index = load_bank_index()
    
    if voice_id not in index.voices:
        raise HTTPException(status_code=404, detail="Voice not found in bank")
    
    voice_dir = get_voice_dir(voice_id)
    version_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    version_dir = voice_dir / f"versions/{version_id}"
    version_dir.mkdir(parents=True, exist_ok=True)
    
    # Save new audio
    audio_path = version_dir / f"sample{Path(audio_file.filename).suffix}"
    with open(audio_path, "wb") as f:
        content = await audio_file.read()
        f.write(content)
    
    # Update entry
    entry = index.voices[voice_id]
    entry.versions.append(version_id)
    entry.current_version = version_id
    entry.updated_at = datetime.now().isoformat()
    
    save_bank_index(index)
    
    return {
        "voice_id": voice_id,
        "version_id": version_id,
        "total_versions": len(entry.versions),
    }


@router.get("/{voice_id}/export")
async def export_voice(voice_id: str):
    """Export a voice profile as a portable package."""
    index = load_bank_index()
    
    if voice_id not in index.voices:
        raise HTTPException(status_code=404, detail="Voice not found in bank")
    
    voice_dir = get_voice_dir(voice_id)
    entry = index.voices[voice_id]
    
    # Create export package
    import zipfile
    import tempfile
    
    export_path = Path(tempfile.gettempdir()) / f"{voice_id}_export.zip"
    
    with zipfile.ZipFile(export_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # Add metadata
        metadata = VoiceExportPackage(
            voice_id=voice_id,
            name=entry.name,
            created_at=entry.created_at,
            embedding_version=entry.embedding_version,
            quality_score=entry.quality_score,
        )
        zf.writestr("metadata.json", json.dumps(metadata.model_dump(), indent=2))
        
        # Add embedding
        embedding_path = voice_dir / "embedding.json"
        if embedding_path.exists():
            zf.write(embedding_path, "embedding.json")
        
        # Add sample audio
        for ext in [".wav", ".mp3", ".m4a"]:
            sample_path = voice_dir / f"sample{ext}"
            if sample_path.exists():
                zf.write(sample_path, f"sample{ext}")
                break
    
    return FileResponse(
        export_path,
        media_type="application/zip",
        filename=f"{voice_id}_voice.zip",
    )


@router.post("/import")
async def import_voice(package: UploadFile = File(...)):
    """Import a voice profile from a package."""
    import zipfile
    import tempfile
    
    # Save uploaded file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp:
        content = await package.read()
        tmp.write(content)
        tmp_path = tmp.name
    
    try:
        with zipfile.ZipFile(tmp_path, "r") as zf:
            # Read metadata
            metadata = json.loads(zf.read("metadata.json"))
            voice_id = metadata["voice_id"]
            
            # Check for conflicts
            index = load_bank_index()
            if voice_id in index.voices:
                # Generate new ID
                voice_id = f"{voice_id}_{uuid.uuid4().hex[:4]}"
            
            # Extract to voice dir
            voice_dir = get_voice_dir(voice_id)
            voice_dir.mkdir(parents=True, exist_ok=True)
            
            for name in zf.namelist():
                if name != "metadata.json":
                    zf.extract(name, voice_dir)
            
            # Create bank entry
            entry = VoiceBankEntry(
                id=voice_id,
                name=metadata["name"],
                created_at=datetime.now().isoformat(),
                embedding_version=metadata.get("embedding_version", "unknown"),
                quality_score=metadata.get("quality_score"),
                versions=["imported"],
                current_version="imported",
            )
            
            index.voices[voice_id] = entry
            save_bank_index(index)
            
            return {
                "status": "imported",
                "voice_id": voice_id,
                "name": entry.name,
            }
    
    finally:
        os.unlink(tmp_path)
