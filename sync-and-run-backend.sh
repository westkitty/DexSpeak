#!/bin/bash
# Sync backend code and run
set -e

echo "🔄 Syncing backend code to runtime location..."

SRC_DIR="$HOME/Desktop/Anti_grav/DexSpeak/backend-python"
RUNTIME_DIR="$HOME/Library/Application Support/DexSpeak/backend-python"

# Sync Python code (but NOT venv directory)
rsync -av --exclude='venv' --exclude='__pycache__' --exclude='.DS_Store' "$SRC_DIR/" "$RUNTIME_DIR/"

echo "✅ Code synced"
echo ""
echo "🚀 Starting backend..."

# Kill existing
pkill -f "python.*main.py" 2>/dev/null || true
sleep 1

# Start fresh
cd "$RUNTIME_DIR"
DEXSPEAK_PORT=8765 ./venv/bin/python main.py >> "$HOME/Library/Application Support/DexSpeak/Logs/backend-process.log" 2>&1 &

echo "Backend starting (PID: $!)"
sleep 3

# Check
if curl -s http://127.0.0.1:8765/health > /dev/null 2>&1; then
    echo "✅ Backend is healthy!"
else
    echo "❌ Backend failed - check logs"
    tail -20 "$HOME/Library/Application Support/DexSpeak/Logs/backend.log"
    exit 1
fi
