#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRATCH_DIR="/tmp/wizlols_appimage_build"
APPDIR="$SCRATCH_DIR/WizLoLS.AppDir"
DEFAULT_SCRATCH_TOOL="/home/deck/.gemini/antigravity/brain/0ec8ed0e-5f3d-4b8d-8e32-286cb4b59d2a/scratch/appimagetool-x86_64.AppImage"
if [ -n "${APPIMAGETOOL:-}" ]; then
    :
elif [ -x "$DEFAULT_SCRATCH_TOOL" ]; then
    APPIMAGETOOL="$DEFAULT_SCRATCH_TOOL"
else
    APPIMAGETOOL="/tmp/appimagetool-x86_64.AppImage"
fi
OUT_APPIMAGE="$ROOT_DIR/WizLoLS-Installer-x86_64.AppImage"

rm -rf "$SCRATCH_DIR"
mkdir -p "$APPDIR/usr/share/wizlols/mod/build"

# Copy runtime payload
cp -r "$ROOT_DIR/installer" "$APPDIR/usr/share/wizlols/"
rm -rf "$APPDIR/usr/share/wizlols/installer/packaging"
cp -r "$ROOT_DIR/enhancer" "$APPDIR/usr/share/wizlols/"
cp "$ROOT_DIR/mod/CMakeLists.txt" "$ROOT_DIR/mod/toolchain-mingw32.cmake" "$APPDIR/usr/share/wizlols/mod/"
cp -r "$ROOT_DIR/mod/include" "$ROOT_DIR/mod/src" "$APPDIR/usr/share/wizlols/mod/"
cp "$ROOT_DIR/mod/build/LoLS_mod.dll" "$APPDIR/usr/share/wizlols/mod/build/"

# Clean __pycache__
find "$APPDIR" -name "__pycache__" -type d -exec rm -rf {} +

# AppRun
cat > "$APPDIR/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${0}")")"
export PYTHONPATH="$HERE/usr/share/wizlols${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m installer "$@"
EOF
chmod +x "$APPDIR/AppRun"

# Desktop entry
cat > "$APPDIR/wizlols-installer.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Wizardry LoLS Installer
Comment=Unofficial Enhancement Mod Installer for Wizardry: Labyrinth of Lost Souls
Exec=AppRun
Icon=wizlols-installer
Categories=Utility;
Terminal=false
EOF

# Bundle AppImage icon
cp "$ROOT_DIR/installer/assets/app_icon.png" "$APPDIR/wizlols-installer.png"
cp "$APPDIR/wizlols-installer.png" "$APPDIR/.DirIcon"

desktop-file-validate "$APPDIR/wizlols-installer.desktop"

if [ ! -x "$APPIMAGETOOL" ]; then
    echo "[*] Downloading appimagetool..."
    curl -fL "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage" -o "$APPIMAGETOOL"
    chmod +x "$APPIMAGETOOL"
fi

ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$APPIMAGETOOL" "$APPDIR" "$OUT_APPIMAGE.tmp"
chmod +x "$OUT_APPIMAGE.tmp"
mv -f "$OUT_APPIMAGE.tmp" "$OUT_APPIMAGE"
rm -rf "$SCRATCH_DIR"
echo "[+] Created AppImage: $OUT_APPIMAGE"
