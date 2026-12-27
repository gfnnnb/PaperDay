"""No real vault, downloads, stored papers, Codex requests or schedules."""
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import io
import json
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import engine,intake,model,notes,reading,reports,sources
try:
    import pymupdf as fitz
except ImportError:
    fitz=None

Q='Accuracy on this split: base 72.2 vs new model 81.4.'
ROW=dict(experiment='示例实验',metric='准确率 ↑（%）',baseline='A',control='72.2',method='B',result='81.4',
         page=1,controlQuote=Q,resultQuote=Q)
RESPONSE=dict(findings=[dict(section='主要结果',page=1,quote=Q,body='测试数据。')],comparisons=[ROW])


class LibraryTest(unittest.TestCase):
    def setUp(self):
        ctx=ExitStack()
        self.addCleanup(ctx.close)
        self.root=Path(ctx.enter_context(tempfile.TemporaryDirectory()))
        for m in (engine,sources,model,reading):
            ctx.enter_context(patch.object(m,'ROOT',self.root))
        ctx.enter_context(patch.object(sources,'CACHE',self.root/'cache'))
        ctx.enter_context(patch.object(reading,'ARCHIVE',self.root/'archive'))
        ctx.enter_context(patch.object(engine,'PLIST',self.root/'test.plist'))
        self.fetch=ctx.enter_context(patch('sources.fetch',side_effect=sources.UserError('offline')))
        self.model=ctx.enter_context(patch('model.infer',side_effect=AssertionError('No Codex')))
        ctx.enter_context(patch('engine.schedule',side_effect=AssertionError('No scheduling')))
        ctx.enter_context(patch('reading.fetch_pdf',side_effect=AssertionError('No downloads')))
        self.db=engine.connect()
        ctx.callback(self.db.close)
        self.vault=self.root/'笔记 库'
        (self.vault/'.obsidian').mkdir(parents=True)

    def test_source_urls_restricted(self):
        self.assertEqual(intake.identify('arXiv:2410.12345v2')[1],'2410.12345v2')
        self.assertEqual(intake.identify('https://arxiv.org/pdf/2410.12345.pdf?foo')[1],'2410.12345')
        self.assertEqual(intake.identify('https://doi.org/10.1109/xx%2F343')[1],'10.1109/xx/343')
        self.assertEqual(intake.identify('https://openreview.net/pdf?id=xx123&foo=1')[2],'https://openreview.net/forum?id=xx123')
        for bad in ['file:///foo.pdf','https://openreview.net.evil/forum?id=ABC','https://arxiv.org@invalid/abs/2410.12345','https://doi.org/10.1234/../oops']:
            with self.assertRaises(sources.UserError):intake.identify(bad)

    def test_link_resolution(self):
        data=[('2410.12345','<feed><entry><id>http://arxiv.org/abs/2410.12345v1</id><title>Test one</title><summary>Text</summary><published>2024-10-21</published></entry></feed>'),
              ('10.1038/test',json.dumps({'message':dict(DOI='10.1038/test',title=['Test two'])})),
              ('https://openreview.net/forum?id=abc',json.dumps({'notes':[dict(id='abc',content={'title':{'value':'Test three'}})]}))]
        self.fetch.side_effect=[fixture for _,fixture in data]
        for link,_ in data:
            self.assertTrue(intake.ingest(self.db,dict(link=link))[1])
        self.assertEqual(len(engine.state(self.db,False)['papers']),3)
        self.assertEqual(self.db.execute('select count(*) from issues').fetchone()[0],0)
        self.assertFalse(self.model.called)

    def test_import_link_fallback_and_dedup(self):
        with self.assertRaises(sources.UserError):intake.ingest(self.db,dict(link='10.1000/test'))
        uid,ok=intake.ingest(self.db,dict(link='10.1000/test',title='Example',tags='MRI，VQA, mri'))
        self.assertTrue(ok)
        self.assertEqual(intake.ingest(self.db,dict(link='https://doi.org/10.1000/test')),(uid,False))
        self.assertEqual(engine.state(self.db,False)['papers'][0]['tags'],['MRI','VQA'])
        self.assertEqual(intake.update_tags(self.db,uid,'医学 , #MRI, VQA'),['医学','MRI','VQA'])
        reading.document(self.db,dict(task='archive',uid=uid),print)
        self.assertEqual(engine.state(self.db,False)['papers'][0]['tags'],['医学','MRI','VQA'])

    def test_status_transitions_from_engine(self):
        uid,_=intake.ingest(self.db,dict(link='10.1000/test',title='Example'))
        def status(**args):
            stdin=io.StringIO(json.dumps(dict(cmd='mark',uid=uid,field='finished',**args)))
            with patch('sys.stdin',stdin),patch('engine.send') as send:
                engine.run()
                return send.call_args.kwargs['value']
        self.assertEqual(status(value=False,reading=True,onOpen=True),-1)
        done=status(value=True)
        self.assertGreater(done,0)
        self.assertEqual(status(value=False,reading=True,onOpen=True),done)
        self.assertEqual(status(value=False),0)

    def test_note_update_preserves_writing_and_modified_block(self):
        uid,_=intake.ingest(self.db,dict(link='10.1000/test',title='Sample [A]'))
        def write():return Path(reading.document(self.db,dict(uid=uid,task='note',vault=str(self.vault)),print)['notePath'])
        path=write()
        path.write_text(path.read_text()+'\n这是我的批注。')
        intake.update_tags(self.db,uid,'图像分类')
        self.assertEqual(write(),path)
        self.assertIn('图像分类',path.read_text())
        self.assertTrue(path.read_text().endswith('这是我的批注。'))
        content=path.read_text().replace('图像分类','手动修改')
        path.write_text(content)
        with self.assertRaisesRegex(sources.UserError,'保留'):write()
        self.assertEqual(path.read_text(),content)

    def test_note_invalid_target(self):
        uid,_=intake.ingest(self.db,dict(link='10.1000/test',title='Sample'))
        with self.assertRaises(sources.UserError):
            reading.document(self.db,dict(uid=uid,task='note',vault=str(self.root)),print)
        (self.vault/'PaperDay').symlink_to(self.root)
        with self.assertRaises(sources.UserError):
            reading.document(self.db,dict(uid=uid,task='note',vault=str(self.vault)),print)

    def test_experiment_evidence_and_delta(self):
        group=[dict(text=Q,page=1)]
        self.assertEqual(reports.cells(ROW)[3],'+9.2 个百分点')
        self.assertEqual(reports.cells(dict(ROW,result='70.0'))[3],'-2.2 个百分点')
        for wrong in [dict(page=3),dict(control='2.2'),dict(result='81'),dict(controlQuote='unrelated text'),dict(method='')]:
            result=reports.validate(dict(findings=[],comparisons=[dict(ROW,**wrong)]),group)
            self.assertIsNone(result)
        self.assertTrue(reports.validate(RESPONSE,group))

    @unittest.skipUnless(fitz,'PDF toolkit required')
    def test_import_review_auto_note(self):
        source=self.root/'fixture.pdf'
        with fitz.open() as pdf:
            pdf.new_page().insert_text((60,120),Q)
            pdf.set_metadata({'title':'Sample study'})
            pdf.save(source)
        uid,ok=intake.ingest(self.db,dict(path=str(source)))
        self.assertTrue(ok)
        self.assertEqual(intake.ingest(self.db,dict(path=str(source),title='Different name')),(uid,False))
        self.assertFalse(self.model.called)
        source.unlink()
        self.model.side_effect=None
        self.model.return_value=RESPONSE
        result=reading.document(self.db,dict(uid=uid,task='review',vault=str(self.vault)),lambda _:None)
        self.assertTrue(result['hasReport'])
        note=Path(result['notePath']).read_text()
        for item in ('原文','精读报告','+9.2 个百分点','## 我的思考','关键实验对比'):
            self.assertIn(item,note)
        with fitz.open(result['path']) as doc:
            self.assertIn('81.4',doc[0].get_text())
            self.assertIn('原文依据',doc[-1].get_text())
        self.assertEqual(engine.state(self.db,False)['papers'][0]['finished'],0)
        self.assertEqual(self.model.call_count,1)
        self.assertEqual(engine.state(self.db,False)['issues'],[])
        result=reading.document(self.db,dict(uid=uid,task='review',vault=str(self.root)),lambda _:None)
        self.assertTrue(result['hasReview'])
        self.assertIn('已保存',result['notice'])
        self.assertEqual(self.model.call_count,1)

    @unittest.skipUnless(fitz,'PDF toolkit required')
    def test_invalid_attachment_does_not_create_paper(self):
        file=self.root/'invalid.pdf';file.write_text('oops')
        with self.assertRaises(sources.UserError):intake.ingest(self.db,dict(path=str(file)))
        self.assertEqual(engine.state(self.db,False)['papers'],[])

    @unittest.skipUnless(fitz,'PDF toolkit required')
    def test_translate_refreshes_only_an_existing_note(self):
        source=self.root/'manual.pdf'
        with fitz.open() as pdf:
            pdf.new_page().insert_text((60,120),Q)
            pdf.save(source)
        uid,_=intake.ingest(self.db,dict(path=str(source)))
        def send(task):return reading.document(self.db,dict(uid=uid,task=task,vault=str(self.vault)),lambda _:None)
        def translate_copy(p,base,path,kind,progress):
            target=base/reading.files(p)[kind]
            target.write_bytes(path.read_bytes())
            return target
        with patch.object(reading,'process',side_effect=translate_copy):
            self.assertFalse(send('translate')['notePath'])
            self.assertFalse((self.vault/'PaperDay').exists())
            base=reading.folder(uid)
            paper=engine.state(self.db,False)['papers'][0]
            (base/reading.files(paper)['translate']).unlink()
            note=Path(send('note')['notePath'])
            note.write_text(note.read_text()+'个人内容')
            self.assertNotIn('[中文版]',note.read_text())
            self.assertEqual(send('translate')['notePath'],str(note))
            self.assertIn('[中文版]',note.read_text())
            self.assertTrue(note.read_text().endswith('个人内容'))
