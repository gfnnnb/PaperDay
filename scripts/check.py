"""Inspect local dependencies without opening a library, contacting Codex or starting a browser."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import model
import reading
import reports
import translation_skill
from sources import UserError


def main():
    checks = [('导入 PDF', reading.pdf_module), ('精读排版', reports.check_environment)]
    if sys.argv[1:] != ['pdf']:
        checks.append(('翻译排版', translation_skill.verify_runtime))
    print('Codex CLI  ' + ('已找到，未检查登录状态' if model.codex_path() else '未找到，仍可使用本地论文库'))
    ok = True
    for name, verify in checks:
        try:
            verify()
            print(f'✓ {name}')
        except UserError as exc:
            ok = False
            print(f'× {name}  {exc}', file=sys.stderr)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
