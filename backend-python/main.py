#!/usr/bin/env python3
"""
DexSpeak Backend Server
=======================
FastAPI-based TTS service with local voice cloning (XTTS v2).
Designed to run as a subprocess of the macOS app.
"""

import os
import sys
import asyncio
import signal
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Server
    host: str = "127.0.0.1"
    port: int = 8765
    log_level: str = "info"
    
    # Paths
    app_support_dir: Optional[str] = None
    models_dir: Optional[str] = None
    
    # Performance
    use_mps: bool = True  # Use Metal Performance Shaders if available
    max_workers: int = 1  # Concurrent TTS jobs (1 for 8GB RAM)
    chunk_max_chars: int = 200  # Max characters per TTS chunk
    
    class Config:
        env_prefix = "DEXSPEAK_"

    def get_app_support_path(self) -> Path:
        """Get Application Support directory, creating if needed."""
        if self.app_support_dir:
            path = Path(self.app_support_dir)
        else:
            path = Path.home() / "Library" / "Application Support" / "DexSpeak"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    def get_models_path(self) -> Path:
        """Get models directory."""
        if self.models_dir:
            path = Path(self.models_dir)
        else:
            path = self.get_app_support_path() / "Models"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    def get_voices_path(self) -> Path:
        """Get voices directory."""
        path = self.get_app_support_path() / "Voices"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    def get_projects_path(self) -> Path:
        """Get projects directory."""
        path = self.get_app_support_path() / "Projects"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    def get_cache_path(self) -> Path:
        """Get cache directory."""
        path = self.get_app_support_path() / "Cache"
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    def get_logs_path(self) -> Path:
        """Get logs directory."""
        path = self.get_app_support_path() / "Logs"
        path.mkdir(parents=True, exist_ok=True)
        return path


# Global settings instance
settings = Settings()


def setup_logging():
    """Configure loguru for file and console logging."""
    log_path = settings.get_logs_path() / "backend.log"
    
    # Remove default handler
    logger.remove()
    
    # Console handler
    logger.add(
        sys.stderr,
        level=settings.log_level.upper(),
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        colorize=True,
    )
    
    # File handler with rotation
    logger.add(
        log_path,
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation="10 MB",
        retention="7 days",
        compression="zip",
    )
    
    logger.info(f"Logging initialized. Log file: {log_path}")


# Application state
class AppState:
    """Holds application state including loaded models."""
    
    def __init__(self):
        self.xtts_model = None
        self.xtts_config = None
        self.queue_manager = None
        self.is_shutting_down = False


app_state = AppState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup/shutdown."""
    logger.info("DexSpeak backend starting...")
    
    # Initialize directories
    settings.get_app_support_path()
    settings.get_models_path()
    settings.get_voices_path()
    settings.get_cache_path()
    settings.get_logs_path()
    
    # Initialize queue manager
    from job_queue.manager import QueueManager
    app_state.queue_manager = QueueManager(settings)
    await app_state.queue_manager.initialize()
    
    logger.info(f"Backend ready at http://{settings.host}:{settings.port}")
    
    yield
    
    # Shutdown
    logger.info("DexSpeak backend shutting down...")
    app_state.is_shutting_down = True
    
    if app_state.queue_manager:
        await app_state.queue_manager.shutdown()
    
    logger.info("Shutdown complete.")


# Create FastAPI app
app = FastAPI(
    title="DexSpeak Backend",
    description="Local TTS service with voice cloning",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# Health & Status Endpoints
# ============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint for app startup verification."""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "models": {
            "xtts_loaded": app_state.xtts_model is not None,
        },
        "queue": {
            "pending": app_state.queue_manager.pending_count if app_state.queue_manager else 0,
            "processing": app_state.queue_manager.processing_count if app_state.queue_manager else 0,
        }
    }


@app.get("/status")
async def get_status():
    """Detailed status including model and system info."""
    import torch
    
    mps_available = torch.backends.mps.is_available() if hasattr(torch.backends, 'mps') else False
    
    return {
        "server": {
            "host": settings.host,
            "port": settings.port,
            "uptime_seconds": 0,  # TODO: track uptime
        },
        "hardware": {
            "mps_available": mps_available,
            "mps_enabled": settings.use_mps and mps_available,
        },
        "models": {
            "xtts_loaded": app_state.xtts_model is not None,
            "xtts_path": str(settings.get_models_path() / "XTTS-v2"),
        },
        "storage": {
            "app_support": str(settings.get_app_support_path()),
            "models": str(settings.get_models_path()),
            "voices": str(settings.get_voices_path()),
        },
        "queue": {
            "max_workers": settings.max_workers,
            "pending": app_state.queue_manager.pending_count if app_state.queue_manager else 0,
            "processing": app_state.queue_manager.processing_count if app_state.queue_manager else 0,
            "completed": app_state.queue_manager.completed_count if app_state.queue_manager else 0,
            "failed": app_state.queue_manager.failed_count if app_state.queue_manager else 0,
        }
    }


# ============================================================================
# Include Routers
# ============================================================================

# Import and include API routers
from api.routes import health, voices, tts, queue as queue_routes
from api.routes import streaming, voice_bank, quality, batch_export

app.include_router(health.router, tags=["Health"])
app.include_router(voices.router, prefix="/voices", tags=["Voices"])
app.include_router(tts.router, prefix="/tts", tags=["TTS"])
app.include_router(queue_routes.router, prefix="/queue", tags=["Queue"])

# New feature routes
app.include_router(streaming.router, prefix="/tts", tags=["Streaming"])
app.include_router(voice_bank.router, prefix="/bank", tags=["Voice Bank"])
app.include_router(quality.router, prefix="/quality", tags=["Quality"])
app.include_router(batch_export.router, prefix="/export", tags=["Export"])


# ============================================================================
# Main Entry Point
# ============================================================================

def handle_shutdown(signum, frame):
    """Handle shutdown signals gracefully."""
    logger.info(f"Received signal {signum}, initiating shutdown...")
    app_state.is_shutting_down = True
    sys.exit(0)


def main():
    """Main entry point for the backend server."""
    import argparse
    
    parser = argparse.ArgumentParser(description="DexSpeak Backend Server")
    parser.add_argument("--host", default=settings.host, help="Host to bind to")
    parser.add_argument("--port", type=int, default=settings.port, help="Port to bind to")
    parser.add_argument("--log-level", default=settings.log_level, choices=["debug", "info", "warning", "error"])
    parser.add_argument("--app-support-dir", help="Override Application Support directory")
    args = parser.parse_args()
    
    # Update settings
    settings.host = args.host
    settings.port = args.port
    settings.log_level = args.log_level
    if args.app_support_dir:
        settings.app_support_dir = args.app_support_dir
    
    # Setup logging
    setup_logging()
    
    # Register signal handlers
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)
    
    logger.info(f"Starting DexSpeak backend on {settings.host}:{settings.port}")
    
    # Run server
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level,
        reload=False,  # Disable reload in production
    )


if __name__ == "__main__":
    main()
