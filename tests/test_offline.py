"""Local fixtures only. No remote search, subscription use or launchd registration."""
import datetime as dt
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import engine
import model
import sources
import reading

def fake(index=0,venue='ICLR'):
    return sources.paper(venue,2026,f'MLLMs Demo Record {index}',f'https://iclr.cc/virtual/2026/poster/{index}',
        authors='Test Authors',abstract='A synthetic record for an offline unit test. No research results are provided.')

def result(idx=0, quote='A synthetic record for an offline unit test.'):
    return dict(id=idx,zh='界面测试',tag='测试',highlights=[dict(text='仅验证显示。',quote=quote)],zhAbstract='离线测试摘要。')

class TestPaperDay(unittest.TestCase):
    def setUp(self):
        # Fresh roots for every test, including when sources was imported first.
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        for module in [engine,model,sources,reading]:
            bound=patch.object(module,'ROOT',root)
            bound.start()
            self.addCleanup(bound.stop)
        for module,field in [(engine,'CACHE'),(sources,'CACHE'),(reading,'ARCHIVE'),(engine,'PLIST')]:
            bound=patch.object(module,field,root/field.lower())
            bound.start()
            self.addCleanup(bound.stop)
        self.db=engine.connect()
        self.assertEqual(Path(self.db.execute('pragma database_list').fetchone()[2]).parent.resolve(),root.resolve())
        for target in ['sources.fetch','model.infer','engine.schedule']:
            block=patch(target,side_effect=AssertionError('No external actions in tests'))
            block.start();self.addCleanup(block.stop)
        status=patch('model.connected',return_value=True);status.start();self.addCleanup(status.stop)

    def tearDown(self):
        self.db.close()
    def test_manual_only(self):
        engine.save_config(self.db,engine.DEFAULT)
        engine.schedule.assert_not_called()
        engine.generate(self.db,daily=True)
        self.assertEqual(engine.state(self.db)['papers'],[])
        model.infer.assert_not_called()
    def test_limits(self):
        for key,value in [('count',11),('count',0),('at','28:70'),('venues',[]),('year','1994')]:
            with self.assertRaises(sources.UserError):
                engine.validate(dict(engine.DEFAULT,**{key:value}))
    def test_search_dedupe(self):
        ps=[fake(0),fake(1),fake(2,'NeurIPS'),fake(1,'CVPR'),fake(3)]
        ps[-1]['title']='Off topic'
        short,count=model.shortlist(ps,model.terms_for('多模态大模型',print),{fake(0)['uid']},10)
        self.assertEqual(count,2)
        self.assertEqual({p['venue'] for p in short},{'ICLR','NeurIPS'})
    def test_quotes_and_ids(self):
        model.infer.side_effect=None
        item=result()
        item['highlights'].append(dict(text='没有依据的亮点',quote='not a valid quote'))
        model.infer.return_value={'picks':[result(9),item,result(0)]}
        choice=model.recommend([fake()],engine.DEFAULT)
        self.assertEqual(len(choice),1)
        self.assertEqual(choice[0]['highlights'],['仅验证显示。'])
        self.assertEqual(choice[0]['zhAbstract'],'离线测试摘要。')
        self.assertEqual(choice[0]['title'],fake()['title'])
        model.infer.return_value={'picks':[result(0,'not a valid quote')]}
        with self.assertRaises(sources.UserError):model.recommend([fake()],engine.DEFAULT)
    def test_issue_history_and_autoskip(self):
        model.infer.side_effect=None
        model.infer.return_value={'picks':[result()]}
        with patch('engine.collect',return_value=([fake(1),fake(2)],[],[])),patch('model.enrich',side_effect=lambda x:x):
            engine.generate(self.db)
            with self.db: engine.put(self.db,'config',dict(engine.DEFAULT,auto=True))
            engine.generate(self.db,daily=True)
            self.assertEqual(model.infer.call_count,1)
            engine.generate(self.db)
            self.assertEqual(len(engine.state(self.db)['issues']),2)
            self.assertEqual(len({p['uid'] for p in engine.state(self.db)['papers']}),2)
            with self.assertRaises(sources.UserError): engine.generate(self.db)
            self.assertEqual(len(engine.state(self.db)['issues']),2)
    def test_issue_remembers_requested_count(self):
        model.infer.side_effect=None
        model.infer.return_value={'picks':[result()]}
        with patch('engine.collect',return_value=([fake(1)],[],[])),patch('model.enrich',side_effect=lambda x:x):
            engine.generate(self.db)
        engine.save_config(self.db,dict(engine.DEFAULT,count=8))
        data=engine.state(self.db)
        self.assertEqual(data['issues'][0]['requested'],1)
        self.assertEqual(data['config']['count'],8)
        self.assertEqual(len(data['papers']),1)
    def test_parse_official_detail(self):
        item=fake(773)
        sources.fetch.side_effect=None
        sources.fetch.return_value='<h1 class="event-title">MLLMs Demo Record 773</h1><div class="event-organizers">First ⋅ Second</div><div class="abstract-text-inner"><p>One &amp; two</p></div><a href="https://openreview.net/forum?id=Example">test</a>'
        p=sources.detail(item)
        self.assertEqual(p['abstract'],'One & two')
        self.assertEqual(p['authors'],'First · Second')
        self.assertTrue(p['pdf'].startswith('https://openreview.net/pdf?'))
    def test_empty_abstract(self):
        model.infer.side_effect=None
        model.infer.return_value={'picks':[result()]}
        p=model.recommend([dict(fake(),abstract='')],engine.DEFAULT)[0]
        self.assertEqual((p['method'],p['result'],p['evidence']),('','',''))
        self.assertEqual((p['highlights'],p['zhAbstract']),([],''))
    def test_journal_issn(self):
        self.assertEqual(sources.journal_id('Nature Medicine'),'1078-8956')
        self.assertEqual(sources.journal_id('1234-567X'),'1234-567X')
        sources.fetch.side_effect=None
        sources.fetch.return_value=json.dumps({'message':{'items':[{'title':'Test Journal Part A','ISSN':['1234-567X']}]}})
        with self.assertRaises(sources.UserError): sources.journal_id('Test Journal')
    def test_profile_schedule_isolation(self):
        item=dict(engine.DEFAULT,name='测试',auto=True,at='20:00')
        actual=engine.save_profiles(self.db,[item])
        self.assertEqual(set(actual[0]),{'name','count','venues','topic','year'})
        self.assertFalse(engine.state(self.db)['config']['auto'])
        self.assertEqual(engine.state(self.db)['profiles'],actual)
        engine.schedule.assert_not_called()
        model.infer.assert_not_called()

    def test_duplicate_profiles_fail_atomically(self):
        a=dict(engine.DEFAULT,name='测试')
        engine.save_profiles(self.db,[a])
        with self.assertRaises(sources.UserError): engine.save_profiles(self.db,[a,a])
        self.assertEqual(len(engine.profiles(self.db)),1)

    def test_old_settings_survive_first_change(self):
        engine.save_config(self.db,dict(engine.DEFAULT,count=2,topic='其他方向'))
        self.assertEqual(engine.profiles(self.db)[0]['count'],1)
        self.assertEqual(engine.state(self.db)['config']['count'],2)
        self.assertEqual(engine.profiles(self.db)[0]['topic'],engine.DEFAULT['topic'])
        engine.schedule.assert_not_called()

    def test_revision_and_login(self):
        before=engine.revision(self.db)
        engine.state(self.db,include_login=False)
        model.connected.assert_not_called()
        with self.db:
            engine.put(self.db,'scheduledError','offline fixture')
        self.assertNotEqual(before,engine.revision(self.db))

if __name__=='__main__': unittest.main()
