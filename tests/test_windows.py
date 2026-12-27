"""Offline loopback integration tests with synthetic metadata and an isolated library."""
from contextlib import ExitStack
import http.client
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
with patch.object(sys, 'path', [str(BASE / 'src'), str(BASE), str(BASE / 'tests'), *sys.path]):
    import engine
    import model
    import reading
    import sources
    from smoke_windows import sample_pdf
    with patch.dict(os.environ):
        from windows import server


class LiteTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())) / '测试 目录'
        stack.enter_context(patch.dict(os.environ, {'PAPERDAY_HOME': str(self.root)}))
        for module in (engine, model, sources, reading):
            stack.enter_context(patch.object(module, 'ROOT', self.root))
        for module in (engine, sources):
            stack.enter_context(patch.object(module, 'CACHE', self.root / 'cache'))
        stack.enter_context(patch.object(reading, 'ARCHIVE', self.root / 'archive'))
        stack.enter_context(patch.object(engine, 'PLIST', self.root / 'no-schedule'))
        self.net = stack.enter_context(patch.object(sources, 'fetch', side_effect=sources.UserError('离线')))
        self.login = stack.enter_context(patch.object(model, 'connected', return_value=True))
        stack.enter_context(patch.object(model, 'codex_command', return_value=['codex']))
        self.model = stack.enter_context(patch.object(model, 'infer', side_effect=AssertionError('No real model')))
        self.schedule = stack.enter_context(patch.object(engine, 'schedule', side_effect=AssertionError('No scheduler')))
        stack.enter_context(patch.object(engine, 'progress'))
        self.server = stack.enter_context(server.LocalServer())
        thread = threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        stack.callback(thread.join, 1)
        stack.callback(self.server.shutdown)
        self.headers = {'Content-Type': 'application/json', 'X-PaperDay-Token': self.server.token,
                        'Origin': 'http://' + self.server.authority}

    def request(self, path='/', data=None, headers=None, status=200):
        connection = http.client.HTTPConnection(self.server.authority, timeout=10)
        try:
            method = 'GET' if data is None else 'POST'
            body = json.dumps(data).encode() if isinstance(data, dict) else data
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            result = response.read()
            self.assertEqual(response.status, status, result[:120])
            self.assertEqual(response.getheader('Cache-Control'), 'no-store')
            self.assertIsNone(response.getheader('Access-Control-Allow-Origin'))
            if response.getheader('Content-Type').startswith('application/json'):
                return json.loads(result)
            if response.getheader('Content-Type') == 'application/pdf':
                self.assertRegex(response.getheader('Content-Disposition'),
                                 r'^attachment; filename="PaperDay-[a-f0-9]{24}-(open|translate|review)\.pdf"$')
                self.assertEqual(response.getheader('X-Content-Type-Options'), 'nosniff')
            return result
        finally:
            connection.close()

    def api(self, action, *, expected=200, **values):
        return self.request('/api', dict(action=action, **values), self.headers, status=expected)

    def upload(self, uid, body, status=200):
        return self.request('/attach/' + uid, body, {**self.headers, 'Content-Type':'application/pdf'},
                            status=status)

    def wait_job(self, expected):
        deadline = time.monotonic() + 5
        job = self.api('job')
        while job['status'] == 'working' and time.monotonic() < deadline:
            time.sleep(0.02)
            job = self.api('job')
        self.assertEqual(job['status'], expected, job)
        self.assertNotIn(str(self.root), json.dumps(job, ensure_ascii=False))
        return job

    def add_paper(self):
        return self.api('import', link='2410.12345', title='离线测试', project='文档')['uid']

    def test_login_requires_button_action_and_returns_no_secrets(self):
        with patch.object(model, 'start_login', return_value=True) as login:
            self.api('state')
            self.api('login', expected=400, command='ignored')
            self.request('/api', {'action':'login'}, {**self.headers,'Origin':'null'}, status=403)
            login.assert_not_called()
            self.assertEqual(self.api('login'), {'loggedIn':True})
            login.assert_called_once_with()
            login.side_effect = sources.UserError('未完成登录')
            self.assertEqual(self.api('login', expected=400), {'error':'未完成登录'})
        self.login.assert_not_called()

    def test_protected_pdf_routes_and_confirmation(self):
        uid = self.add_paper()
        pdf = '/pdf/' + uid + '/open'
        attach = '/attach/' + uid
        file_headers = {**self.headers, 'Content-Type':'application/pdf'}
        for route in (pdf, attach):
            self.request(route, status=404)
            self.request(route, b'invalid', {}, status=403)
            self.request(route, b'invalid', {**self.headers, 'Origin':'null'}, status=403)
        self.request(attach, {}, self.headers, status=415)
        self.request(attach, b'x', {**file_headers,'Content-Length':'104857601'}, status=400)
        self.request(pdf, {}, self.headers, status=404)
        self.request(pdf, {'path':'/private/example'}, self.headers, status=400)
        self.request(pdf + '/../other', {}, self.headers, status=404)
        self.request('/pdf/'+'b'*24+'/open', {}, self.headers, status=400)
        with patch.object(server, 'PDF_TOOLS', True), patch.object(reading, 'document') as document:
            for task in ('review','translate'):
                for value in (False, 'true', 1):
                    self.api('document', uid=uid, task=task, confirmed=value, expected=400)
            self.api('document', uid=uid, task='attach', confirmed=True, expected=400)
            self.api('document', uid=uid, task='open', path='/tmp/untrusted', expected=400)
            self.api('document', uid='../bad', task='open', expected=400)
            self.upload(uid, b'<html>not a pdf</html>', status=400)
            document.assert_not_called()
        self.assertEqual(self.api('job')['status'],'idle')
        self.model.assert_not_called()

    def test_existing_pdf_available_without_engine_but_rejects_unsafe_files(self):
        uid = self.add_paper()
        p = self.api('state')['papers'][0]
        path = reading.folder(uid)/reading.files(p)['open']
        pdf = '/pdf/' + uid + '/open'
        with patch.object(server, 'PDF_TOOLS', False):
            self.assertFalse(self.api('state')['pdfTools'])
            self.upload(uid, sample_pdf(), status=400)
            self.api('document', uid=uid, task='review', confirmed=True, expected=400)
            path.write_bytes(b'<html>invalid</html>')
            self.request(pdf, {}, self.headers, status=400)
            path.write_bytes(sample_pdf())
            self.assertEqual(self.request(pdf, {}, self.headers), sample_pdf())
            extra = self.root / 'unrelated.pdf'
            os.link(path, extra)
            self.request(pdf, {}, self.headers, status=400)
        self.model.assert_not_called()

    def test_download_failure_manual_attach_translate_review_and_archive(self):
        uid = self.add_paper()
        pdf = sample_pdf()
        def generate(p, base, source, kind, progress):
            self.assertEqual(source.read_bytes(), pdf)
            progress('正在排版')
            out = base / reading.files(p)[kind]
            out.write_bytes(pdf)
            return out
        with ExitStack() as stack:
            if not server.PDF_TOOLS:
                stack.enter_context(patch.object(server, 'PDF_TOOLS', True))
                stack.enter_context(patch.object(reading, 'validate_pdf',
                                                  side_effect=lambda path: self.assertEqual(path.read_bytes(),pdf)))
            fetch = stack.enter_context(patch.object(reading,'fetch_pdf',side_effect=reading.NeedsPDF('无权限')))
            process = stack.enter_context(patch.object(reading,'process',side_effect=generate))
            self.api('document', uid=uid, task='translate', confirmed=True)
            self.assertIn('无权限', self.wait_job('needsPDF')['message'])
            self.assertEqual(self.upload(uid,pdf),{'attached':True})
            self.upload(uid,pdf,status=400)
            process.assert_not_called()
            for task in ('open','translate','review'):
                start = self.api('document', uid=uid, task=task, confirmed=True)
                done = self.wait_job('done')
                self.assertEqual(done['id'],start['id'])
                self.assertEqual(self.request('/pdf/'+uid+'/'+task,{},self.headers),pdf)
            self.assertEqual(process.call_count,2)
            fetch.assert_called_once()
            paper = self.api('state')['papers'][0]
            self.assertTrue(all(paper[k] for k in ('hasTranslation','hasReview','hasPDF')))
            self.assertNotIn(str(self.root),json.dumps(paper,ensure_ascii=False))
            self.api('mark',uid=uid,status='read')
            folder = self.root/'archive'/'已归档'/'文档'
            self.assertEqual(len(list(folder.glob('*/*.pdf'))),3)
        self.model.assert_not_called()

    def test_auto_download_only_after_click_then_reuse(self):
        uid = self.add_paper()
        pdf = sample_pdf()
        def save(url, file):
            self.assertEqual(url, 'https://arxiv.org/pdf/2410.12345')
            file.write_bytes(pdf)
        with ExitStack() as stack:
            if not server.PDF_TOOLS:
                stack.enter_context(patch.object(server,'PDF_TOOLS',True))
                stack.enter_context(patch.object(reading,'validate_pdf',
                                                  side_effect=lambda path: self.assertEqual(path.read_bytes(),pdf)))
            fetch = stack.enter_context(patch.object(reading,'fetch_pdf',side_effect=save))
            self.assertFalse(self.api('state')['papers'][0]['hasPDF'])
            fetch.assert_not_called()
            for _ in range(2):
                self.api('document',uid=uid,task='open')
                self.wait_job('done')
                self.assertTrue(self.api('state')['papers'][0]['hasPDF'])
                self.assertEqual(self.request('/pdf/'+uid+'/open',{},self.headers),pdf)
            fetch.assert_called_once()
        self.model.assert_not_called()
        self.login.assert_not_called()

    @patch.object(server, 'PDF_TOOLS', True)
    def test_only_one_document_job_and_no_path_leak(self):
        uid = self.add_paper()
        started, finish = threading.Event(), threading.Event()
        def handler(db, msg, progress):
            progress('正在精读 1 / 2')
            started.set()
            finish.wait(5)
            raise OSError(str(self.root))
        with patch.object(reading, 'document', side_effect=handler) as doc:
            self.api('document',uid=uid,task='review',confirmed=True)
            try:
                self.assertTrue(started.wait(2))
                self.assertEqual(self.api('job')['message'],'正在精读 1 / 2')
                self.api('document',uid=uid,task='translate',confirmed=True,expected=400)
                self.upload(uid,sample_pdf(),status=400)
            finally:
                finish.set()
            self.wait_job('failed')
            doc.assert_called_once()

    def test_no_browser_startup(self):
        with patch.object(sys, 'argv', ['server.py', '--no-browser']), \
             patch.object(sys, 'stdout', io.StringIO()) as output, \
             patch.object(server.webbrowser, 'open') as browser, \
             patch.object(server.LocalServer, 'serve_forever', side_effect=KeyboardInterrupt):
            server.main()
        browser.assert_not_called()
        url, hint = output.getvalue().splitlines()
        self.assertRegex(url, r'^http://127\.0\.0\.1:\d+/$')
        self.assertIn('Ctrl+C', hint)
        self.assertNotIn(str(self.root), output.getvalue())

    def test_local_page_and_isolated_state(self):
        self.assertEqual(self.server.server_address[0], '127.0.0.1')
        page = self.request()
        self.assertEqual(page.count(self.server.token.encode()), 1)
        self.assertNotIn(b'__PAPERDAY_TOKEN__', page)
        for name in ('/app.js', '/styles.css', '/icon.png', '/day.png'):
            self.assertTrue(self.request(name))
        state = self.api('state')
        self.assertEqual(state['conferences'], ['NeurIPS','ICLR','CVPR','ICML','KDD'])
        self.assertEqual(state['papers'], [])
        self.assertEqual(set(state['config']), {'project','topic','venues','year'})
        self.assertNotIn(str(self.root), json.dumps(state, ensure_ascii=False))
        self.net.assert_not_called()
        self.model.assert_not_called()
        self.login.assert_not_called()
        self.schedule.assert_not_called()

    def test_access_and_input_limits(self):
        self.request('/server.py', status=404)
        self.request('/api', status=404)
        self.request('/../src/model.py', status=404)
        self.request(headers={'Host': 'example.invalid'}, status=403)
        for header in ('Host', 'Origin', 'X-PaperDay-Token'):
            self.request('/api', {'action':'state'}, {**self.headers, header:'invalid'}, status=403)
        self.request('/api', {'action':'state'}, {'Content-Type':'application/json'}, status=403)
        self.request('/api', b'{}', {**self.headers,'Content-Type':'text/plain'}, status=415)
        self.request('/api', b'bad json', self.headers, status=400)
        self.request('/api', b'[]', self.headers, status=400)
        self.request('/api', b' ' * 17000, self.headers, status=400)
        self.api('remove', expected=400)
        self.api('generate', venues=['arXiv'], expected=400)
        self.api('generate', venues=['CVPR'], topic='  ', expected=400)
        self.api('generate', venues=['CVPR'], topic='video', project='../invalid', expected=400)
        self.api('mark', uid='bad', status='read', expected=400)
        self.api('import', path=str(self.root / 'local.pdf'), expected=400)
        self.net.assert_not_called()
        self.login.assert_not_called()
        self.schedule.assert_not_called()

    def test_recommend_archive_restore_and_filter(self):
        quote = 'A synthetic comparison of two methods on an invented benchmark.'
        sample = sources.paper('ICLR', 2026, 'A study of video models',
                               'https://iclr.cc/virtual/2026/poster/123',
                               original='https://openreview.net/forum?id=Fixture',
                               abstract=quote, privateField='internal')
        self.model.side_effect = None
        self.model.return_value = dict(picks=[dict(id=0,zh='虚构的论文',tag='示例',
             highlights=[dict(text='对比两种方法。',quote=quote)], zhAbstract='摘要示例。')])
        with patch.object(engine,'collect',return_value=([sample],[],[])), \
             patch.object(model,'enrich',side_effect=lambda rows:rows):
            result = self.api('generate', topic='video', project='视频问答', venues=['ICLR'],
                              year='latest', count=10, auto=True)
        self.schedule.assert_not_called()
        self.model.assert_called_once()
        self.assertEqual(result['uid'],sample['uid'])
        paper, = result['papers']
        uid = paper['uid']
        self.assertEqual(paper['pdf'], 'https://openreview.net/pdf?id=Fixture')
        self.assertEqual(paper['highlights'], ['对比两种方法。'])
        self.assertEqual(paper['zhAbstract'], '摘要示例。')
        self.assertFalse(paper['manual'])
        for key in ('recordPath', 'privateField','projectRecordPath','archiveRoot'):
            self.assertNotIn(key, paper)
        self.assertNotIn('internal',json.dumps(result))
        self.assertTrue(self.api('hide',uid=uid)['papers'][0]['feedback']=='dislike')
        self.assertFalse(self.api('restore',uid=uid)['papers'][0]['feedback'])
        self.assertEqual(self.api('mark',uid=uid,status='reading')['papers'][0]['finished'],-1)
        self.api('mark',uid=uid,status='read')
        saved = self.api('state')['papers'][0]
        self.assertGreater(saved['finished'],0)
        self.assertGreater(saved['archived'],0)
        folder = self.root/'archive'/'已归档'/'视频问答'/'文献记录'
        self.assertEqual(len(list(folder.glob('*.md'))),1)
        back = self.api('mark',uid=uid,status='unread')['papers'][0]
        self.assertEqual((back['finished'],back['archived']),(0,0))
        self.assertEqual(len(list(folder.glob('*.md'))),1)
        self.model.assert_called_once()

    def test_manual_import_and_deduplication(self):
        self.api('import', link='2410.12345',expected=400)
        sample = self.api('import', link='2410.12345',title='自定义题录',project='自选')
        duplicate = self.api('import', link='https://arxiv.org/abs/2410.12345')
        self.assertEqual(sample['uid'],duplicate['uid'])
        paper, = duplicate['papers']
        self.assertTrue(paper['manual'])
        self.assertEqual(paper['project'],'自选')
        self.assertEqual(paper['pdf'],'https://arxiv.org/pdf/2410.12345')
        self.assertGreater(self.api('mark',uid=paper['uid'],status='read')['papers'][0]['archived'],0)
        self.api('hide',uid=paper['uid'],expected=400)
        self.login.assert_not_called()
        self.model.assert_not_called()

    def test_kdd_source_link(self):
        link = 'https://doi.org/10.1145/1234567.7654321'
        self.net.side_effect = None
        self.net.return_value = 'const papers = ' + json.dumps([
            {'track': 'rtp', 'title': 'Example paper', 'url': link}
        ])
        paper, = sources.kdd_programme(2026)
        self.assertTrue(sources.conference_record(paper))
        public = server.public_paper(dict(paper, issue=1, finished=0))
        self.assertEqual(public['url'], link)

    def test_login_failure_preserves_configuration(self):
        self.login.return_value=False
        self.assertIn('error',self.api('generate',topic='video',venues=['ICML'],project='实验',expected=400))
        self.assertEqual(self.api('state')['config'], dict(topic='video',venues=['ICML'],project='实验',year='latest'))
        self.model.assert_not_called()
        self.net.assert_not_called()

    def test_internal_error_does_not_return_file_paths(self):
        with patch.object(engine, 'connect', side_effect=OSError(str(self.root))):
            error = self.api('state', expected=500)
        self.assertNotIn(str(self.root), error['error'])
        self.assertFalse(server.public_url('file:///local/sample.pdf'))
        self.assertFalse(server.public_url('https://example.invalid/abc'))


if __name__ == '__main__':
    unittest.main()
