"""
WebSocket Streaming TTS Routes
==============================
Real-time audio streaming for reduced perceived latency.
"""

import json
import asyncio
import uuid
from typing import Optional
from pathlib import Path
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from loguru import logger

router = APIRouter()


class TTSStreamSession:
    """Manages a streaming TTS session."""
    
    def __init__(self, websocket: WebSocket, session_id: str):
        self.websocket = websocket
        self.session_id = session_id
        self.is_active = True
        self.chunks_sent = 0
        self.total_chunks = 0
    
    async def send_status(self, status: str, data: dict = None):
        """Send status update to client."""
        message = {
            "type": "status",
            "status": status,
            "session_id": self.session_id,
            "timestamp": datetime.now().isoformat(),
            **(data or {}),
        }
        await self.websocket.send_json(message)
    
    async def send_audio_chunk(self, chunk_data: bytes, chunk_index: int, is_last: bool = False):
        """Send audio chunk to client."""
        import base64
        
        message = {
            "type": "audio_chunk",
            "chunk_index": chunk_index,
            "total_chunks": self.total_chunks,
            "is_last": is_last,
            "audio_base64": base64.b64encode(chunk_data).decode("utf-8"),
            "format": "wav",
        }
        await self.websocket.send_json(message)
        self.chunks_sent += 1
    
    async def send_error(self, error: str):
        """Send error to client."""
        message = {
            "type": "error",
            "error": error,
            "session_id": self.session_id,
        }
        await self.websocket.send_json(message)


@router.websocket("/stream")
async def stream_tts(websocket: WebSocket):
    """
    WebSocket endpoint for streaming TTS.
    
    Client sends:
    {
        "action": "synthesize",
        "text": "Hello world...",
        "voice_id": "system-samantha",
        "speed": 1.0
    }
    
    Server sends:
    - {"type": "status", "status": "starting", ...}
    - {"type": "audio_chunk", "chunk_index": 0, "audio_base64": "...", ...}
    - {"type": "audio_chunk", "chunk_index": 1, "is_last": true, ...}
    - {"type": "status", "status": "complete", ...}
    """
    await websocket.accept()
    session_id = f"stream-{uuid.uuid4().hex[:8]}"
    session = TTSStreamSession(websocket, session_id)
    
    logger.info(f"WebSocket stream connected: {session_id}")
    
    try:
        while session.is_active:
            # Receive message
            data = await websocket.receive_text()
            message = json.loads(data)
            
            action = message.get("action")
            
            if action == "synthesize":
                await handle_synthesize(session, message)
            elif action == "cancel":
                session.is_active = False
                await session.send_status("cancelled")
            elif action == "ping":
                await session.send_status("pong")
            else:
                await session.send_error(f"Unknown action: {action}")
    
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await session.send_error(str(e))
        except:
            pass
    finally:
        session.is_active = False


async def handle_synthesize(session: TTSStreamSession, message: dict):
    """Handle synthesis request with streaming response."""
    import subprocess
    import tempfile
    
    text = message.get("text", "")
    voice_id = message.get("voice_id", "system-samantha")
    speed = message.get("speed", 1.0)
    
    if not text:
        await session.send_error("No text provided")
        return
    
    await session.send_status("starting", {"text_length": len(text)})
    
    # Chunk the text for streaming
    from api.routes.tts import chunk_text
    chunks = chunk_text(text, max_chars=150)  # Smaller chunks for faster streaming
    session.total_chunks = len(chunks)
    
    await session.send_status("processing", {"chunk_count": len(chunks)})
    
    # Process each chunk
    for i, chunk_text in enumerate(chunks):
        if not session.is_active:
            break
        
        try:
            # Synthesize chunk
            audio_data = await synthesize_chunk_system(chunk_text, voice_id, speed)
            
            if audio_data:
                is_last = (i == len(chunks) - 1)
                await session.send_audio_chunk(audio_data, i, is_last)
                await session.send_status("chunk_complete", {
                    "chunk_index": i,
                    "chunks_remaining": len(chunks) - i - 1,
                })
        except Exception as e:
            logger.error(f"Chunk synthesis failed: {e}")
            await session.send_error(f"Failed to synthesize chunk {i}: {str(e)}")
    
    if session.is_active:
        await session.send_status("complete", {
            "chunks_sent": session.chunks_sent,
            "total_chunks": session.total_chunks,
        })


async def synthesize_chunk_system(text: str, voice_id: str, speed: float) -> Optional[bytes]:
    """Synthesize a single chunk using system voice."""
    import subprocess
    import tempfile
    from pathlib import Path
    
    voice_name = voice_id.replace("system-", "").title()
    rate_wpm = int(180 * speed)
    
    with tempfile.TemporaryDirectory() as tmpdir:
        aiff_path = Path(tmpdir) / "chunk.aiff"
        wav_path = Path(tmpdir) / "chunk.wav"
        
        # Generate with 'say'
        result = await asyncio.create_subprocess_exec(
            "say", "-v", voice_name, "-r", str(rate_wpm),
            "-o", str(aiff_path), text,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        await result.wait()
        
        if result.returncode != 0:
            return None
        
        # Convert to WAV
        result = await asyncio.create_subprocess_exec(
            "afconvert", "-f", "WAVE", "-d", "LEI16",
            str(aiff_path), str(wav_path),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        await result.wait()
        
        if wav_path.exists():
            return wav_path.read_bytes()
    
    return None
