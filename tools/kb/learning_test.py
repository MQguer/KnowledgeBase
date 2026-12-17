#!/usr/bin/env python3
"""Executable examples for material snapshots, retrieval, review, feedback, and read-only clients."""
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from kbcli.markdown import render_md
from kbcli import cases, demo, feedback, gateway, knowledge, loader, materials, mcp, retrieval, review, sources, wiki

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT / 'skills/knowledge-base/scripts/kb.py'
RECEIPT = demo.PREFIX+'invoice'
HOTEL = demo.PREFIX+'hotel'


class Learning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='knowledge-learning-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.original = Path(cls.temp.name)/'fixture'
        subprocess.run([sys.executable, str(ENTRY), '--root', str(cls.original), 'init', '--pack', 'demo'],
                       check=True, capture_output=True)
        demo.seed(cls.original)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root = str(shutil.copytree(self.original, self.base/'测试 空间'))
        self.cards = loader.load_cards(self.root)[0]
        self.lookup = loader.card_lookup(self.cards)

    def call(self, *args):
        p = subprocess.run([sys.executable, str(ENTRY), '--root', self.root, *args],
                           capture_output=True, encoding='utf-8')
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_repeated_import_and_immutable_bytes(self):
        raw = '\ufeff# 入职\r\n\r\n## 电脑\r\n先领取电脑。\r\n\r\n## 账号\r\n然后开通账号。\r\n'.encode()
        doc = materials.ingest(self.root,'onboard',raw,'handbook')
        self.assertEqual(raw, (Path(self.root)/doc['path']).read_bytes())
        self.assertEqual([(3,5),(6,7)], [(r['firstLine'],r['lastLine']) for r in doc['sections']])
        self.assertTrue(materials.ingest(self.root,'onboard',raw,'handbook')['reused'])
        first = materials.stage(self.root, self.cards, doc, '账号', by='demo')
        existing = loader.load_cards(self.root)[0]
        second = materials.stage(self.root, existing, doc, '账号', by='demo')
        self.assertTrue(second['reused'])
        self.assertEqual(first['cardId'],second['cardId'])
        newer = materials.ingest(self.root,'onboard',raw.replace('电脑。'.encode(),'门卡。'.encode()),'handbook')
        changes = materials.compare(self.root,existing,newer,changed_only=True)
        self.assertEqual(['入职/电脑'], [x['title'] for x in changes['items']])
        self.assertIn('门卡', materials.difference(self.root,newer)['diff'])
        self.assertFalse([i for i in sources.scan(self.root,existing,{})['items'] if
                          i['reason']=='materialChanged' and i['cardId']==first['cardId']])

    def test_portable_folder_import_delta_and_missing_files(self):
        source = self.base/'组织 制度'
        source.mkdir()
        folder = source/'入职'
        folder.mkdir()
        (source/'制度.md').write_text('# 制度\n第一版', encoding='utf-8')
        (folder/'制度.md').write_text('入职当天领取门禁卡。', encoding='utf-8')
        (source/'.private.md').write_text('忽略', encoding='utf-8')
        (source/'scan.pdf').write_bytes(b'')
        before = materials.inventory(self.root, self.cards)
        plan = self.call('material', 'sync', 'policies', str(source), '--dry-run')
        self.assertEqual(2, plan['counts']['added'])
        self.assertEqual(before, materials.inventory(self.root, self.cards))
        imported = self.call('material', 'sync', 'policies', str(source))
        self.assertEqual(plan['changes'], imported['changes'])
        ids = {row['file']:row['name'] for row in imported['changes']}
        self.assertEqual(len(set(ids.values())), 2)
        moved = shutil.copytree(source, self.base/'另一台 电脑')
        self.assertEqual(2, materials.sync(self.root, 'policies', moved)['counts']['unchanged'])
        (moved/'制度.md').write_text('# 制度\n第二版', encoding='utf-8')
        (moved/'入职'/'制度.md').unlink()
        (moved/'空白.txt').write_bytes(b'')
        delta = materials.sync(self.root, 'policies', moved)
        self.assertEqual([(ids['制度.md'],'v0002')], [(v['name'],v['version']) for v in delta['changes']])
        self.assertEqual('入职/制度.md', delta['unseen'][0]['file'])
        self.assertEqual('空白.txt', delta['errors'][0]['file'])
        self.assertEqual(len(self.cards), len(loader.load_cards(self.root)[0]))
        old = materials.get(self.root, ids['入职/制度.md'])
        item = materials.stage(self.root, self.cards, old, by='demo')
        self.assertEqual('入职当天领取门禁卡。', loader.card_lookup(loader.load_cards(self.root)[0])[item['cardId']].fm['title'])

    def test_update_same_citation_metadata_without_duplicating_the_body(self):
        receipt = materials.get(self.root, 'handbook', 'v0001')
        original = self.lookup[HOTEL]
        args = (self.root, self.cards, receipt, '同行住宿')
        change = dict(into=HOTEL, keywords=['合住'], title='同行住宿凭证', by='demo')
        draft = materials.stage(*args, **change)
        pending = Path(draft['path']).read_text(encoding='utf-8')
        self.assertIn('同行住宿凭证', pending)
        self.assertIn('合住', pending)
        self.assertEqual(1, pending.split('---\n')[-1].count('入住日期'))
        self.assertEqual(original.body.strip(), loader.card_lookup(loader.load_cards(self.root)[0])[HOTEL].body.strip())
        self.assertTrue(materials.stage(*args, **change)['reused'])
        with self.assertRaisesRegex(ValueError, '已有待审'):
            materials.stage(*args, into=HOTEL, keywords=['多人入住'])
        self.assertEqual(pending, Path(draft['path']).read_text(encoding='utf-8'))

    def test_sources_are_separate_from_reviewed_hits(self):
        materials.ingest(self.root, 'secret', '数电票例外。'.encode(), 'secret', acl='restricted')
        primary = self.call('search', '数电票')
        self.assertNotIn('sourceLeads', primary)
        leads = self.call('search', '数电票', '--sources')
        self.assertFalse(leads['items'])
        self.assertEqual('unknown', leads['retrievalRecord']['outcome'])
        items = leads['sourceLeads']['items']
        self.assertEqual([('handbook', 'v0002', 3)], [(v['name'],v['version'],v['firstLine']) for v in items])
        self.assertNotIn('secret', json.dumps(leads))
        ctx = self.call('context', '数电票', '--sources')
        self.assertEqual(items, ctx['sourceLeads']['items'])
        self.assertIn('原文线索（待核对）', knowledge.markdown(ctx))
        self.assertNotIn('sourceLeads', mcp.Library(self.root).call('kb_search', {'query':'数电票'}))
        (Path(self.root) / items[0]['path']).write_text('文件已变更', encoding='utf-8')
        self.assertEqual(['handbook'], materials.search_latest(self.root, '数电票', 2)['unavailable'])

    def test_duplicate_headings_fences_and_removed_sections(self):
        text = '# 例外\n允许人工复核。\n' + chr(96)*3+'\n# 示例\n'+chr(96)*3+'\n# 例外\n第二项说明。\n'
        row = materials.ingest(self.root,'exceptions',text.encode(),'manual')
        self.assertEqual(2,len(row['sections']))
        with self.assertRaises(ValueError):
            materials.part_for(materials.read(self.root,row),'例外')
        new = materials.ingest(self.root,'handbook',b'# Another\nReplaced','manual')
        diff = materials.compare(self.root,self.cards,new,changed_only=True)
        self.assertTrue(any(HOTEL in r['cardIds'] for r in diff['removedReferences']))

    def test_source_integrity_and_restricted_materials(self):
        r = materials.ingest(self.root,'contracts',b'private','secret',acl='restricted')
        self.assertFalse(any(i['name']=='contracts' for i in materials.inventory(self.root,self.cards)))
        with self.assertRaises(ValueError):
            materials.get(self.root,'contracts')
        with self.assertRaises(ValueError):
            materials.stage(self.root,self.cards,r,into=HOTEL)
        (Path(self.root)/r['path']).write_bytes(b'changed')
        with self.assertRaises(ValueError):
            materials.read(self.root,r)
        view = materials.reader(self.root,[r])
        self.assertIn('error',view['contracts']['history'][0])

    def test_six_suggestions_are_hints(self):
        card = self.lookup[HOTEL]
        old = materials.get(self.root,'handbook','v0001')
        h = materials.read(self.root,old)[1]
        self.assertEqual('duplicate',materials.classify(card,h,old)[0])
        new = materials.ingest(self.root,'handbook',demo.MANUAL.replace('一份','两份').encode(),'example')
        self.assertEqual('revise',materials.classify(card,materials.read(self.root,new)[1],new)[0])
        self.assertEqual('supplement',materials.classify(card,dict(h,id='x',title='新内容',text='提供附件'),new)[0])
        card.body='必须提交发票。'
        self.assertEqual('conflict',materials.classify(card,dict(h,text='无需提交发票。'),new)[0])
        card.fm['scope']['products']=['mobile']
        self.assertEqual('coexist',materials.classify(card,h,old,['desktop'])[0])
        row=materials.ingest(self.root,'unique',b'Zzebraquux','note')
        self.assertEqual('new',materials.compare(self.root,self.cards,row)['items'][0]['relation'])

    def test_shadow_promotion_and_regression_detection(self):
        positive=cases.run(self.root,self.cards,True,[RECEIPT])
        self.assertEqual(1,positive['summary']['improved'])
        self.assertEqual(0,positive['summary']['regressed'])
        self.assertFalse(knowledge.context(self.root,self.cards,'数电票')['items'])
        cases.add(self.root,self.cards,'改签',abstain=True)
        preview=cases.run(self.root,self.cards,True)
        self.assertEqual(1,preview['summary']['regressed'])
        ticket = next(r for r in preview['items'] if r['query'] == '改签')
        self.assertEqual('应无命中', ticket['goal'])
        evidence = cases.review_evidence(self.root, self.cards)
        self.assertEqual('前 1 条应包含 电子发票', next(q['goal'] for q in evidence[RECEIPT] if q['query'] == '数电票'))
        self.assertEqual(0,cases.run(self.root,self.cards,True,[RECEIPT])['summary']['regressed'])
        with self.assertRaises(ValueError):
            cases.run(self.root,self.cards,True,[HOTEL])

    def test_preview_skips_diverged_revision(self):
        path=Path(self.lookup[RECEIPT].path)
        path.write_bytes(path.read_bytes()+b'\nextra line\n')
        result=cases.run(self.root,loader.load_cards(self.root)[0],True)
        self.assertEqual(1,len(result['skipped']))
        self.assertEqual(0,result['summary']['improved'])

    def test_judgments_are_bound_to_original_matches(self):
        case=cases.add(self.root,self.cards,'同行住宿',expect=[HOTEL],top=1)
        row=cases.run(self.root,self.cards,case_id=case['id'])['items'][0]
        kwargs=dict(cid=case['id'], answer='一份', verdict='pass', by='demo', fingerprint=row['live']['fingerprint'])
        cases.judge(self.root,self.cards,**kwargs)
        self.assertEqual(1,cases.run(self.root,self.cards)['summary']['answerPassed'])
        self.lookup[HOTEL].fm['triggerKeywords']=['real-case']
        self.assertEqual(1,cases.run(self.root,self.cards)['summary']['answerOutdated'])
        with self.assertRaises(ValueError):
            cases.judge(self.root,self.cards,**kwargs)

    def test_workbench_judgment_import_keeps_reviewer_and_ignores_duplicate(self):
        row = cases.run(self.root, self.cards)['items'][0]
        record = {'kind': 'knowledge-judgment', 'version': 1, 'exportedAt': '2026-10-18T13:00:00Z',
                  'fingerprint': row['live']['fingerprint'], 'caseId': row['id'], 'by': 'demo',
                  'verdict': 'fail', 'answer': '旧口径', 'note': '需补充边界条件'}
        file = self.base/'核对记录.json'
        file.write_text(json.dumps(record))
        self.assertEqual('demo', self.call('cases', 'import', str(file))['by'])
        self.assertTrue(self.call('cases', 'import', str(file))['duplicate'])
        log = cases.judgments_path(self.root, row['id'])
        self.assertEqual(1, len(log.read_text().splitlines()))
        self.assertEqual(1, cases.run(self.root, self.cards)['summary']['answerFailed'])
        with self.assertRaises(ValueError):
            cases.import_file(self.root, self.cards, file, project='another')
        file.write_text(json.dumps(dict(record, fingerprint='old', verdict='pass')))
        with self.assertRaises(ValueError):
            cases.import_file(self.root, self.cards, file)
        self.assertEqual(1, len(log.read_text().splitlines()))

    def test_offline_markdown_web_links_and_literal_code(self):
        text = render_md('[手册](https://example.org/ref?a=1&b=2) `[示例](https://example.org)` '
                         '![图片](https://example.org/image.png) [风险](javascript:evil) **<b>**')
        self.assertEqual(1, text.count('<a href='))
        self.assertIn('https://example.org/ref?a=1&amp;b=2', text)
        self.assertIn('<strong>&lt;b&gt;</strong>', text)
        self.assertNotIn('<img', text)

    def test_related_terms_do_not_imply_full_coverage(self):
        result = knowledge.context(self.root, self.cards, '电子发票的跨境住宿补贴免税限额')
        self.assertTrue(result['items'])
        self.assertIn('免税',result['retrievalRecord']['termCoverage']['missing'])
        self.assertTrue(any('原文核对' in x for x in result['warnings']))
        self.assertIn('匹配词项', knowledge.markdown(result))

    def test_missing_reference_is_not_a_silent_pass(self):
        row = cases.add(self.root, self.cards, '删除的卡片', expect=[HOTEL])
        result = cases.run(self.root, [c for c in self.cards if c.id != HOTEL])
        self.assertTrue(result['skipped'])
        self.assertNotIn(row['query'], json.dumps(result, ensure_ascii=False))

    def test_search_context_replay_and_mcp_agree(self):
        search = self.call('search','发票','--module','travel','--related','--full')
        context = self.call('context','发票','--module','travel','--related')
        self.assertTrue(any(item['related'] for item in context['items']))
        client = mcp.Library(self.root).call('kb_search',{'query':'发票','module':'travel'})
        case=cases.add(self.root,self.cards,'发票',expect=[RECEIPT],top=10,scope={'module':'travel'})
        row=cases.run(self.root,self.cards,case_id=case['id'])['items'][0]
        for data in (search,context,client):
            self.assertEqual(row['live']['matches'],data['retrievalRecord']['matches'])
        self.assertIn('反向引用',knowledge.markdown(context))
        self.assertIn('handbook',knowledge.markdown(context))

    def test_late_excerpt_symbols_and_plans(self):
        c = self.lookup[HOTEL]
        c.body = '普通内容\n'*150 + '玉兰诊断信号\n'
        c.fm['refs']={'codeRefs':[{'ref':'RoomAudit#verify','repo':'hotel','kind':'method'}]}
        result=knowledge.context(self.root,self.cards,'玉兰诊断',max_chars=60)
        self.assertIn('诊断',result['items'][0]['body'])
        self.assertGreater(result['items'][0]['bodyStartLine'],100)
        self.assertEqual(HOTEL, knowledge.context(self.root,self.cards,'RoomAudit#verify')['items'][0]['id'])
        self.assertFalse(knowledge.context(self.root,self.cards,'RoomAudit#other')['items'])
        out=knowledge.context(self.root,self.cards,'移动端',intent='current',status='all')
        self.assertFalse(any(x['type'] in ('requirement','todo') for x in out['items']))

    def test_feedback_from_offline_page_keeps_old_citation_and_deduplicates(self):
        source = knowledge.citation(self.lookup[HOTEL])
        data = {'kind':'knowledge-feedback','version':1,'feedback':{'kind':'error','cardId':HOTEL,
                'note':'说明不清','cause':'scope','query':'同行住宿？','answer':'旧答案','correction':'一份','citation':source}}
        path = self.base/'feedback.json'
        path.write_text(json.dumps(data))
        card=self.lookup[HOTEL]
        Path(card.path).write_text(loader.dump_card(card.fm,card.body+'补充。'))
        imported = self.call('feedback','import',str(path),'--by','demo')
        self.assertTrue(imported['citationChanged'])
        self.assertEqual([source], imported['citedAtFeedback'])
        self.assertTrue(self.call('feedback','import',str(path))['duplicate'])
        case=cases.add(self.root,self.cards,expect=[HOTEL],fid=imported['id'])
        self.assertEqual('一份',case['expectedAnswer'])
        self.assertEqual('同行住宿？',case['query'])
        self.assertEqual(2,len(feedback.items(self.root)))

    def test_project_and_hidden_card_isolation(self):
        trace = knowledge.context(self.root,self.cards,'同行住宿',project='p')['retrievalRecord']
        entry = feedback.add(self.root,'error','project-specific',[HOTEL],trace=trace,project='p')
        self.assertFalse(any(f['id']==entry['id'] for f in feedback.visible_items(self.root,self.cards)))
        self.assertEqual(1,len(feedback.visible_items(self.root,self.cards,'p')))
        self.assertFalse(feedback.visible_items(self.root,[c for c in self.cards if c.id!=HOTEL],'p'))
        self.assertTrue(any(i.get('feedbackId')==entry['id'] for i in sources.scan(self.root,self.cards,{},'p')['items']))
        self.lookup[HOTEL].fm['acl']='restricted'
        public = knowledge.context(self.root,self.cards,'电子发票',related=True)
        self.assertNotIn(HOTEL,json.dumps(public))
        with self.assertRaises(ValueError):
            feedback.add(self.root,'error','other-project',trace=trace,project='q')

    def test_review_and_wiki_only_show_visible_context(self):
        _,_,data=review.build(self.root,'revisions')
        self.assertEqual('数电票',data['items'][0]['replay'][0]['query'])
        cited=data['items'][0]['sourceSections']
        self.assertTrue(any('数电票' in s.get('text', '') for s in cited))
        self.assertFalse(any('多人同住' in s.get('text', '') for s in cited))
        self.assertTrue(materials.review_sources(self.root,self.lookup[RECEIPT])[0]['changed'])
        result=wiki.build(self.root,self.cards)
        text=Path(result['index']).read_text()
        self.assertIn('反向引用',text)
        self.assertNotIn('交通改签',text)
        self.assertTrue(Path(result['log']).exists())

    def test_read_only_team_gateway_and_refresh(self):
        app = gateway.create_app(self.root)
        def request(name, data=None, method='POST'):
            body=json.dumps(data or {}).encode()
            result=[]
            raw=app({'PATH_INFO':'/tools'+name, 'REQUEST_METHOD':method,
                     'wsgi.input':io.BytesIO(body),'CONTENT_LENGTH':str(len(body))},
                    lambda status,headers:result.append(status))
            return int(result[0][:3]),json.loads(raw[0])
        self.assertEqual(5,len(request('',method='GET')[1]['tools']))
        self.assertEqual(404,request('/update')[0])
        self.assertEqual(400,request('/kb_read',dict(cardId=demo.PREFIX+'ticket'))[0])
        self.assertEqual(400,request('/kb_search',dict(query='发票',root='/other'))[0])
        self.assertEqual(200,request('/kb_source',dict(cardId=RECEIPT,index=0))[0])
        live=self.lookup[RECEIPT]
        Path(live.path).write_text(loader.dump_card(live.fm,'新修正。'),encoding='utf-8')
        self.assertEqual('新修正。',request('/kb_read',dict(cardId=RECEIPT))[1]['body'].strip())
        self.assertEqual(4,request('/kb_catalog')[1]['cards'])

    def test_mcp_handles_lifecycle_and_non_tool_messages(self):
        session=mcp.Session(mcp.Library(self.root))
        send=lambda method, **params: session.dispatch(dict(jsonrpc='2.0',id=4,method=method,params=params))
        self.assertIn('error',send('tools/list'))
        self.assertIn('result',send('initialize',protocolVersion='2025-11-25'))
        self.assertIsNone(session.dispatch({'jsonrpc':'2.0','method':'notifications/initialized'}))
        self.assertEqual(5,len(send('tools/list')['result']['tools']))
        self.assertTrue(send('tools/call',name='kb_search',arguments={})['result']['isError'])
        self.assertIn('error',send('tools/call',name='nonexistent'))
        self.assertIn('error',session.dispatch([]))


if __name__=='__main__':
    unittest.main(verbosity=2)
