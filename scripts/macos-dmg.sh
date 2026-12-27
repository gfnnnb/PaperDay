#!/bin/zsh
# Use a clean arm64 CPython environment with scripts/standalone.txt installed.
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
export PAPERDAY_TOOLS="${PAPERDAY_TOOLS:-$stage/tools}"
if [[ ! -d "$PAPERDAY_TOOLS" ]]; then
    "$python" -IB scripts/bundle_tools.py "$PAPERDAY_TOOLS"
fi
"$python" -IB scripts/freeze.py "$stage"
"$python" -IB scripts/notices.py "$stage/bin/NOTICES.txt"
./build.sh
app="$stage/volume/PaperDay.app"
mv "$stage/build/PaperDay.app" "$app"
ln -s /Applications "$stage/volume/Applications"
codesign --verify --deep --strict "$app"
cmp LICENSE "$app/Contents/Resources/LICENSE.txt"
# Check the actual relocated helper. Sync avoids login, network and launchd.
printf '%s\n' '{"cmd":"sync"}' | "$app/Contents/Helpers/PaperDayCore" | \
  "$python" -IB -c 'import json,sys
reply=json.load(sys.stdin)
assert reply["event"]=="state" and reply["data"]["papers"]==[] and not reply["data"]["scheduled"], reply'
"$app/Contents/Helpers/PaperDayCore" --check-documents
name=PaperDay-macOS-arm64.dmg
hdiutil create -quiet -volname PaperDay -fs HFS+ -format UDZO \
    -srcfolder "$stage/volume" "$stage/$name"
hdiutil verify "$stage/$name"
mv "$stage/$name" "dist/$name"
shasum -a 256 "dist/$name"
