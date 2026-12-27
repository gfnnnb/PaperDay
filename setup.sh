#!/bin/zsh
# Optional PDF tools. No downloads at app launch or during a source build.
set -eu
umask 077
cd "$(dirname "$0")"
mode=${1:-all}
runtime="${PAPERDAY_RUNTIME:-$HOME/Library/Application Support/PaperDay/runtime}"
[[ "$runtime" = /* && "$runtime" != / ]] || { echo 'PAPERDAY_RUNTIME 需要专用的绝对路径。' >&2; exit 2; }
export PAPERDAY_RUNTIME="$runtime"
python="$runtime/python/bin/python"
case "$mode" in
  check)
    [[ -x "$python" ]] || python=/usr/bin/python3
    exec "$python" -I -B scripts/check.py all ;;
  pdf|all) ;;
  *) echo "用法  ./setup.sh [pdf|all|check]" >&2; exit 2 ;;
esac
interpreter="${PYTHON:-python3}"
"$interpreter" -I -B -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else "请安装 Python 3.11 或更新版本，或用 PYTHON 指定解释器。")'
if [[ "$mode" = all ]]; then
  command -v npm >/dev/null && command -v node >/dev/null && node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 20 ? 0 : 1)' || {
    echo '翻译需要 Node.js 20 或更新版本和 npm。仅安装 PDF 工具可用 ./setup.sh pdf。' >&2
    exit 1
  }
fi
if [[ ! -x "$python" ]]; then
  "$interpreter" -I -m venv "$runtime/python"
fi
[[ -f "$runtime/python/pyvenv.cfg" ]] || { echo '缺少独立虚拟环境，安装已停止。' >&2; exit 1; }
"$python" -I -m pip --disable-pip-version-check install --only-binary=:all: -r scripts/requirements.txt
if [[ "$mode" = all ]]; then
  # Only run npm ci in a dedicated, versioned directory. Keep previous installs intact on failure.
  mkdir -p "$runtime/layout"
  staged=$(mktemp -d "$runtime/layout/install.XXXXXXXX")
  cp scripts/package{,-lock}.json "$staged/"
  (cd "$staged" && npm ci --ignore-scripts --no-audit --no-fund)
  ln -s "$(node -p 'process.execPath')" "$staged/node"
  PAPERDAY_LAYOUT="$staged" "$python" -I -B scripts/check.py all
  "$python" -I -B - "$staged" <<'PY'
import os, sys
from pathlib import Path
path = Path(sys.argv[1])
link = path / 'next'
link.symlink_to(path.name)
os.replace(link, path.parent / 'current')
PY
else
  "$python" -I -B scripts/check.py pdf
fi
echo '安装完成。已打开的 PaperDay 下次处理文献时即可使用。'
