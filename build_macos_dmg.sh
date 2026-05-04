#!/usr/bin/env bash
set -euo pipefail

APP_NAME="ETC-Linkam-T95-FTIR600"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${VENV_DIR:-${SCRIPT_DIR}/.venv-macos-build}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
SIGN_IDENTITY="${SIGN_IDENTITY:-}"
STAGING_DIR="$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/${APP_NAME}.XXXXXX")"

cleanup() {
    rm -rf "$STAGING_DIR"
}
trap cleanup EXIT

cd "$SCRIPT_DIR"

if [[ ! -x "${VENV_DIR}/bin/python" ]]; then
    "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

"${VENV_DIR}/bin/python" -m pip install --upgrade pip
"${VENV_DIR}/bin/python" -m pip install -r requirements.txt "pyinstaller>=6"

if [[ ! -f etc_lab_icon.icns ]]; then
    ICON_SOURCE="etc_lab_icon.ico"
    ICONSET="build/${APP_NAME}.iconset"
    rm -rf "$ICONSET"
    mkdir -p "$ICONSET"

    for size in 16 32 128 256 512; do
        /usr/bin/sips -s format png -z "$size" "$size" "$ICON_SOURCE" \
            --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
        double_size=$((size * 2))
        /usr/bin/sips -s format png -z "$double_size" "$double_size" "$ICON_SOURCE" \
            --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
    done

    /usr/bin/iconutil -c icns "$ICONSET" -o etc_lab_icon.icns
fi

"${VENV_DIR}/bin/python" -m PyInstaller --noconfirm --clean ETC-Linkam-T95-FTIR600-macos.spec

APP_BUNDLE="dist/${APP_NAME}.app"
if [[ ! -d "$APP_BUNDLE" ]]; then
    echo "Expected app bundle was not created: $APP_BUNDLE" >&2
    exit 1
fi

ARCH="$(/usr/bin/uname -m)"
DMG_ROOT="${STAGING_DIR}/dmg-root"
STAGED_APP="${DMG_ROOT}/${APP_NAME}.app"
DMG_PATH="dist/${APP_NAME}-macOS-${ARCH}.dmg"

rm -rf "$DMG_PATH"
mkdir -p "$DMG_ROOT"
/usr/bin/ditto --noextattr --noqtn "$APP_BUNDLE" "$STAGED_APP"
/usr/bin/xattr -crs "$STAGED_APP"

if [[ -n "$SIGN_IDENTITY" ]]; then
    /usr/bin/codesign --force --deep --options runtime --timestamp --sign "$SIGN_IDENTITY" "$STAGED_APP"
else
    /usr/bin/codesign --force --deep --sign - "$STAGED_APP" >/dev/null
fi
/usr/bin/codesign --verify --deep --strict "$STAGED_APP"

ln -s /Applications "$DMG_ROOT/Applications"

/usr/bin/hdiutil create -volname "$APP_NAME" -srcfolder "$DMG_ROOT" -ov -format UDZO "$DMG_PATH"

echo "Created ${DMG_PATH}"
