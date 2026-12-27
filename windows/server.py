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
import stat
import sys
import tempfile
import threading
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
import model
import reading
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
DOCUMENTS = ('open', 'translate', 'review')
NO_TOOLS = '当前版本缺少 PDF 工具，请安装带文档工具的 Windows 版。'


def has_pdf_tools():
    try:
        reading.pdf_module()
        return True
    except (UserError, ImportError, OSError):
        return False


PDF_TOOLS = has_pdf_tools()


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
                manual=bool(p.get('manual')), finished=p['finished'], archived=p.get('archived', 0),
                hasPDF=bool(p.get('hasPDF')), hasTranslation=bool(p.get('hasTranslation')),
                hasReview=bool(p.get('hasReview')))


def field(data, key):
    value = data.get(key, '')
    if not isinstance(value, str) or '\x00' in value:
        raise UserError('请检查输入格式。')
    return value.strip()


def paper_files(db, uid):
    """Resolve only known paper slots, directly under this library's documents directory."""
    base = reading.folder(uid)
    row = db.execute('SELECT content FROM papers WHERE uid=?', (uid,)).fetchone()
    if not row:
        raise UserError('未找到这篇论文，请刷新页面。')
    paper = json.loads(row[0])
    expected = reading.ROOT.resolve() / 'documents' / uid
    if (paper.get('uid') != uid or base.is_symlink() or base.parent.is_symlink()
            or base.resolve() != expected):
        raise UserError('论文文件夹异常，请检查本地资料库。')
    slots = {key: base / value for key, value in reading.files(paper).items()}
    slots['review'] = reading.review_pdf(paper, base)
    if not slots['translate'].exists():
        legacy = reading.legacy_pdf(paper, base)
        if legacy.exists():
            slots['translate'] = legacy
    for path in slots.values():
        if path.is_symlink() or path.resolve() != expected / path.name:
            raise UserError('论文文件位置异常。')
        if path.exists():
            info = path.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise UserError('请使用普通 PDF 文件。')
    return slots


def user_message(exc):
    message = str(exc)
    if 'setup.sh' in message or 'macOS' in message:
        return NO_TOOLS
    if re.search(r'\\|(?:^|\s)/\S|[A-Za-z]:/|/(?:Users|private|tmp)/', message):
        return '文档处理失败，请检查本地文档工具和文件权限。'
    return message[:500]


class Documents:
    """One active job per session. A browser refresh never repeats a model call."""
    def __init__(self):
        self._busy = threading.Lock()
        self._mutex = threading.Lock()
        self._state = dict(status='idle', uid='', task='', message='', id='')

    def status(self):
        with self._mutex:
            return self._state.copy()

    def _update(self, status, message):
        with self._mutex:
            self._state.update(status=status, message=message)

    def _acquire(self):
        if not PDF_TOOLS:
            raise UserError(NO_TOOLS)
        if not self._busy.acquire(blocking=False):
            raise UserError('正在处理另一份 PDF，请稍后再试。')

    def start(self, data):
        uid, task = field(data, 'uid'), field(data, 'task')
        if task not in DOCUMENTS or set(data) - {'action','uid','task','confirmed'}:
            raise UserError('不支持此文档操作。')
        if task != 'open' and data.get('confirmed') is not True:
            raise UserError('请先确认将论文文字发送给 Codex。')
        self._acquire()
        try:
            with closing(engine.connect()) as db:
                paper_files(db, uid)
            state = dict(id=secrets.token_hex(12), status='working', uid=uid,
                         task=task, message='正在准备原文…')
            with self._mutex:
                self._state = state.copy()
            threading.Thread(target=self._run, args=(uid, task), daemon=True).start()
            return state
        except Exception:
            self._busy.release()
            raise

    def _run(self, uid, task):
        def report(message):
            self._update('working', user_message(message))
        try:
            with closing(engine.connect()) as db:
                result = reading.document(db, dict(uid=uid, task=task), report)
                if not paper_files(db, uid)[task].is_file():
                    raise UserError('未找到生成的 PDF，请重试。')
            self._update('done', user_message(result.get('notice') or 'PDF 已保存到本机。'))
        except downloads.NeedsPDF as exc:
            self._update('needsPDF', user_message(exc))
        except UserError as exc:
            self._update('failed', user_message(exc))
        except Exception:
            self._update('failed', '文档处理失败，请检查网络、文件权限和可用空间。')
        finally:
            self._busy.release()

    def attach(self, uid, stream, length):
        # The browser supplies only bytes. Neither a client filename nor a path is used.
        self._acquire()
        try:
            with closing(engine.connect()) as db, tempfile.TemporaryDirectory() as tmp:
                if paper_files(db, uid)['open'].exists():
                    raise UserError('这篇论文已有原文，不会覆盖原文件。')
                source = Path(tmp) / 'source.pdf'
                with source.open('xb') as out:
                    while length:
                        chunk = stream.read(min(length, 1024 * 128))
                        if not chunk:
                            raise UserError('文件传输中断，请重新选择。')
                        out.write(chunk)
                        length -= len(chunk)
                with source.open('rb') as check:
                    if not check.read(1024).lstrip().startswith(b'%PDF-'):
                        raise UserError('所选文件不是 PDF，请重新选择。')
                reading.document(db, dict(uid=uid, task='attach', path=str(source)), lambda _: None)
            return dict(attached=True)
        finally:
            self._busy.release()


def request_action(data, documents):
    if not isinstance(data, dict):
        raise UserError('无法读取请求，请刷新页面后重试。')
    action = field(data, 'action')
    if action == 'login':
        if set(data) != {'action'}:
            raise UserError('登录无须提供任何参数。')
        model.start_login()
        return dict(loggedIn=True)
    if action == 'job':
        return documents.status()
    if action == 'document':
        return documents.start(data)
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
        return dict(config=config, conferences=list(CONFERENCES), uid=uid, pdfTools=PDF_TOOLS,
                    papers=[public_paper(p) for p in state['papers']])


class LocalHandler(BaseHTTPRequestHandler):
    timeout = 15
    server_version = 'PaperDay'
    sys_version = ''

    def log_message(self, *args):
        pass  # Request URLs and local data should not end up in a shared console log.

    def send_metadata(self, status, length, content_type, filename=None):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(length))
        if filename:
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; frame-src blob:; object-src 'none'; base-uri 'none'; "
                         "frame-ancestors 'none'; form-action 'none'; img-src 'self' data:")
        self.end_headers()

    def reply(self, status, body, content_type='application/json; charset=utf-8'):
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_metadata(status, len(body), content_type)
        self.wfile.write(body)

    def send_pdf(self, uid, task):
        with closing(engine.connect()) as db:
            path = paper_files(db, uid)[task]
        if not path.is_file():
            return self.reply(404, {'error': '本机没有这份 PDF。'})
        with path.open('rb') as handle:
            info = os.fstat(handle.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                    not 0 < info.st_size <= downloads.MAX_BYTES or
                    not handle.read(1024).lstrip().startswith(b'%PDF-')):
                raise UserError('文件不可读或超过 100 MB。')
            handle.seek(0)
            self.send_metadata(200, info.st_size, 'application/pdf', f'PaperDay-{uid}-{task}.pdf')
            remaining = info.st_size
            try:
                while remaining:
                    chunk = handle.read(min(remaining, 128 * 1024))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            except OSError:
                self.close_connection = True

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
        if (not self.header_is('Host', self.server.authority)
                or not self.header_is('Origin', 'http://' + self.server.authority)
                or not self.header_is('X-PaperDay-Token', self.server.token)):
            return self.reply(403, {'error': '会话已失效，请刷新页面。'})
        attach = re.fullmatch(r'/attach/([0-9a-f]{24})', self.path)
        pdf = re.fullmatch(r'/pdf/([0-9a-f]{24})/(open|translate|review)', self.path)
        if not (self.path == '/api' or attach or pdf):
            return self.reply(404, {'error': '页面不存在。'})
        mime = 'application/pdf' if attach else 'application/json'
        if len(self.headers.get_all('Content-Type', [])) != 1 or self.headers.get_content_type() != mime:
            return self.reply(415, {'error': '请求格式不正确。'})
        lengths = self.headers.get_all('Content-Length', [])
        if ('Transfer-Encoding' in self.headers or len(lengths) != 1
                or not re.fullmatch('[1-9][0-9]{0,8}', lengths[0])
                or int(lengths[0]) > (downloads.MAX_BYTES if attach else MAX_BODY)):
            return self.reply(400, {'error': '请求为空或过长。'})
        try:
            if attach:
                result = self.server.documents.attach(attach[1], self.rfile, int(lengths[0]))
            else:
                try:
                    payload = json.loads(self.rfile.read(int(lengths[0])).decode('utf-8'))
                except (UnicodeError, ValueError, RecursionError):
                    return self.reply(400, {'error': '请求格式无效。'})
                if pdf:
                    if payload != {}:
                        raise UserError('读取 PDF 无须提供地址。')
                    return self.send_pdf(*pdf.groups())
                result = request_action(payload, self.server.documents)
        except UserError as exc:
            # The shared engine also serves the Mac app, which supports local PDFs.
            message = user_message(exc).replace('，或直接导入 PDF', '').replace('，也可以直接导入本机 PDF', '')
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
        self.documents = Documents()

    def handle_error(self, request, client_address):
        # A browser can disconnect during a long-running recommendation.
        # Never print tracebacks containing local paths or request data.
        pass


def main():
    if sys.argv[1:] == ['--check-documents']:
        from check_documents import main as check_documents
        check_documents()
        return
    parser = argparse.ArgumentParser(description='PaperDay')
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
