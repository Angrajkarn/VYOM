#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${VYOM_SIGN_IDENTITY:-}" != "Developer ID Application: "* || -z "${VYOM_NOTARY_PROFILE:-}" ]]; then
    echo "Set VYOM_SIGN_IDENTITY and VYOM_NOTARY_PROFILE" >&2
    exit 2
fi
security find-identity -v -p codesigning | grep -F -- "\"$VYOM_SIGN_IDENTITY\"" >/dev/null
xcrun notarytool history --keychain-profile "$VYOM_NOTARY_PROFILE" >/dev/null
VYOM_SIGN_IDENTITY=- ./build.sh
app=dist/VYOM.app
tmp=$(mktemp -d)
trap 'rm -f "$tmp/submit.zip"; rmdir "$tmp"' EXIT
codesign --force --options runtime --timestamp --entitlements release.entitlements \
    --sign "$VYOM_SIGN_IDENTITY" "$app"
codesign --verify --strict --verbose=2 "$app"
ditto -c -k --keepParent "$app" "$tmp/submit.zip"
xcrun notarytool submit "$tmp/submit.zip" --keychain-profile "$VYOM_NOTARY_PROFILE" --wait
xcrun stapler staple "$app"
xcrun stapler validate "$app"
spctl --assess --type execute --verbose=2 "$app"
ditto -c -k --keepParent "$app" dist/VYOM-notarized.zip
shasum -a 256 dist/VYOM-notarized.zip
