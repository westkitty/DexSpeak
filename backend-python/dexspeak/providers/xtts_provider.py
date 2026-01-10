import os
import asyncio
import torch
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Generator, Optional
from loguru import logger

from .base import BaseProvider

class XTTSProvider(BaseProvider):
    """
    XTTS v2 Voice Cloning Provider.
    Implements the BaseProvider interface.
    """
    
    MODEL_NAME = "XTTS-v2"
    
    def __init__(self, settings):
        self.settings = settings
        self.tts = None
        self.device = "mps" if torch.backends.mps.is_available() and settings.use_mps else "cpu"
        self._lock = asyncio.Lock()
        logger.info(f"XTTSProvider initialized on {self.device}")
        
    async def list_capabilities(self) -> Dict[str, Any]:
        return {
            "name": "xtts",
            "display_name": "XTTS v2 (Local Clone)",
            "streaming": False, # XTTS high-level API doesn't support streaming easily
            "voice_cloning": True,
            "local": True,
            "recommended_sample_length": "10-20s",
            "status": "ready" if self.tts else "not_loaded",
            "downloaded": bool(self.settings.get_models_path().joinpath(self.MODEL_NAME).exists()),
        }
    
    async def validate_reference_audio(self, file_path: Path) -> Dict[str, Any]:
        """
        Validate reference audio for XTTS using robust heuristics.
        """
        from audio.validation import validate_audio_sample
        return validate_audio_sample(file_path, min_duration=5.0, max_duration=60.0)

    async def synthesize(
        self, 
        text: str, 
        voice_profile: Dict[str, Any], 
        params: Dict[str, Any], 
        out_path: Path
    ) -> Dict[str, Any]:
        """
        Synthesize text using XTTS v2.
        """
        if not await self.load_model():
            return {"status": "error", "message": "Failed to load model"}
            
        speaker_wav = voice_profile.get("sample_path")
        if not speaker_wav:
            clips = voice_profile.get("reference_clips") or []
            speaker_wav = clips[0] if clips else None
        if not speaker_wav:
            return {"status": "error", "message": "No reference clip provided"}
            
        language = params.get("language", "en")
        speed = params.get("speed", 1.0)
        
        try:
            logger.info(f"XTTS synthesizing: {text[:50]}...")
            
            # Use high-level TTS API
            self.tts.tts_to_file(
                text=text,
                speaker_wav=str(speaker_wav),
                language=language,
                file_path=str(out_path),
                speed=speed if speed != 1.0 else None,
            )
            
            return {
                "status": "completed",
                "output_path": str(out_path),
                "duration": 0.0 # TODO: extract from file
            }
        except Exception as e:
            logger.error(f"XTTS synthesis failed: {e}")
            return {"status": "error", "message": str(e)}
    
    async def stream(
        self, 
        text: str, 
        voice_profile: Dict[str, Any], 
        params: Dict[str, Any]
    ) -> Generator[bytes, None, None]:
        raise NotImplementedError("Streaming not supported for XTTS provider yet")

    async def load_model(self) -> bool:
        if self.tts is not None:
            return True
        
        async with self._lock:
            if self.tts is not None:
                return True
            
            try:
                from TTS.api import TTS
                os.environ["COQUI_TOS_AGREED"] = "1"
                self.tts = TTS(
                    model_name="tts_models/multilingual/multi-dataset/xtts_v2",
                    progress_bar=False,
                    gpu=False
                )
                return True
            except Exception as e:
                logger.error(f"Failed to load XTTS model: {e}")
                return False
    
    def unload_model(self):
        if self.tts is not None:
            del self.tts
            self.tts = None
            if self.device == "mps":
                torch.mps.empty_cache()
            logger.info("XTTS model unloaded")
