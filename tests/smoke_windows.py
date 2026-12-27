"""Launch PaperDay.cmd, dist/PaperDay.exe or windows/server.py with a disposable library."""
import argparse
from contextlib import closing
import http.client
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time


def command(target):
    if target.suffix.lower() == '.py':
        return [sys.executable, '-X', 'utf8', '-IB', str(target), '--no-browser']
    if os.name == 'nt':
        if target.name.lower() == 'paperday.cmd':
            # Run from the launcher's directory. Keep paths out of cmd's command string.
            return [os.environ['COMSPEC'], '/d', '/c', r'.\PaperDay.cmd', '--no-browser']
        if target.suffix.lower() == '.exe':
            return [str(target), '--no-browser']
    raise ValueError('Use PaperDay.cmd or PaperDay.exe on Windows, or windows/server.py.')


def wait_for_port(process, log):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f'PaperDay exited during startup ({process.returncode}).')
        # Match only an exact loopback URL, independent of the console encoding.
        with log.open('rb') as output:
            match = re.search(rb'^http://127\.0\.0\.1:(\d{1,5})/\r?$', output.read(65536), re.M)
        if match and 0 < int(match[1]) <= 65535:
            return int(match[1])
        time.sleep(0.1)
    raise TimeoutError('PaperDay did not print its loopback URL within 90 seconds.')


def verify(port, home):
    def request(path, mime, token=None):
        with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=10)) as client:
            if token is None:
                client.request('GET', path)
            else:
                client.request('POST', path, b'{"action":"state"}', {
                    'Origin': f'http://127.0.0.1:{port}', 'Content-Type': 'application/json',
                    'X-PaperDay-Token': token,
                })
            response = client.getresponse()
            data = response.read()
            if response.status != 200 or response.headers.get_content_type() != mime or not data:
                raise RuntimeError(f'Invalid response for {path} (HTTP {response.status}).')
            return data

    page = request('/', 'text/html')
    tokens = re.findall(rb'name="paperday-token" content="([\w-]{32,})"', page)
    if len(tokens) != 1 or b'__PAPERDAY_TOKEN__' in page:
        raise RuntimeError('Missing session token in index.html.')
    request('/app.js', 'text/javascript')
    request('/styles.css', 'text/css')
    for name in ('/day.png', '/icon.png'):
        if not request(name, 'image/png').startswith(b'\x89PNG\r\n\x1a\n'):
            raise RuntimeError(f'Invalid PNG: {name}')
    state = json.loads(request('/api', 'application/json', tokens[0].decode('ascii')))
    if state['papers'] != [] or not (home / 'library.sqlite3').is_file():
        raise RuntimeError('Expected a new, empty library in the isolated directory.')
    if set(state['conferences']) != {'NeurIPS', 'CVPR', 'ICLR', 'ICML', 'KDD'}:
        raise RuntimeError('Unexpected conference list.')


def stop(process, port):
    if process.poll() is None:
        if os.name == 'nt':
            # cmd and PyInstaller can both have children. Never kill anything by image name.
            taskkill = Path(os.environ['SystemRoot']) / 'System32/taskkill.exe'
            subprocess.run([str(taskkill), '/PID', str(process.pid), '/T', '/F'],
                           capture_output=True, timeout=15, check=True)
        else:
            os.killpg(process.pid, signal.SIGTERM)
    process.wait(timeout=15)
    if port is not None:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                # Windows may retry a refused TCP connection before reporting it.
                with socket.create_connection(('127.0.0.1', port), timeout=5):
                    pass
            except ConnectionRefusedError:
                return
            time.sleep(0.1)
        raise RuntimeError('PaperDay is still listening after shutdown.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('launcher', type=Path)
    target = parser.parse_args().launcher.resolve(strict=True)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        home, log = root / '临时 论文库', root / 'startup.log'
        # Keep the bootloader extraction and all library files inside the test directory.
        env = dict(os.environ, PAPERDAY_HOME=str(home), TEMP=temp, TMP=temp, TMPDIR=temp)
        group = (dict(creationflags=subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == 'nt'
                 else dict(start_new_session=True))
        with log.open('wb') as output:
            process = subprocess.Popen(command(target), cwd=target.parent, env=env,
                                       stdin=subprocess.DEVNULL, stdout=output,
                                       stderr=subprocess.STDOUT, **group)
            port = None
            try:
                port = wait_for_port(process, log)
                verify(port, home)
            finally:
                stop(process, port)
    print(f'{target.name} smoke test passed.')


if __name__ == '__main__':
    main()
