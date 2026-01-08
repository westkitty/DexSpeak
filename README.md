# DexSpeak

**macOS Text-to-Speech with Local Voice Cloning**

A feature-rich desktop app for high-quality TTS using system voices and custom voices created from small audio samples. Built for Apple Silicon (M1/M2/M3).

![Platform](https://img.shields.io/badge/platform-macOS%2014%2B-blue)
![Architecture](https://img.shields.io/badge/arch-Apple%20Silicon-green)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

## Features

- **System Voices**: Access all installed macOS voices
- **Voice Cloning**: Create custom voices from 6-60 second samples (XTTS v2)
- **Batch Queue**: Render multiple projects with progress tracking
- **Export Formats**: WAV (16/24-bit), MP3, M4A
- **Starsilk UI**: Dark, terminal-sci-fi aesthetic with ambient animations
- **Local-First**: All processing on-device by default
- **Ethics Built-In**: Consent requirements, watermarking, anti-impersonation guardrails

## Requirements

- **macOS**: 14.0 (Sonoma) or later
- **Hardware**: Apple Silicon Mac (M1/M2/M3), 8GB+ RAM
- **Storage**: ~3GB for app + models
- **Xcode**: 15.0+ (for building from source)
- **Python**: 3.11+ (for backend development)
- **Homebrew**: Optional, for ffmpeg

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

### Building the Final .app

```bash
# Package backend as standalone binary
cd packaging
./build-backend.sh

# Build complete app bundle
./build-app.sh
# Output: dist/DexSpeak.app
```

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

DexSpeak uses [Coqui XTTS v2](https://huggingface.co/coqui/XTTS-v2) for local voice cloning.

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

### Backend won't start

```bash
# Check if port is in use
lsof -i :8765

# Run backend manually with verbose logging
cd backend-python
source venv/bin/activate
python main.py --log-level debug
```

### Model download fails

1. Check internet connection
2. Ensure ~2GB free disk space
3. Try manual download:
   ```bash
   cd ~/Library/Application Support/DexSpeak/Models
   git lfs install
   git clone https://huggingface.co/coqui/XTTS-v2
   ```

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
pytest tests/ -v
```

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
