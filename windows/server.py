"""PaperDay Lite. Only the current loopback session can access the local library."""
import argparse
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
from urllib.parse import urlsplit
import webbrowser


ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1]))
WEB = ROOT / 'windows'
if not os.getenv('PAPERDAY_HOME'):
    if os.name == 'nt':
        local = Path(os.getenv('LOCALAPPDATA') or Path.home() / 'AppData/Local')
        library = local / 'PaperDay'
    else:
        library = Path.home() / '.local/share/PaperDayLite'
    os.environ['PAPERDAY_HOME'] = str(library)
sys.path.insert(0, str(ROOT / 'src'))
import downloads
import engine
import intake
from sources import CONFERENCES, HOSTS, UserError


STATIC = {
    '/': (WEB / 'index.html', 'text/html; charset=utf-8'),
    '/index.html': (WEB / 'index.html', 'text/html; charset=utf-8'),
    '/app.js': (WEB / 'app.js', 'text/javascript; charset=utf-8'),
    '/styles.css': (WEB / 'styles.css', 'text/css; charset=utf-8'),
    '/day.png': (ROOT / 'Art/Day.png', 'image/png'),
    '/icon.png': (WEB / 'icon.png', 'image/png'),
}
MAX_BODY = 16384
LINK_HOSTS = downloads.ALLOWED | set(HOSTS.values()) | {'doi.org'}


def public_url(url):
    """Only return HTTPS source links. Never expose file paths or arbitrary protocols."""
    try:
        return url if (url and not re.search(r'[\x00-\x20\\]', url)
                       and urlsplit(url).scheme == 'https'
                       and urlsplit(url).netloc in LINK_HOSTS) else ''
    except ValueError:
        return ''


def public_paper(p):
    fields = ('uid', 'venue', 'year', 'title', 'authors', 'zh', 'tag', 'zhAbstract',
              'abstract', 'project', 'feedback')
    item = {key: p.get(key) or '' for key in fields}
    for key in ('url', 'original', 'pdf'):
        item[key] = public_url(p.get(key))
    return dict(item, highlights=p.get('highlights') or [], issue=p['issue'],
                manual=bool(p.get('manual')), finished=p['finished'], archived=p.get('archived', 0))


def field(data, key):
    value = data.get(key, '')
    if not isinstance(value, str) or '\x00' in value:
        raise UserError('请检查输入格式。')
    return value.strip()


def request_action(data):
    if not isinstance(data, dict):
        raise UserError('无法读取请求，请刷新页面后重试。')
    action = field(data, 'action')
    uid = None
    with closing(engine.connect()) as db:
        if action == 'generate':
            venues = data.get('venues')
            if not isinstance(venues, list) or not venues or any(v not in CONFERENCES for v in venues):
                raise UserError('请至少选择一个支持的会议。')
            cfg = dict(engine.DEFAULT, project=field(data, 'project'), topic=field(data, 'topic'),
                       venues=venues, year=field(data, 'year') or 'latest', count=1, auto=False)
            if not cfg['topic']:
                raise UserError('请输入研究方向。')
            cfg = engine.validate(cfg)
            engine.save_config(db, cfg)
            engine.generate(db, daily=False, manual=cfg)
            uid = db.execute('SELECT uid FROM papers WHERE issue > 0 ORDER BY issue DESC LIMIT 1').fetchone()[0]
        elif action == 'import':
            # Never pass client-provided paths or arbitrary engine commands through.
            uid, _ = intake.ingest(db, dict(link=field(data, 'link'), title=field(data, 'title'),
                                            project=field(data, 'project')))
        elif action in ('mark', 'hide', 'restore'):
            uid = field(data, 'uid')
            if not re.fullmatch('[0-9a-f]{24}', uid):
                raise UserError('无法识别这篇论文，请刷新页面后重试。')
            if action == 'mark':
                status = field(data, 'status')
                if status not in ('read', 'reading', 'unread'):
                    raise UserError('请选择有效的阅读状态。')
                engine.mark(db, dict(uid=uid, field='finished', value=status == 'read',
                                     reading=status == 'reading'))
            else:
                engine.feedback(db, uid, 'dislike' if action == 'hide' else 'undo')
        elif action != 'state':
            raise UserError('此操作暂不支持。')
        state = engine.state(db, include_login=False)
        config = {key: state['config'].get(key, '') for key in ('topic','venues','project','year')}
        return dict(config=config, conferences=list(CONFERENCES), uid=uid,
                    papers=[public_paper(p) for p in state['papers']])


class LocalHandler(BaseHTTPRequestHandler):
    timeout = 15
    server_version = 'PaperDay'
    sys_version = ''

    def log_message(self, *args):
        pass  # Request URLs and local data should not end up in a shared console log.

    def reply(self, status, body, content_type='application/json; charset=utf-8'):
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; object-src 'none'; base-uri 'none'; "
                         "frame-ancestors 'none'; form-action 'none'; img-src 'self' data:")
        self.end_headers()
        self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {'error': '请求无效。'})

    def header_is(self, field_name, value):
        return self.headers.get_all(field_name) == [value]

    def do_GET(self):
        if not self.header_is('Host', self.server.authority):
            return self.reply(403, {'error': '仅限本机访问。'})
        if self.path not in STATIC:
            return self.reply(404, {'error': '页面不存在。'})
        path, content_type = STATIC[self.path]
        try:
            body = path.read_bytes()
        except OSError:
            return self.reply(500, {'error': '界面文件缺失，请完整解压后重新启动。'})
        if path == WEB / 'index.html':
            body = body.replace(b'__PAPERDAY_TOKEN__', self.server.token.encode('ascii'))
        self.reply(200, body, content_type)

    def do_POST(self):
        if (self.path != '/api' or not self.header_is('Host', self.server.authority)
                or not self.header_is('Origin', 'http://' + self.server.authority)
                or not self.header_is('X-PaperDay-Token', self.server.token)):
            return self.reply(403, {'error': '会话已失效，请刷新页面。'})
        if self.headers.get_content_type() != 'application/json':
            return self.reply(415, {'error': '仅支持 JSON 请求。'})
        lengths = self.headers.get_all('Content-Length', [])
        if ('Transfer-Encoding' in self.headers or len(lengths) != 1
                or not re.fullmatch('[1-9][0-9]{0,4}', lengths[0]) or int(lengths[0]) > MAX_BODY):
            return self.reply(400, {'error': '请求为空或过长。'})
        try:
            payload = json.loads(self.rfile.read(int(lengths[0])).decode('utf-8'))
        except (UnicodeError, ValueError, RecursionError):
            return self.reply(400, {'error': '请求格式无效。'})
        try:
            result = request_action(payload)
        except UserError as exc:
            # The shared engine also serves the Mac app, which supports local PDFs.
            message = str(exc).replace('，或直接导入 PDF', '').replace('，也可以直接导入本机 PDF', '')
            return self.reply(400, {'error': message})
        except (OSError, sqlite3.Error):
            return self.reply(500, {'error': '无法完成操作，请检查本机存储和网络连接。'})
        except Exception:
            return self.reply(500, {'error': '暂时无法完成操作，请刷新后重试。'})
        self.reply(200, result)


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self):
        super().__init__(('127.0.0.1', 0), LocalHandler)
        self.authority = f'127.0.0.1:{self.server_port}'
        self.token = secrets.token_urlsafe(32)

    def handle_error(self, request, client_address):
        # A browser can disconnect during a long-running recommendation.
        # Never print tracebacks containing local paths or request data.
        pass


def main():
    parser = argparse.ArgumentParser(description='PaperDay Lite')
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    engine.progress = lambda message: None
    with LocalServer() as server:
        url = 'http://' + server.authority + '/'
        print(url, flush=True)
        print('请保持此窗口打开，按 Ctrl+C 退出 PaperDay。浏览器未打开时，请复制上方地址访问。', flush=True)
        if not args.no_browser:
            try:
                webbrowser.open(url)
            except (OSError, webbrowser.Error):
                pass  # The address is also available in the terminal.
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
