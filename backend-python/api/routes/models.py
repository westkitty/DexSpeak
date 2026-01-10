"""
Model Management Routes
=======================
Endpoints for downloading and managing local TTS models.
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
from loguru import logger
from pathlib import Path

router = APIRouter()

class ModelStatus(BaseModel):
    name: str
    downloaded: bool
    loaded: bool
    path: str

@router.get("/status", response_model=ModelStatus)
async def get_model_status():
    """Get status of the XTTS v2 model."""
    from main import settings, app_state
    from providers.xtts_provider import get_xtts_provider
    
    xtts = get_xtts_provider(settings)
    return ModelStatus(
        name="XTTS-v2",
        downloaded=xtts.is_model_downloaded,
        loaded=app_state.xtts_model is not None,
        path=str(xtts.model_path)
    )

@router.post("/download")
async def download_model(background_tasks: BackgroundTasks):
    """Trigger model download in the background."""
    from main import settings
    from providers.xtts_provider import get_xtts_provider
    
    xtts = get_xtts_provider(settings)
    
    if xtts.is_model_downloaded:
        return {"status": "already_downloaded", "message": "Model is already present"}
    
    background_tasks.add_task(xtts.download_model)
    return {"status": "started", "message": "Model download started in background"}
