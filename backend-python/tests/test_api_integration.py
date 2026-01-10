"""API integration tests against a running backend process."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
import httpx


def _get_free_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def _wait_for_health(base_url: str, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            res = httpx.get(f"{base_url}/health", timeout=1.0)
            if res.status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError("Backend did not become healthy in time")

def _wait_for_job(base_url: str, job_id: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        res = httpx.get(f"{base_url}/queue/jobs/{job_id}", timeout=1.0)
        if res.status_code == 200:
            status = res.json().get("status")
            if status == "completed":
                return
            if status in {"failed", "cancelled"}:
                raise RuntimeError(f"Job failed with status {status}")
        time.sleep(0.5)
    raise RuntimeError("Job did not complete in time")

@pytest.mark.fast
def test_api_integration(tmp_path):
    root = Path(__file__).resolve().parents[1]
    port = _get_free_port()
    base_url = f"http://127.0.0.1:{port}"

    env = os.environ.copy()
    env["DEXSPEAK_TEST_MODE"] = "1"
    env["DEXSPEAK_APP_SUPPORT_DIR"] = str(tmp_path)

    process = subprocess.Popen(
        [
            sys.executable,
            "main.py",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--app-support-dir",
            str(tmp_path),
        ],
        cwd=str(root),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        _wait_for_health(base_url)

        res = httpx.get(f"{base_url}/providers", timeout=5.0, follow_redirects=True)
        assert res.status_code == 200
        data = res.json()
        assert "sopro" in data
        assert "xtts" in data

        res = httpx.post(
            f"{base_url}/tts/render",
            json={
                "text": "Integration test",
                "voice_id": "system-samantha",
                "mode": "final",
            },
            timeout=5.0,
            follow_redirects=True,
        )
        assert res.status_code == 200
        job = res.json()
        assert "job_id" in job

        _wait_for_job(base_url, job["job_id"])
        audio = httpx.get(f"{base_url}/queue/jobs/{job['job_id']}/audio", timeout=5.0, follow_redirects=True)
        assert audio.status_code == 200
        assert audio.content

    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
