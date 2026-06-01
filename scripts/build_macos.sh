#!/usr/bin/env bash
set -euo pipefail

VERSION="${1:-0.1.0}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "This script must be run on macOS." >&2
    exit 1
fi

cd "$PROJECT_ROOT"

BUILD_VENV="$PROJECT_ROOT/.venv-build"
BUILD_PYTHON="$BUILD_VENV/bin/python"

if [[ ! -x "$BUILD_PYTHON" ]]; then
    python3 -m venv "$BUILD_VENV"
fi

if [[ "${QWENTRANS_UPGRADE_PIP:-0}" == "1" ]]; then
    "$BUILD_PYTHON" -m pip install --upgrade pip
fi
"$BUILD_PYTHON" -m pip install -r requirements.txt
"$BUILD_PYTHON" -m pip install -r requirements-build.txt
QWENTRANS_VERSION="$VERSION" "$BUILD_PYTHON" -m PyInstaller --noconfirm --clean QwenTrans.macos.spec

mkdir -p release
DMG_PATH="release/QwenTrans-${VERSION}-macOS.dmg"
rm -f "$DMG_PATH"
hdiutil create -volname "QwenTrans" -srcfolder "dist/QwenTrans.app" -ov -format UDZO "$DMG_PATH"

echo "Built macOS app: dist/QwenTrans.app"
echo "Built macOS DMG: $DMG_PATH"
