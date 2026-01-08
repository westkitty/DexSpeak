"""
XTTS v2 Voice Cloning Provider
==============================
Local voice cloning using Coqui XTTS v2 model.
Runs on Apple Silicon using MPS acceleration when available.
"""

import os
import json
import asyncio
import hashlib
from pathlib import Path
from typing import Optional, List, Tuple
from datetime import datetime

import torch
import numpy as np
from loguru import logger


class XTTSProvider:
    """
    Voice cloning provider using XTTS v2.
    
    Supports:
    - Speaker embedding extraction from reference audio
    - Text-to-speech synthesis with cloned voice
    - Chunked processing for long text
    - MPS acceleration on Apple Silicon
    """
    
    MODEL_NAME = "XTTS-v2"
    MODEL_REPO = "coqui/XTTS-v2"
    
    def __init__(self, settings):
        self.settings = settings
        self.model = None
        self.config = None
        self.device = "cpu"
        self._lock = asyncio.Lock()
        
        # Determine device
        if settings.use_mps and torch.backends.mps.is_available():
            self.device = "mps"
            logger.info("Using MPS (Metal Performance Shaders) for inference")
        else:
            self.device = "cpu"
            logger.info(f"Using CPU for inference with {settings.max_workers} threads")
            torch.set_num_threads(settings.max_workers)
    
    @property
    def model_path(self) -> Path:
        return self.settings.get_models_path() / self.MODEL_NAME
    
    @property
    def is_model_downloaded(self) -> bool:
        """Check if model files exist."""
        model_file = self.model_path / "model.pth"
        config_file = self.model_path / "config.json"
        return model_file.exists() and config_file.exists()
    
    async def download_model(self, progress_callback=None) -> bool:
        """
        Download XTTS v2 model from Hugging Face.
        
        Args:
            progress_callback: Optional callback(downloaded, total) for progress
            
        Returns:
            True if successful
        """
        logger.info(f"Downloading XTTS v2 model to {self.model_path}")
        
        try:
            from huggingface_hub import snapshot_download
            
            # Download model files
            snapshot_download(
                repo_id=self.MODEL_REPO,
                local_dir=str(self.model_path),
                local_dir_use_symlinks=False,
            )
            
            logger.info("Model download complete")
            return True
            
        except Exception as e:
            logger.error(f"Model download failed: {e}")
            return False
    
    async def load_model(self) -> bool:
        """Load the XTTS model into memory."""
        if self.model is not None:
            return True
        
        if not self.is_model_downloaded:
            logger.error("Model not downloaded. Call download_model() first.")
            return False
        
        async with self._lock:
            if self.model is not None:  # Double-check after acquiring lock
                return True
            
            try:
                logger.info("Loading XTTS v2 model...")
                
                from TTS.tts.configs.xtts_config import XttsConfig
                from TTS.tts.models.xtts import Xtts
                
                # Load config
                config_path = self.model_path / "config.json"
                self.config = XttsConfig()
                self.config.load_json(str(config_path))
                
                # Load model
                self.model = Xtts.init_from_config(self.config)
                self.model.load_checkpoint(
                    self.config,
                    checkpoint_dir=str(self.model_path),
                    use_deepspeed=False,
                )
                
                # Move to device
                if self.device == "mps":
                    self.model = self.model.to("mps")
                else:
                    self.model = self.model.cpu()
                
                self.model.eval()
                
                logger.info(f"XTTS v2 model loaded on {self.device}")
                return True
                
            except Exception as e:
                logger.error(f"Failed to load model: {e}")
                self.model = None
                self.config = None
                return False
    
    def unload_model(self):
        """Unload the model to free memory."""
        if self.model is not None:
            del self.model
            self.model = None
            self.config = None
            
            # Clear MPS cache if using Metal
            if self.device == "mps":
                torch.mps.empty_cache()
            
            logger.info("Model unloaded")
    
    async def extract_speaker_embedding(
        self,
        audio_path: Path,
        save_path: Optional[Path] = None,
    ) -> Optional[dict]:
        """
        Extract speaker embedding from reference audio.
        
        Args:
            audio_path: Path to reference audio file
            save_path: Optional path to save embedding
            
        Returns:
            Speaker embedding dict or None on error
        """
        if not await self.load_model():
            return None
        
        try:
            import librosa
            
            logger.info(f"Extracting speaker embedding from {audio_path}")
            
            # Load and preprocess audio
            audio, sr = librosa.load(audio_path, sr=22050)
            
            # Limit to first 60 seconds for memory efficiency
            max_samples = 60 * sr
            if len(audio) > max_samples:
                audio = audio[:max_samples]
                logger.info("Audio truncated to 60 seconds for embedding")
            
            # Get speaker conditioning
            gpt_cond_latent, speaker_embedding = self.model.get_conditioning_latents(
                audio_path=[str(audio_path)],
            )
            
            # Create embedding dict
            embedding = {
                "model": self.MODEL_NAME,
                "audio_file": str(audio_path),
                "audio_duration": len(audio) / sr,
                "created_at": datetime.now().isoformat(),
                "gpt_cond_latent": gpt_cond_latent.cpu().numpy().tolist(),
                "speaker_embedding": speaker_embedding.cpu().numpy().tolist(),
            }
            
            # Save if path provided
            if save_path:
                save_path.parent.mkdir(parents=True, exist_ok=True)
                with open(save_path, "w") as f:
                    json.dump(embedding, f)
                logger.info(f"Speaker embedding saved to {save_path}")
            
            return embedding
            
        except Exception as e:
            logger.error(f"Failed to extract speaker embedding: {e}")
            return None
    
    async def synthesize(
        self,
        text: str,
        voice_embedding: dict,
        output_path: Path,
        language: str = "en",
        speed: float = 1.0,
    ) -> Optional[Path]:
        """
        Synthesize speech using a cloned voice.
        
        Args:
            text: Text to synthesize
            voice_embedding: Speaker embedding from extract_speaker_embedding
            output_path: Path to save output audio
            language: Language code (default: "en")
            speed: Speech rate multiplier
            
        Returns:
            Output path or None on error
        """
        if not await self.load_model():
            return None
        
        try:
            import soundfile as sf
            
            logger.info(f"Synthesizing {len(text)} characters")
            
            # Reconstruct tensors from embedding
            gpt_cond_latent = torch.tensor(
                voice_embedding["gpt_cond_latent"],
                device=self.device,
            )
            speaker_embedding = torch.tensor(
                voice_embedding["speaker_embedding"],
                device=self.device,
            )
            
            # Chunk text if needed
            chunks = self._chunk_text(text, self.settings.chunk_max_chars)
            logger.info(f"Processing {len(chunks)} chunks")
            
            # Generate audio for each chunk
            audio_chunks = []
            
            for i, chunk in enumerate(chunks):
                logger.debug(f"Synthesizing chunk {i+1}/{len(chunks)}: {chunk[:50]}...")
                
                # Generate
                output = self.model.inference(
                    text=chunk,
                    language=language,
                    gpt_cond_latent=gpt_cond_latent,
                    speaker_embedding=speaker_embedding,
                    speed=speed,
                )
                
                audio_chunks.append(output["wav"])
            
            # Stitch chunks with small silence
            final_audio = self._stitch_audio(
                audio_chunks,
                sample_rate=22050,
                silence_ms=50,
            )
            
            # Save
            output_path.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(output_path), final_audio, 22050)
            
            logger.info(f"Audio saved to {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Synthesis failed: {e}")
            return None
    
    def _chunk_text(self, text: str, max_chars: int) -> List[str]:
        """Split text into chunks for processing."""
        import re
        
        if len(text) <= max_chars:
            return [text.strip()]
        
        chunks = []
        remaining = text.strip()
        
        # Patterns for splitting
        sentence_pattern = re.compile(r'([.!?]+)\s+')
        clause_pattern = re.compile(r'([,;:—])\s+')
        
        while remaining:
            if len(remaining) <= max_chars:
                chunks.append(remaining)
                break
            
            chunk = remaining[:max_chars]
            
            # Find best split point
            sentence_match = None
            for match in sentence_pattern.finditer(chunk):
                sentence_match = match
            
            if sentence_match and sentence_match.end() > max_chars * 0.4:
                split_point = sentence_match.end()
            else:
                clause_match = None
                for match in clause_pattern.finditer(chunk):
                    clause_match = match
                
                if clause_match and clause_match.end() > max_chars * 0.5:
                    split_point = clause_match.end()
                else:
                    last_space = chunk.rfind(' ')
                    if last_space > max_chars * 0.5:
                        split_point = last_space + 1
                    else:
                        split_point = max_chars
            
            chunks.append(remaining[:split_point].strip())
            remaining = remaining[split_point:].strip()
        
        return chunks
    
    def _stitch_audio(
        self,
        chunks: List[np.ndarray],
        sample_rate: int,
        silence_ms: int = 50,
    ) -> np.ndarray:
        """Stitch audio chunks with silence between them."""
        if not chunks:
            return np.array([])
        
        if len(chunks) == 1:
            return chunks[0]
        
        # Create silence
        silence_samples = int(sample_rate * silence_ms / 1000)
        silence = np.zeros(silence_samples, dtype=np.float32)
        
        # Stitch
        result = []
        for i, chunk in enumerate(chunks):
            result.append(chunk)
            if i < len(chunks) - 1:
                result.append(silence)
        
        return np.concatenate(result)
    
    async def get_status(self) -> dict:
        """Get provider status."""
        return {
            "name": "XTTS v2",
            "model_downloaded": self.is_model_downloaded,
            "model_loaded": self.model is not None,
            "device": self.device,
            "model_path": str(self.model_path),
        }


# Singleton instance
_provider: Optional[XTTSProvider] = None


def get_xtts_provider(settings) -> XTTSProvider:
    """Get or create XTTS provider singleton."""
    global _provider
    if _provider is None:
        _provider = XTTSProvider(settings)
    return _provider
