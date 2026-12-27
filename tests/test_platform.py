"""Portable engine checks. No login, real library, network, or PDF tools required."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import downloads
import engine
import intake
import model
import platform_io
import reading
import removal
import sources


class PlatformTests(unittest.TestCase):
    def setUp(self):
        scope = ExitStack()
        self.addCleanup(scope.close)
        self.root = Path(scope.enter_context(tempfile.TemporaryDirectory()))/'演示 书库'
        scope.enter_context(patch.dict(os.environ, PAPERDAY_HOME=str(self.root)))
        for module in (model, engine, sources, reading):
            scope.enter_context(patch.object(module,'ROOT',self.root))
        for module in (sources,engine):
            scope.enter_context(patch.object(module,'CACHE',self.root/'cache'))
        scope.enter_context(patch.object(reading,'ARCHIVE',self.root/'archive'))
        scope.enter_context(patch.object(engine,'PLIST',self.root/'no.plist'))
        scope.enter_context(patch.object(engine,'progress'))
        scope.enter_context(patch.object(model,'_login_ok',False))
        self.run_local = scope.enter_context(patch.object(subprocess,'run',side_effect=AssertionError('offline')))
        self.db = engine.connect()
        scope.callback(self.db.close)

    def state(self):
        return engine.state(self.db,include_login=False)

    def test_import_and_publish_without_overwriting(self):
        with patch.object(sources,'fetch',side_effect=sources.UserError('offline')):
            uid,created=intake.ingest(self.db,dict(link='10.1000/test',title='本地样例：研究甲',project='方向 甲'))
        self.assertTrue(created)
        item=self.state()['papers'][0]
        self.assertEqual(item['uid'],uid)
        first=Path(item['recordPath'])
        self.assertIn('本地样例',first.read_text(encoding='utf-8'))
        first.write_text('已有批注',encoding='utf-8')
        copy=reading.publish(item,reading.folder(uid))['record']
        self.assertNotEqual(copy,first)
        self.assertEqual(first.read_text(encoding='utf-8'),'已有批注')
        self.assertEqual(reading.publish(item,reading.folder(uid))['record'],copy)
        self.assertEqual(intake.classify(self.db,uid,'专题','另一个项目')['project'],'另一个项目')
        self.assertTrue(first.is_file())

    def test_manual_recommendation_feedback_archive_and_undo(self):
        cfg=dict(engine.DEFAULT,project='多模态 研究',venues=['ICLR'])
        engine.save_config(self.db,cfg)
        quote='An offline fixture for testing summaries.'
        sample=sources.paper('ICLR',2026,'Test VLM','https://iclr.cc/virtual/2026/poster/1',abstract=quote)
        pick=dict(id=0,zh='论文甲',tag='虚构',zhAbstract='离线中文摘要',
                  highlights=[dict(text='来自演示数据',quote=quote)])
        with patch.object(model,'connected',return_value=True), \
             patch.object(engine,'collect',return_value=([sample],[],[])), \
             patch.object(model,'enrich',side_effect=lambda items:items), \
             patch.object(model,'infer',return_value={'picks':[pick]}):
            engine.generate(self.db,False,cfg)
        p=self.state()['papers'][0]
        self.assertEqual(p['zhAbstract'],pick['zhAbstract'])
        self.assertEqual(p['project'],cfg['project'])
        self.assertFalse(self.state()['scheduled'])
        uid=p['uid']
        engine.feedback(self.db,uid,'dislike')
        self.assertEqual(self.state()['papers'][0]['feedback'],'dislike')
        engine.feedback(self.db,uid,'undo')
        args=dict(uid=uid,field='finished',value=True)
        done=engine.mark(self.db,args)
        record=Path(done['recordPath'])
        self.assertEqual(record.parent,reading.ARCHIVE/'已归档'/cfg['project']/'文献记录')
        self.assertIn('离线中文摘要',record.read_text(encoding='utf-8'))
        self.assertGreater(done['archived'],0)
        self.assertEqual(engine.mark(self.db,dict(args,value=False))['archived'],0)
        self.assertTrue(record.is_file())
        self.run_local.assert_not_called()

    def test_file_lock_contention_and_close(self):
        uid='a'*24
        with reading.document_lock(uid):
            with self.assertRaises(sources.UserError), reading.document_lock(uid):
                self.fail('lock must be exclusive')
        with reading.document_lock(uid) as base:
            self.assertEqual(base,reading.folder(uid))
        with (self.root/'generating.lock').open('a+b') as handle:
            platform_io.lock_exclusive(handle)
            with self.assertRaisesRegex(sources.UserError,'已有一期'):
                engine.generate(self.db)

    @patch.object(platform_io,'WINDOWS',True)
    def test_windows_no_removal_or_background_tasks(self):
        with self.assertRaisesRegex(sources.UserError,'手动推荐'):
            engine.save_config(self.db,dict(engine.DEFAULT,auto=True))
        with self.assertRaisesRegex(sources.UserError,'手动推荐'):
            engine.generate(self.db,daily=True)
        with self.assertRaisesRegex(sources.UserError,'不支持移除'):
            removal.remove(self.db,dict(confirmed=True))
        self.run_local.assert_not_called()

    @patch.object(platform_io,'WINDOWS',True)
    def test_windows_filenames(self):
        for bad in ['CON','lpt9.md','PRN .x','NUL','COM¹','bad?','a|b','a*','x<y','a"b','path/name','..']:
            with self.subTest(bad=bad), self.assertRaises(sources.UserError):
                reading.project_name(bad)
        p=dict(title='CON.txt '+('A'*300)+'末尾',venue='Test')
        name=reading.files(p)['open']
        self.assertLess(len(name),100)
        self.assertFalse(reading.reserved_name(name))
        self.assertNotEqual(name,reading.files(dict(p,title=p['title']+'2'))['open'])

    @patch.object(platform_io,'WINDOWS',True)
    def test_windows_node_shim_and_login(self):
        npm=self.root/'npm'
        cli=npm/'node_modules/@openai/codex/bin/codex.js'
        cli.parent.mkdir(parents=True)
        cli.touch()
        (npm/'codex.cmd').touch()
        node=self.root/'node.exe'
        with patch.dict(os.environ,PATH=str(self.root),APPDATA=str(self.root),USERPROFILE=str(self.root),HOME=str(self.root)):
            self.assertEqual(model.codex_command(),[])
            node.touch()
            self.assertEqual(model.codex_command(),[str(node),str(cli)])
            self.run_local.side_effect=None
            self.run_local.return_value=subprocess.CompletedProcess([],0,b'',b'Logged in using ChatGPT')
            self.assertTrue(model.connected())
            args=self.run_local.call_args
            self.assertEqual(args.args[0],[str(node),str(cli),'login','status'])
            self.assertEqual(args.kwargs['env']['USERPROFILE'],str(self.root))
            self.assertFalse(args.kwargs.get('shell'))
            self.run_local.return_value=subprocess.CompletedProcess([],1,b'',b'Not logged in')
            self.assertFalse(model.connected())
            native=self.root/'codex.exe'
            native.touch()
            self.assertEqual(model.codex_command(),[str(native)])

    def test_bundled_codex_and_interactive_login(self):
        tools=self.root/'tools'
        (tools/'codex').mkdir(parents=True)
        with patch.object(model.tools_runtime,'TOOLS',tools),patch.object(model.tools_runtime,'BUNDLED',True):
            for win,name in [(False,'codex'),(True,'codex.exe')]:
                cli=tools/'codex'/name
                cli.touch(mode=0o755)
                with patch.object(platform_io,'WINDOWS',win):
                    self.assertEqual(model.codex_command(),[str(cli)])
        done=subprocess.CompletedProcess([],0,b'',b'Logged in using ChatGPT')
        pending=subprocess.CompletedProcess([],1,b'',b'Not logged in')
        self.run_local.side_effect=[pending,subprocess.CompletedProcess([],0),done]
        with patch.object(model,'codex_command',return_value=['codex']):
            self.assertTrue(model.start_login())
        calls=self.run_local.call_args_list
        self.assertEqual([c.args[0] for c in calls],[['codex','login','status'],['codex','login'],['codex','login','status']])
        for fd in ('stdin','stdout','stderr'):
            self.assertEqual(calls[1].kwargs[fd],subprocess.DEVNULL)

    def test_login_reuses_session_and_never_asks_for_credentials(self):
        with patch.object(model,'codex_command',return_value=['codex']),patch.object(model,'connected',return_value=True):
            self.assertTrue(model.start_login())
            self.run_local.assert_not_called()
        with patch.object(model,'codex_command',return_value=['codex']),patch.object(model,'connected',return_value=False):
            self.run_local.side_effect=subprocess.TimeoutExpired('login',180)
            with self.assertRaisesRegex(sources.UserError,'登录超时'):
                model.start_login()

    def test_no_unsafe_retry_on_legacy_cli(self):
        self.run_local.side_effect=[subprocess.CompletedProcess([],1,b'',b'unexpected argument --no-subagents')]
        with patch.object(model,'connected',return_value=True),patch.object(model,'codex_command',return_value=['codex']):
            with self.assertRaisesRegex(sources.UserError,'版本不兼容'):
                model.infer('test',model.obj(text=model.S))
        self.run_local.assert_called_once()
        args=self.run_local.call_args.args[0]
        for flag in ['--ignore-user-config','--no-subagents','--ephemeral','--sandbox','read-only','shell_tool','apps','hooks','memories']:
            self.assertIn(flag,args)

    @patch.object(platform_io,'WINDOWS',True)
    def test_windows_curl_cache_and_redirects(self):
        url='https://openreview.net/pdf?id=Fixture'
        page='离线题录 — α'
        self.run_local.side_effect=[subprocess.CompletedProcess([],0,s) for s in
                                    (page.encode(),b'302\r\n'+url.encode(),b'200\r\n')]
        self.assertEqual(sources.fetch(url),page)
        self.assertEqual(sources.fetch(url),page)
        self.assertEqual(self.run_local.call_count,1)
        self.assertNotIn('--compressed',self.run_local.call_args.args[0])
        downloads.fetch_pdf(url,self.root/'fixture.pdf')
        self.assertEqual(self.run_local.call_count,3)
        for call in self.run_local.call_args_list:
            self.assertEqual(Path(call.args[0][0]).name,'curl.exe')

    def test_codex_json_roundtrip(self):
        def stub(command,**kwargs):
            self.assertEqual(command[1],'exec')
            self.assertIn('仅供测试',kwargs['input'].decode('utf-8'))
            dest=Path(kwargs['cwd'])/'result.json'
            dest.write_text(json.dumps({'text':'中文'},ensure_ascii=False),encoding='utf-8')
            return subprocess.CompletedProcess(command,0,b'',b'')
        self.run_local.side_effect=stub
        with patch.object(model,'connected',return_value=True),patch.object(model,'codex_command',return_value=['codex']):
            result=model.infer('仅供测试',model.obj(text=model.S))
        self.assertEqual(result,{'text':'中文'})


if __name__=='__main__':
    unittest.main()
