#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
swift test
swift build -c release --product VYOM
swift run -c release Measure
bundle="dist/VYOM.app"
mkdir -p "$bundle/Contents/MacOS"
mkdir -p "$bundle/Contents/Resources" dist/VYOM.iconset
for size in 16 32 128 256 512; do
    sips -z "$size" "$size" ../web/vyom.png --out "dist/VYOM.iconset/icon_${size}x${size}.png" >/dev/null
    sips -z "$((size*2))" "$((size*2))" ../web/vyom.png --out "dist/VYOM.iconset/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns dist/VYOM.iconset -o "$bundle/Contents/Resources/VYOM.icns"
cp Info.plist "$bundle/Contents/Info.plist"
cp "$(swift build -c release --show-bin-path)/VYOM" "$bundle/Contents/MacOS/VYOM"
plutil -lint "$bundle/Contents/Info.plist"
codesign --force --sign "${VYOM_SIGN_IDENTITY:--}" "$bundle"
codesign --verify --strict "$bundle"
"$bundle/Contents/MacOS/VYOM" --smoke-test
ditto -c -k --keepParent "$bundle" dist/VYOM-mac.zip
