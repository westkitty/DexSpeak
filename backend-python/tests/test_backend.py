"""
Backend Unit Tests
==================
Tests for DexSpeak backend components.
"""

import pytest
import asyncio
import tempfile
import numpy as np
from pathlib import Path


# ============================================================================
# Text Chunking Tests
# ============================================================================

class TestTextChunking:
    """Tests for text chunking in TTS routes."""
    
    def test_short_text_no_chunking(self):
        """Short text should not be chunked."""
        from api.routes.tts import chunk_text
        
        text = "Hello, this is a test."
        chunks = chunk_text(text, max_chars=200)
        
        assert len(chunks) == 1
        assert chunks[0] == text
    
    def test_long_text_split_on_sentence(self):
        """Long text should split on sentence boundaries."""
        from api.routes.tts import chunk_text
        
        text = "First sentence. Second sentence. Third sentence. Fourth sentence."
        chunks = chunk_text(text, max_chars=40)
        
        assert len(chunks) >= 2
        # Each chunk should end with a sentence
        for chunk in chunks[:-1]:
            assert chunk.rstrip().endswith('.')
    
    def test_chunk_respects_max_chars(self):
        """Chunks should not exceed max_chars significantly."""
        from api.routes.tts import chunk_text
        
        text = "This is a sentence. " * 50
        chunks = chunk_text(text, max_chars=100)
        
        for chunk in chunks:
            # Allow some overflow for finding split points
            assert len(chunk) <= 120
    
    def test_empty_text(self):
        """Empty text should return empty list or single empty string."""
        from api.routes.tts import chunk_text
        
        chunks = chunk_text("", max_chars=200)
        assert len(chunks) <= 1
    
    def test_text_with_inline_tags(self):
        """Text with inline tags should be handled."""
        from api.routes.tts import chunk_text
        
        text = "Hello [pause=500] world. How are [rate=1.2] you today?"
        chunks = chunk_text(text, max_chars=50)
        
        # Tags should be preserved
        full_text = " ".join(chunks)
        assert "[pause=500]" in full_text or "pause=500" in full_text


class TestInlineTagParsing:
    """Tests for SSML-like tag parsing."""
    
    def test_pause_tag(self):
        """[pause=ms] tag should create pause segment."""
        from api.routes.tts import parse_inline_tags
        
        segments = parse_inline_tags("Hello [pause=500] world")
        
        assert len(segments) == 3
        assert segments[0]["text"] == "Hello"
        assert segments[1].get("pause_ms") == 500
        assert segments[2]["text"] == "world"
    
    def test_rate_tag(self):
        """[rate=x] tag should set rate parameter."""
        from api.routes.tts import parse_inline_tags
        
        segments = parse_inline_tags("Normal [rate=1.5] fast speech")
        
        assert len(segments) >= 2
        fast_segment = next(s for s in segments if s.get("rate"))
        assert fast_segment["rate"] == 1.5
    
    def test_no_tags(self):
        """Text without tags should return single segment."""
        from api.routes.tts import parse_inline_tags
        
        segments = parse_inline_tags("Just plain text here")
        
        assert len(segments) == 1
        assert segments[0]["text"] == "Just plain text here"


# ============================================================================
# Audio Processing Tests
# ============================================================================

class TestAudioCleaner:
    """Tests for audio processing utilities."""
    
    def test_trim_silence(self):
        """Silence trimming should remove quiet portions."""
        from audio.cleaner import trim_silence
        
        sr = 22050
        # Create audio with silence at start and end
        silence = np.zeros(sr)  # 1 second silence
        speech = np.random.randn(sr) * 0.5  # 1 second "speech"
        audio = np.concatenate([silence, speech, silence])
        
        trimmed = trim_silence(audio, sr, top_db=20)
        
        # Should be shorter than original
        assert len(trimmed) < len(audio)
    
    def test_normalize_loudness(self):
        """Loudness normalization should adjust levels."""
        from audio.cleaner import normalize_loudness
        
        sr = 22050
        # Quiet audio
        audio = np.random.randn(sr) * 0.01
        
        normalized = normalize_loudness(audio, sr, target_lufs=-16.0)
        
        # Should be louder
        assert np.abs(normalized).max() > np.abs(audio).max()
    
    def test_detect_clipping(self):
        """Clipping detection should identify clipped audio."""
        from audio.cleaner import detect_clipping
        
        # Normal audio
        normal = np.random.randn(1000) * 0.5
        assert not detect_clipping(normal)
        
        # Clipped audio
        clipped = np.clip(np.random.randn(1000) * 2, -1, 1)
        clipped[100] = 1.0  # Ensure at least one sample at limit
        assert detect_clipping(clipped, threshold=0.99)
    
    def test_quality_score_calculation(self):
        """Quality score should return reasonable values."""
        from audio.cleaner import calculate_quality_score
        import soundfile as sf
        
        # Create a test audio file
        sr = 22050
        audio = np.random.randn(sr * 10) * 0.3  # 10 seconds
        
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            sf.write(f.name, audio, sr)
            result = calculate_quality_score(Path(f.name))
        
        assert "quality_score" in result
        assert 0.0 <= result["quality_score"] <= 1.0
        assert "duration_seconds" in result
        assert result["duration_seconds"] > 9.0  # ~10 seconds


# ============================================================================
# Queue Manager Tests
# ============================================================================

class TestQueueManager:
    """Tests for job queue management."""
    
    @pytest.fixture
    async def queue_manager(self, tmp_path):
        """Create a temporary queue manager."""
        from job_queue.manager import QueueManager
        
        class MockSettings:
            max_workers = 1
            use_mps = False
            chunk_max_chars = 200
            
            def get_app_support_path(self):
                return tmp_path
            
            def get_models_path(self):
                return tmp_path / "Models"
            
            def get_voices_path(self):
                return tmp_path / "Voices"
            
            def get_cache_path(self):
                return tmp_path / "Cache"
            
            def get_logs_path(self):
                return tmp_path / "Logs"
        
        manager = QueueManager(MockSettings())
        await manager.initialize()
        yield manager
        await manager.shutdown()
    
    @pytest.mark.asyncio
    async def test_enqueue_job(self, queue_manager):
        """Jobs should be enqueued successfully."""
        job = {
            "id": "test-job-1",
            "voice_id": "system-samantha",
            "text": "Hello world",
            "chunks": [{"text": "Hello world", "index": 0}],
            "chunk_count": 1,
        }
        
        position = await queue_manager.enqueue(job)
        
        assert position >= 1
        assert queue_manager.pending_count >= 1
    
    @pytest.mark.asyncio
    async def test_get_job(self, queue_manager):
        """Should retrieve job by ID."""
        job = {
            "id": "test-job-2",
            "voice_id": "system-alex",
            "text": "Test text",
            "chunks": [{"text": "Test text", "index": 0}],
            "chunk_count": 1,
        }
        
        await queue_manager.enqueue(job)
        retrieved = await queue_manager.get_job("test-job-2")
        
        assert retrieved is not None
        assert retrieved["id"] == "test-job-2"
        assert retrieved["voice_id"] == "system-alex"
    
    @pytest.mark.asyncio
    async def test_cancel_job(self, queue_manager):
        """Pending jobs should be cancellable."""
        job = {
            "id": "test-job-3",
            "voice_id": "system-samantha",
            "text": "Cancel me",
            "chunks": [{"text": "Cancel me", "index": 0}],
            "chunk_count": 1,
        }
        
        await queue_manager.enqueue(job)
        success = await queue_manager.cancel_job("test-job-3")
        
        assert success
        
        retrieved = await queue_manager.get_job("test-job-3")
        assert retrieved["status"] == "cancelled"


# ============================================================================
# Voice Profile Tests
# ============================================================================

class TestVoiceProfile:
    """Tests for voice profile management."""
    
    def test_voice_index_persistence(self, tmp_path):
        """Voice index should persist to file."""
        import json
        
        index_path = tmp_path / "index.json"
        
        # Write index
        index = {
            "voices": {
                "custom-test": {
                    "id": "custom-test",
                    "name": "Test Voice",
                    "type": "custom",
                }
            }
        }
        with open(index_path, "w") as f:
            json.dump(index, f)
        
        # Read back
        with open(index_path) as f:
            loaded = json.load(f)
        
        assert loaded["voices"]["custom-test"]["name"] == "Test Voice"


# ============================================================================
# Integration Tests
# ============================================================================

class TestHealthEndpoint:
    """Tests for health check endpoint."""
    
    @pytest.mark.asyncio
    async def test_health_returns_ok(self):
        """Health endpoint should return healthy status."""
        from fastapi.testclient import TestClient
        from main import app
        
        # Note: This requires the app to be importable
        # In practice, run with: pytest --import-mode=importlib
        client = TestClient(app)
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data


# ============================================================================
# Run Configuration
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
