"""Preserve runtime notices from the same environment used to freeze the app."""
from importlib.metadata import distribution
from pathlib import Path
import sys
import sysconfig


def main(destination):
    stdlib = Path(sysconfig.get_path('stdlib'))
    candidates = [stdlib, *stdlib.parents[:2], Path(sys.base_prefix)]
    license_path = next((p / 'LICENSE.txt' for p in candidates if (p/'LICENSE.txt').is_file()), None)
    if license_path is None:
        raise SystemExit('Missing CPython LICENSE.txt in build environment')
    python_license = license_path.read_text(encoding='utf-8')
    if 'PYTHON SOFTWARE FOUNDATION' not in python_license.upper():
        raise SystemExit('Check CPython LICENSE.txt')
    package = distribution('pyinstaller')
    copying = next(p for p in package.files if p.name == 'COPYING.txt' and 'dist-info' in str(p))
    license_text = copying.locate().read_text(encoding='utf-8')
    if 'Bootloader Exception' not in license_text:
        raise SystemExit('Check PyInstaller COPYING.txt')
    destination.write_text(
        'PaperDay runtime notices\n\nCPython ' + sys.version.split()[0] +
        ' (bundled interpreter and selected standard library modules)\n\n' +
        python_license + '\n\nPyInstaller ' + package.version + ' (bootloader)\n\n' + license_text,
        encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
