"""Build the two offline document runtimes from pinned upstream artifacts."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bundle_codex

ROOT = Path(__file__).resolve().parents[1]
NODE = '24.22.3'
SHELL = 'https://cdn.playwright.dev/dbazure/download/playwright/builds/chromium/1194/'
FONT = 'https://raw.githubusercontent.com/google/fonts/main/ofl/notosanssc/'
FILES = {
    'browser-mac.zip': (SHELL+'chromium-headless-shell-mac-arm64.zip', 'c4c97caab34c16f9a2bb411da0e68505deacb35c86d70db63dc117381a5e6d60'),
    'browser-win.zip': (SHELL+'chromium-headless-shell-win64.zip', 'c745ef87016c69b11f461ca5eced32c69abcf1ae450e37b450585de9f446e103'),
    'COPYING': ('https://raw.githubusercontent.com/chromium/chromium/main/LICENSE','368cca1106be99d39ecd32a38d8305585d802a475effb66380b91ffc9bcf709b'),
    'node-mac.tar.gz': (f'https://nodejs.org/dist/v{NODE}/node-v{NODE}-darwin-arm64.tar.gz','ff6e17d4874b76d272212b908cc020d6e815fba5a6c7eaaa06add725840307fd'),
    'node-win.zip': (f'https://nodejs.org/dist/v{NODE}/node-v{NODE}-win-x64.zip','e612af99f626ab415ea225af6bce5c971feb448cb5cae250bb1c3fa50c5f7d9f'),
    'Chinese.ttf': (FONT+'NotoSansSC%5Bwght%5D.ttf','a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da'),
    'OFL.txt': (FONT+'OFL.txt','1c05c68c34f9708415aada51f17e1b0092d2cea709bf4a94cd38114f9e73d7d9'),
}


def build(tools, work, cache):
    def get(name):
        url, sha = FILES[name]
        return bundle_codex.fetch(cache/'download' if cache else None, work, name, url, bytes.fromhex(sha))

    windows = sys.platform == 'win32'
    target = 'win32-x64' if windows else 'darwin-arm64'
    tools.mkdir(parents=True, exist_ok=False)
    bundle_codex.stage(tools, target, cache/'cli' if cache else None)
    node = tools/'node'
    node.mkdir()
    if windows:
        with zipfile.ZipFile(get('node-win.zip')) as z:
            for name in ['node.exe','LICENSE']:
                (node/name).write_bytes(z.read(f'node-v{NODE}-win-x64/{name}'))
    else:
        with tarfile.open(get('node-mac.tar.gz')) as z:
            for name in ['bin/node','LICENSE']:
                bundle_codex.extract(z, f'node-v{NODE}-darwin-arm64/{name}', node/Path(name).name)
        (node/'node').chmod(0o755)

    # Only the Chromium headless shell is needed. No Chrome user profile,
    # Playwright installer cache, browser extensions or FFmpeg are copied.
    browser = tools/'browser'
    variant = 'win' if windows else 'mac'
    with zipfile.ZipFile(get(f'browser-{variant}.zip')) as z:
        z.extractall(browser)
    if not windows:
        (browser/'chrome-mac/headless_shell').chmod(0o755)
    shutil.copyfile(get('COPYING'),browser/'LICENSE')
    fonts = tools/'fonts'
    fonts.mkdir()
    with TTFont(get('Chinese.ttf')) as font:
        instantiateVariableFont(font, {'wght':400}, inplace=True)
        font.save(fonts/'Chinese.ttf')
    shutil.copyfile(get('OFL.txt'), fonts/'OFL.txt')

    layout=tools/'layout'
    layout.mkdir()
    for name in ['package-lock.json','package.json']:
        shutil.copyfile(ROOT/'scripts'/name,layout/name)
    npm = shutil.which('npm.cmd' if windows else 'npm')
    if not npm:
        raise RuntimeError('npm is required on the build host')
    subprocess.run([npm,'ci','--ignore-scripts','--no-audit','--no-fund','--omit=optional',
                    '--no-bin-links'], cwd=layout, check=True)
    # Keep the libraries and their notices, omit installer scripts and browser binaries.
    (layout/'node_modules/.package-lock.json').unlink(missing_ok=True)
    if not windows:
        for path in [node/'node', *sorted(browser.rglob('*.dylib')),browser/'chrome-mac/headless_shell']:
            subprocess.run(['codesign','--force','--sign','-',str(path)],check=True)
    info = dict(format=1,platform=target,node=NODE,codex=bundle_codex.VERSION,
                chromium='141.0.7390.37', chineseFont='Noto Sans SC, static Regular instance',
                inputs={name:url for name,(url,_) in FILES.items() if 'win' not in name and 'mac' not in name or variant in name})
    (tools/'runtime.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('directory',type=Path)
    cli.add_argument('--cache',type=Path)
    args=cli.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        build(args.directory.resolve(),Path(temp),args.cache)
