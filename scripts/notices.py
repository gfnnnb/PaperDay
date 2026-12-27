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
    extra=[]
    for name in ('pypdfium2','pypdf','pdfminer.six','pillow','reportlab','charset-normalizer','cryptography','cffi','pycparser'):
        pkg=distribution(name)
        licenses=[entry for entry in pkg.files if '.dist-info/' in str(entry) and
                  any(word in str(entry).lower() for word in ('licen','copying','notice')) and
                  not str(entry).lower().endswith(('.py','.pyc'))]
        if not licenses:
            raise RuntimeError('Missing license for '+name)
        for entry in licenses:
            extra.extend([name+' '+pkg.version+' / '+str(entry),entry.locate().read_text(encoding='utf-8',errors='replace')])
    destination.write_text(
        'PaperDay runtime notices\n\nCPython ' + sys.version.split()[0] +
        ' (bundled interpreter and selected standard library modules)\n\n' +
        python_license + '\n\nPyInstaller ' + package.version + ' (bootloader)\n\n' + license_text + '\n\n' + '\n\n'.join(extra),
        encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
