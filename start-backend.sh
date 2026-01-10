#!/bin/bash
# DexSpeak Quick Start Script
# Ensures backend is running with the latest code

set -e

echo "🚀 Starting DexSpeak Backend..."

# Kill any existing backends
pkill -f "python.*DexSpeak.*main.py" 2>/dev/null || true
sleep 1

# Start backend
cd "$HOME/Library/Application Support/DexSpeak/backend-python"
DEXSPEAK_PORT=8765 ./venv/bin/python main.py >> "$HOME/Library/Application Support/DexSpeak/Logs/backend-process.log" 2>&1 &

BACKEND_PID=$!
echo "Backend started (PID: $BACKEND_PID)"

# Wait for health check
sleep 3

if curl -s http://127.0.0.1:8765/health > /dev/null 2>&1; then
    echo "✅ Backend is healthy and ready!"
    echo ""
    echo "Now run the app in Xcode (Cmd+R) or open the built app"
else
    echo "❌ Backend failed to start - check logs:"
    echo "  tail -f ~/Library/Application\\ Support/DexSpeak/Logs/backend.log"
    exit 1
fi
