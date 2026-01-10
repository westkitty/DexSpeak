"""
DexSpeak Backend Self-Test
==========================
Validates Application Support access, provider registry, and Sopro synthesis.
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from loguru import logger

sys.path.append(str(Path(__file__).resolve().parents[1]))

TEST_PHRASE = "DexSpeak self-test."
EXPECTED_SAMPLE_RATE = 24000


def verify_app_support(settings) -> Path:
    app_support = settings.get_app_support_path()
    test_file = app_support / "selftest_write_check.txt"
    test_file.write_text("ok")
    test_file.unlink(missing_ok=True)
    return app_support


def get_reference_clip() -> Path:
    ref_path = Path(__file__).resolve().parents[1] / "tests" / "assets" / "ref_generic.wav"
    if not ref_path.exists():
        raise FileNotFoundError(f"Missing reference clip at {ref_path}")
    return ref_path


def validate_output(path: Path) -> None:
    if not path.exists():
        raise RuntimeError("Output file was not created")

    audio, sr = sf.read(str(path), dtype="float32")
    if sr != EXPECTED_SAMPLE_RATE:
        raise RuntimeError(f"Unexpected sample rate {sr}, expected {EXPECTED_SAMPLE_RATE}")

    if audio.size == 0:
        raise RuntimeError("Output audio is empty")

    duration = audio.shape[0] / float(sr)
    if duration <= 0.2:
        raise RuntimeError(f"Output duration too short: {duration:.3f}s")

    if not np.isfinite(audio).all():
        raise RuntimeError("Output contains NaN or inf values")


async def run_selftest() -> int:
    logger.info("Starting DexSpeak backend self-test...")

    try:
        from main import Settings
        from dexspeak.providers.registry import ProviderRegistry
    except Exception as exc:
        logger.error(f"Failed to import backend modules: {exc}")
        return 1

    settings = Settings()

    try:
        app_support = verify_app_support(settings)
        logger.info(f"Application Support OK: {app_support}")
    except Exception as exc:
        logger.error(f"Application Support check failed: {exc}")
        return 1

    try:
        registry = ProviderRegistry(settings)
    except Exception as exc:
        logger.error(f"Provider registry failed: {exc}")
        return 1

    provider = registry.get_provider("sopro")
    if provider is None:
        logger.error("Sopro provider not registered")
        return 1

    if hasattr(provider, "is_model_downloaded") and not provider.is_model_downloaded():
        models_dir = settings.get_models_path() / "Sopro"
        logger.error("Sopro model not found.")
        logger.error("Download via the DexSpeak app (Settings > Voice Cloning Model).")
        logger.error("Or run a first synthesis after setting HUGGINGFACE_TOKEN if required.")
        logger.error(f"Expected model cache under: {models_dir}")
        return 1

    ref_clip = get_reference_clip()
    voice_profile = {
        "sample_path": str(ref_clip),
        "reference_clips": [str(ref_clip)],
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        out_path = Path(tmpdir) / "selftest.wav"
        result = await provider.synthesize(
            text=TEST_PHRASE,
            voice_profile=voice_profile,
            params={"speed": 1.0},
            out_path=out_path,
        )

        if result.get("status") != "completed":
            logger.error(f"Sopro synthesis failed: {result}")
            return 1

        try:
            validate_output(out_path)
        except Exception as exc:
            logger.error(f"Output validation failed: {exc}")
            return 1

    logger.info("Self-test passed.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run_selftest()))
