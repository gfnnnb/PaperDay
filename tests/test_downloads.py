"""Offline transport tests with simulated curl output."""
import sys
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import downloads as dl


class DownloadTests(unittest.TestCase):
    url='https://openreview.net/pdf?id=example'
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dest=Path(temp.name)/'test.pdf'
        mock=patch('downloads.subprocess.run')
        self.request=mock.start()
        self.addCleanup(mock.stop)

    def replies(self,*responses):
        self.request.side_effect=[CompletedProcess([],0,r.encode()) for r in responses]

    def test_recover_by_id_only(self):
        self.assertEqual(dl.pdf_link(dict(original='https://openreview.net/forum?id=example')),self.url)
        self.assertEqual(dl.pdf_link(dict(url='https://arxiv.org/abs/2503.01234v2')),
                         'https://arxiv.org/pdf/2503.01234v2')
        self.assertEqual(dl.pdf_link(dict(url='https://openaccess.thecvf.com/content/CVPR2026/html/foo.html')),
                         'https://openaccess.thecvf.com/content/CVPR2026/papers/foo.pdf')
        self.assertFalse(dl.pdf_link(dict(url='https://doi.org/10.1/example',title='Example')))

    def test_no_cross_site_redirect(self):
        for url in ['http://arxiv.org/pdf/1','https://arxiv.org:123/','https://arxiv.org@localhost/foo',
                    'https://openreview.net.evil.test/','https://example.com/','https://[bad']:
            with self.assertRaises(dl.NeedsPDF):dl.fetch_pdf(url,self.dest)
        self.request.assert_not_called()
        self.replies('302\nhttps://example.com/fake.pdf')
        with self.assertRaises(dl.NeedsPDF):dl.fetch_pdf(self.url,self.dest)
        self.request.assert_called_once()

    def test_no_challenge_retries(self):
        for status in ['403','401','429','302\nhttps://openreview.net/challenge']:
            self.replies(status)
            with self.assertRaisesRegex(dl.NeedsPDF,'浏览器'):dl.fetch_pdf(self.url,self.dest)
        self.assertEqual(self.request.call_count,4)

    @patch('downloads.time.sleep')
    def test_transient_only_one_retry(self,sleep):
        self.replies('503','503')
        with self.assertRaises(dl.NeedsPDF):dl.fetch_pdf(self.url,self.dest)
        self.assertEqual(self.request.call_count,2)
        sleep.assert_called_once()

    def test_same_id_fallback(self):
        self.replies('404','200')
        dl.fetch_pdf(self.url,self.dest)
        self.assertEqual(self.request.call_args.args[0][-1],'https://api2.openreview.net/pdf?id=example')
