#!/usr/bin/env python3
"""
Generate embeddings for all voices that don't have them yet.
"""
import sys
import os
sys.path.insert(0, os.path.expanduser("~/Library/Application Support/DexSpeak/backend-python"))

from pathlib import Path
from providers.xtts_provider import get_xtts_provider
import asyncio

class Settings:
    use_mps = True
    max_workers = 1
    chunk_max_chars = 500
    
    def get_app_support_path(self):
        return Path.home() / "Library/Application Support/DexSpeak"
    
    def get_models_path(self):
        return self.get_app_support_path() / "models"
    
    def get_cache_path(self):
        return self.get_app_support_path() / "cache"

async def main():
    settings = Settings()
    provider = get_xtts_provider(settings)
    
    voices_dir = settings.get_app_support_path() / "Voices"
    
    for voice_dir in voices_dir.glob("custom-*"):
        if not voice_dir.is_dir():
            continue
            
        sample_path = voice_dir / "sample.wav"
        embedding_path = voice_dir / "embedding.json"
        
        if not sample_path.exists():
            print(f"⚠️  {voice_dir.name}: No sample.wav")
            continue
            
        if embedding_path.exists():
            print(f"✓ {voice_dir.name}: Embedding exists")
            continue
        
        print(f"🔄 {voice_dir.name}: Generating embedding...")
        embedding = await provider.extract_speaker_embedding(
            sample_path,
            embedding_path
        )
        
        if embedding:
            print(f"✅ {voice_dir.name}: Embedding created")
        else:
            print(f"❌ {voice_dir.name}: Failed to create embedding")

if __name__ == "__main__":
    asyncio.run(main())
