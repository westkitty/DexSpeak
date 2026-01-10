#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="${SCRIPT_DIR}/.."

cd "${BACKEND_DIR}"

if [[ ! -d "venv" ]]; then
  echo "Missing venv. Create it with: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

source venv/bin/activate

python scripts/selftest.py

# Packaged binary note:
# If using the bundled backend binary, run it from the app bundle and ensure
# models are downloaded in ~/Library/Application Support/DexSpeak/Models.
