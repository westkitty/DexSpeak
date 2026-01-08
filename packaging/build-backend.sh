#!/bin/bash
# Build DexSpeak backend as standalone binary for macOS
# Run from the packaging/ directory

set -e

echo "=== DexSpeak Backend Build Script ==="
echo ""

# Navigate to backend directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
BACKEND_DIR="$SCRIPT_DIR/../backend-python"
DIST_DIR="$SCRIPT_DIR/dist"

cd "$BACKEND_DIR"

# Check Python version
echo "Checking Python version..."
python3 --version

# Create/activate virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt
pip install pyinstaller

# Run PyInstaller
echo "Building standalone binary with PyInstaller..."

pyinstaller \
    --name "dexspeak-backend" \
    --onefile \
    --noconfirm \
    --clean \
    --log-level INFO \
    --hidden-import TTS \
    --hidden-import TTS.tts.configs.xtts_config \
    --hidden-import TTS.tts.models.xtts \
    --hidden-import torch \
    --hidden-import torchaudio \
    --hidden-import numpy \
    --hidden-import scipy \
    --hidden-import librosa \
    --hidden-import soundfile \
    --hidden-import pydub \
    --hidden-import aiosqlite \
    --hidden-import uvicorn \
    --hidden-import fastapi \
    --collect-all TTS \
    --collect-all torch \
    --exclude-module tkinter \
    --exclude-module matplotlib \
    --target-arch arm64 \
    main.py

# Move to dist directory
mkdir -p "$DIST_DIR"
mv dist/dexspeak-backend "$DIST_DIR/backend-macos-arm64"

echo ""
echo "=== Build Complete ==="
echo "Binary: $DIST_DIR/backend-macos-arm64"
echo ""

# Show file size
ls -lh "$DIST_DIR/backend-macos-arm64"

# Verify it runs
echo ""
echo "Verifying binary..."
"$DIST_DIR/backend-macos-arm64" --help || echo "Note: Binary may require model files to be present"

echo ""
echo "Done! Binary is ready for packaging into the macOS app."
