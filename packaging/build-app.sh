#!/bin/bash
# Build complete DexSpeak.app for macOS
# Run from the packaging/ directory

set -e

echo "=== DexSpeak App Build Script ==="
echo ""

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$SCRIPT_DIR/.."
SWIFT_PROJECT="$PROJECT_ROOT/app-macos-swiftui"
DIST_DIR="$SCRIPT_DIR/dist"
APP_NAME="DexSpeak"

# 1. Build backend if not already built
BACKEND_BINARY="$DIST_DIR/backend-macos-arm64"
if [ ! -f "$BACKEND_BINARY" ]; then
    echo "Backend binary not found. Building..."
    "$SCRIPT_DIR/build-backend.sh"
fi

# 2. Build SwiftUI app
echo ""
echo "Building SwiftUI app..."
cd "$SWIFT_PROJECT"

# Build with xcodebuild
xcodebuild \
    -project DexSpeak.xcodeproj \
    -scheme DexSpeak \
    -configuration Release \
    -derivedDataPath "$DIST_DIR/DerivedData" \
    -archivePath "$DIST_DIR/$APP_NAME.xcarchive" \
    archive \
    ONLY_ACTIVE_ARCH=NO \
    CODE_SIGN_IDENTITY="-"

# Export archive to .app
xcodebuild \
    -exportArchive \
    -archivePath "$DIST_DIR/$APP_NAME.xcarchive" \
    -exportPath "$DIST_DIR" \
    -exportOptionsPlist "$SCRIPT_DIR/ExportOptions.plist"

APP_BUNDLE="$DIST_DIR/$APP_NAME.app"

# 3. Embed backend binary
echo ""
echo "Embedding backend binary..."
RESOURCES_DIR="$APP_BUNDLE/Contents/Resources/backend"
mkdir -p "$RESOURCES_DIR"
cp "$BACKEND_BINARY" "$RESOURCES_DIR/dexspeak-backend"
chmod +x "$RESOURCES_DIR/dexspeak-backend"

# 4. Create Info additions
echo ""
echo "Updating Info.plist..."
/usr/libexec/PlistBuddy -c "Add :NSMicrophoneUsageDescription string 'DexSpeak needs microphone access to record voice samples.'" \
    "$APP_BUNDLE/Contents/Info.plist" 2>/dev/null || true

# 5. Code sign (ad-hoc for local use)
echo ""
echo "Code signing (ad-hoc)..."
codesign --force --deep --sign - "$APP_BUNDLE"

# 6. Create DMG (optional)
echo ""
echo "Creating DMG..."
DMG_PATH="$DIST_DIR/$APP_NAME.dmg"
rm -f "$DMG_PATH"

hdiutil create \
    -volname "$APP_NAME" \
    -srcfolder "$APP_BUNDLE" \
    -ov \
    -format UDZO \
    "$DMG_PATH"

echo ""
echo "=== Build Complete ==="
echo ""
echo "App:  $APP_BUNDLE"
echo "DMG:  $DMG_PATH"
echo ""
echo "To run:"
echo "  open $APP_BUNDLE"
echo ""
echo "For distribution, you'll need to:"
echo "1. Sign with a valid Developer ID certificate"
echo "2. Notarize with Apple"
echo "3. Staple the notarization ticket"
