#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
swift test
swift build -c release --product VYOM
swift run -c release Measure
bundle="dist/VYOM.app"
mkdir -p "$bundle/Contents/MacOS"
cp Info.plist "$bundle/Contents/Info.plist"
cp "$(swift build -c release --show-bin-path)/VYOM" "$bundle/Contents/MacOS/VYOM"
plutil -lint "$bundle/Contents/Info.plist"
codesign --force --sign "${VYOM_SIGN_IDENTITY:--}" "$bundle"
codesign --verify --strict "$bundle"
"$bundle/Contents/MacOS/VYOM" --smoke-test
ditto -c -k --keepParent "$bundle" dist/VYOM-mac.zip
