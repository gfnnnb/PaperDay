#!/bin/zsh
# Build from a fresh directory to exclude stale resources, caches and personal files.
set -eu
cd "$(dirname "$0")"
output="${PAPERDAY_BUILD_DIR:-$PWD/build}"
mkdir -p "$output"
target="$output/PaperDay.app"
if [[ -e "$target" || -L "$target" ]]; then
  [[ ! -L "$target" && "$(/usr/bin/plutil -extract CFBundleIdentifier raw "$target/Contents/Info.plist" 2>/dev/null)" = local.paperday.reader ]] || {
    echo '目标位置已有其他文件，请选择空的 PAPERDAY_BUILD_DIR。' >&2; exit 1
  }
fi
stage=$(mktemp -d "$output/.paperday.XXXXXXXX")
trap 'if [[ ! -e "$stage/previous" ]]; then rm -rf -- "$stage"; fi' EXIT
app="$stage/PaperDay.app/Contents"
res="$app/Resources"
layout=paper-translate-html
mkdir -p "$app/MacOS" "$app/Helpers" "$res/$layout/"{scripts,assets} "$stage/PaperDay.iconset"
flags=(-swift-version 5 -target arm64-apple-macosx14.0)
swiftc "$flags[@]" -O src/Native/*.swift -o "$app/MacOS/PaperDay"
swiftc "$flags[@]" -O src/Trash.swift -o "$app/Helpers/PaperDayTrash"
codesign --force --sign - "$app/Helpers/PaperDayTrash"
if [[ -n "${PAPERDAY_CORE:-}" ]]; then
  install -m 755 "$PAPERDAY_CORE" "$app/Helpers/PaperDayCore"
  cp "$(dirname "$PAPERDAY_CORE")/NOTICES.txt" "$res/"
  [[ -f "$PAPERDAY_TOOLS/runtime.json" ]] || exit 1
  ditto "$PAPERDAY_TOOLS" "$res/tools"
  codesign --force --sign - "$app/Helpers/PaperDayCore"
fi
cp src/Info.plist "$app/"
cp LICENSE "$res/LICENSE.txt"
cp src/*.py src/chinese.css "$res/"
cp Art/Day.png Art/Night.png "$res/"
cp "src/$layout/"{SKILL.md,LICENSE} "$res/$layout/"
cp "src/$layout/scripts/"{source_layout.py,source_layout.cjs,build_html.cjs,math.cjs,export_pdf.cjs} "$res/$layout/scripts/"
cp "src/$layout/assets/"{image_viewer.css,image_viewer.js,paper.css,reader.css,source-print.css} "$res/$layout/assets/"
swiftc "$flags[@]" src/Native/Design.swift src/Icon.swift -o "$stage/render-icon"
"$stage/render-icon" "$stage/PaperDay.iconset"
iconutil --convert icns "$stage/PaperDay.iconset" -o "$res/PaperDay.icns"
codesign --force --sign - "$stage/PaperDay.app"
codesign --verify --deep --strict "$stage/PaperDay.app"
if [[ -d "$target" ]]; then mv "$target" "$stage/previous"; fi
if ! mv "$stage/PaperDay.app" "$target"; then
  if [[ -d "$stage/previous" ]]; then mv "$stage/previous" "$target"; fi
  exit 1
fi
rm -rf -- "$stage/previous"
echo "$target"
