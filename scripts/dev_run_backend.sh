#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="${ROOT_DIR}/backend-python"

cd "${BACKEND_DIR}"

if [[ ! -d "venv" ]]; then
  echo "Missing venv. Create it with: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

source venv/bin/activate

export DEXSPEAK_HOST="127.0.0.1"
export DEXSPEAK_PORT="8765"

python main.py
