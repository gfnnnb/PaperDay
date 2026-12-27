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
import sqlite3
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


def sample_pdf():
    """One-page, text-based synthetic PDF. Do not depend on the engine under test."""
    stream = b'BT /F1 12 Tf 30 140 Td (Offline PaperDay sample) Tj ET\n'
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] '
        b'/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        b'<< /Length %d >>\nstream\n' % len(stream) + stream + b'endstream',
    ]
    body = b'%PDF-1.4\n'
    offsets = []
    for n, item in enumerate(objects, 1):
        offsets.append(len(body))
        body += b'%d 0 obj\n' % n + item + b'\nendobj\n'
    start = len(body)
    body += b'xref\n0 6\n0000000000 65535 f \n'
    body += b''.join(b'%010d 00000 n \n' % offset for offset in offsets)
    return body + b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n' % start + b'%%EOF\n'


def verify(port, home, with_pdf=False):
    def request(path, mime, token=None, body=None):
        with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=10)) as client:
            if token is None:
                client.request('GET', path)
            else:
                body = body if body is not None else dict(action='state')
                raw = isinstance(body, bytes)
                client.request('POST', path, body if raw else json.dumps(body).encode(), {
                    'Origin': f'http://127.0.0.1:{port}',
                    'Content-Type': 'application/pdf' if raw else 'application/json',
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
    token = tokens[0].decode('ascii')

    def api(action, **fields):
        return json.loads(request('/api', 'application/json', token, dict(action=action, **fields)))

    state = api('state')
    if state['papers'] != [] or not (home / 'library.sqlite3').is_file():
        raise RuntimeError('Expected a new, empty library in the isolated directory.')
    if set(state['conferences']) != {'NeurIPS', 'CVPR', 'ICLR', 'ICML', 'KDD'}:
        raise RuntimeError('Unexpected conference list.')
    if not with_pdf:
        return
    if not state.get('pdfTools'):
        raise RuntimeError('Missing PDF engine in this build.')
    # No real source URL and no login or model requests.
    uid = 'e' * 24
    paper = dict(uid=uid, venue='Test', year='2026', title='Offline PaperDay sample',
                 authors='', url='', project='离线测试', manual=True)
    with closing(sqlite3.connect(home / 'library.sqlite3')) as db, db:
        db.execute('INSERT INTO papers(uid, issue, content) VALUES(?,0,?)', (uid, json.dumps(paper)))
    pdf = sample_pdf()
    result = json.loads(request('/attach/' + uid, 'application/json', token, pdf))
    if not result.get('attached') or not api('state')['papers'][0].get('hasPDF'):
        raise RuntimeError('Could not attach synthetic PDF.')
    if request('/pdf/' + uid + '/open', 'application/pdf', token, {}) != pdf:
        raise RuntimeError('PaperDay did not return the attached PDF unchanged.')
    job = api('document', uid=uid, task='open')
    deadline = time.monotonic() + 30
    while job['status'] == 'working' and time.monotonic() < deadline:
        time.sleep(0.15)
        job = api('job')
    if job['status'] != 'done' or job['uid'] != uid:
        raise RuntimeError('Failed to open a previously attached PDF.')
    done = api('mark', uid=uid, status='read')['papers'][0]
    folder = home/'archive'/'已归档'/'离线测试'/'论文原文'
    if not done.get('archived') or [item.read_bytes() for item in folder.glob('*.pdf')] != [pdf]:
        raise RuntimeError('Expected an archived copy of the synthetic PDF.')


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
    parser.add_argument('--with-pdf', action='store_true', help='Check the PDF engine using a synthetic paper.')
    args = parser.parse_args()
    target = args.launcher.resolve(strict=True)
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
                verify(port, home, args.with_pdf)
            finally:
                stop(process, port)
    print(f'{target.name} smoke test passed.')


if __name__ == '__main__':
    main()
