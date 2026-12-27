"""Translation regression cases. No user papers, live models or library state."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import model
import paper_assets
import reading
import translation_skill as skill
from sources import UserError
from layout_support import requires_layout
try:
    import pymupdf as fitz
except ImportError:
    fitz=None


@requires_layout
class Layout(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        self.source=self.base/'source.pdf'
        self.paper=dict(title='Layout Sample',zh='中文版式测试',venue='Sample')
        with fitz.open() as doc:
            p=doc.new_page(width=612,height=792)
            p.insert_text((50,35),'Repeated heading 1')
            for y in range(78,186,22):
                p.draw_rect((50,y,562,y+20),color=(0,0,.88))
                p.insert_text((65,y+13),'A vector panel with the word LABEL and some data.',fontsize=9)
            p.insert_text((50,202),'Figure 5: Example. Text in rectangles.',fontsize=10)
            for y in range(240,392,13):
                for x,mark in ((50,'Left'),(320,'Right')):
                    p.insert_text((x,y),mark+' passage has enough prose for column detection.',fontsize=9)
            p.insert_text((50,437),'Table 7: Full data, including the last row.',fontsize=10)
            for y in (445,466,615):p.draw_line((50,y),(280,y))
            for y in range(459,614,17):
                p.insert_text((65,y),'Method')
                p.insert_text((240,y),'0.427')
            p.insert_text((382,491),'a = b')
            p.insert_text((540,491),'(3)')
            p.insert_text((421,556),'x = y')
            p=doc.new_page(width=595,height=842)
            p.insert_text((50,35),'Repeated heading 2')
            for y in range(100,273,15):
                p.insert_text((54,y),'A single column results section with enough continuous prose to traverse the center of the page.',fontsize=10)
            doc.save(self.source)

    def test_inline_emphasis_is_paired_across_equations(self):
        text=skill.inline(r'**对于** \(x\)，**执行**算法。')
        self.assertIn('**执行**',text)
        self.assertNotIn('**\u2009执行',text)

    def test_geometry_panels_tall_table_and_mixed_paper(self):
        with fitz.open(self.source) as doc:
            assets,plan,texts=paper_assets.extract(doc,self.base)
        self.assertEqual([p['columns'] for p in plan['pages']],[2,1])
        self.assertNotIn('Repeated heading',''.join(texts))
        self.assertNotIn('LABEL',texts[0])
        self.assertIn('Figure 5:',texts[0])
        self.assertLess(texts[0].rfind('Left passage'),texts[0].find('Right passage'))
        self.assertIn('【原件：式3】',texts[0])
        self.assertIn('【原件：无编号式1】',texts[0])
        boxes={i['key']:fitz.Rect(i['rect']) for i in plan['pages'][0]['items']}
        self.assertGreater(boxes['图5'].height,100)
        self.assertGreater(boxes['表7'].y1,614)
        self.assertEqual(set(assets[0]),{'图5','表7','式3','无编号式1'})

    def test_omissions_restored_old_copy_kept_and_pdf_checked(self):
        current=self.base/reading.files(self.paper)['translate']
        current.write_bytes(self.source.read_bytes())
        (self.base/'zh-skill.sha256').write_text(reading.digest(self.source))
        def omitted(prompt,schema,timeout):
            group=json.loads(prompt.rsplit('\n',1)[1])
            return dict(translations=[dict(id=t['id'],text='摘要\n图 5：说明。\n'+
                '段落示例。'*12 if t['page']==1 else '附录\n末页内容。') for t in group])
        with patch.object(model,'infer',side_effect=omitted):
            output=reading.process(self.paper,self.base,self.source,'translate',lambda _:None)
        self.assertEqual((self.base/'历史版本'/current.name).read_bytes(),self.source.read_bytes())
        report=json.loads(next(self.base.rglob('layout.json')).read_text())
        self.assertEqual(set(report['audit']['restored']['1']),{'式3','表7','无编号式1'})
        with fitz.open(output) as doc:
            self.assertAlmostEqual(doc[0].rect.width,612,delta=1)
            self.assertAlmostEqual(doc[-1].rect.width,595,delta=1)
            self.assertEqual(sum(len(pg.get_image_info()) for pg in doc),4)
            self.assertTrue(any(im['bbox'][2]-im['bbox'][0]>400 for im in doc[0].get_image_info()))
        manifest=next(self.base.rglob('source-layout.json'))
        with self.assertRaises(ValueError):
            paper_assets.scanner().verify(self.source,json.loads(manifest.read_text()),report['assets'],manifest.parent)

    def test_wrong_image_same_count_blocked(self):
        with fitz.open(self.source) as doc:
            assets,plan,_=paper_assets.extract(doc,self.base)
        md=self.base/'content.md'
        md.write_text('<!-- source-page: 1 -->\n\n# 中文测试\n\n'+
                      '\n\n'.join('!['+key+'](assets/'+assets[0]['图5'].name+')' for key in assets[0])+
                      '\n\n<!-- source-page: 2 -->\n\n附录。\n')
        with self.assertRaisesRegex(UserError,'表7'):
            skill.run('build_html.cjs',['--input',md,'--output',md.with_suffix('.html'),
                      '--marked-module',skill.MARKED,'--katex-module',skill.KATEX])

    def test_unresolved_asset_includes_one_source_page(self):
        with fitz.open() as doc:
            page=doc.new_page(width=612,height=792)
            page.insert_text((70,144),'Figure 11: Unresolved diagram.')
            page.insert_text((70,244),'Table 2: Unresolved table.')
            doc.save(self.source)
        with patch.object(model,'infer',return_value=dict(translations=[dict(
                id='1.1',text='摘要\n图 11：未识别的图。\n表 2：边界不明的表。')])):
            output=reading.process(self.paper,self.base,self.source,'translate',lambda _:None)
        report=json.loads(next(self.base.rglob('layout.json')).read_text())
        self.assertEqual(report['audit']['recoveredPages'],[1])
        with fitz.open(output) as doc:self.assertEqual(sum(len(p.get_image_info()) for p in doc),1)
