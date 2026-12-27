"""Public build paths and dependency failures. Only temporary data."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import engine
import model
import reading
import removal
import translation_skill as skill
from sources import UserError


class Location(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript('CREATE TABLE preferences(k TEXT PRIMARY KEY, v TEXT); CREATE TABLE papers(content TEXT);')
        self.docs = Path('/example/Documents')

    def add(self, **data):
        self.db.execute('INSERT INTO papers VALUES (?)', (json.dumps(data),))

    def test_clean_start(self):
        self.assertEqual(engine.archive_location(self.db,self.docs),self.docs/'PaperDay')

    def test_frozen_helpers_use_stable_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            helpers=Path(temp).resolve()/'My Apps/PaperDay.app/Contents/Helpers'
            core=helpers/'PaperDayCore'
            stage=Path(temp)/'removed'
            with patch.object(sys,'frozen',True,create=True), patch.object(sys,'executable',str(core)), \
                 patch.object(removal.subprocess,'run') as run:
                self.assertEqual(engine.daily_command(),[str(core),'--daily'])
                run.return_value.returncode=0
                run.return_value.stdout=b''
                removal.trash(stage)
                run.assert_called_once_with([str(helpers/'PaperDayTrash'),str(stage)],capture_output=True)
        self.assertEqual(engine.daily_command(),['/usr/bin/python3','-I','-B',str(engine.BASE/'launch.py'),'--daily'])

    def test_existing_root_retained_when_records_change(self):
        old = self.docs/'Existing library'
        self.add(recordPath=str(old/'已归档/Project/文献记录/record.md'),
                 projectRecordPath=str(old/'项目/Project/文献记录/record.md'))
        self.assertEqual(engine.archive_location(self.db,self.docs),old)
        self.db.execute('DELETE FROM papers')
        self.assertEqual(engine.archive_location(self.db,self.docs),old)

    def test_no_migration_from_other_paths(self):
        for path in ('/outside','/example/Documents/../Other','fake','/example/Documents'):
            self.add(recordPath=path+'/项目/A/文献记录/sample.md')
        self.add(recordPath='文献记录/a.md')
        self.assertEqual(engine.archive_location(self.db,self.docs),self.docs/'PaperDay')

    def test_missing_python_help(self):
        with patch('tools_runtime.PORTABLE_PDF',False), patch.dict(sys.modules,{'pymupdf':None}), self.assertRaisesRegex(UserError,'setup.sh pdf'):
            reading.pdf_module()

    def test_packaged_rules_only(self):
        self.assertEqual(skill.SKILL,Path(skill.__file__).resolve().with_name('paper-translate-html'))
        self.assertNotIn('local-settings', (skill.SKILL/'SKILL.md').read_text())
        with tempfile.TemporaryDirectory() as tmp, patch.object(skill,'NODE',Path(tmp)/'missing'), patch.object(model,'infer') as infer:
            with self.assertRaisesRegex(UserError,'setup.sh'):
                reading.translate(['test'],Path(tmp),lambda _:None)
            infer.assert_not_called()
