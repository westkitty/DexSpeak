"""
Backend Unit Tests
==================
Tests for DexSpeak backend components.
"""
import os
import pytest
import pytest_asyncio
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


class TestChunkingTagBoundaries:
    """Ensure chunking does not split inline tags across chunks."""

    @pytest.mark.fast
    def test_chunker_preserves_tags(self):
        from api.routes.tts import chunk_text

        text = "Hello [pause=500] world. This is a longer sentence to force chunking."
        chunks = chunk_text(text, max_chars=20)

        for chunk in chunks:
            assert chunk.count("[") == chunk.count("]")
            open_idx = chunk.rfind("[")
            close_idx = chunk.rfind("]")
            assert open_idx <= close_idx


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
        
        # Normal audio - constrained to avoid outliers
        normal = (np.random.randn(1000) * 0.3).clip(-0.9, 0.9)
        assert not detect_clipping(normal)
        
        # Clipped audio
        clipped = np.ones(1000)  # All samples at maximum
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


class TestStitching:
    """Tests for audio stitching."""

    @pytest.mark.fast
    def test_stitching_outputs_valid_wav(self, tmp_path):
        import soundfile as sf
        from audio.stitching import stitch_chunks

        sr = 24000
        t = np.linspace(0, 0.25, int(sr * 0.25), endpoint=False)
        tone = 0.1 * np.sin(2 * np.pi * 440.0 * t)

        chunk1 = tmp_path / "c1.wav"
        chunk2 = tmp_path / "c2.wav"
        sf.write(chunk1, tone, sr)
        sf.write(chunk2, tone, sr)

        out_path = tmp_path / "out.wav"
        ok = stitch_chunks([chunk1, chunk2], out_path, crossfade_ms=50, silence_ms=20)
        assert ok
        assert out_path.exists()

        audio, out_sr = sf.read(out_path, dtype="float32")
        assert out_sr == sr
        duration = audio.shape[0] / float(out_sr)
        assert duration > 0.2
        assert duration < 1.0


# ============================================================================
# Queue Manager Tests
# ============================================================================

class TestQueueManager:
    """Tests for job queue management."""
    
    @pytest_asyncio.fixture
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
        from httpx import AsyncClient, ASGITransport
        from main import app
        
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data


class TestProvidersEndpoint:
    """Tests for /providers endpoint."""

    @pytest.mark.fast
    @pytest.mark.skip(reason="Requires app lifespan context for provider_registry initialization")
    @pytest.mark.asyncio
    async def test_providers_lists_expected(self):
        from httpx import AsyncClient, ASGITransport
        from main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test", follow_redirects=True) as client:
            response = await client.get("/providers")
        assert response.status_code == 200
        data = response.json()
        assert "sopro" in data
        assert "xtts" in data


class TestRenderSystemVoice:
    """Integration-style test for /tts/render using system voice (mocked)."""

    @pytest.mark.fast
    @pytest.mark.asyncio
    async def test_render_system_voice(self, tmp_path, monkeypatch):
        import soundfile as sf
        from httpx import AsyncClient, ASGITransport
        import main as backend_main
        from job_queue.manager import QueueManager

        backend_main.settings.app_support_dir = str(tmp_path)
        backend_main.app_state.queue_manager = QueueManager(backend_main.settings)
        await backend_main.app_state.queue_manager.initialize()

        def fake_run(cmd, capture_output=False, text=False, timeout=None):
            class Result:
                returncode = 0
                stderr = ""

            if "-o" in cmd:
                out_idx = cmd.index("-o") + 1
                Path(cmd[out_idx]).write_bytes(b"AIFF")
            if "afconvert" in cmd or "ffmpeg" in cmd:
                wav_path = Path(cmd[-1])
                sr = 24000
                t = np.linspace(0, 0.3, int(sr * 0.3), endpoint=False)
                tone = 0.1 * np.sin(2 * np.pi * 440.0 * t)
                sf.write(wav_path, tone, sr)
            return Result()

        monkeypatch.setattr("subprocess.run", fake_run)

        try:
            async with AsyncClient(transport=ASGITransport(app=backend_main.app), base_url="http://test", follow_redirects=True) as client:
                response = await client.post(
                    "/tts/render",
                    json={
                        "text": "Hello system",
                        "voice_id": "system-samantha",
                        "mode": "final",
                    },
                )
            assert response.status_code == 200
            data = response.json()
            assert data["status"] in {"completed", "queued"}
        finally:
            await backend_main.app_state.queue_manager.shutdown()
            backend_main.app_state.queue_manager = None


class TestRenderSoproSlow:
    """Slow integration test for /tts/render with Sopro provider."""

    @pytest.mark.slow
    def test_render_sopro_if_model_available(self, tmp_path):
        import json
        import time
        from fastapi.testclient import TestClient
        import main as backend_main
        from dexspeak.providers.sopro_provider import SoproProvider

        app_support = Path(os.getenv("DEXSPEAK_APP_SUPPORT_DIR", str(tmp_path)))
        backend_main.settings.app_support_dir = str(app_support)

        provider = SoproProvider(backend_main.settings)
        if not provider.is_model_downloaded():
            pytest.skip("Sopro model not available; set DEXSPEAK_APP_SUPPORT_DIR to a populated Models dir.")

        voice_id = "custom-sopro-test"
        voices_dir = backend_main.settings.get_voices_path() / voice_id
        voices_dir.mkdir(parents=True, exist_ok=True)

        ref_clip = Path(__file__).resolve().parents[1] / "tests" / "assets" / "ref_generic.wav"
        sample_path = voices_dir / "sample.wav"
        sample_path.write_bytes(ref_clip.read_bytes())

        index_path = backend_main.settings.get_voices_path() / "index.json"
        index = {"voices": {}}
        if index_path.exists():
            index = json.loads(index_path.read_text())

        index["voices"][voice_id] = {
            "id": voice_id,
            "name": "Sopro Test",
            "type": "custom",
            "provider": "sopro",
            "created_at": "now",
            "sample_path": str(sample_path),
            "reference_clips": [str(sample_path)],
            "consent_confirmed": True,
        }
        index_path.write_text(json.dumps(index, indent=2))

        with TestClient(backend_main.app) as client:
            response = client.post(
                "/tts/render",
                json={
                    "text": "Sopro slow test.",
                    "voice_id": voice_id,
                    "mode": "final",
                },
            )
            assert response.status_code == 200
            job = response.json()
            job_id = job["job_id"]

            for _ in range(120):
                status = client.get(f"/queue/jobs/{job_id}")
                if status.status_code != 200:
                    break
                data = status.json()
                if data["status"] == "completed":
                    audio = client.get(f"/queue/jobs/{job_id}/audio")
                    assert audio.status_code == 200
                    assert audio.content
                    return
                if data["status"] == "failed":
                    pytest.fail(f"Sopro job failed: {data.get('error')}")
                time.sleep(1)

        pytest.fail("Sopro job did not complete in time")


# ============================================================================
# Run Configuration
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
