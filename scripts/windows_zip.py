"""Make a standalone Windows ZIP and verify it after extraction."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def run(*args):
    subprocess.run([sys.executable,'-X','utf8','-IB',*args],cwd=ROOT,check=True)


def build():
    if sys.platform!='win32':
        raise SystemExit('Build the Windows ZIP on Windows x64.')
    out=ROOT/'dist'
    out.mkdir(exist_ok=True)
    # PyInstaller computes paths relative to the spec. TEMP can be on another drive.
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stage=Path(tmp)
        folder=stage/'bin'
        run('scripts/freeze.py',stage)
        shutil.copyfile(ROOT/'LICENSE',folder/'LICENSE.txt')
        run('scripts/notices.py',folder/'NOTICES.txt')
        run('scripts/bundle_tools.py',folder/'tools')
        # Include the same reviewed translation rules and assets as the Mac app.
        for name in (ROOT/'scripts/release-files.txt').read_text(encoding='utf-8').splitlines():
            if name.startswith('src/paper-translate-html/') or name=='src/chinese.css':
                dest=folder/Path(name).relative_to('src')
                dest.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(ROOT/name,dest)
        package=stage/'PaperDay-Windows-x64.zip'
        with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for path in sorted(folder.rglob('*')):
                if path.is_symlink():
                    raise RuntimeError('Unexpected symlink in distribution')
                if path.is_file():
                    z.write(path,path.relative_to(folder).as_posix())
        # The release is useful only if it also works after relocation.
        installed=stage/'论文 PaperDay'
        with zipfile.ZipFile(package) as z:
            z.extractall(installed)
        if (installed/'LICENSE.txt').read_bytes()!=(ROOT/'LICENSE').read_bytes():
            raise RuntimeError('Missing or incorrect PaperDay license in Windows package')
        exe=installed/'PaperDay.exe'
        subprocess.run([exe,'--check-documents'],cwd=installed,check=True,timeout=240)
        run('tests/smoke_windows.py',exe,'--with-pdf')
        shutil.copyfile(package,out/package.name)


if __name__=='__main__':
    build()
