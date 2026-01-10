#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="${SCRIPT_DIR}/.."
DIST_DIR="${BACKEND_DIR}/dist"
SPEC_PATH="${BACKEND_DIR}/packaging/pyinstaller.spec"

cd "${BACKEND_DIR}"

echo "=== DexSpeak Backend Build ==="

if [[ ! -d "venv" ]]; then
  echo "Creating virtual environment..."
  python3 -m venv venv
fi

source venv/bin/activate

python -m pip install --upgrade pip

if [[ -f "requirements.lock" ]]; then
  python -m pip install -r requirements.lock
else
  python -m pip install -r requirements.txt
fi

python -m pip install pyinstaller

rm -rf "${DIST_DIR}" build

python -m PyInstaller --noconfirm --clean --log-level=INFO "${SPEC_PATH}"

mkdir -p "${DIST_DIR}"

if [[ -f "dist/dexspeak-backend" ]]; then
  cp "dist/dexspeak-backend" "${DIST_DIR}/dexspeak-backend"
fi

chmod +x "${DIST_DIR}/dexspeak-backend"

ls -lh "${DIST_DIR}/dexspeak-backend"

echo "Backend binary: ${DIST_DIR}/dexspeak-backend"
