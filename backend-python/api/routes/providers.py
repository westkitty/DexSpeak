from fastapi import APIRouter, HTTPException
from typing import Dict, Any

router = APIRouter()

@router.get("/")
async def list_providers():
    """List all available TTS providers and their capabilities."""
    from main import app_state
    
    if not app_state.provider_registry:
        raise HTTPException(status_code=500, detail="Provider registry not initialized")
        
    return await app_state.provider_registry.get_all_capabilities()

@router.get("/{name}/status")
async def get_provider_status(name: str):
    """Get detailed status for a specific provider."""
    from main import app_state
    
    if not app_state.provider_registry:
        raise HTTPException(status_code=500, detail="Provider registry not initialized")
        
    provider = app_state.provider_registry.get_provider(name)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
        
    return await provider.list_capabilities()
