#!/bin/zsh
# Use a clean, arm64 CPython environment with PyInstaller installed.
set -eu
cd "$(dirname "$0")/.."
[[ "$(uname -m)" == arm64 ]] || { echo 'An Apple silicon build host is required.' >&2; exit 1; }
python="${PYTHON:-python3}"
mkdir -p dist
stage=$(mktemp -d "$PWD/dist/.mac.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/volume"
export PAPERDAY_HOME="$stage/test library"
export PAPERDAY_BUILD_DIR="$stage/build"
export PAPERDAY_CORE="$stage/bin/PaperDayCore"
export PYINSTALLER_CONFIG_DIR="$stage/cache"
"$python" -m PyInstaller --clean --noconfirm --onefile --console --target-arch arm64 \
    --name PaperDayCore --python-option "X utf8" --paths src \
    --distpath "$stage/bin" --specpath "$stage" --workpath "$stage/work" \
    --exclude-module pymupdf --exclude-module fitz --exclude-module PIL \
    --exclude-module reportlab --exclude-module tkinter src/launch.py
"$python" -IB scripts/notices.py "$stage/bin/NOTICES.txt"
./build.sh
app="$stage/volume/PaperDay.app"
mv "$stage/build/PaperDay.app" "$app"
ln -s /Applications "$stage/volume/Applications"
codesign --verify --deep --strict "$app"
# Check the actual relocated helper. Sync avoids login, network and launchd.
printf '%s\n' '{"cmd":"sync"}' | "$app/Contents/Helpers/PaperDayCore" | \
  "$python" -IB -c 'import json,sys
reply=json.load(sys.stdin)
assert reply["event"]=="state" and reply["data"]["papers"]==[] and not reply["data"]["scheduled"], reply'
name=PaperDay-macOS-arm64.dmg
hdiutil create -quiet -volname PaperDay -fs HFS+ -format UDZO \
    -srcfolder "$stage/volume" "$stage/$name"
hdiutil verify "$stage/$name"
mv "$stage/$name" "dist/$name"
shasum -a 256 "dist/$name"
