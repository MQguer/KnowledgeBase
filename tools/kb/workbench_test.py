#!/usr/bin/env python3
"""Offline UI and exported human decisions against disposable knowledge."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest
import prd_test
from kbcli import loader,review
ROOT=Path(__file__).resolve().parents[2]

class WorkbenchTests(unittest.TestCase):
    setUp=prd_test.PrdTests.setUp
    cmd=prd_test.PrdTests.cmd
    ingest=prd_test.PrdTests.ingest
    show=prd_test.PrdTests.show
    sid=prd_test.PrdTests.sid
    plan=prd_test.PrdTests.plan
    mapping=prd_test.PrdTests.mapping
    split=prd_test.PrdTests.split
    req=prd_test.PrdTests.req
    card=prd_test.PrdTests.card

    def build(self):
        spec=importlib.util.spec_from_file_location('workbench_viewer',ROOT/'tools/card-viewer/build.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
        return m.build(str(self.root),str(self.root/'generated/viewer'))

    def todo(self,key='wording'):
        return self.cmd('prd','todo','add','demo','--section',self.sid('文案'),'--question','Which wording? '+key,'--key',key)['cardId']

    def exported(self,cid):
        from kbcli import todo_review
        return {'kind':'todo-decisions','schemaVersion':'1.0.0','actor':'tester','items':[dict(todo_review.baseline(str(self.root),self.card(cid)),action='resolve',answer='Use concise wording')]}

    def test_view_integrates_real_review_sessions_without_reviewing_todos(self):
        self.ingest();self.mapping();r=self.req('delivery');self.split([r]);todo=self.todo()
        _,data=self.build();sessions=data['reviewSessions']
        self.assertTrue(sessions)
        knowledge=next(s for s in sessions if s['key']=='draft')['data']['items']
        requirements=next(s for s in sessions if s['key']=='requirements-pre')['data']['items']
        self.assertNotIn(todo,[i['cardId'] for s in sessions for i in s['data']['items']])
        self.assertNotIn(r['id'],[i['cardId'] for i in knowledge]);self.assertIn(r['id'],[i['cardId'] for i in requirements])
        for s in sessions:self.assertTrue((Path(s['directory'])/'manifest.json').exists())

    def test_navigation_in_browse_and_both_requirement_review_stages(self):
        ids={}
        for stage in ('proposal','development'):
            names=[stage+'-parent',stage+'-child',stage+'-leaf']
            ids[stage]=['kb/engineering/workflow/'+name for name in names]
            for i,cid in enumerate(ids[stage]):
                fm=loader.with_defaults(dict(id=cid,type='requirement',title='navigation '+('leaf' if i==2 else names[i]),
                    owner='tester',summary='Synthetic navigation coverage.',requirementStage=stage,workStatus='open',
                    status='draft' if stage=='proposal' else 'active',refs={'codeRefs':[]},
                    evidence={'items':[{'kind':'doc','ref':'fixture','status':'valid'}]},
                    relations=[{'type':'contains','targetId':ids[stage][i+1]}] if i<2 else []))
                Path(self.root,'packs/demo/cards/engineering/workflow',names[i]+'.md').write_text(loader.dump_card(fm,'## 需求说明\nSynthetic navigation.\n## 验收与完成总结\nPending.\n'))
        page,data=self.build()
        def check(path,stage):
            result=subprocess.run(['node',str(ROOT/'tools/kb/navigation-ui-test.js'),str(path),*ids[stage]],capture_output=True,text=True)
            self.assertEqual(0,result.returncode,result.stdout+result.stderr)
        check(page,'proposal')
        for key,stage in [('requirements-pre','proposal'),('requirements','development')]:
            session=next(s for s in data['reviewSessions'] if s['key']==key)
            check(Path(session['directory'])/'index.html',stage)
            # Workbench embeds the same template with each stage's actual session data.
            embedded=Path(self.tmp.name)/(key+'-embedded.html')
            payload=dict(session['data'],embedded=True)
            embedded.write_text(data['reviewTemplate'].replace('__DATA__',json.dumps(payload,ensure_ascii=False).replace('<','\\u003c')))
            check(embedded,stage)

    def test_exported_todo_is_previewed_then_applied(self):
        self.ingest();cid=self.todo();p=self.plan('answers',self.exported(cid))
        preview=self.cmd('prd','todo','apply',p,'--dry-run');self.assertEqual(1,preview['ready']);self.assertEqual('open',self.card(cid).fm['todoStatus'])
        out=self.cmd('prd','todo','apply',p);self.assertEqual(1,out['applied']);self.assertEqual('resolved',self.card(cid).fm['todoStatus'])
        self.cmd('prd','todo','apply',p,ok=1)

    def test_handover_lists_export_until_applied(self):
        self.ingest()
        cid=self.todo()
        path=self.root/'generated/todo/exports/answer.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(self.exported(cid)))
        self.assertEqual([{'path':'generated/todo/exports/answer.json','cards':[cid]}],self.build()[1]['pendingExports'])
        self.cmd('prd','todo','apply',str(path))
        self.assertFalse(self.build()[1]['pendingExports'])

    def test_changed_clause_rejects_exported_todo_decision(self):
        self.ingest();cid=self.todo();p=self.plan('answers',self.exported(cid))
        self.file.write_text(self.file.read_text().replace('您可以提交','你需要审批后提交'));self.ingest()
        self.cmd('prd','todo','apply',p,ok=1);self.assertEqual('open',self.card(cid).fm['todoStatus'])

    def test_unrelated_document_change_does_not_discard_user_answer(self):
        self.ingest();cid=self.todo();p=self.plan('answers',self.exported(cid))
        self.file.write_text(self.file.read_text().replace('展示原因','展示具体原因'));self.ingest()
        self.cmd('prd','todo','apply',p);self.assertEqual('resolved',self.card(cid).fm['todoStatus'])

    def test_invalid_batch_does_not_apply_other_answers(self):
        self.ingest();a=self.todo('first');b=self.todo('second');data=self.exported(a);bad=self.exported(b)['items'][0];bad['answer']='';data['items'].append(bad)
        self.cmd('prd','todo','apply',self.plan('bad',data),ok=1)
        self.assertEqual('open',self.card(a).fm['todoStatus'])

    def test_export_requires_named_actor_and_known_decision(self):
        self.ingest();cid=self.todo();data=self.exported(cid);data['actor']=''
        self.cmd('prd','todo','apply',self.plan('bad',data),ok=1)
        data['actor']='tester';data['items'][0]['action']='approve'
        self.cmd('prd','todo','apply',self.plan('bad2',data),ok=1)

    def test_actual_workbench_script_handles_scenes_and_explicit_answers(self):
        self.ingest();cid=self.todo()
        fact=self.card('kb/engineering/workflow/commit-actions');Path(fact.path).write_text(loader.dump_card(fact.fm,fact.body+'\nLiteral $& and <script>example</script>.\n'))
        html,_=self.build()
        r=subprocess.run(['node',str(ROOT/'tools/kb/workbench-ui-test.js'),html,cid],capture_output=True,text=True)
        self.assertEqual(0,r.returncode,r.stdout+r.stderr)


    def test_cancel_is_recorded_without_approving_knowledge(self):
        self.ingest();cid=self.todo();data=self.exported(cid);data['items'][0].update(action='cancel',answer='User excluded this question from scope')
        self.cmd('prd','todo','apply',self.plan('cancel',data))
        self.assertEqual('cancelled',self.card(cid).fm['todoStatus']);self.assertEqual('draft',self.card(cid).status)

    def test_build_only_changes_caches_and_preserves_cards_and_events(self):
        self.ingest();self.todo()
        def files():return {str(p.relative_to(self.root)):p.read_bytes() for pattern in ('packs/*/cards/**/*.md','events/**/*.jsonl') for p in self.root.glob(pattern)}
        before=files();self.build();self.assertEqual(before,files())

if __name__=='__main__':unittest.main(verbosity=2)
