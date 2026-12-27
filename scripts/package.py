"""Package a reviewed set of sources. Leave local library data and Git metadata out."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
import os
import plistlib
import re
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT/'scripts/release-files.txt'
ART = {
    'Art/Day.png', 'Art/Night.png', 'windows/icon.png',
    'docs/images/cover.jpg', 'docs/images/cover-en.jpg', 'docs/images/social.jpg',
    'docs/images/home.jpg', 'docs/images/library.jpg', 'docs/images/windows.jpg',
    'docs/images/sample.jpg', 'docs/images/macos.png', 'docs/images/windows.png',
}
FORBIDDEN = re.compile(
    rb'/Us' rb'ers/[^/\s]+/|/var/' rb'folders/|-----BEGIN [A-Z ]*PRIVATE KEY-----|'
    rb'(?:gh[pousr]_|github_pat_|sk-(?:proj-)?)[A-Za-z0-9_-]{24,}|'
    rb'\b[A-Za-z0-9_.+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'
)


def check(names):
    if (ROOT/'.git').exists():
        tracked = set(subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().strip('\0').split('\0'))
        diff = tracked.symmetric_difference(names)
        if diff:
            raise SystemExit('Resolve files missing from the release list or Git index: '+', '.join(sorted(diff)))
    result = {}
    for name in sorted(names):
        rel = PurePosixPath(name)
        path = ROOT/name
        if (not name or rel.is_absolute() or '..' in rel.parts or str(rel)!=name
                or '\\' in name or not path.is_file() or path.resolve()!=path):
            raise SystemExit('Invalid release path: '+name)
        blob = path.read_bytes()
        if name in ART:
            if not blob.startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff')):
                raise SystemExit('Expected a PNG or JPEG: '+name)
        else:
            if rel.suffix not in {'.md','.html','.cmd','.swift','.plist','.sh','.zsh','.py','.js','.cjs','.css','.json','.yml','.txt'} and name not in {'.gitignore','src/paper-translate-html/LICENSE','LICENSE'}:
                raise SystemExit('Unreviewed file type: '+name)
            text = blob.decode('utf-8')
            if '\x00' in text or FORBIDDEN.search(blob):
                raise SystemExit('Review private or binary content in '+name)
            if rel.suffix=='.md':
                refs = re.findall(r'\]\(([^)\s]+)\)', text)
                refs.extend(re.findall(r'<(?:a|img)\s+[^>]*?\b(?:href|src)="([^"]+)"', text))
                for ref in refs:
                    if ref.startswith(('https://','#')): continue
                    target=(path.parent/ref.split('#')[0]).resolve().relative_to(ROOT).as_posix()
                    if target not in names and not any(n.startswith(target+'/') for n in names):
                        raise SystemExit('Broken link in '+name+': '+ref)
        result[name]=blob
    return result


def main():
    names = MANIFEST.read_text().splitlines()
    if len(set(names))!=len(names): raise SystemExit('Duplicate release path')
    files = check(set(names))
    version = plistlib.loads(files['src/Info.plist'])['CFBundleShortVersionString']
    if not re.fullmatch(r'\d+\.\d+\.\d+',version): raise SystemExit('Invalid version')
    folder = 'PaperDay-'+version
    out = ROOT/'dist'
    out.mkdir(exist_ok=True)
    dest = out/(folder+'-source.zip')
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        temp = Path(tmp)/dest.name
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            for name,blob in files.items():
                info=zipfile.ZipInfo(folder+'/'+name)
                info.create_system=3
                info.external_attr=(0o100755 if os.access(ROOT/name,os.X_OK) else 0o100644)<<16
                archive.writestr(info,blob,compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None: raise SystemExit('Archive verification failed')
        temp.replace(dest)
    checksum=sha256(dest.read_bytes()).hexdigest()+'  '+dest.name+'\n'
    dest.with_suffix('.zip.sha256').write_text(checksum)
    print(f'{len(files)} files, {dest.relative_to(ROOT)}')
    print(checksum.strip())


if __name__=='__main__':
    main()
