"""Only synthetic fixtures. Never touch a real archive or the system Trash."""
from contextlib import ExitStack
import fcntl
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import engine
import reading
import removal
import sources


class RemovalTests(unittest.TestCase):
    def setUp(self):
        ctx=ExitStack()
        self.addCleanup(ctx.close)
        self.root=Path(ctx.enter_context(tempfile.TemporaryDirectory()))
        self.archive=self.root/'archive'
        for mod in (engine,reading,sources):
            ctx.enter_context(patch.object(mod,'ROOT',self.root))
        ctx.enter_context(patch.object(reading,'ARCHIVE',self.archive))
        self.bin=self.root/'test-bin'
        def trash(stage):
            stage.rename(self.bin)
            return self.bin
        self.trash=ctx.enter_context(patch.object(removal,'trash',side_effect=trash))
        self.db=engine.connect()
        ctx.callback(self.db.close)
        self.p=sources.paper('ICLR',2026,'Offline test: removable paper','',authors='Fixture',zh='测试文献',why='测试')
        self.uid=self.p['uid']
        self.base=reading.folder(self.uid)
        self.args=dict(uid=self.uid,confirmed=True)
        with self.db:
            self.db.execute("insert into issues values(7,'2026-01-01','{}')")
            self.db.execute("insert into papers values(?,7,?,11,-1)",(self.uid,json.dumps(self.p)))

    def stage(self):
        self.base.mkdir(parents=True)
        for task,name in reading.files(self.p).items():(self.base/name).write_text(task)
        (self.base/'parts').mkdir()
        (self.base/'parts'/'chunk').write_text('private')
        reading.legacy_pdf(self.p,self.base).write_text('previous')

    def publish(self):
        return Path(reading.document(self.db,dict(uid=self.uid,task='archive'),lambda _:None)['recordPath'])

    def remove(self):
        return removal.remove(self.db,self.args)

    def test_remove_archive_working_files_and_history(self):
        self.stage()
        record=self.publish()
        original=self.root/'user-original.pdf'
        original.write_text('open')
        other=reading.archive_root('')/'论文原文'/'Unrelated.pdf'
        other.write_bytes(b'other')
        reading.document(self.db,dict(uid=self.uid,task='restore'),lambda _:None)
        result=self.remove()
        self.assertTrue(result['trashed'])
        self.assertFalse(result['protected'])
        self.assertFalse(record.exists())
        self.assertFalse(self.base.exists())
        self.assertEqual(len(list((self.bin/'归档').rglob('*.pdf'))),3)
        self.assertTrue((self.bin/'论文文件/parts/chunk').exists())
        self.assertEqual(other.read_bytes(),b'other')
        self.assertEqual(original.read_text(),'open')
        self.assertEqual(self.db.execute('select uid from removed').fetchall(),[(self.uid,)])
        state=engine.state(self.db,False)
        self.assertEqual((state['issues'],state['papers']),([],[]))
        with self.assertRaises(sources.UserError):self.remove()
        self.trash.assert_called_once()

    def test_legacy_version_and_collision(self):
        self.stage()
        name=reading.files(self.p)['open']
        dest=reading.archive_root('')/'论文原文'/name
        dest.parent.mkdir(parents=True)
        dest.write_text('pre-existing')
        self.publish()
        (self.base/'archive-files.json').unlink()
        self.remove()
        self.assertEqual(dest.read_text(),'pre-existing')
        self.assertEqual(len(list((self.bin/'归档').rglob('*.pdf'))),3)

    def test_reused_and_edited_files_stay(self):
        self.stage()
        reused=reading.archive_root('')/'论文原文'/reading.files(self.p)['open']
        reused.parent.mkdir(parents=True)
        reused.write_text('open')
        record=self.publish()
        record.write_text('personal notes')
        self.publish()
        self.assertTrue(self.remove()['protected'])
        self.assertEqual(record.read_text(),'personal notes')
        self.assertEqual(reused.read_text(),'open')

    def test_pre_project_receipt_keeps_legacy_path_support(self):
        self.stage()
        p=dict(self.p)
        record=reading.publish(p,self.base)['record']
        p.update(recordPath=str(record),archived=111)
        with self.db:self.db.execute('update papers set content=?',(json.dumps(p),))
        (self.base/'archive-files.json').unlink()
        self.remove()
        self.assertFalse(record.exists())
        self.assertEqual(len(list((self.bin/'归档').rglob('*.pdf'))),3)

    def test_failed_trash_rolls_back_files_and_database(self):
        self.stage()
        record=self.publish()
        self.trash.side_effect=OSError('trash unavailable')
        with self.assertRaises(OSError):self.remove()
        self.assertTrue(record.exists())
        self.assertEqual(len(list(self.archive.rglob('*.pdf'))),3)
        self.assertTrue((self.base/'parts/chunk').exists())
        self.assertEqual(self.db.execute('select uid,saved,finished from papers').fetchall(),[(self.uid,11,-1)])
        self.assertEqual(self.db.execute('select id from issues').fetchall(),[(7,)])
        self.assertEqual(list((self.root/'removing').iterdir()),[])

    def test_no_pdf_does_not_trash_other_papers(self):
        other=sources.paper('CVPR',2026,'Other record','')
        with self.db:self.db.execute('insert into papers values(?,7,?,5,1)',(other['uid'],json.dumps(other)))
        self.assertFalse(self.remove()['trashed'])
        self.trash.assert_not_called()
        self.assertEqual(self.db.execute('select id from issues').fetchall(),[(7,)])
        self.assertEqual(self.db.execute('select uid,saved,finished from papers').fetchall(),[(other['uid'],5,1)])

    def test_unsafe_paths_and_missing_confirmation(self):
        for msg in (dict(uid=self.uid),dict(uid=self.uid,confirmed='true'),dict(uid='../other',confirmed=True)):
            with self.assertRaises(sources.UserError):removal.remove(self.db,msg)
        self.base.parent.mkdir(parents=True)
        self.base.symlink_to(self.root)
        with self.assertRaises(sources.UserError):self.remove()
        self.trash.assert_not_called()

    def test_configured_archive_link_but_no_linked_children(self):
        actual=self.root/'Desktop'/'Archive'
        actual.mkdir(parents=True)
        self.archive.symlink_to(actual)
        self.stage()
        self.publish()
        (self.base/'archive-files.json').unlink()
        original=actual/'已归档'/'未分组'/'论文原文'
        moved=actual/'other files'
        original.rename(moved)
        original.symlink_to(moved)
        self.assertTrue(self.remove()['protected'])
        self.assertTrue(self.archive.is_symlink())
        self.assertTrue((moved/reading.files(self.p)['open']).is_file())
        self.assertEqual(len(list((self.bin/'归档').rglob('*.pdf'))),2)

    def test_busy_document_is_left_alone(self):
        self.stage()
        with (self.base/'document.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            with self.assertRaises(sources.UserError):self.remove()
        self.assertTrue(self.base.exists())
        self.trash.assert_not_called()

    def test_untrusted_ledger_and_record_path(self):
        self.stage()
        external=self.root/'untouched.md'
        external.write_text('user document')
        ledger=dict(legacy=True,files={'../untouched.md':reading.digest(external)})
        (self.base/'archive-files.json').write_text(json.dumps(ledger))
        with self.db:self.db.execute('update papers set content=?',(json.dumps(dict(self.p,recordPath=str(external))),))
        self.assertTrue(self.remove()['protected'])
        self.assertEqual(external.read_text(),'user document')

if __name__=='__main__':unittest.main()
