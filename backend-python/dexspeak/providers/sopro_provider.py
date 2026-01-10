import os
import tempfile
from pathlib import Path
from typing import Dict, Any, Generator, Optional

import torch
import soundfile as sf
from loguru import logger

from .base import BaseProvider

class SoproProvider(BaseProvider):
    """
    Sopro TTS Provider implementation.
    Zero-shot voice cloning from short reference audio.
    """
    
    def __init__(self, settings):
        self.settings = settings
        self.device = "mps" if torch.backends.mps.is_available() and settings.use_mps else "cpu"
        self.model = None
        logger.info(f"SoproProvider initialized on {self.device}")

    @property
    def cache_dir(self) -> Path:
        return self.settings.get_models_path() / "Sopro"

    def is_model_downloaded(self) -> bool:
        snapshots = self.cache_dir / "hub" / "models--samuel-vitorino--sopro" / "snapshots"
        if not snapshots.exists():
            return False
        return any((path / "model.safetensors").exists() for path in snapshots.iterdir() if path.is_dir())
        
    async def list_capabilities(self) -> Dict[str, Any]:
        return {
            "name": "sopro",
            "display_name": "Sopro (Small Sample Clone)",
            "streaming": True,
            "voice_cloning": True,
            "local": True,
            "recommended_sample_length": "6-15s",
            "max_generation_span": "25s",
            "status": "ready" if self.model else "not_loaded",
            "downloaded": self.is_model_downloaded(),
        }
    
    async def validate_reference_audio(self, file_path: Path) -> Dict[str, Any]:
        """
        Validate reference audio for Sopro using robust heuristics.
        """
        from audio.validation import validate_audio_sample
        return validate_audio_sample(file_path, min_duration=5.0, max_duration=30.0)

    async def synthesize(
        self, 
        text: str, 
        voice_profile: Dict[str, Any], 
        params: Dict[str, Any], 
        out_path: Path
    ) -> Dict[str, Any]:
        """
        Synthesize text using Sopro.
        """
        if not self.model and not self.load_model():
            return {"status": "error", "message": "Failed to load Sopro model"}

        ref_audio = voice_profile.get("sample_path")
        if not ref_audio:
            clips = voice_profile.get("reference_clips") or []
            ref_audio = clips[0] if clips else None

        if not ref_audio or not Path(ref_audio).exists():
            return {"status": "error", "message": "Reference audio not found for Sopro synthesis"}

        logger.info(f"Sopro synthesizing: {text[:50]}...")

        try:
            wav = self.model.synthesize(text, ref_audio_path=str(ref_audio))
            out_path.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(out_path), wav.detach().cpu().numpy(), 24000)
            return {
                "status": "completed",
                "output_path": str(out_path),
                "duration": float(len(wav)) / 24000.0,
            }
        except Exception as e:
            logger.error(f"Sopro synthesis failed: {e}")
            return {"status": "error", "message": str(e)}
    
    async def stream(
        self, 
        text: str, 
        voice_profile: Dict[str, Any], 
        params: Dict[str, Any]
    ) -> Generator[bytes, None, None]:
        """
        Stream synthesized audio chunks from Sopro.
        """
        if not self.model and not self.load_model():
            raise RuntimeError("Failed to load Sopro model")

        ref_audio = voice_profile.get("sample_path")
        if not ref_audio:
            clips = voice_profile.get("reference_clips") or []
            ref_audio = clips[0] if clips else None

        if not ref_audio or not Path(ref_audio).exists():
            raise RuntimeError("Reference audio not found for Sopro streaming")

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            wav = self.model.synthesize(text, ref_audio_path=str(ref_audio))
            sf.write(str(tmp_path), wav.detach().cpu().numpy(), 24000)
            yield tmp_path.read_bytes()
        finally:
            tmp_path.unlink(missing_ok=True)

    def load_model(self) -> bool:
        """
        Load Sopro model.
        """
        try:
            from sopro import SoproTTS
            logger.info("Loading Sopro model weights...")
            hf_token = os.getenv("HUGGINGFACE_TOKEN")
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            self.model = SoproTTS.from_pretrained(
                "samuel-vitorino/sopro",
                cache_dir=str(self.cache_dir),
                token=hf_token,
                device=self.device,
            )
            return True
        except ImportError:
            logger.error("Sopro package not installed. Run pip install git+https://github.com/samuel-vitorino/sopro")
            return False
        except Exception as e:
            logger.error(f"Failed to load Sopro model: {e}")
            return False
    
    def unload_model(self):
        if self.model:
            del self.model
            self.model = None
            if self.device == "mps":
                torch.mps.empty_cache()
            logger.info("Sopro model unloaded")
