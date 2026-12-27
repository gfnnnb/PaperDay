"""Synthetic PDFs, local fixtures and stubbed model responses only."""
import sys, os, tempfile, json, unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import sources, engine, reading, model
from layout_support import requires_layout
try:
    import pymupdf as fitz
except ImportError:
    fitz=None

QUOTE='The baseline reached 42 percent on this invented test.'

def sample(index=1):
    return sources.paper('ICLR',2026,'Sample VLM study '+str(index),'https://iclr.cc/virtual/2026/poster/'+str(index),
                         authors='Testing only',abstract=QUOTE,zh='离线示例',tag='功能测试',
                         why='用于验证阅读界面。',method='虚构样本',result='虚构结果',evidence=QUOTE)

def fixture(path):
    with fitz.open() as doc:
        for i in [1,2]:
            page=doc.new_page()
            page.insert_text((60,90),'PaperDay Offline UI Test / Page '+str(i),fontsize=20)
            page.insert_text((60,145),QUOTE if i==1 else 'This is a fictional sample with no scientific content.',fontsize=13)
            page.draw_rect((60,180,300,240),color=(0.2,0.45,0.68),fill=(0.78,0.88,0.97))
        doc.save(path)

def offline_call(prompt,schema,timeout=150):
    if 'translations' in schema['properties']:
        group=json.loads(prompt.rsplit('\n',1)[1])
        return {'translations':[dict(id=t['id'],text='第%d页。离线测试译文。数值 42%%。'%t['page']) for t in group]}
    if 'findings' in schema['properties']:
        return dict(findings=[dict(section='主要结果',body='离线测试数值为 42%。',page=1,quote=QUOTE),
                              dict(section='方法',body='虚构错误，不应采纳。',page=2,quote=QUOTE),
                              dict(section='方法',body='虚构错误。',page=1,quote='A quote which does not exist.')])
    raise AssertionError('Network and real inference are disabled')

class TestReading(unittest.TestCase):
    def setUp(self):
        ctx=ExitStack()
        self.addCleanup(ctx.close)
        self.home=Path(ctx.enter_context(tempfile.TemporaryDirectory()))
        for mod in [engine,reading,sources,model]:
            ctx.enter_context(patch.object(mod,'ROOT',self.home))
        ctx.enter_context(patch.object(engine,'CACHE',self.home/'cache'))
        ctx.enter_context(patch.object(reading,'ARCHIVE',self.home/'archive'))
        ctx.enter_context(patch.object(model,'connected',return_value=True))
        ctx.enter_context(patch.object(engine,'schedule',side_effect=AssertionError('No scheduling')))
        ctx.enter_context(patch.object(sources,'fetch',side_effect=AssertionError('No network')))
        ctx.enter_context(patch.object(reading,'fetch_pdf',side_effect=AssertionError('No downloads')))
        self.infer=ctx.enter_context(patch.object(model,'infer',side_effect=offline_call))
        self.db=engine.connect()
        ctx.callback(self.db.close)
        self.item=sample()
        with self.db:
            self.db.execute('insert into papers(uid,issue,content) values(?,?,?)',(self.item['uid'],5,json.dumps(self.item)))

    def run_task(self,task,**kwargs):
        return reading.document(self.db,dict(uid=self.item['uid'],task=task,**kwargs),lambda _:None)

    def test_daily_is_one_and_independent(self):
        with self.db: engine.put(self.db,'config',dict(engine.DEFAULT,count=7,auto=True))
        self.infer.side_effect=None
        self.infer.return_value=dict(picks=[dict(sample(),id=i,zhAbstract='测试摘要。',highlights=[dict(text='亮点',quote=QUOTE)]) for i in range(2)])
        with patch('engine.collect',return_value=([sample(3),sample(4)],[],[])),patch('model.enrich',side_effect=lambda x:x):
            engine.generate(self.db,daily=True)
            engine.generate(self.db,daily=True)
        state=engine.state(self.db)
        self.assertEqual(len(state['papers']),2)
        self.assertEqual(state['issues'][0]['requested'],1)
        self.assertTrue(state['issues'][0]['automatic'])
        self.assertEqual(self.infer.call_count,1)
        self.assertEqual(state['config']['count'],7)
        self.assertFalse(engine.DEFAULT['auto'])

    def test_archive_metadata_only_keeps_status_and_files(self):
        with self.db: self.db.execute('update papers set finished=7,saved=45')
        r=self.run_task('archive')
        self.assertGreater(r['archived'],0)
        p=engine.state(self.db)['papers'][0]
        self.assertEqual((p['finished'],p['saved']),(7,45))
        record=Path(r['recordPath'])
        self.assertTrue(record.is_file())
        self.assertEqual(self.run_task('restore')['archived'],0)
        self.assertTrue(record.exists())
        self.assertEqual(self.run_task('archive')['recordPath'],str(record))
        self.infer.assert_not_called()

    def test_unsafe_input(self):
        with self.assertRaises(sources.UserError): reading.folder('../x')
        other=self.home/'invalid.pdf'
        other.write_bytes(b'<html>moved</html>')
        with self.assertRaises(sources.UserError): self.run_task('attach',path=str(other))
        self.assertFalse(reading.availability(self.item)['hasPDF'])

    def test_archive_copy_collision(self):
        item=self.home/'source';item.write_bytes(b'new version')
        old=self.home/'dest.pdf';old.write_bytes(b'annotations')
        dest=reading.copy_unique(item,old)
        self.assertNotEqual(dest,old)
        self.assertEqual(old.read_bytes(),b'annotations')
        self.assertEqual(reading.copy_unique(item,old),dest)

    def test_skipped_translation_does_not_publish(self):
        self.infer.side_effect=None
        self.infer.return_value={'translations':[]}
        with patch('translation_skill.instructions',return_value='test'), self.assertRaisesRegex(sources.UserError,'部分译文缺失'):
            reading.translate(['input'],self.home,lambda _:None)
        self.infer.assert_called_once()

    def test_experiment_evidence_checked_by_page(self):
        report=reading.review([QUOTE,'untitled'],self.home,lambda _:None)
        self.assertIn('42%',report)
        self.assertIn('原文第 1 页',report)
        self.assertNotIn('虚构错误',report)

    @requires_layout
    def test_pdf_round_trip_and_archive(self):
        path=self.home/'input.pdf'
        fixture(path)
        self.run_task('attach',path=str(path))
        self.assertEqual(reading.digest(Path(self.run_task('open')['path'])),reading.digest(path))
        self.run_task('archive')
        self.infer.assert_not_called()
        for task,expected in [('translate','离线测试译文'),('review','42%')]:
            result=self.run_task(task)
            with fitz.open(result['path']) as doc:
                content=''.join(p.get_text() for p in doc)
                self.assertIn(expected,content)
                if task=='translate':
                    self.assertEqual(doc.page_count,1)
                    self.assertIn('中文版.pdf',result['path'])
                    self.assertEqual(doc.get_toc()[0][1],'离线示例')
                    self.assertAlmostEqual(doc[0].rect.width,595,delta=2)
                    self.assertAlmostEqual(doc[0].rect.height,842,delta=2)
                    for i in (1,2):self.assertIn('第%d页'%i,content)
                    self.assertNotIn('PaperDay Offline',content)
                    self.assertNotIn('论文导读',content)
                else: self.assertNotIn('虚构错误',content)
            self.run_task(task)
        self.run_task('showTranslation');self.run_task('showReview')
        self.assertEqual(self.infer.call_count,2)
        self.assertEqual(len(list(reading.ARCHIVE.rglob('*.pdf'))),3)
        self.assertEqual(len(list(reading.ARCHIVE.rglob('*.md'))),1)
        self.assertTrue(path.exists())
        self.assertTrue(engine.state(self.db)['papers'][0]['hasReview'])


    def test_time_only_does_not_register_agent(self):
        engine.save_config(self.db,dict(engine.DEFAULT,auto=False,at='21:37'))
        engine.schedule.assert_not_called()
        self.assertEqual(engine.state(self.db)['config']['at'],'21:37')

    def test_archived_article_stays_excluded_from_recommendation(self):
        self.run_task('archive')
        with patch('engine.collect',return_value=([self.item],[],[])):
            with self.assertRaises(sources.UserError):
                engine.generate(self.db)
        self.infer.assert_not_called()

    def remote(self):
        self.item['pdf']='https://openreview.net/pdf?id=example'
        with self.db:
            self.db.execute('update papers set content=?',(json.dumps(self.item),))

    def test_metadata_does_not_download(self):
        self.remote()
        self.run_task('archive')
        self.assertFalse(engine.state(self.db)['papers'][0]['hasPDF'])
        reading.fetch_pdf.assert_not_called()
        self.infer.assert_not_called()

    @unittest.skipUnless(fitz,'Requires PyMuPDF')
    def test_manual_review_after_download_failure(self):
        self.remote()
        reading.fetch_pdf.side_effect=lambda url,dest:dest.write_bytes(b'<html>Sign in</html>')
        with self.assertRaises(reading.NeedsPDF):
            self.run_task('review')
        self.infer.assert_not_called()
        self.assertFalse(reading.availability(self.item)['hasPDF'])
        source=self.home/'manual.pdf'
        fixture(source)
        result=self.run_task('review',path=str(source))
        self.assertTrue(result['hasReview'] and result['hasPDF'])
        reading.fetch_pdf.assert_called_once()
        self.assertEqual(engine.state(self.db)['papers'][0]['finished'],0)
        self.assertIn(QUOTE,self.infer.call_args.args[0])
        self.assertTrue(source.is_file())

    @unittest.skipUnless(fitz,'Requires PyMuPDF')
    def test_auto_once_and_no_inference_for_open(self):
        self.remote()
        reading.fetch_pdf.side_effect=lambda url,dest:fixture(dest)
        first=self.run_task('open')
        self.assertEqual(self.run_task('open')['path'],first['path'])
        reading.fetch_pdf.assert_called_once()
        self.infer.assert_not_called()

    @requires_layout
    def test_view_legacy_never_calls_model(self):
        local=self.home/'fixture.pdf'
        fixture(local)
        self.run_task('attach',path=str(local))
        old=reading.legacy_pdf(self.item,reading.folder(self.item['uid']))
        old.write_bytes(local.read_bytes())
        with self.assertRaisesRegex(sources.UserError,'缓存'):
            self.run_task('showTranslation')
        self.assertTrue(reading.availability(self.item)['legacyTranslation'])
        self.assertEqual(old.read_bytes(),local.read_bytes())
        self.infer.assert_not_called()

    @requires_layout
    def test_migrate_cached_translation_in_place(self):
        original=self.home/'old.pdf'
        fixture(original)
        source=Path(self.run_task('attach',path=str(original))['path'])
        base=source.parent
        old=base/(source.stem+'_左右对照.pdf')
        old.write_bytes(original.read_bytes())
        area=base/'parts'/reading.digest(original)
        area.mkdir(parents=True)
        batch={'translations':[dict(id=f'{n}.1',text='正文第%d页。'%n) for n in (1,2)]}
        (area/'translate-old.json').write_text(json.dumps(batch))
        result=self.run_task('showTranslation')
        self.assertTrue(result['path'].endswith('_中文版.pdf'))
        self.assertTrue(result['legacyTranslation'])
        with fitz.open(result['path']) as doc:
            self.assertIn('正文第2页',doc[0].get_text())
            self.assertNotIn('PaperDay Offline',doc[0].get_text())
        self.assertEqual(old.read_bytes(),original.read_bytes())
        self.run_task('archive')
        self.assertEqual(len(list(reading.ARCHIVE.rglob('*.pdf'))),2)
        self.assertNotIn('左右对照',str(list(reading.ARCHIVE.rglob('*.pdf'))))
        self.run_task('showTranslation')
        self.infer.assert_not_called()
        reading.fetch_pdf.assert_not_called()

    @requires_layout
    def test_skill_math_and_continuations(self):
        import translation_skill as ts
        original=self.home/'math.pdf'
        fixture(original)
        def reply(prompt,schema,timeout):
            self.assertIn((ts.SKILL/'SKILL.md').read_text(),prompt)
            return dict(translations=[
                dict(id='1.1',text='## 测试\n图 1：数据。\n【图表数据】\n'+r'变量 \(x_i\) 与单位。\(\invalidMacro{x}\)'+
                     '\n'+r'\[a=\frac{1}{2}\tag{1}\]'+'\n![不读取](file:///tmp/unknown.png)'),
                dict(id='2.1',text='第二页。'+('正文与关键结论。'*550)+'不能遗漏末尾。')])
        self.infer.side_effect=reply
        result=self.run_task('translate',path=str(original))
        self.assertFalse(result['legacyTranslation'])
        with fitz.open(result['path']) as doc:
            self.assertGreater(len(doc),1)
            self.assertEqual([x[1] for x in doc.get_toc()],['离线示例','测试'])
            content=''.join(pg.get_text() for pg in doc)
            # Different source margins can put a line break in the last sentence.
            self.assertIn('不能遗漏末尾',doc[-1].get_text().replace('\n',''))
            self.assertNotIn('Page 2',content)
            self.assertIn('图 1',content)
            self.assertIn('unknown.png',content)
            self.assertTrue(any('KaTeX' in x[3] for pg in doc for x in pg.get_fonts()))
        info=json.loads(next(self.home.rglob('layout.json')).read_text())
        self.assertEqual(info['renderedMath'],2)
        self.assertEqual(info['translation'],'skill')
        self.assertEqual(info['originalMathFallbacks'],1)
        self.assertEqual(info['sha256'],reading.digest(original))

    def test_missing_skill_never_sends(self):
        import translation_skill as ts
        with patch.object(ts,'SKILL',self.home/'absent'):
            with self.assertRaisesRegex(sources.UserError,'Skill'):
                reading.translate(['sample'],self.home,lambda msg:None)
        self.infer.assert_not_called()

    @requires_layout
    def test_printed_assets_stay_in_chinese_edition(self):
        original=self.home/'source.pdf'
        with fitz.open() as doc:
            page=doc.new_page()
            page.insert_text((50,85),'This paragraph should never appear in the translated body of the document.')
            page.draw_rect((85,106,450,203),fill=(.45,.65,.85))
            page.insert_text((85,224),'Figure 1: A printed blue region with an original legend.')
            page.insert_text((85,266),'Table 1: The result of the controlled experiment.')
            for y in (275,300,340):page.draw_line((80,y),(455,y))
            page.insert_text((100,292),'Method                 Result')
            page.insert_text((100,329),'A                           0.42')
            page.insert_text((225,420),'a = b')
            page.insert_text((480,420),'(1)')
            doc.save(original)
        def reply(prompt,schema,timeout):
            group=json.loads(prompt.rsplit('\n',1)[1])
            self.assertEqual(set(group[0]['assets']),{'图1','表1','式1'})
            return {'translations':[dict(id='1.1',text='摘要\n中文正文。\n图 1：区域。\n表 1：实验结果。\n【公式 1】')]}
        self.infer.side_effect=reply
        path=self.run_task('translate',path=str(original))['path']
        with fitz.open(path) as doc:
            self.assertEqual(sum(len(p.get_image_info()) for p in doc),3)
            text=''.join(p.get_text() for p in doc)
            self.assertIn('中文正文',text)
            self.assertNotIn('paragraph',text)
            self.assertNotIn('请核对原文',text)
