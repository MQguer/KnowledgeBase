#!/usr/bin/env python3
"""PRD workflows in disposable synthetic knowledge roots."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).parent))
from fixtures import populate_fixture
from kbcli import loader,review
ROOT=Path(__file__).resolve().parents[2]
LEAF='kb/engineering/workflow/commit-actions'

class PrdTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='kb-prd-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(populate_fixture(Path(self.tmp.name)/'kb'))
        self.file=Path(self.tmp.name)/'prd.md'
        self.file.write_text('# PRD\n\n## 文案\n您可以提交。\n\n## 提交流程\n按权限提交，失败时展示原因。\n')

    def cmd(self,*args,ok=0):
        r=subprocess.run([sys.executable,str(ROOT/'skills/knowledge-base/scripts/kb.py'),'--root',str(self.root),*args],capture_output=True,text=True)
        self.assertEqual(ok,r.returncode,r.stdout+r.stderr)
        if ok and not r.stdout.strip(): return {"error":r.stderr}
        if args[0]=="bundle":return {"output":r.stdout}
        return json.loads(r.stdout)

    def ingest(self):return self.cmd('prd','ingest','demo','--file',str(self.file),'--card-prefix','kb/engineering/workflow','--owner','tester')
    def show(self):return self.cmd('prd','show','demo')
    def sid(self,title):return next(x['id'] for x in self.show()['sections'] if x['title']==title)
    def plan(self,name,data):
        p=Path(self.tmp.name)/(name+'.json');p.write_text(json.dumps(data,ensure_ascii=False));return str(p)
    def mapping(self):
        d=self.show();items=[{'section':s['id'],'disposition':'planned','note':'Existing implementation gap; do not create current facts'} for s in d['sections'] if not s['blocked']]
        p=self.plan('map',{'version':d['version'],'items':items})
        return self.cmd('prd','map','demo','--file',p)
    def split(self,rows):
        p=self.plan('split',{'version':self.show()['version'],'requirements':rows})
        return self.cmd('prd','split','demo','--file',p,'--apply')
    def req(self,slug,**extra):return dict(dict(id='kb/engineering/workflow/'+slug,title=slug,goal='Deliver submission',acceptance=['Submit accepted by fixture'],sections=[self.sid('提交流程')]),**extra)
    def card(self,cid):return next(c for c in loader.load_cards(str(self.root))[0] if c.id==cid)
    def approval(self,ids):
        _,base,_=review.build(str(self.root),'all')
        p=json.loads(Path(base,'review.template.json').read_text());p['reviewers']=[{'erp':'tester'}];p['items']=[i for i in p['items'] if i['cardId'] in ids]
        for i in p['items']:i.update(action='approve',checks=dict.fromkeys(i['checks'],True))
        return self.plan('review',p)

    def develop(self,cid):
        _,base,_=review.build(str(self.root),'all',purpose='requirements-pre')
        p=json.loads(Path(base,'review.template.json').read_text());p['reviewers']=[{'erp':'tester'}]
        p['items']=[i for i in p['items'] if i['cardId']==cid]
        for i in p['items']:i.update(action='approve',checks=dict.fromkeys(i['checks'],True))
        self.cmd('review','apply',self.plan('pre-review',p))

    def test_partial_requirement_edit_preserves_members_and_assignee(self):
        self.ingest(); self.mapping()
        parent = self.req('parent', assignee='alice', involves=[LEAF])
        child = self.req('child', parent=parent['id'])
        self.split([parent, child])
        before = self.card(parent['id'])
        self.split([{'id': before.id, 'action': 'update', 'baseHash': before.content_hash,
                     'goal': 'Revised submission goal'}])
        after = self.card(before.id)
        self.assertEqual(before.relations, after.relations)
        self.assertEqual('alice', after.fm['assignee'])
        self.assertIn('Submit accepted by fixture', after.body)
        self.split([{'id': before.id, 'action':'update', 'baseHash':after.content_hash,
                     'assignee':None, 'involves':[]}])
        cleared = self.card(before.id)
        self.assertFalse(cleared.fm.get('assignee'))
        self.assertEqual([{'type':'contains','targetId':child['id']}], cleared.relations)

    def test_backup_can_resume_exported_review(self):
        result = self.approval([LEAF])
        dry = self.cmd('review','apply',result,'--dry-run')
        backup = Path(self.tmp.name)/'backup.zip'
        export = self.root/'generated/review/exports/review-result.json'
        export.parent.mkdir(exist_ok=True)
        export.write_bytes(Path(result).read_bytes())
        self.cmd('bundle','--out',str(backup))
        self.root = Path(self.tmp.name)/'restored'
        with zipfile.ZipFile(backup) as archive:
            archive.extractall(self.root)
        self.assertEqual(dry, self.cmd('review','apply',result,'--dry-run'))
        self.cmd('review','apply',str(self.root/'generated/review/exports/review-result.json'))

    def test_renamed_feedback_remains_actionable(self):
        from kbcli import ops
        fid = self.cmd('feedback','add','--kind','error','--note','Check behavior','--card',LEAF)['id']
        new = LEAF+'-renamed'
        ops.rename(str(self.root),LEAF,new)
        self.assertEqual([new], self.cmd('feedback','list','--open')['items'][0]['cards'])
        self.cmd('feedback','resolve',fid,'--note','Verified')
        self.assertFalse(self.cmd('feedback','list','--open')['items'])

    def test_sentence_search_matches_context(self):
        card = self.card(LEAF)
        card.fm['title'] = '融合提交的二次确认'
        Path(card.path).write_text(loader.dump_card(card.fm,card.body))
        query = '什么情况下融合提交需要二次确认？'
        for cmd in ('search','context'):
            self.assertEqual(LEAF,self.cmd(cmd,query,'--status','all')['items'][0]['id'])
            result = self.cmd(cmd,query)
            self.assertFalse(result['items'])
            self.assertIn('草稿',result['retrievalRecord']['draftHint'])

    def test_historical_mapping_is_version_specific(self):
        from kbcli import prd
        self.ingest(); first = self.mapping()
        self.file.write_text(self.file.read_text()+'\n## 新增\n新目标。\n')
        self.ingest(); self.mapping()
        self.assertEqual(first,prd.show(self.root,'demo',first['version'])['mapping'])

    def test_split_from_partial_first_mapping(self):
        self.ingest()
        row = self.req('first')
        plan = {'partial':True,'version':self.show()['version'],
                'items':[{'section':row['sections'][0],'disposition':'planned','note':'First increment'}]}
        self.cmd('prd','map','demo','--file',self.plan('partial',plan))
        self.split([row])
        other = self.req('later',sections=[self.sid('文案')])
        self.cmd('prd','split','demo','--file',self.plan('other',{'version':plan['version'],'requirements':[other]}),ok=1)

    def test_identical_ingest_reuses_version_and_change_is_section_scoped(self):
        a=self.ingest();b=self.ingest();self.assertEqual(a['version'],b['version']);self.assertTrue(b['reused'])
        sid=self.sid('文案');self.file.write_text(self.file.read_text().replace('您可以提交。','您可以提交，也可以取消。'))
        c=self.ingest();self.assertNotEqual(a['version'],c['version'])
        self.assertIn(sid,c['changes']['modified']);self.assertNotIn(self.sid('提交流程'),c['changes']['modified'])
        self.assertTrue((self.root/c['sourcePath']).is_file())

    def test_fixed_correction_persists_and_reports_each_version(self):
        self.ingest();s=self.sid('文案')
        rule=self.cmd('prd','correction','add','demo','--section',s,'--old','您','--new','你','--reason','User requested wording','--by','tester')
        a=self.cmd('prd','refresh','demo');self.assertEqual('applied',a['corrections'][0]['status'])
        self.assertIn('你可以提交',self.show()['cleaned'])
        self.file.write_text(self.file.read_text()+'\n## 验收\n检查结果。\n');b=self.ingest()
        self.assertEqual('applied',b['corrections'][0]['status'])
        self.cmd('prd','correction','disable','demo',rule['id'],'--reason','User withdrew correction','--by','tester')
        self.cmd('prd','refresh','demo');self.assertIn('您可以提交',self.show()['cleaned'])

    def test_unmatched_correction_is_retained_and_reported(self):
        self.ingest();self.cmd('prd','correction','add','demo','--section',self.sid('文案'),'--old','不存在','--new','替换','--reason','User rule','--by','tester')
        out=self.cmd('prd','refresh','demo');self.assertEqual('not-matched',out['corrections'][0]['status'])
        self.assertTrue(self.cmd('prd','correction','list','demo')['items'][0]['enabled'])

    def test_todo_blocks_only_affected_sections_and_user_answer_releases_them(self):
        self.ingest();sid=self.sid('文案')
        todo=self.cmd('prd','todo','add','demo','--section',sid,'--question','Which text should be displayed?','--key','wording')
        same=self.cmd('prd','todo','add','demo','--section',sid,'--question','Which text should be displayed?','--key','wording')
        self.assertEqual(todo['cardId'],same['cardId'])
        self.assertTrue(next(s for s in self.show()['sections'] if s['id']==sid)['blocked'])
        result=self.cmd('prd','compare','demo');self.assertNotIn(sid,[x['section'] for x in result['items']])
        self.cmd('prd','todo','resolve',todo['cardId'],'--answer','Use concise wording','--by','tester')
        self.assertFalse(next(s for s in self.show()['sections'] if s['id']==sid)['blocked'])
        self.assertEqual('resolved',self.card(todo['cardId']).fm['todoStatus'])
        _,_,d=review.build(str(self.root),'all');self.assertNotIn(todo['cardId'],[i['cardId'] for i in d['items']])

    def test_changed_clause_reopens_clarification_without_losing_answer(self):
        self.ingest();todo=self.cmd('prd','todo','add','demo','--section',self.sid('文案'),'--question','Confirm wording','--key','wording')
        self.cmd('prd','todo','resolve',todo['cardId'],'--answer','Use original wording','--by','tester')
        self.file.write_text(self.file.read_text().replace('您可以提交','您必须审批后提交'));self.ingest()
        self.assertEqual('open',self.card(todo['cardId']).fm['todoStatus'])
        self.assertTrue(self.card(todo['cardId']).fm['answerHistory'])

    def test_failed_ingest_preserves_version_todos_and_history(self):
        from kbcli import prd
        self.ingest();todo=self.cmd('prd','todo','add','demo','--section',self.sid('文案'),'--question','Confirm wording','--key','wording')
        self.cmd('prd','todo','resolve',todo['cardId'],'--answer','Use original wording','--by','tester')
        def snapshot():
            return {str(p.relative_to(self.root)):p.read_bytes() for pattern in ('documents/**/*','packs/*/cards/**/*.md','events/**/*') for p in self.root.glob(pattern) if p.is_file()}
        before=snapshot();self.file.write_text(self.file.read_text().replace('您可以提交','您必须审批后提交'))
        with self.assertRaises((OSError,ValueError)):
            prd.ingest(self.root,'demo',file=self.file,original=Path(self.tmp.name)/'missing.pdf')
        self.assertEqual(before,snapshot())
        write=prd.write
        def fail_manifest(path,data):
            if Path(path).name=='manifest.json':raise OSError('Cannot write snapshot')
            return write(path,data)
        with mock.patch.object(prd,'write',side_effect=fail_manifest):
            with self.assertRaises(OSError):prd.ingest(self.root,'demo',file=self.file)
        self.assertEqual(before,snapshot())
        self.ingest();self.assertEqual('open',self.card(todo['cardId']).fm['todoStatus'])

    def test_mapping_does_not_split_requirements_and_stale_mapping_cannot_be_used(self):
        self.ingest();self.mapping();self.assertFalse([c for c in loader.load_cards(str(self.root))[0] if c.type=='requirement'])
        self.file.write_text(self.file.read_text().replace('展示原因','展示具体原因'));self.ingest()
        p=self.plan('split',{'version':self.show()['version'],'requirements':[self.req('delivery')]})
        self.cmd('prd','split','demo','--file',p,'--apply',ok=1)

    def test_split_is_idempotent_and_requires_independent_acceptance(self):
        self.ingest();self.mapping();row=self.req('delivery',assignee='developer-a')
        a=self.split([row]);b=self.split([row]);self.assertEqual(a['cards'],b['cards'])
        c=self.card(row['id']);self.assertEqual('open',c.fm['workStatus']);self.assertEqual('developer-a',c.fm['assignee'])
        self.assertEqual(self.show()['version'],c.fm['prdRef']['version'])

    def test_four_level_requirement_tree_is_rejected(self):
        self.ingest();self.mapping();rows=[];last=None
        for slug in ['big','middle','small','too-small']:
            r=self.req(slug)
            if last:r['parent']=last
            rows.append(r);last=r['id']
        p=self.plan('deep',{'version':self.show()['version'],'requirements':rows})
        self.cmd('prd','split','demo','--file',p,'--apply',ok=1)

    def test_requirement_needs_knowledge_closeout_plan_before_approval(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r]);self.develop(r['id']);p=self.approval([r['id']])
        result=self.cmd('review','apply',p,ok=1);self.assertEqual(1,result['invalid'])
        self.assertEqual('open',self.card(r['id']).fm['workStatus'])

    def test_no_change_plan_allows_completion_without_inventing_cards(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r]);self.develop(r['id'])
        plan=self.plan('close',{'deliveryEvidence':'Fixture acceptance checked','noChangeReason':'Existing knowledge already covers implementation','changes':[]})
        self.cmd('prd','reconcile',r['id'],'--file',plan,'--apply');self.cmd('prd','integrate',r['id'],'--by','tester')
        self.cmd('review','apply',self.approval([r['id']]))
        self.assertEqual('closed',self.card(r['id']).fm['workStatus'])
        from kbcli import delivery
        self.assertEqual([],delivery.closure_blockers(str(self.root),self.card(r['id'])))

    def test_pending_knowledge_changes_block_integration(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r]);self.develop(r['id'])
        payload={'id':'kb/engineering/workflow/new-rule','type':'decision','title':'Actual delivered behavior','summary':'Verified fixture result','owner':'tester','refs':{'codeRefs':[]},'evidence':{'items':[{'kind':'doc','ref':'materials/delivery.md','status':'valid'}]},'body':'## 背景\nVerified delivery.\n## 备选方案\nReuse.\n## 取舍\nSimple.\n## 后续影响\nMaintain.\n'}
        plan=self.plan('close',{'deliveryEvidence':'Fixture checked','changes':[{'action':'create','outputs':[payload]}]})
        self.cmd('prd','reconcile',r['id'],'--file',plan,'--apply')
        self.cmd('prd','integrate',r['id'],'--by','tester',ok=1)
        self.cmd('review','apply',self.approval([payload['id']]))
        self.cmd('prd','integrate',r['id'],'--by','tester')
        self.cmd('review','apply',self.approval([r['id']]))
        self.assertEqual('closed',self.card(r['id']).fm['workStatus'])
        from kbcli import delivery
        self.assertEqual([],delivery.closure_blockers(str(self.root),self.card(r['id'])))

    def test_documents_corrections_and_todos_are_in_backup(self):
        self.ingest();todo=self.cmd('prd','todo','add','demo','--section',self.sid('文案'),'--question','Confirm text')
        archive=Path(self.tmp.name)/'backup.zip';self.cmd('bundle','--out',str(archive))
        import zipfile
        with zipfile.ZipFile(archive) as z:
            self.assertTrue(any(x.startswith('documents/demo/versions/') and x.endswith('source.md') for x in z.namelist()))
            self.assertTrue(any(x.endswith(todo['cardId'].split('/')[-1]+'.md') for x in z.namelist()))


    def test_blocked_section_cannot_be_split_but_other_sections_can(self):
        self.ingest();self.cmd('prd','todo','add','demo','--section',self.sid('文案'),'--question','Confirm text');self.mapping()
        bad=self.req('blocked',sections=[self.sid('文案')]);p=self.plan('bad',{'version':self.show()['version'],'requirements':[bad]})
        self.cmd('prd','split','demo','--file',p,'--apply',ok=1)
        self.split([self.req('good')]);self.assertEqual('requirement',self.card(self.req('good')['id']).type)

    def test_answer_and_correction_changes_invalidate_existing_requirement_intent(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r])
        self.cmd('prd','correction','add','demo','--section',self.sid('提交流程'),'--old','按权限','--new','按角色权限','--reason','User clarification','--by','tester')
        self.cmd('prd','refresh','demo')
        p=self.plan('close',{'deliveryEvidence':'Checked','noChangeReason':'None','changes':[]})
        self.cmd('prd','reconcile',r['id'],'--file',p,'--apply',ok=1)

    def test_invalid_batch_never_creates_first_requirement(self):
        self.ingest();self.mapping();a=self.req('valid');b=self.req('invalid',acceptance=[])
        p=self.plan('bad',{'version':self.show()['version'],'requirements':[a,b]})
        self.cmd('prd','split','demo','--file',p,'--apply',ok=1)
        self.assertNotIn(a['id'],[c.id for c in loader.load_cards(str(self.root))[0]])

    def test_explicit_update_and_cancel_preserve_history(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r]);c=self.card(r['id'])
        changed=dict(r,action='update',baseHash=c.content_hash,goal='Explicit new goal')
        self.split([changed]);c=self.card(r['id']);self.assertIn('Explicit new goal',c.body)
        self.split([dict(changed,action='cancel',baseHash=c.content_hash,reason='User cancelled')])
        self.assertEqual('archived',self.card(r['id']).status);self.assertEqual('open',self.card(r['id']).fm['workStatus'])

    def test_unrelated_change_keeps_answer_resolved(self):
        self.ingest();todo=self.cmd('prd','todo','add','demo','--section',self.sid('文案'),'--question','Confirm')
        self.cmd('prd','todo','resolve',todo['cardId'],'--answer','Use this wording','--by','tester')
        self.file.write_text(self.file.read_text().replace('展示原因','展示详细原因'));self.ingest()
        self.assertEqual('resolved',self.card(todo['cardId']).fm['todoStatus'])

    def test_dependency_cycle_is_rejected_before_write(self):
        self.ingest();self.mapping();a=self.req('a',dependsOn=['kb/engineering/workflow/b']);b=self.req('b',dependsOn=[a['id']])
        p=self.plan('cycle',{'version':self.show()['version'],'requirements':[a,b]});self.cmd('prd','split','demo','--file',p,'--apply',ok=1)
        self.assertNotIn(a['id'],[c.id for c in loader.load_cards(str(self.root))[0]])

    def test_mapping_implemented_claim_requires_evidence(self):
        self.ingest();d=self.show();p=self.plan('badmap',{'version':d['version'],'items':[{'section':s['id'],'disposition':'reuse','cards':[LEAF],'note':'From PRD only'} for s in d['sections']]})
        self.cmd('prd','map','demo','--file',p,ok=1)

    def test_reconcile_retry_is_idempotent(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r]);self.develop(r['id'])
        p=self.plan('close',{'deliveryEvidence':'Checked','noChangeReason':'Already documented','changes':[]})
        self.cmd('prd','reconcile',r['id'],'--file',p,'--apply')
        self.assertTrue(self.cmd('prd','reconcile',r['id'],'--file',p,'--apply')['reused'])

    def test_viewer_includes_history_corrections_and_todo(self):
        self.ingest();todo=self.cmd('prd','todo','add','demo','--section',self.sid('文案'),'--question','Confirm')
        import importlib.util
        spec=importlib.util.spec_from_file_location('prd_viewer',ROOT/'tools/card-viewer/build.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        html,data=module.build(str(self.root),str(self.root/'generated/viewer'))
        self.assertEqual('demo',data['documents'][0]['document']);self.assertEqual(1,len(data['documents'][0]['history']))
        self.assertEqual(todo['cardId'],data['documents'][0]['todos'][0]['cardId'])
        self.assertIn('需求文档工作台',Path(html).read_text())
        result=subprocess.run(['node',str(ROOT/'tools/kb/prd-ui-test.js'),html],capture_output=True,text=True)
        self.assertEqual(0,result.returncode,result.stdout+result.stderr)

    def test_markdown_assets_are_portable_without_outside_reads(self):
        (self.file.parent/'image.svg').write_text('<svg/>');self.file.write_text(self.file.read_text()+'\n![图](image.svg)\n[外部](../secret.txt)')
        result=self.ingest();self.assertTrue(result['assets']);self.assertTrue(result['warnings'])
        self.assertTrue((self.root/Path(result['sourcePath']).parent/result['assets'][0]).exists())
        self.assertTrue(self.cmd('prd','refresh','demo')['reused'])

    def test_existing_card_hashes_are_unchanged_by_read_only_analysis(self):
        before={c.id:loader.source_hash(c.path) for c in loader.load_cards(str(self.root))[0]}
        self.ingest();self.cmd('prd','compare','demo');after={c.id:loader.source_hash(c.path) for c in loader.load_cards(str(self.root))[0]}
        self.assertEqual(before,after)


    def fact(self,slug):
        return {'id':'kb/engineering/workflow/'+slug,'type':'decision','title':'Verified '+slug,'summary':'Verified actual delivery','owner':'tester','refs':{'codeRefs':[]},'evidence':{'items':[{'kind':'doc','ref':'materials/accepted.md','status':'valid'}]},'body':'## 背景\nVerified.\n## 备选方案\nReuse.\n## 取舍\nSimple.\n## 后续影响\nMaintain.\n'}

    def test_merge_keeps_originals_until_replacements_approved(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r]);self.develop(r['id']);sources=[LEAF,'kb/platform/logging/structured-logs'];out=self.fact('merged-fact')
        p=self.plan('merge',{'deliveryEvidence':'Actual implementation checked','changes':[{'action':'merge','sources':sources,'outputs':[out]}]})
        self.cmd('prd','reconcile',r['id'],'--file',p,'--apply');self.assertNotEqual('archived',self.card(LEAF).status)
        self.cmd('prd','integrate',r['id'],'--by','tester',ok=1)
        self.cmd('review','apply',self.approval([out['id']]))
        self.cmd('prd','integrate',r['id'],'--by','tester')
        for cid in sources:self.assertEqual('archived',self.card(cid).status);self.assertEqual(out['id'],self.card(cid).fm['mergedInto'])

    def test_split_requires_all_approved_outputs_and_keeps_old_history(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r]);self.develop(r['id']);outs=[self.fact('first-part'),self.fact('second-part')]
        p=self.plan('splitfacts',{'deliveryEvidence':'Actual implementation checked','changes':[{'action':'split','sources':[LEAF],'outputs':outs}]})
        self.cmd('prd','reconcile',r['id'],'--file',p,'--apply')
        self.cmd('review','apply',self.approval([outs[0]['id']]))
        self.cmd('prd','integrate',r['id'],'--by','tester',ok=1);self.assertEqual('draft',self.card(LEAF).status)
        self.cmd('review','apply',self.approval([outs[1]['id']]))
        self.cmd('prd','integrate',r['id'],'--by','tester');self.assertEqual([o['id'] for o in outs],self.card(LEAF).fm['splitInto'])
        self.assertTrue(list((self.root/'delivery/history').rglob('*.md')))

    def test_revise_live_fact_keeps_old_version_until_review(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r]);self.develop(r['id']);live='kb/platform/logging/structured-logs';old=self.card(live)
        p=self.fact('unused');p.update(id=live,type='rule',title=old.fm['title'],refs=old.fm['refs'],body='## 结论\nUpdated actual rule.\n## 依据\nVerified code.\n## 反例\nInvalid request.\n## 怎么校验\nInspect source.\n')
        plan=self.plan('revise',{'deliveryEvidence':'Actual rule checked','changes':[{'action':'revise','outputs':[p]}]})
        self.cmd('prd','reconcile',r['id'],'--file',plan,'--apply');self.assertEqual(old.body,self.card(live).body)
        self.cmd('prd','integrate',r['id'],'--by','tester',ok=1)
        _,base,_=review.build(str(self.root),'revisions');data=json.loads(Path(base,'review.template.json').read_text());data['reviewers']=[{'erp':'tester'}]
        for row in data['items']:row.update(action='approve',checks=dict.fromkeys(row['checks'],True))
        self.cmd('review','apply',self.plan('revision-review',data));self.cmd('prd','integrate',r['id'],'--by','tester')
        self.assertIn('Updated actual rule',self.card(live).body)

    def test_organize_keeps_source_and_summaries_and_invalidates_on_change(self):
        result=self.ingest();source=(self.root/result['sourcePath']).read_text()
        plan=self.plan('organize',{'version':result['version'],'blocks':{'4':[{'sections':[self.sid('提交流程')],'text':'按权限提交；失败时说明原因。'}]}})
        organized=self.cmd('prd','organize','demo','--file',plan);self.assertIn('按权限提交；失败时说明原因。',self.show()['cleaned'])
        self.assertEqual(source,(self.root/organized['sourcePath']).read_text())
        self.assertTrue(self.cmd('prd','refresh','demo')['reused'])
        self.file.write_text(self.file.read_text().replace('展示原因','展示原因和修复建议'));out=self.ingest()
        self.assertTrue(any('语义整理待重新核对' in w for w in out['warnings']))


    def test_private_prd_context_is_omitted_from_default_viewer(self):
        self.ingest();todo=self.cmd('prd','todo','add','demo','--section',self.sid('文案'),'--question','Private question')
        c=self.card(todo['cardId']);c.fm['acl']='restricted';Path(c.path).write_text(loader.dump_card(c.fm,c.body))
        import importlib.util
        spec=importlib.util.spec_from_file_location('private_prd_viewer',ROOT/'tools/card-viewer/build.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        html,data=module.build(str(self.root),str(self.root/'generated/private-view'))
        self.assertEqual([],data['documents']);self.assertNotIn('Private question',Path(html).read_text())


    def test_conflicting_correction_requires_explicit_user_resolution(self):
        self.ingest();sid=self.sid('文案')
        self.cmd('prd','correction','add','demo','--section',sid,'--old','您','--new','你','--reason','User choice','--by','tester')
        self.cmd('prd','correction','add','demo','--section',sid,'--old','您','--new','用户','--reason','Conflicting choice','--by','tester',ok=1)
        self.assertEqual(1,len(self.cmd('prd','correction','list','demo')['items']))

if __name__=='__main__':unittest.main(verbosity=2)
