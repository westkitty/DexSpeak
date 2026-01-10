#!/usr/bin/env python3
"""
Smoke render test for DexSpeak.
Starts the backend, enqueues a system voice render, and verifies output.
"""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path


def get_free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def http_json(method: str, url: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wait_for_health(base_url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("Backend did not become healthy in time")


def wait_for_job(base_url: str, job_id: str, timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = http_json("GET", f"{base_url}/queue/jobs/{job_id}")
        status = job.get("status")
        if status == "completed":
            return job
        if status in {"failed", "cancelled"}:
            raise RuntimeError(f"Job failed with status {status}: {job.get('error')}")
        time.sleep(0.5)
    raise RuntimeError("Job did not complete in time")


def is_relative_to(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
        return True
    except ValueError:
        return False


def validate_wav(path: Path, min_bytes: int = 1024) -> None:
    if not path.exists():
        raise RuntimeError(f"Output file missing: {path}")
    size = path.stat().st_size
    if size <= 44 or size < min_bytes:
        raise RuntimeError(f"Output file too small ({size} bytes)")
    with wave.open(str(path), "rb") as wav_file:
        if wav_file.getnframes() == 0:
            raise RuntimeError("Output WAV contains no audio frames")


def main() -> int:
    backend_root = Path(__file__).resolve().parents[1]
    app_support_dir = backend_root / ".smoke_appsupport"
    app_support_dir.mkdir(parents=True, exist_ok=True)

    port = get_free_port()
    base_url = f"http://127.0.0.1:{port}"

    env = os.environ.copy()
    env["DEXSPEAK_TEST_MODE"] = "1"
    env["DEXSPEAK_APP_SUPPORT_DIR"] = str(app_support_dir)

    process = subprocess.Popen(
        [
            sys.executable,
            "main.py",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--app-support-dir",
            str(app_support_dir),
        ],
        cwd=str(backend_root),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        wait_for_health(base_url)

        response = http_json(
            "POST",
            f"{base_url}/tts/render",
            {
                "text": "Smoke test render from DexSpeak.",
                "voice_id": "system-alex",
                "mode": "final",
            },
        )
        job_id = response.get("job_id")
        if not job_id:
            raise RuntimeError(f"Missing job_id in response: {response}")

        job = wait_for_job(base_url, job_id)
        output_path = job.get("output_path")
        if not output_path:
            raise RuntimeError("Job completed but output_path missing")

        output_path = Path(output_path)
        renders_dir = app_support_dir / "Renders"
        logs_dir = app_support_dir / "Logs"

        if not is_relative_to(output_path, renders_dir):
            raise RuntimeError(f"Output not in renders dir: {output_path}")
        if is_relative_to(output_path, logs_dir):
            raise RuntimeError(f"Output incorrectly located in logs dir: {output_path}")

        validate_wav(output_path)

        print(f"Smoke render OK: {output_path}")
        return 0
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    raise SystemExit(main())
