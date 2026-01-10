# DexSpeak

**macOS Text-to-Speech with Local Voice Cloning**

A feature-rich desktop app for high-quality TTS using system voices and custom voices created from small audio samples. Built for Apple Silicon (M1/M2/M3).

![Platform](https://img.shields.io/badge/platform-macOS%2014%2B-blue)
![Architecture](https://img.shields.io/badge/arch-Apple%20Silicon-green)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

## Features

- **System Voices**: Access all installed macOS voices
- **Sopro Small-Sample Clone**: Fast local cloning from short references
- **XTTS v2 Local Clone**: High-quality voice cloning for longer samples
- **Streaming Preview vs Final Render**: Quick preview and queued final renders
- **Batch Queue**: Render multiple projects with progress tracking
- **Export Formats**: WAV (16/24-bit), MP3, M4A
- **Starsilk UI**: Dark, terminal-sci-fi aesthetic with ambient animations
- **Local-First**: All processing on-device by default
- **Consent + Watermark Safeguards**: Explicit consent gating and default watermarking

## Requirements

- **macOS**: 14.0 (Sonoma) or later
- **Hardware**: Apple Silicon Mac (M1/M2/M3), 8GB+ RAM
- **Storage**: ~3GB for app + models
- **Xcode**: 15.x or latest (for building from source)
- **Python**: 3.11+ (for backend development)
- **ffmpeg**: Required for format conversion and exports
- **Homebrew**: Optional, for installing ffmpeg

## Quick Start

### Option 1: Pre-built App

Download the latest `.app` from Releases and drag to Applications.

On first launch:
1. Grant microphone permission (for voice recording)
2. Download the XTTS v2 model (~1.8GB) when prompted
3. Accept the usage policy

### Option 2: Build from Source

```bash
# Clone and enter directory
cd ~/Desktop/Anti_grav/DexSpeak

# 1. Set up Python backend
cd backend-python
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Run backend for development
python main.py
# Backend runs at http://127.0.0.1:8765

# 3. Open SwiftUI project in Xcode
cd ../app-macos-swiftui
open DexSpeak.xcodeproj

# 4. Build and run (Cmd+R)
```

For Xcode dev runs with a local backend checkout, set:

- `DEXSPEAK_DEV_BACKEND_PATH=/absolute/path/to/DexSpeak/backend-python`

### Smoke Render (Backend Pipeline Check)

```bash
backend-python/venv/bin/python backend-python/scripts/smoke_render.py
```

This runs a short system-voice render end-to-end and verifies:
- Output is written under `backend-python/.smoke_appsupport/Renders`
- No output lands in the Logs directory
- The WAV file is non-empty and valid

### Building the Final .app

```bash
# One-command build (backend + app)
./scripts/build_all.sh

# Output: dist/DexSpeak.app
```

### Reproducible Builds

- Python dependencies are pinned in `backend-python/requirements.lock`.
- Use `backend-python/scripts/build_backend.sh` to build the backend binary from pinned deps.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    DexSpeak.app                         │
├─────────────────────────────────────────────────────────┤
│  SwiftUI Frontend                                       │
│  ├── Voice Library (manage voices)                      │
│  ├── TTS Studio (edit, preview, render)                 │
│  ├── Queue (batch processing)                           │
│  └── Settings (models, performance, privacy)            │
├─────────────────────────────────────────────────────────┤
│  HTTP IPC (localhost:8765)                              │
├─────────────────────────────────────────────────────────┤
│  Python Backend (FastAPI)                               │
│  ├── XTTS v2 Provider (voice cloning)                   │
│  ├── Audio Processing (clean, stitch, export)           │
│  └── Job Queue (SQLite persistence)                     │
└─────────────────────────────────────────────────────────┘
```

## Voice Cloning

DexSpeak supports Sopro (small-sample clone) and [Coqui XTTS v2](https://huggingface.co/coqui/XTTS-v2).

### Sample Requirements

| Quality | Sample Length | Notes |
|---------|---------------|-------|
| Minimum | 6 seconds | May sound robotic |
| Good | 15-30 seconds | Recommended starting point |
| Best | 1-3 minutes | Most natural results |

### Tips for Best Results

- Record in a quiet environment
- Use consistent microphone distance
- Speak naturally (avoid monotone)
- Include varied intonation
- WAV or high-quality MP3 preferred

## Performance

On M1 MacBook Air (8GB):
- System voice: ~instant
- XTTS v2 generation: 2-10 sec per sentence
- Long text auto-chunks for memory efficiency

Enable MPS acceleration in Settings for faster inference.

## Ethics & Safety

DexSpeak enforces responsible use:

1. **Consent Required**: Must confirm ownership/permission for voice samples
2. **Watermarking**: Audio exports watermarked by default
3. **No Presets**: No celebrity or famous voice packs
4. **Local-First**: Cloud features require explicit opt-in

See [docs/ETHICS.md](docs/ETHICS.md) for full usage policy.

## Troubleshooting

### ffmpeg missing

Install via Homebrew:

```bash
brew install ffmpeg
```

### Model download issues

- Ensure ~2GB free disk space
- If required, set `HUGGINGFACE_TOKEN` in your environment
- Models live in `~/Library/Application Support/DexSpeak/Models`

### Backend won't start

```bash
# Check if port is in use
lsof -i :8765

# Run backend manually with verbose logging
cd backend-python
source venv/bin/activate
python main.py --log-level debug
```

### MPS vs CPU fallback

- If MPS causes instability, disable it in Settings (Performance).
- CPU fallback is supported but slower.

### Audio clipping/distortion

- Reduce input sample volume
- Enable auto-clean in voice settings
- Check output normalization preset

### Out of memory

- Reduce text chunk size in Settings
- Close other apps
- Disable MPS (uses more memory than CPU)

## Development

### Backend Tests

```bash
cd backend-python
source venv/bin/activate
pytest -m "not slow" tests/ -v
pytest -m "slow" tests/ -v
pytest tests/test_api_integration.py -v
```

### Backend Self-Test

```bash
./backend-python/scripts/selftest.sh
```

### Manual QA Checklist

See `docs/QA.md`.

### Project Structure

```
DexSpeak/
├── app-macos-swiftui/    # SwiftUI frontend
├── backend-python/       # FastAPI backend
├── packaging/            # Build scripts
└── docs/                 # Documentation
```

## License

MIT License. See LICENSE for details.

## Acknowledgments

- [Coqui TTS](https://github.com/coqui-ai/TTS) for XTTS v2
- Apple for AVSpeechSynthesizer
- The open-source AI/ML community
