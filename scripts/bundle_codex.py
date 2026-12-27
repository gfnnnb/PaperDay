"""Stage the pinned Codex CLI for a PaperDay build, never a local user installation."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.request


VERSION = '0.180.0'
UPSTREAM = f'https://raw.githubusercontent.com/openai/codex/rust-v{VERSION}'
# npm registry dist.integrity, base64 SHA-512. A version change requires reviewing
# both archives, helper layout, exec isolation flags and upstream notices.
PACKAGES = {
    'darwin-arm64': ('aarch64-apple-darwin',
        '19IG8fNGmwNPqdkP9EusfDJKCP1iexr+WqpgUMSBD5fSstK25p4G+g4w43G1Mlu286PI+nFEDWyA1bjVSTxAJA=='),
    'win32-x64': ('x86_64-pc-windows-msvc',
        'd2lvL89PG2IqUOoF66EeGOUP9swhXcXDrjcEUqf0oEwa6jUWbGGpi6pnZWugr4UsqsHNcPgMlA5JnHINRH6g0Q=='),
}
NOTICES = {
    'LICENSE': (UPSTREAM+'/LICENSE', 'd17f227e4df5da1600391338865ce0f3055211760a36688f816941d58232d8dc'),
    'NOTICE': (UPSTREAM+'/NOTICE', '9d71575ecfd9a843fc1677b0efb08053c6ba9fd686a0de1a6f5382fd3c220915'),
    'WEZTERM-LICENSE': (UPSTREAM+'/third_party/wezterm/LICENSE',
                        '331312c214f14dc1455a0e45e3a66f4b70bbc73916cffd525570e8cdb9d63bf4'),
}


def fetch(cache, work, name, url, digest):
    path = cache/name if cache and (cache/name).is_file() else work/name
    if not path.exists():
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url, timeout=150) as response, path.open('wb') as output:
                    shutil.copyfileobj(response, output)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha512' if len(digest)==64 else 'sha256').digest()
    if actual != digest:
        raise ValueError('Integrity check failed for '+name)
    return path


def extract(archive, member, destination):
    entry = archive.getmember(member)
    if not entry.isfile():
        raise ValueError('Not a regular file: '+member)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with archive.extractfile(entry) as src, destination.open('xb') as dest:
        shutil.copyfileobj(src, dest)


def stage(tools, target, cache=None):
    triple, integrity = PACKAGES[target]
    tools.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tools) as temp:
        work = Path(temp)
        out = work/'codex'
        archive_name = f'codex-{VERSION}-{target}.tgz'
        url = 'https://registry.npmjs.org/@openai/codex/-/'+archive_name
        package = fetch(cache, work, 'openai-'+archive_name, url, base64.b64decode(integrity))
        vendor = f'package/vendor/{triple}/'
        windows = target == 'win32-x64'
        name = 'codex.exe' if windows else 'codex'
        with tarfile.open(package, 'r:gz') as archive:
            extract(archive, vendor+'bin/'+name, out/name)
            (out/name).chmod(0o755)
            if windows:
                for helper in ('codex-command-runner.exe', 'codex-windows-sandbox-setup.exe'):
                    relative = 'codex-resources/'+helper
                    extract(archive, vendor+relative, out/relative)
                # The upstream Windows package-root layout requires the metadata
                # entrypoint to match the adjacent executable's filename.
                meta = json.load(archive.extractfile(vendor+'codex-package.json'))
                if meta['layoutVersion'] != 1 or meta['entrypoint'] != 'bin/'+name:
                    raise ValueError('Unsupported Codex packaging layout')
                meta['entrypoint'] = name
                (out/'codex-package.json').write_text(json.dumps(meta, indent=2)+'\n',encoding='utf-8')
        for filename,(address,sha256) in NOTICES.items():
            shutil.copyfile(fetch(cache,work,filename,address,bytes.fromhex(sha256)),out/filename)
        # Codex NOTICE credits Ratatui. The digest comes from the tagged Cargo.lock.
        crate = fetch(cache,work,'ratatui-0.30.2.crate',
                      'https://static.crates.io/crates/ratatui/ratatui-0.30.2.crate',
                      bytes.fromhex('3274ba0a2c5e1bcad2a2005d20f4dc59dad26b2eb0940fb094500dba4099d57d'))
        with tarfile.open(crate,'r:gz') as archive:
            extract(archive,'ratatui-0.30.2/LICENSE',out/'RATATUI-LICENSE')
        (out/'SOURCE.txt').write_text(
            f'OpenAI Codex CLI {VERSION}\n{url}\nsha512-{integrity}\n'
            f'https://github.com/openai/codex/tree/rust-v{VERSION}\n'
            'PaperDay packages the CLI without voice, search or code-mode helpers.\n'
            'On Windows PaperDay adjusts the metadata entrypoint to codex.exe.\n',
            encoding='utf-8')
        out.rename(tools/'codex')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tools',type=Path,help='Tools directory in a fresh build')
    parser.add_argument('--cache',type=Path,help='Optional directory of pinned upstream archives and notices')
    args = parser.parse_args()
    target = {('darwin','arm64'):'darwin-arm64',
              ('win32','amd64'):'win32-x64',('win32','x86_64'):'win32-x64'}.get(
        (sys.platform,platform.machine().lower()))
    if not target:
        parser.error('Use a macOS arm64 or Windows x64 builder')
    stage(args.tools,target,args.cache)
    print('Bundled Codex CLI', VERSION, target)


if __name__=='__main__':
    main()
