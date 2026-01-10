#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_BUILD="${ROOT_DIR}/backend-python/scripts/build_backend.sh"
APP_PROJECT="${ROOT_DIR}/app-macos-swiftui"
DIST_DIR="${ROOT_DIR}/dist"
APP_NAME="DexSpeak"

mkdir -p "${DIST_DIR}"

"${BACKEND_BUILD}"

BACKEND_BINARY="${ROOT_DIR}/backend-python/dist/dexspeak-backend"
if [[ ! -f "${BACKEND_BINARY}" ]]; then
  echo "Backend binary missing at ${BACKEND_BINARY}"
  exit 1
fi

echo "=== Building macOS app ==="
cd "${APP_PROJECT}"

xcodebuild \
  -project DexSpeak.xcodeproj \
  -scheme DexSpeak \
  -configuration Release \
  -derivedDataPath "${DIST_DIR}/DerivedData" \
  -archivePath "${DIST_DIR}/${APP_NAME}.xcarchive" \
  archive \
  ONLY_ACTIVE_ARCH=NO \
  CODE_SIGN_IDENTITY="-"

xcodebuild \
  -exportArchive \
  -archivePath "${DIST_DIR}/${APP_NAME}.xcarchive" \
  -exportPath "${DIST_DIR}" \
  -exportOptionsPlist "${ROOT_DIR}/packaging/ExportOptions.plist"

APP_BUNDLE="${DIST_DIR}/${APP_NAME}.app"
RESOURCES_DIR="${APP_BUNDLE}/Contents/Resources/backend"

mkdir -p "${RESOURCES_DIR}"
cp "${BACKEND_BINARY}" "${RESOURCES_DIR}/dexspeak-backend"
chmod +x "${RESOURCES_DIR}/dexspeak-backend"

/usr/libexec/PlistBuddy -c "Add :NSMicrophoneUsageDescription string 'DexSpeak needs microphone access to record voice samples.'" \
  "${APP_BUNDLE}/Contents/Info.plist" 2>/dev/null || true

codesign --force --deep --sign - "${APP_BUNDLE}"

echo "App bundle ready at ${APP_BUNDLE}"
