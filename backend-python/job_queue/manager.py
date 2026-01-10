"""
Job Queue Manager
=================
Manages TTS job queue with SQLite persistence and worker processing.
"""

import os
import json
import asyncio
import aiosqlite
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
from loguru import logger


class QueueManager:
    """
    Manages the TTS job queue with persistent storage.
    
    Jobs are stored in SQLite for persistence across restarts.
    Workers process jobs asynchronously.
    """
    
    def __init__(self, settings):
        self.settings = settings
        self.db_path = settings.get_app_support_path() / "queue.db"
        self.db: Optional[aiosqlite.Connection] = None
        self.workers: List[asyncio.Task] = []
        self.is_running = False
        self._lock = asyncio.Lock()
        
        # Counters (updated from DB on init)
        self.pending_count = 0
        self.processing_count = 0
        self.completed_count = 0
        self.failed_count = 0
    
    async def initialize(self):
        """Initialize the database and start workers."""
        logger.info(f"Initializing queue manager with database: {self.db_path}")
        
        # Connect to SQLite
        self.db = await aiosqlite.connect(self.db_path)
        self.db.row_factory = aiosqlite.Row
        
        # Create tables
        await self.db.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                voice_id TEXT NOT NULL,
                text TEXT NOT NULL,
                text_preview TEXT,
                text_length INTEGER,
                chunks TEXT,  -- JSON array
                chunk_count INTEGER DEFAULT 0,
                chunks_completed INTEGER DEFAULT 0,
                status TEXT DEFAULT 'pending',
                priority INTEGER DEFAULT 0,
                created_at TEXT,
                started_at TEXT,
                completed_at TEXT,
                error TEXT,
                output_path TEXT,
                params TEXT  -- JSON object
            )
        """)
        
        await self.db.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)
        """)
        
        await self.db.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_priority ON jobs(priority DESC, created_at ASC)
        """)
        
        await self.db.commit()
        
        # Reset any jobs that were processing when we shut down
        await self.db.execute(
            "UPDATE jobs SET status = 'pending' WHERE status = 'processing'"
        )
        await self.db.commit()
        
        # Update counters
        await self._update_counters()
        
        # Start workers
        self.is_running = True
        for i in range(self.settings.max_workers):
            worker = asyncio.create_task(self._worker_loop(i))
            self.workers.append(worker)
        
        logger.info(f"Queue manager initialized with {len(self.workers)} workers")
    
    async def shutdown(self):
        """Shutdown workers and close database."""
        logger.info("Shutting down queue manager...")
        
        self.is_running = False
        
        # Cancel workers
        for worker in self.workers:
            worker.cancel()
            try:
                await worker
            except asyncio.CancelledError:
                pass
        
        self.workers.clear()
        
        # Close database
        if self.db:
            await self.db.close()
            self.db = None
        
        logger.info("Queue manager shutdown complete")
    
    async def _update_counters(self):
        """Update job count statistics from database."""
        if not self.db:
            return
        
        async with self.db.execute(
            "SELECT status, COUNT(*) as count FROM jobs GROUP BY status"
        ) as cursor:
            counts = {"pending": 0, "processing": 0, "completed": 0, "failed": 0, "cancelled": 0}
            async for row in cursor:
                counts[row["status"]] = row["count"]
            
            self.pending_count = counts["pending"]
            self.processing_count = counts["processing"]
            self.completed_count = counts["completed"]
            self.failed_count = counts["failed"] + counts["cancelled"]
    
    async def enqueue(self, job: Dict[str, Any]) -> int:
        """
        Add a job to the queue.
        
        Returns the position in queue.
        """
        if not self.db:
            raise RuntimeError("Queue manager not initialized")
        
        async with self._lock:
            await self.db.execute(
                """
                INSERT INTO jobs (
                    id, voice_id, text, text_preview, text_length,
                    chunks, chunk_count, chunks_completed, status,
                    priority, created_at, params
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job["id"],
                    job["voice_id"],
                    job["text"],
                    job.get("text_preview", job["text"][:100]),
                    job.get("text_length", len(job["text"])),
                    json.dumps(job.get("chunks", [])),
                    job.get("chunk_count", 0),
                    0,
                    "pending",
                    job.get("priority", 0),
                    job.get("created_at", datetime.now().isoformat()),
                    json.dumps(job.get("params", {})),
                )
            )
            await self.db.commit()
            
            # Get position
            async with self.db.execute(
                "SELECT COUNT(*) as count FROM jobs WHERE status = 'pending'"
            ) as cursor:
                row = await cursor.fetchone()
                position = row["count"] if row else 1
            
            await self._update_counters()
            
            logger.info(f"Job {job['id']} enqueued at position {position}")
            return position
    
    async def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get a job by ID."""
        if not self.db:
            return None
        
        async with self.db.execute(
            "SELECT * FROM jobs WHERE id = ?", (job_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            
            return self._row_to_dict(row)
    
    async def get_status(self) -> Dict[str, Any]:
        """Get full queue status with job list."""
        if not self.db:
            return {
                "pending": 0,
                "processing": 0,
                "completed": 0,
                "failed": 0,
                "jobs": [],
            }
        
        await self._update_counters()
        
        jobs = []
        async with self.db.execute(
            """
            SELECT * FROM jobs 
            WHERE status IN ('pending', 'processing')
            ORDER BY 
                CASE status WHEN 'processing' THEN 0 ELSE 1 END,
                priority DESC, 
                created_at ASC
            LIMIT 100
            """
        ) as cursor:
            async for row in cursor:
                jobs.append(self._row_to_dict(row))
        
        # Also include recent completed/failed
        async with self.db.execute(
            """
            SELECT * FROM jobs 
            WHERE status IN ('completed', 'failed', 'cancelled')
            ORDER BY completed_at DESC
            LIMIT 20
            """
        ) as cursor:
            async for row in cursor:
                jobs.append(self._row_to_dict(row))
        
        return {
            "pending": self.pending_count,
            "processing": self.processing_count,
            "completed": self.completed_count,
            "failed": self.failed_count,
            "jobs": jobs,
        }
    
    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a job if it's pending or processing."""
        if not self.db:
            return False
        
        result = await self.db.execute(
            """
            UPDATE jobs 
            SET status = 'cancelled', completed_at = ?
            WHERE id = ? AND status IN ('pending', 'processing')
            """,
            (datetime.now().isoformat(), job_id)
        )
        await self.db.commit()
        
        if result.rowcount > 0:
            await self._update_counters()
            logger.info(f"Job {job_id} cancelled")
            return True
        return False
    
    async def retry_job(self, job_id: str) -> bool:
        """Retry a failed job."""
        if not self.db:
            return False
        
        result = await self.db.execute(
            """
            UPDATE jobs 
            SET status = 'pending', 
                started_at = NULL, 
                completed_at = NULL, 
                error = NULL,
                chunks_completed = 0
            WHERE id = ? AND status IN ('failed', 'cancelled')
            """,
            (job_id,)
        )
        await self.db.commit()
        
        if result.rowcount > 0:
            await self._update_counters()
            logger.info(f"Job {job_id} queued for retry")
            return True
        return False
    
    async def clear_finished(self) -> int:
        """Clear completed and failed jobs."""
        if not self.db:
            return 0
        
        result = await self.db.execute(
            "DELETE FROM jobs WHERE status IN ('completed', 'failed', 'cancelled')"
        )
        await self.db.commit()
        
        count = result.rowcount
        await self._update_counters()
        logger.info(f"Cleared {count} finished jobs")
        return count
    
    async def _worker_loop(self, worker_id: int):
        """Worker loop that processes jobs from the queue."""
        logger.info(f"Worker {worker_id} started")
        
        while self.is_running:
            try:
                # Get next pending job
                job = await self._get_next_job()
                
                if job:
                    await self._process_job(job, worker_id)
                else:
                    # No jobs, wait a bit
                    await asyncio.sleep(0.5)
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker {worker_id} error: {e}")
                await asyncio.sleep(1)
        
        logger.info(f"Worker {worker_id} stopped")
    
    async def _get_next_job(self) -> Optional[Dict[str, Any]]:
        """Get the next pending job and mark it as processing."""
        if not self.db:
            return None
        
        async with self._lock:
            # Get highest priority pending job
            async with self.db.execute(
                """
                SELECT * FROM jobs 
                WHERE status = 'pending'
                ORDER BY priority DESC, created_at ASC
                LIMIT 1
                """
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                
                job = self._row_to_dict(row)
            
            # Mark as processing
            await self.db.execute(
                "UPDATE jobs SET status = 'processing', started_at = ? WHERE id = ?",
                (datetime.now().isoformat(), job["id"])
            )
            await self.db.commit()
            await self._update_counters()
            
            return job
    
    async def _process_job(self, job: Dict[str, Any], worker_id: int):
        """Process a single TTS job."""
        job_id = job["id"]
        logger.info(f"Worker {worker_id} processing job {job_id}")
        
        try:
            # Get provider from registry
            from main import app_state
            
            # Fetch voice profile to determine provider
            from api.routes.voices import load_voice_index
            index = load_voice_index()
            voice = index.get("voices", {}).get(job["voice_id"])
            
            if not voice and job["voice_id"].startswith("system-"):
                final_wav = await self._process_system_voice_job(job)
            elif not voice:
                raise RuntimeError(f"Voice {job['voice_id']} not found")
            else:
                provider_name = voice.get("provider", "xtts")
                provider = app_state.provider_registry.get_provider(provider_name)
                
                if not provider:
                    # Fallback to XTTS
                    provider = app_state.provider_registry.get_provider("xtts")
                
                # Process chunks
                chunks = job.get("chunks", [])
                output_dir = self.settings.get_cache_path() / "jobs" / job["id"]
                output_dir.mkdir(parents=True, exist_ok=True)
                
                chunk_files = []
                for i, chunk in enumerate(chunks):
                    chunk_path = output_dir / f"chunk_{i}.wav"
                    result = await provider.synthesize(
                        text=chunk["text"],
                        voice_profile=voice,
                        params=job.get("params", {}),
                        out_path=chunk_path
                    )
                    
                    if result.get("status") == "completed":
                        chunk_files.append(chunk_path)
                        # Update progress in DB if needed
                    else:
                        raise RuntimeError(f"Chunk {i} failed: {result.get('message')}")
                
                # Stitch chunks
                if len(chunk_files) > 1:
                    from audio.stitching import stitch_chunks
                    final_wav = output_dir / "output.wav"
                    stitched = stitch_chunks(chunk_files, final_wav)
                    if not stitched or not final_wav.exists():
                        raise RuntimeError("Chunk stitching failed")
                elif len(chunk_files) == 1:
                    # Just one chunk, move it to output.wav
                    import shutil
                    final_wav = output_dir / "output.wav"
                    shutil.copy2(chunk_files[0], final_wav)
                else:
                    raise RuntimeError("No chunks synthesized")
            
            self._validate_output_audio(final_wav)
            
            # Finalize to Renders folder
            await self._finalize_output(job["id"], final_wav, job["text"])
            
            # Mark as completed
            await self.db.execute(
                """
                UPDATE jobs 
                SET status = 'completed', 
                    completed_at = ?,
                    chunks_completed = chunk_count
                WHERE id = ?
                """,
                (datetime.now().isoformat(), job_id)
            )
            await self.db.commit()
            await self._update_counters()
            
            logger.info(f"Job {job_id} completed")
            
        except Exception as e:
            logger.error(f"Job {job_id} failed: {e}")
            
            await self.db.execute(
                """
                UPDATE jobs 
                SET status = 'failed', 
                    completed_at = ?,
                    error = ?
                WHERE id = ?
                """,
                (datetime.now().isoformat(), str(e), job_id)
            )
            await self.db.commit()
            await self._update_counters()

    def _get_safe_text_preview(self, text: str, length: int = 30) -> str:
        """Create a filesystem-safe filename from text."""
        import re
        # Keep only alphanumeric and spaces, then replace spaces with underscores
        safe = re.sub(r'[^a-zA-Z0-9\s]', '', text[:100])
        safe = safe.strip().replace(' ', '_')
        return safe[:length] if safe else "speech"

    def _validate_output_audio(self, wav_path: Path, min_bytes: int = 1024) -> None:
        """Ensure the output WAV is non-empty and readable."""
        if not wav_path.exists():
            raise RuntimeError("Output file was not created")
        
        size = wav_path.stat().st_size
        if size <= 44 or size < min_bytes:
            raise RuntimeError(f"Output file too small ({size} bytes)")
        
        try:
            import wave
            with wave.open(str(wav_path), "rb") as wav_file:
                if wav_file.getnframes() == 0:
                    raise RuntimeError("Output WAV contains no audio frames")
        except wave.Error as exc:
            raise RuntimeError(f"Output WAV is invalid: {exc}") from exc

    async def _finalize_output(self, job_id: str, temp_wav_path: Path, text: str):
        """Move output to the user-friendly Renders directory with a readable name."""
        import shutil
        
        renders_dir = self.settings.get_renders_path()
        
        # Create readable filename
        safe_text = self._get_safe_text_preview(text)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        final_filename = f"{safe_text}_{timestamp}.wav"
        final_path = renders_dir / final_filename
        
        # Copy to final location
        shutil.copy2(temp_wav_path, final_path)
        
        # Update job with the user-friendly path
        await self.db.execute(
            "UPDATE jobs SET output_path = ? WHERE id = ?",
            (str(final_path), job_id)
        )
        logger.info(f"Final output saved to: {final_path}")
    
    async def _process_system_voice_job(self, job: Dict[str, Any]):
        """Process a job using macOS system voice."""
        import subprocess
        
        voice_name = job["voice_id"].replace("system-", "").title()
        params = job.get("params", {})
        
        # Create output directory
        output_dir = self.settings.get_cache_path() / "jobs" / job["id"]
        output_dir.mkdir(parents=True, exist_ok=True)
        
        aiff_path = output_dir / "output.aiff"
        wav_path = output_dir / "output.wav"

        if os.getenv("DEXSPEAK_TEST_MODE") == "1":
            import numpy as np
            import soundfile as sf
            duration = 0.3
            sr = params.get("sample_rate", 24000)
            t = np.linspace(0, duration, int(sr * duration), endpoint=False)
            tone = 0.1 * np.sin(2 * np.pi * 440.0 * t)
            sf.write(str(wav_path), tone, sr)
            return wav_path
        
        # Generate with 'say' command
        rate_wpm = int(180 * params.get("speed", 1.0))
        
        result = subprocess.run(
            [
                "say",
                "-v", voice_name,
                "-r", str(rate_wpm),
                "-o", str(aiff_path),
                job["text"],
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(f"System voice synthesis failed: {detail}")
        
        # Convert to WAV
        result = subprocess.run(
            ["afconvert", "-f", "WAVE", "-d", "LEI16", str(aiff_path), str(wav_path)],
            capture_output=True,
            timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Audio conversion failed: {result.stderr}")
        
        # Clean up AIFF
        aiff_path.unlink(missing_ok=True)
        
        if not wav_path.exists():
            raise RuntimeError("Audio conversion failed")
        return wav_path
    
    async def _process_xtts_job(self, job: Dict[str, Any]):
        """Process a job using XTTS v2 voice cloning."""
        from providers.xtts_provider import get_xtts_provider
        from pathlib import Path
        
        voice_id = job["voice_id"]
        text = job["text"]
        params = job.get("params", {})
        
        # Get XTTS provider
        provider = get_xtts_provider(self.settings)
        
        # Get voice sample audio file
        voice_dir = self.settings.get_app_support_path() / "Voices" / voice_id
        sample_path = voice_dir / "sample.wav"
        
        if not sample_path.exists():
            raise RuntimeError(
                f"Voice sample not found for {voice_id} at {sample_path}"
            )
        
        # Create output directory
        output_dir = self.settings.get_cache_path() / "jobs" / job["id"]
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "output.wav"
        
        # Synthesize directly from audio file - no embedding needed!
        result = await provider.synthesize(
            text=text,
            speaker_wav=sample_path,
            output_path=output_path,
            language=params.get("language", "en"),
            speed=params.get("speed", 1.0),
        )
        
        if result is None:
            raise RuntimeError("XTTS synthesis failed - check backend logs for details")
        
        # Update job with output path
        await self._finalize_output(job["id"], output_path, job["text"])
    
    def _row_to_dict(self, row: aiosqlite.Row) -> Dict[str, Any]:
        """Convert a database row to a dictionary."""
        result = dict(row)
        
        # Parse JSON fields
        if result.get("chunks"):
            result["chunks"] = json.loads(result["chunks"])
        if result.get("params"):
            result["params"] = json.loads(result["params"])
        
        # Calculate progress
        chunk_count = result.get("chunk_count", 0)
        chunks_completed = result.get("chunks_completed", 0)
        if chunk_count > 0:
            result["progress_percent"] = (chunks_completed / chunk_count) * 100
        else:
            result["progress_percent"] = 0
        
        return result
