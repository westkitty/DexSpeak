"""
XTTS v2 Voice Cloning Provider - SIMPLIFIED
===========================================
Uses high-level TTS API that handles everything automatically.
"""

import os
import json
import asyncio
from pathlib import Path
from typing import Optional
from datetime import datetime

import torch
import numpy as np
from loguru import logger


class XTTSProvider:
    """Voice cloning provider using XTTS v2 high-level API."""
    
    MODEL_NAME = "XTTS-v2"
    
    def __init__(self, settings):
        self.settings = settings
        self.tts = None
        self.device = "cpu"
        self._lock = asyncio.Lock()
        
        # Determine device
        if settings.use_mps and torch.backends.mps.is_available():
            self.device = "mps"
            logger.info("Using MPS (Metal Performance Shaders) for inference")
        else:
            self.device = "cpu"
            logger.info(f"Using CPU for inference")
            torch.set_num_threads(settings.max_workers)
    
    @property
    def model_path(self) -> Path:
        return self.settings.get_models_path() / self.MODEL_NAME
    
    @property
    def is_model_downloaded(self) -> bool:
        """Check if model files exist."""
        return self.model_path.exists() and (self.model_path / "model.pth").exists()
    
    async def load_model(self) -> bool:
        """Load the XTTS model."""
        if self.tts is not None:
            return True
        
        async with self._lock:
            if self.tts is not None:
                return True
            
            try:
                logger.info("Loading XTTS v2 model...")
                from TTS.api import TTS
                
                # Agree to Coqui TOS to avoid interactive prompt
                os.environ["COQUI_TOS_AGREED"] = "1"
                
                # Use high-level TTS API - much simpler!
                # Note: gpu=False but PyTorch will use MPS automatically when available
                self.tts = TTS(
                    model_name="tts_models/multilingual/multi-dataset/xtts_v2",
                    progress_bar=False,  # Disable progress bar for non-interactive mode
                    gpu=False  # Use CPU mode - PyTorch handles MPS internally
                )
                
                logger.info(f"XTTS v2 model loaded on {self.device}")
                return True
                
            except Exception as e:
                logger.error(f"Failed to load model: {e}")
                self.tts = None
                return False
    
    def unload_model(self):
        """Unload the model to free memory."""
        if self.tts is not None:
            del self.tts
            self.tts = None
            if self.device == "mps":
                torch.mps.empty_cache()
            logger.info("Model unloaded")
    
    async def synthesize(
        self,
        text: str,
        speaker_wav: Path,
        output_path: Path,
        language: str = "en",
        speed: float = 1.0,
    ) -> Optional[Path]:
        """
        Synthesize speech using a reference audio file.
        
        Args:
            text: Text to synthesize
            speaker_wav: Path to reference audio file
            output_path: Path to save output audio
            language: Language code
            speed: Speech rate multiplier
            
        Returns:
            Output path or None on error
        """
        if not await self.load_model():
            return None
        
        try:
            logger.info(f"Synthesizing {len(text)} characters with voice from {speaker_wav.name}")
            
            # Create output directory
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Simple one-line synthesis using high-level API!
            self.tts.tts_to_file(
                text=text,
                speaker_wav=str(speaker_wav),
                language=language,
                file_path=str(output_path),
                speed=speed if speed != 1.0 else None,
            )
            
            logger.info(f"Audio saved to {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Synthesis failed: {e}")
            return None
    
    async def get_status(self) -> dict:
        """Get provider status."""
        return {
            "name": "XTTS v2",
            "model_loaded": self.tts is not None,
            "device": self.device,
        }


# Singleton instance
_provider: Optional[XTTSProvider] = None


def get_xtts_provider(settings) -> XTTSProvider:
    """Get or create XTTS provider singleton."""
    global _provider
    if _provider is None:
        _provider = XTTSProvider(settings)
    return _provider
