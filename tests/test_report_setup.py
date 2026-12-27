"""Check report dependencies before inference using a synthetic local paper."""
from importlib.util import find_spec
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import model,reading,reports
from sources import UserError

HAS_REPORTLAB=find_spec('reportlab') is not None
HAS_FONTS=all(path.is_file() for _,path,_ in reports.REPORT_FONTS)
QUOTE='Evidence from a synthetic experiment.'


class ReportSetup(unittest.TestCase):
    def test_missing_reportlab_has_clear_error(self):
        with patch.dict(sys.modules,{'reportlab.platypus':None}):
            with self.assertRaisesRegex(UserError,'ReportLab'):
                reports.check_environment()


@unittest.skipUnless(find_spec('pymupdf'),'Requires PyMuPDF')
class ReportWorkflow(unittest.TestCase):
    def setUp(self):
        import pymupdf as fitz
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.source=self.base/'fixture.pdf'
        self.paper=dict(title='Sample',venue='Test',year='2026')
        with fitz.open() as pdf:
            pdf.new_page().insert_text((50,60),QUOTE)
            pdf.save(self.source)
        stub=patch.object(model,'infer',side_effect=AssertionError('No live model'))
        self.infer=stub.start()
        self.addCleanup(stub.stop)

    def review(self):
        return reading.process(self.paper,self.base,self.source,'review',lambda _:None)

    def test_missing_reportlab_before_inference(self):
        with patch.dict(sys.modules,{'reportlab.platypus':None}):
            with self.assertRaisesRegex(UserError,'ReportLab'):
                self.review()
        self.infer.assert_not_called()

    @unittest.skipUnless(HAS_REPORTLAB,'Requires ReportLab')
    def test_missing_and_invalid_font_before_inference(self):
        font=self.base/'fixture.ttf'
        with patch.object(reports,'REPORT_FONTS',[('Light',font,0)]):
            for state in ('missing','invalid'):
                with self.subTest(state=state):
                    if state=='invalid':
                        font.write_bytes(b'not a valid font file')
                    with self.assertRaisesRegex(UserError,'fixture.ttf'):
                        self.review()
                    self.infer.assert_not_called()

    @unittest.skipUnless(HAS_REPORTLAB and HAS_FONTS,'Requires ReportLab and macOS fonts')
    def test_real_renderer_and_cached_report(self):
        import pymupdf as fitz
        self.infer.side_effect=None
        self.infer.return_value=dict(findings=[dict(section='主要结果',page=1,body='离线报告',quote=QUOTE)],comparisons=[])
        path=self.review()
        with fitz.open(path) as pdf:
            self.assertIn('离线报告',pdf[0].get_text())
            self.assertIn(QUOTE,pdf[-1].get_text())
        with patch.object(reports,'check_environment',side_effect=AssertionError('Already rendered')):
            self.assertEqual(self.review(),path)
        self.infer.assert_called_once()
