#!/usr/bin/env bash
# Build a self-contained Find Your Stuff AppImage (type-2).
#
# Produces build/dist/FindYourStuff-x86_64.AppImage + SHA256SUMS — the exact
# artifact names config/satellites.toml pins for this satellite. Simpler than
# the AppHelperThingy build: PySide6 ships Qt inside its own wheel, so there's
# no GTK/WebKit/linuxdeploy dance — just bundled Python + pip install + pack.
#
# Two stages:
#   1. Fetch tools (appimagetool + python-build-standalone) into the cache.
#   2. Build the AppDir, pip-install the app + PySide6 into the bundled Python,
#      pack with appimagetool.
#
# Usage:
#   scripts/build-appimage.sh
set -euo pipefail

# ── Pinned versions (bump together) ─────────────────────────────────────────
PY_VERSION="3.13.13"
PBS_TAG="20260510"
PBS_FILE="cpython-${PY_VERSION}+${PBS_TAG}-x86_64-unknown-linux-gnu-install_only.tar.gz"
PBS_URL="https://github.com/astral-sh/python-build-standalone/releases/download/${PBS_TAG}/${PBS_FILE}"
APPIMAGETOOL_URL="https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage"

OUT_NAME="FindYourStuff-x86_64.AppImage"

# ── Layout ───────────────────────────────────────────────────────────────────
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/find-your-stuff-build"
BUILD_DIR="$SRC_DIR/build"
APPDIR="$BUILD_DIR/AppDir"
OUT_DIR="$BUILD_DIR/dist"

say() { printf '\033[1;36m==>\033[0m %s\n' "$*" >&2; }

# ── 1. Fetch tools on first run ───────────────────────────────────────────────
mkdir -p "$CACHE_DIR"

APPIMAGETOOL="$CACHE_DIR/appimagetool-x86_64.AppImage"
if [ ! -x "$APPIMAGETOOL" ]; then
    say "Fetching appimagetool"
    curl -fL "$APPIMAGETOOL_URL" -o "$APPIMAGETOOL"
    chmod +x "$APPIMAGETOOL"
fi

PBS_TAR="$CACHE_DIR/$PBS_FILE"
if [ ! -f "$PBS_TAR" ]; then
    say "Fetching python-build-standalone $PY_VERSION"
    curl -fL "$PBS_URL" -o "$PBS_TAR"
fi

# ── 2. Build the AppDir ────────────────────────────────────────────────────────
say "Resetting build dir"
rm -rf "$BUILD_DIR"
mkdir -p "$APPDIR/opt" "$APPDIR/usr/share/applications" "$OUT_DIR"

say "Extracting bundled Python"
# python-build-standalone install_only tarballs unpack as ./python/...
tar -xzf "$PBS_TAR" -C "$APPDIR/opt/"
PY_BIN="$APPDIR/opt/python/bin/python3"
[ -x "$PY_BIN" ] || { echo "FAIL: bundled python not at $PY_BIN" >&2; exit 1; }

say "Installing the app + PySide6 into the bundled Python"
"$PY_BIN" -m pip install --upgrade pip wheel >/dev/null
# Installing the project pulls PySide6-Essentials (its declared dependency).
"$PY_BIN" -m pip install "$SRC_DIR"

say "Trimming bytecode + obvious unused Qt bits"
find "$APPDIR/opt/python/lib" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
# We use QtCore/QtGui/QtWidgets only — drop the QML/translations weight if present.
SITE="$APPDIR/opt/python/lib/python${PY_VERSION%.*}/site-packages"
rm -rf "$SITE/PySide6/Qt/qml" "$SITE/PySide6/Qt/translations" 2>/dev/null || true

say "Installing AppRun, .desktop and icons"
install -m 0755 "$SRC_DIR/packaging/AppRun" "$APPDIR/AppRun"
install -m 0644 "$SRC_DIR/packaging/find-your-stuff.desktop" "$APPDIR/find-your-stuff.desktop"
install -m 0644 "$SRC_DIR/packaging/find-your-stuff.desktop" "$APPDIR/usr/share/applications/find-your-stuff.desktop"

[ -f "$SRC_DIR/branding/icons/icon-256.png" ] || \
    { echo "FAIL: icons missing — run: python3 packaging/make-icons.py" >&2; exit 1; }
install -m 0644 "$SRC_DIR/branding/icons/icon-256.png" "$APPDIR/find-your-stuff.png"
ln -sf find-your-stuff.png "$APPDIR/.DirIcon"
for size in 16 22 32 48 64 128 256 512; do
    src="$SRC_DIR/branding/icons/icon-$size.png"
    [ -f "$src" ] || continue
    dest_dir="$APPDIR/usr/share/icons/hicolor/${size}x${size}/apps"
    mkdir -p "$dest_dir"
    install -m 0644 "$src" "$dest_dir/find-your-stuff.png"
done

say "Writing version stamp"
GIT_SHA="$(cd "$SRC_DIR" && git rev-parse --short HEAD 2>/dev/null || echo nogit)"
echo "$(date -u +%Y%m%d%H%M%S)-${GIT_SHA}" > "$APPDIR/.find-your-stuff-version"

# ── 3. Pack ──────────────────────────────────────────────────────────────────
# APPIMAGE_EXTRACT_AND_RUN=1 lets appimagetool work without FUSE (containers,
# minimal CI runners, atomic distros).
say "Running appimagetool"
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 \
    "$APPIMAGETOOL" --no-appstream "$APPDIR" "$OUT_DIR/$OUT_NAME"

say "Generating SHA256SUMS"
( cd "$OUT_DIR" && sha256sum "$OUT_NAME" > SHA256SUMS )

say "Done."
ls -lh "$OUT_DIR"
