#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

rm -rf \
  "${ROOT_DIR}/dist" \
  "${ROOT_DIR}/backend-python/dist" \
  "${ROOT_DIR}/backend-python/build" \
  "${ROOT_DIR}/packaging/dist" \
  "${ROOT_DIR}/packaging/DerivedData"

echo "Cleaned build artifacts."
