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
import socket
import errno
import torch
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional, List
from datetime import datetime

# Monkeypatch torch.load to fix PyTorch 2.6+ security restriction for legacy TTS models
original_torch_load = torch.load
def patched_torch_load(*args, **kwargs):
    if "weights_only" not in kwargs:
        kwargs["weights_only"] = False
    return original_torch_load(*args, **kwargs)
torch.load = patched_torch_load

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from pydantic_settings import BaseSettings

if __name__ == "__main__":
    sys.modules.setdefault("main", sys.modules[__name__])


def get_runtime_root() -> Path:
    """Return the runtime root for bundled or source execution."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent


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

    def get_renders_path(self) -> Path:
        """Get renders directory, ensuring it isn't nested under Logs."""
        base_dir = self.get_app_support_path()
        if base_dir.name.lower() == "logs":
            logger.warning("App support dir points to Logs; redirecting renders to parent directory.")
            base_dir = base_dir.parent
        path = base_dir / "Renders"
        path.mkdir(parents=True, exist_ok=True)
        return path


def configure_cache_env(settings: Settings) -> None:
    """Ensure model/cache paths resolve into Application Support."""
    models_path = settings.get_models_path()
    os.environ.setdefault("HF_HOME", str(models_path / "HF"))
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(models_path / "HF" / "hub"))
    os.environ.setdefault("TTS_HOME", str(models_path / "TTS"))


# Global settings instance
settings = Settings()
configure_cache_env(settings)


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
        self.provider_registry: Optional['ProviderRegistry'] = None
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
    settings.get_renders_path()
    
    # Initialize queue manager
    from job_queue.manager import QueueManager
    app_state.queue_manager = QueueManager(settings)
    await app_state.queue_manager.initialize()
    
    # Initialize provider registry
    from dexspeak.providers.registry import ProviderRegistry
    app_state.provider_registry = ProviderRegistry(settings)
    
    # Queue manager will be initialized, but we'll load models on demand
    logger.info(f"Backend ready at http://{settings.host}:{settings.port}")
    
    yield
    
    # Shutdown
    logger.info("DexSpeak backend shutting down...")
    app_state.is_shutting_down = True
    
    if app_state.queue_manager:
        await app_state.queue_manager.shutdown()
    
    # Unload XTTS model
    try:
        from providers.xtts_provider import get_xtts_provider
        xtts = get_xtts_provider(settings)
        xtts.unload_model()
    except:
        pass
    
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
from api.routes import health, voices, tts, queue as queue_routes, models, providers
from api.routes import streaming, voice_bank, quality, batch_export

app.include_router(health.router, tags=["Health"])
app.include_router(voices.router, prefix="/voices", tags=["Voices"])
app.include_router(tts.router, prefix="/tts", tags=["TTS"])
app.include_router(queue_routes.router, prefix="/queue", tags=["Queue"])
app.include_router(models.router, prefix="/models", tags=["Models"])
app.include_router(providers.router, prefix="/providers", tags=["Providers"])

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
    configure_cache_env(settings)
    
    # Setup logging
    setup_logging()
    
    # Register signal handlers
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)
    
    logger.info(f"Starting DexSpeak backend on {settings.host}:{settings.port}")

    can_listen, bind_error = can_bind(settings.host, settings.port)
    if not can_listen:
        detail = f"Backend cannot bind to {settings.host}:{settings.port}: {bind_error}"
        if bind_error is not None:
            if bind_error.errno in (errno.EPERM, errno.EACCES):
                detail += " (Operation not permitted). This usually means the OS blocked local server sockets for this process."
            elif bind_error.errno == errno.EADDRINUSE:
                detail += " (Address already in use). Another process may already be using this port."
        logger.error(detail)
        write_startup_error(detail)
        return
    
    # Run server
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level,
        reload=False,  # Disable reload in production
    )


def write_startup_error(message: str) -> None:
    """Persist startup errors for the macOS app to surface."""
    try:
        error_path = settings.get_logs_path() / "backend-startup-error.txt"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        error_path.write_text(f"{timestamp} | {message}\n")
    except Exception:
        # Best-effort only; logging may not be ready yet.
        pass


def can_bind(host: str, port: int) -> tuple[bool, Optional[OSError]]:
    """Return whether the backend can bind to the requested host/port."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((host, port))
        return True, None
    except OSError as exc:
        return False, exc
    finally:
        sock.close()


if __name__ == "__main__":
    main()
