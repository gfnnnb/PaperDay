"""Synthetic project storage, daily selection and conference provenance, entirely offline."""
from contextlib import ExitStack
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import engine,intake,model,reading,removal,sources


class Projects(unittest.TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        self.root=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        for mod in (engine,model,reading,sources):
            stack.enter_context(patch.object(mod,'ROOT',self.root))
        for mod in (engine,sources):
            stack.enter_context(patch.object(mod,'CACHE',self.root/'cache'))
        stack.enter_context(patch.object(reading,'ARCHIVE',self.root/'library'))
        stack.enter_context(patch.object(engine,'PLIST',self.root/'no.plist'))
        stack.enter_context(patch.object(engine,'schedule',side_effect=AssertionError('launchd disabled')))
        stack.enter_context(patch.object(model,'connected',return_value=True))
        self.net=stack.enter_context(patch.object(sources,'fetch',side_effect=sources.UserError('offline')))
        self.llm=stack.enter_context(patch.object(model,'infer',side_effect=AssertionError('offline')))
        self.trash=stack.enter_context(patch.object(removal,'trash',side_effect=lambda p:p.rename(self.root/'test-trash')))
        self.db=engine.connect()
        stack.callback(self.db.close)
        self.cfg=dict(engine.DEFAULT,project='脑 MRI',auto=True,at='09:00',count=7,venues=['ICLR','KDD'])
        with self.db:engine.put(self.db,'config',self.cfg)

    def add(self,project='脑 MRI'):
        return intake.ingest(self.db,dict(link='10.1000/fixture',title='Example',project=project))[0]

    def first(self):
        return engine.state(self.db,False)['papers'][0]

    def test_legacy_and_profiles(self):
        self.assertNotIn('project',engine.validate(engine.DEFAULT))
        self.assertEqual(engine.save_profiles(self.db,[dict(self.cfg,name='A')])[0]['project'],'脑 MRI')
        self.assertNotIn('auto',engine.profiles(self.db)[0])
        self.assertEqual(engine.state(self.db,False)['config']['at'],'09:00')
        uid=self.add('')
        self.assertFalse(reading.ARCHIVE.exists())
        intake.classify(self.db,uid,'VQA','神经影像')
        self.assertTrue(Path(self.first()['recordPath']).is_file())

    def test_move_all_and_remove_only_verified(self):
        uid=self.add()
        p=self.first()
        self.assertEqual(p['finished'],0)
        self.assertFalse(p.get('archived'))
        base=reading.folder(uid)
        for name in reading.files(p).values():(base/name).write_bytes(name.encode())
        reading.document(self.db,dict(task='archive',uid=uid),lambda _:None)
        old=reading.archive_root(p['project'])
        self.assertEqual(len(list(old.rglob('*.pdf'))),3)
        edited=next((old/'翻译PDF').iterdir())
        edited.write_text('annotated')
        out=intake.classify(self.db,uid,'MRI','Project B')
        self.assertTrue(out['protected'])
        self.assertEqual(self.first()['project'],'Project B')
        self.assertGreater(self.first()['archived'],0)
        self.assertFalse(Path(p['recordPath']).exists())
        self.assertEqual(len(list(old.rglob('*.pdf'))),1)
        self.assertTrue(Path(out['recordPath']).is_file())
        new=reading.archive_root('Project B')
        self.assertEqual(len(list(new.rglob('*.pdf'))),3)
        removal.remove(self.db,dict(uid=uid,confirmed=True))
        self.assertEqual(edited.read_text(),'annotated')
        self.assertFalse(list(new.rglob('*.pdf')))
        self.assertEqual(len(list((self.root/'test-trash'/'归档').rglob('*.pdf'))),3)

    def test_unassign_and_keep_status(self):
        uid=self.add()
        old=self.first()['recordPath']
        with self.db:self.db.execute('update papers set finished=-1,saved=12')
        out=intake.classify(self.db,uid,'A','')
        self.assertEqual(Path(out['recordPath']).parent,reading.ARCHIVE/'文献记录')
        self.assertFalse(Path(old).exists())
        self.assertEqual((self.first()['finished'],self.first()['saved']),(-1,12))

    def test_target_locked_or_unsafe(self):
        uid=self.add()
        old=self.first()
        for name in ['../A','.',r'm\q','too:long','x'*61]:
            with self.assertRaises(sources.UserError):intake.classify(self.db,uid,'x',name)
        target=self.root/'outside'
        target.mkdir()
        (reading.ARCHIVE/'项目'/'link').symlink_to(target)
        with self.assertRaises(sources.UserError):intake.classify(self.db,uid,'x','link')
        self.assertTrue(Path(old['recordPath']).is_file())
        self.assertFalse(list(target.iterdir()))
        self.assertEqual(self.first(),old)

    def test_receipt_rollback(self):
        uid=self.add()
        old=self.first()
        with patch.object(removal,'trash',side_effect=sources.UserError('rollback')):
            with self.assertRaises(sources.UserError):removal.remove(self.db,dict(uid=uid,confirmed=True))
        self.assertTrue(Path(old['recordPath']).is_file())
        self.assertEqual(self.first(),old)

    def test_programme_and_abstract(self):
        doi='https://doi.org/10.1145/111.222'
        row=dict(track='ais',title='Brain MRI',url=doi,authors='Test (X); Other (Y)')
        self.net.side_effect=None
        self.net.return_value='const cycle1Papers = '+json.dumps([row,dict(row,track='workshop',url=doi+'1'),dict(row,url='https://arxiv.org/abs/123')])
        p,=sources.programme('KDD',2026)
        self.assertTrue(sources.conference_record(p))
        self.assertFalse(sources.conference_record(dict(p,programme='')))
        self.net.return_value=json.dumps(dict(title=row['title'],doi=doi,abstract_inverted_index={'one':[0,2],'two':[1]}))
        self.assertEqual(sources.detail(p)['abstract'],'one two one')
        self.assertFalse(sources.detail(dict(p,title='Different'))['abstract'])
        self.assertFalse(sources.conference_record(dict(p,venue='ICLR')))
        self.assertFalse(sources.conference_record(dict(p,venue='ICML',url='https://icml.cc/virtual/2026/workshop/1')))

    def test_daily_main_only_dedupe_and_project(self):
        def rec(i):return sources.paper('ICLR',2026,'VLM Test '+str(i),'https://iclr.cc/virtual/2026/poster/'+str(i),abstract='This is a synthetic experiment.')
        a,b,c=rec(1),rec(2),rec(3)
        with self.db:engine.put(self.db,'knownPapers',{'脑 MRI':[b['uid']]})
        pool=[a,b,dict(c,abstract=''),dict(rec(4),venue='arXiv'),dict(rec(5),url='https://iclr.cc/virtual/2026/workshop/5')]
        pick=dict(zh='测试',tag='测试',highlights=[dict(text='亮点',quote=a['abstract'])],zhAbstract='中文测试。')
        self.llm.side_effect=None
        self.llm.return_value=dict(picks=[dict(pick,id=0),dict(pick,id=1)])
        with patch('engine.collect',return_value=(pool,[],[])),patch('model.enrich',side_effect=lambda x:x):
            engine.generate(self.db,True)
            p=self.first()
            self.assertEqual((p['project'],p['uid'],p['finished']),('脑 MRI',a['uid'],0))
            self.assertTrue(Path(p['recordPath']).is_file())
            self.assertIn('/项目/脑 MRI/文献记录/',p['recordPath'])
            self.assertNotIn('Test 2',self.llm.call_args.args[0])
            self.assertNotIn('Test 3',self.llm.call_args.args[0])
            self.assertNotIn('Test 4',self.llm.call_args.args[0])
            self.assertNotIn('Test 5',self.llm.call_args.args[0])
            removal.remove(self.db,dict(uid=p['uid'],confirmed=True))
            engine.generate(self.db,True)
            self.assertEqual(self.llm.call_count,1)

    def test_no_daily_preprints(self):
        with self.db:engine.put(self.db,'config',dict(self.cfg,venues=['arXiv']))
        with self.assertRaises(sources.UserError):engine.generate(self.db,True)
        self.net.assert_not_called()
        self.llm.assert_not_called()

    def test_mri_ranking(self):
        terms=model.terms_for('脑 MRI 多序列问答，问题引导的切片选择，三维医学视觉语言模型，医学视觉问答评测',print)
        titles=['Brain MRI clinical reasoning','3D VQA video quality assessment','Selective Answering for Medical VQA']
        short,count=model.shortlist([sources.paper('ICML',2026,t,'') for t in titles],terms,set(),9)
        self.assertEqual(count,2)
        self.assertEqual(short[0]['title'],titles[0])

    def recommended(self):
        p=sources.paper('ICLR',2026,'Brain MRI offline','https://iclr.cc/virtual/2026/poster/1234',
                        abstract='Original abstract for a fixture.',project='脑 MRI',zh='中文测试',
                        highlights=['亮点一','亮点二'],zhAbstract='这里是中文摘要。')
        reading.file_project(p)
        with self.db:
            self.db.execute("insert into issues values(8,'2026-01-01','{}')")
            self.db.execute('insert into papers values(?,8,?,77,-1)',(p['uid'],json.dumps(p)))
        return p

    def test_both_read_actions_archive_and_undo(self):
        record=self.recommended()
        uid=record['uid']
        base=reading.folder(uid)
        root=reading.ARCHIVE/'已归档'/'脑 MRI'
        for key,name in reading.files(record).items():
            (base/name).write_bytes((key+' annotated').encode())
        original=self.first()
        for seen in (False,True):
            if seen:engine.feedback(self.db,uid,'seen')
            else:
                reply=engine.mark(self.db,dict(uid=uid,field='finished',value=True))
                self.assertGreater(reply['archived'],0)
                self.assertEqual(reply['recordPath'],self.first()['recordPath'])
            paper=self.first()
            self.assertTrue(paper['finished']>0 and paper['archived']>0)
            self.assertEqual(Path(paper['recordPath']).parent,root/'文献记录')
            self.assertEqual(paper['saved'],77)
            for key,directory in reading.DIRECTORIES.items():
                paths=list((root/directory).glob('*.pdf'))
                self.assertEqual(len(paths),1)
                self.assertEqual(paths[0].read_bytes(),(key+' annotated').encode())
            # Delayed WPS callbacks and repeated clicks do not reopen or duplicate a paper.
            engine.mark(self.db,dict(uid=uid,field='finished',reading=True,value=False,onOpen=True))
            self.assertEqual(paper,self.first())
            if seen:engine.feedback(self.db,uid,'undo')
            else:engine.mark(self.db,dict(uid=uid,field='finished',reading=True,value=False))
            self.assertEqual(self.first(),original)
            self.assertTrue(Path(paper['recordPath']).exists())
        self.llm.assert_not_called()

    def test_metadata_only_default_group_and_late_files(self):
        uid=self.add('')
        change=dict(uid=uid,field='finished',value=False)
        engine.mark(self.db,dict(change,reading=True))
        engine.mark(self.db,dict(change,field='saved',value=True))
        self.assertFalse(self.first().get('archived'))
        with patch.object(reading,'fetch_pdf',side_effect=AssertionError('no download')):
            engine.mark(self.db,dict(change,value=True))
        paper=self.first()
        root=reading.ARCHIVE/'已归档'/'未分组'
        self.assertEqual(Path(paper['recordPath']).parent,root/'文献记录')
        self.assertFalse(list(root.rglob('*.pdf')))
        base=reading.folder(uid)
        (base/reading.files(paper)['open']).write_bytes(b'pdf')
        reading.publish(paper,base)
        self.assertEqual(len(list((root/'论文原文').glob('*.pdf'))),1)
        engine.mark(self.db,change)
        self.assertFalse(self.first().get('archived'))
        self.assertNotEqual(reading.archive_root('未分组'),root)

    def test_do_not_undo_a_manual_archive(self):
        uid=self.recommended()['uid']
        manual=reading.document(self.db,dict(uid=uid,task='archive'),lambda _:None)
        engine.feedback(self.db,uid,'seen')
        engine.feedback(self.db,uid,'undo')
        self.assertEqual(self.first()['archived'],manual['archived'])
        self.assertEqual(self.first()['finished'],-1)
        self.assertFalse(self.first().get('autoArchived'))

    def test_autoarchive_failure_is_recoverable(self):
        p=self.recommended()
        uid=p['uid']
        base=reading.folder(uid)
        for name in reading.files(p).values():(base/name).write_bytes(b'original')
        before=self.first()
        root=reading.archive_root(p['project'])
        root.mkdir(parents=True)
        (root/'翻译PDF').write_text('user file')
        for seen in (True,False):
            with self.assertRaises(sources.UserError):
                if seen:engine.feedback(self.db,uid,'seen')
                else:engine.mark(self.db,dict(uid=uid,field='finished',value=True))
            self.assertEqual(before,self.first())
            self.assertFalse(list(root.rglob('*.pdf')))
            self.assertEqual((root/'翻译PDF').read_text(),'user file')
        self.assertTrue(Path(p['recordPath']).exists())

    def test_archived_groups_and_annotations_survive_changes(self):
        p=self.recommended()
        uid=p['uid']
        base=reading.folder(uid)
        live=base/reading.files(p)['translate']
        live.write_text('annotation v1')
        reading.publish(p,base)
        mark=dict(uid=uid,field='finished',value=True)
        engine.mark(self.db,mark)
        old=reading.archive_root(p['project'])/'翻译PDF'
        edition=next(old.iterdir())
        edition.write_text('annotated archive')
        engine.mark(self.db,dict(mark,value=False))
        live.write_text('annotation v2')
        engine.mark(self.db,mark)
        self.assertEqual({f.read_text() for f in old.iterdir()},{'annotated archive','annotation v2'})
        moved=intake.classify(self.db,uid,'','Project C')
        self.assertTrue(moved['protected'])
        self.assertEqual(Path(moved['recordPath']).parent,reading.archive_root('Project C')/'文献记录')
        self.assertEqual(edition.read_text(),'annotated archive')
        self.assertEqual(live.read_text(),'annotation v2')
        engine.mark(self.db,dict(mark,value=False))
        self.assertFalse(self.first().get('archived'))
        self.assertEqual(self.first()['project'],'Project C')
        self.assertNotEqual(self.first().get('recordPath'),p['recordPath'])

    def test_busy_and_unsafe_project_dont_mark_read(self):
        p=self.recommended()
        uid=p['uid']
        before=self.first()
        with reading.document_lock(uid):
            with self.assertRaises(sources.UserError):engine.feedback(self.db,uid,'seen')
        self.assertEqual(self.first(),before)
        outside=self.root/'outside'
        outside.mkdir()
        (reading.ARCHIVE/'已归档').symlink_to(outside)
        with self.assertRaises(sources.UserError):engine.feedback(self.db,uid,'seen')
        self.assertEqual(self.first(),before)
        self.assertFalse(list(outside.iterdir()))

    def test_feedback_persistent_and_reversible(self):
        p=self.recommended()
        uid=p['uid']
        prior=self.first()
        revision=engine.revision(self.db)
        engine.feedback(self.db,uid,'seen')
        engine.feedback(self.db,uid,'seen')
        self.assertGreater(self.first()['finished'],0)
        self.assertNotEqual(revision,engine.revision(self.db))
        other=engine.connect()
        try:
            paper=engine.state(other,False)['papers'][0]
            self.assertEqual((paper['feedback'],paper['project'],paper['saved']),('seen','脑 MRI',77))
        finally:other.close()
        engine.feedback(self.db,uid,'undo')
        self.assertEqual(self.first(),prior)
        engine.feedback(self.db,uid,'dislike')
        self.assertEqual(self.first()['feedback'],'dislike')
        self.assertEqual(self.first()['finished'],-1)
        self.assertTrue(Path(p['recordPath']).is_file())
        engine.feedback(self.db,uid,'undo')
        self.assertEqual(self.first(),prior)
        self.trash.assert_not_called()
        self.llm.assert_not_called()
        self.net.assert_not_called()

    def test_feedback_excludes_the_paper_only(self):
        p=self.recommended()
        uid=p['uid']
        b=sources.paper('ICLR',2026,'Brain MRI different','https://iclr.cc/virtual/2026/poster/1235',
                        abstract='Another synthetic abstract for tests.')
        engine.feedback(self.db,uid,'dislike')
        self.llm.side_effect=None
        self.llm.return_value=dict(picks=[dict(id=0,zh='另一篇',tag='选片',highlights=[
            dict(text='同一方向，另一篇。',quote=b['abstract'])],zhAbstract='本地测试。')])
        with patch('engine.collect',return_value=([p,b],[],[])),patch('model.enrich',side_effect=lambda x:x):
            engine.generate(self.db,manual=dict(self.cfg,topic='brain mri',count=1))
        self.assertEqual(self.first()['uid'],b['uid'])
        self.assertNotIn(p['title'],self.llm.call_args.args[0])
        self.assertEqual(engine.pref(self.db,'config',None),self.cfg)
        self.assertEqual(len(engine.state(self.db,False)['papers']),2)
        removal.remove(self.db,dict(uid=uid,confirmed=True))
        self.assertEqual(self.db.execute('select count(*) from feedback').fetchone()[0],0)
        self.assertEqual(self.db.execute('select uid from removed').fetchone()[0],uid)

    def test_chinese_brief(self):
        p=self.recommended()
        record=Path(p['recordPath']).read_text()
        for text in (record,reading.notes.content(p,reading.folder(p['uid']),[])):
            for key in ['## 论文亮点','## 中文摘要','亮点一','亮点二',p['zhAbstract']]:
                self.assertIn(key,text)
            for key in ['推荐理由','原始摘要',p['abstract']]:
                self.assertNotIn(key,text)

    def test_feedback_invalid_and_import(self):
        uid=self.add()
        for target,reason in ((uid,'seen'),('f'*24,'dislike'),(uid,'remove')):
            with self.assertRaises(sources.UserError):engine.feedback(self.db,target,reason)
        self.assertEqual(self.first()['finished'],0)
        self.assertEqual(self.first()['feedback'],None)
