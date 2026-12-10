#!/usr/bin/env python3
"""Sustainable knowledge workflows; isolated synthetic sources and reviews only."""
import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).parent))
from fixtures import populate_fixture
from kbcli import loader, review
ROOT=Path(__file__).resolve().parents[2]
ACTIVE='kb/platform/logging/structured-logs'
LEAF='kb/engineering/workflow/commit-actions'

class SustainabilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='kb-sustainable-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(populate_fixture(Path(self.tmp.name)/'knowledge'))
        self.repo=Path(self.tmp.name)/'sample-service';(self.repo/'src').mkdir(parents=True)
        (self.repo/'src/Logger.java').write_text('public class Logger { public void record() {} }\n')
        (self.repo/'pom.xml').write_text('<project/>')

    def cmd(self,*args,ok=0):
        r=subprocess.run([sys.executable,str(ROOT/'skills/knowledge-base/scripts/kb.py'),'--root',str(self.root),*args],capture_output=True,text=True)
        self.assertEqual(ok,r.returncode,r.stdout+r.stderr)
        return r.stdout

    def cards(self):return {c.id:c for c in loader.load_cards(str(self.root))[0]}

    def approve(self,scope='revisions',action='approve'):
        _,base,_=review.build(str(self.root),scope)
        p=json.loads(Path(base,'review.template.json').read_text());p['reviewers']=[{'erp':'tester'}]
        for it in p['items']:
            it.update(action=action,comment='Synthetic human fixture',checks=dict.fromkeys(it['checks'],True))
        path=Path(self.tmp.name)/'review.json';path.write_text(json.dumps(p))
        return path

    def add(self,slug,typ='decision',**extra):
        fm=loader.with_defaults(dict(id='kb/engineering/workflow/'+slug,type=typ,title=slug,summary='Synthetic cache submit behavior',owner='tester',
            refs={'codeRefs':[]},evidence={'items':[{'kind':'doc','ref':'fixture','status':'valid'}]},**extra))
        p=self.root/'packs/demo/cards/engineering/workflow'/ (slug+'.md')
        p.write_text(loader.dump_card(fm,'\n## 背景\nCache scope.\n## 备选方案\nReuse.\n## 取舍\nSimple.\n## 后续影响\nReview.\n## 需求说明\nCache submit.\n## 验收与完成总结\nFixture.\n'))
        return fm['id']

    def revision(self):
        out=json.loads(self.cmd('revise',ACTIVE,'--reason','Source behavior changed'))
        p=Path(out['path']);fm,body,err=loader.parse_card(str(p));self.assertIsNone(err)
        p.write_text(loader.dump_card(fm,body+'\nNew verified explanation.\n'))
        return p

    def test_revision_does_not_remove_live_knowledge_and_approval_keeps_history(self):
        before=self.cards()[ACTIVE];old=Path(before.path).read_bytes();candidate=self.revision()
        self.assertEqual(old,Path(before.path).read_bytes())
        self.assertIn('active',self.cmd('search','Synthetic','--type','rule'))
        p=self.approve();self.cmd('review','apply',str(p),'--dry-run')
        self.assertEqual(old,Path(before.path).read_bytes())
        self.cmd('review','apply',str(p));self.assertIn('New verified',self.cards()[ACTIVE].body)
        self.assertEqual('active',self.cards()[ACTIVE].status);self.assertFalse(candidate.exists())
        self.assertTrue(list(self.root.glob('revisions/archive/**/*.md')))
        self.cmd('lint','--no-symbols')

    def test_rejecting_revision_leaves_live_knowledge_intact(self):
        old=Path(self.cards()[ACTIVE].path).read_bytes();candidate=self.revision();p=self.approve(action='reject')
        self.cmd('review','apply',str(p));self.assertEqual(old,Path(self.cards()[ACTIVE].path).read_bytes());self.assertFalse(candidate.exists())

    def test_live_change_invalidates_revision_review(self):
        self.revision();p=self.approve();c=self.cards()[ACTIVE];Path(c.path).write_text(loader.dump_card(c.fm,c.body+'\nOther edit.\n'))
        result=json.loads(self.cmd('review','apply',str(p),ok=1));self.assertEqual(1,result['conflict'])

    def test_revision_is_included_in_portable_bundle(self):
        self.revision();target=Path(self.tmp.name)/'backup.zip';self.cmd('bundle','--out',str(target))
        import zipfile
        with zipfile.ZipFile(target) as z:self.assertTrue(any(n.startswith('revisions/') and n.endswith('card.md') for n in z.namelist()))

    def test_task_context_filters_scope_and_expands_explicit_module(self):
        a=self.add('cache-rule',scope={'products':['web'],'periodTypes':['annual'],'environments':['test']})
        b=self.add('other-scope',scope={'products':['mobile'],'periodTypes':['daily'],'environments':['test']})
        m=self.add('cache-module','module',relations=[{'type':'contains','targetId':a},{'type':'contains','targetId':b}])
        d=json.loads(self.cmd('context','cache submit','--module',m,'--product','web','--period-type','annual','--environment','test','--status','all'))
        ids=[x['id'] for x in d['items']];self.assertIn(a,ids);self.assertNotIn(b,ids)
        self.assertTrue(next(x for x in d['items'] if x['id']==a)['citation'])
        self.assertTrue(d['warnings']);self.assertFalse((self.root/'events/feedback').exists())

    def test_no_hit_creates_no_fake_knowledge(self):
        d=json.loads(self.cmd('context','unfindablezebra'))
        self.assertEqual([],d['items']);self.assertTrue(d['gaps'])

    def test_similarity_explains_candidates_and_does_not_merge(self):
        a=self.add('cache-submit');b=self.add('cache-submit-details')
        d=json.loads(self.cmd('similar','--card',a));self.assertTrue(any(x['id']==b and x['reasons'] for x in d['items']))
        self.assertIn(b,self.cards())
        queried=json.loads(self.cmd('similar','--query','cache submit'))
        self.assertTrue(any(x['id']==b for x in queried['items']))

    def test_closeout_reports_open_children_and_unlinked_candidates(self):
        a=self.add('cache-rule');extra=self.add('cache-rule-extra');child=self.add('child','requirement')
        req=self.add('request','requirement',relations=[{'type':'involves','targetId':a},{'type':'contains','targetId':child}])
        d=json.loads(self.cmd('closeout',req))
        self.assertIn(child,d['openChildren']);self.assertTrue(any(x['id']==extra for x in d['candidates']))
        self.assertTrue(d['actions']);self.assertEqual('open',self.cards()[req].fm['workStatus'])
        _,_,data=review.build(str(self.root),'card:'+req)
        self.assertIn('closeout',data['items'][0])

    def test_feedback_tracks_use_errors_gaps_and_resolution(self):
        e=json.loads(self.cmd('feedback','add','--kind','miss','--query','missing cache retry','--task','Task A','--note','No usable rule'))
        error=json.loads(self.cmd('feedback','add','--kind','error','--card',ACTIVE,'--note','Scope ambiguous'))
        self.cmd('feedback','add','--kind','useful','--card',ACTIVE,'--note','Used in review','--task','Task B')
        self.cmd('feedback','resolve',e['id'],'--card',LEAF,'--note','Added verified explanation')
        d=json.loads(self.cmd('feedback','list','--open'));self.assertFalse(any(x['id']==e['id'] for x in d['items']))
        self.assertTrue(any(x['id']==error['id'] for x in d['items']))
        stats=json.loads(self.cmd('report'));self.assertEqual(1,stats['feedback']['useful']);self.assertEqual(1,stats['feedback']['open'])

    def test_health_detects_change_and_unmapped_is_not_unchanged(self):
        self.cmd('health','capture','--card',ACTIVE,'--repo','sample-service='+str(self.repo))
        (self.repo/'src/Logger.java').write_text('public class Logger { public void record() { int changed=1; } }\n')
        d=json.loads(self.cmd('health','scan','--repo','sample-service='+str(self.repo)))
        self.assertTrue(any(x['cardId']==ACTIVE and x['reason']=='sourceChanged' for x in d['items']))
        unmapped=Path(self.tmp.name)/'unmapped';unmapped.mkdir()
        no=json.loads(self.cmd('health','scan','--repo-root',str(unmapped)))
        self.assertTrue(any(x['cardId']==ACTIVE and x['reason']=='sourceUnavailable' for x in no['items']))
        self.cmd('health','confirm','--card',ACTIVE,'--repo','sample-service='+str(self.repo),'--note','Reviewed code; existing rule still applies')
        checked=json.loads(self.cmd('health','scan','--repo','sample-service='+str(self.repo)))
        self.assertFalse(any(x['cardId']==ACTIVE and x['reason']=='sourceChanged' for x in checked['items']))

    def test_evidence_source_presence_does_not_equal_executed_test(self):
        fm={'evidence':{'items':[{'kind':'code','status':'valid'}, {'kind':'test','status':'valid','verification':'source'}]}}
        self.assertEqual('medium',loader.derive_confidence(fm))
        fm['evidence']['items'][1].update(verification='executed',result='passed',verifiedAt='2026-01-01',scope='cache scenario')
        self.assertEqual('high',loader.derive_confidence(fm))

    def test_review_cannot_approve_after_source_file_changes(self):
        from kbcli.symbols import SymbolIndex
        symbols=SymbolIndex({'sample-service':str(self.repo)}).build()
        _,base,data=review.build(str(self.root),'card:'+ACTIVE,symbols=symbols)
        self.assertTrue(data['items'][0]['sourceState']['files'])
        p=json.loads(Path(base,'review.template.json').read_text());p['reviewers']=[{'erp':'tester'}]
        p['items'][0].update(action='approve',checks=dict.fromkeys(p['items'][0]['checks'],True))
        target=Path(self.tmp.name)/'review.json';target.write_text(json.dumps(p))
        moved = self.repo.with_name('moved-service')
        self.repo.rename(moved)
        self.repo = moved
        (self.root/'repos.local.yaml').write_text('repos:\n  sample-service: ../moved-service\n')
        preview=json.loads(self.cmd('review','apply',str(target),'--dry-run'))
        self.assertEqual(0,preview['conflict'])
        (self.repo/'src/Logger.java').write_text('public class Logger { public void record(){int newer=2;} }')
        result=json.loads(self.cmd('review','apply',str(target),ok=1))
        self.assertEqual(1,result['conflict'])

    def test_revision_uses_live_review_authority_and_failed_write_keeps_old_version(self):
        from unittest.mock import patch
        candidate=self.revision();old=Path(self.cards()[ACTIVE].path).read_bytes()
        fm,body,_=loader.parse_card(str(candidate));fm['owner']='intruder'
        candidate.write_text(loader.dump_card(fm,body))
        p=self.approve();data=json.loads(p.read_text());data['reviewers']=[{'erp':'intruder'}];p.write_text(json.dumps(data))
        result=json.loads(self.cmd('review','apply',str(p),ok=1));self.assertEqual(1,result['unauthorized'])
        data['reviewers']=[{'erp':'tester'}];p.write_text(json.dumps(data))
        with patch('kbcli.review.os.replace',side_effect=OSError('synthetic write failure')):
            with self.assertRaises(OSError):review.apply(str(self.root),str(p))
        self.assertEqual(old,Path(self.cards()[ACTIVE].path).read_bytes());self.assertTrue(candidate.exists())

    def test_context_chinese_markdown_and_hidden_cards_are_handled(self):
        cid=self.add('integrated-submit');c=self.cards()[cid]
        fm=dict(c.fm,title='组织与个人绩效融合提交')
        Path(c.path).write_text(loader.dump_card(fm,c.body))
        text=self.cmd('context','融合提交','--status','all','--format','markdown')
        self.assertIn(cid,text);self.assertIn('revision=',text)
        fm['acl']='restricted';Path(c.path).write_text(loader.dump_card(fm,c.body))
        self.assertNotIn(cid,[x['id'] for x in json.loads(self.cmd('context','融合提交','--status','all'))['items']])

    def test_bundle_restores_feedback_sources_and_pending_revision(self):
        self.revision()
        self.cmd('health','capture','--card',ACTIVE,'--repo','sample-service='+str(self.repo))
        self.cmd('feedback','add','--kind','error','--card',ACTIVE,'--note','Check behavior')
        archive=Path(self.tmp.name)/'portable.zip';self.cmd('bundle','--out',str(archive))
        import zipfile
        new=Path(self.tmp.name)/'restored'
        with zipfile.ZipFile(archive) as z:z.extractall(new)
        self.root=new
        self.assertTrue(json.loads(self.cmd('feedback','list','--open'))['items'])
        self.cmd('lint','--revisions','--no-symbols')
        self.cmd('view')
        data=json.loads((self.root/'generated/viewer/data.json').read_text())
        item=next(x for x in data['cards'] if x['id']==ACTIVE)
        self.assertTrue(item['pendingRevision']);self.assertTrue(data['report']['unresolvedFeedback'])

    def test_local_document_fingerprints_survive_migration(self):
        cid=self.add('document-rule');c=self.cards()[cid]
        doc=self.root/'materials/rule.md';doc.parent.mkdir();doc.write_text('Original rule')
        c.fm['evidence']['items'][0]['ref']='materials/rule.md'
        Path(c.path).write_text(loader.dump_card(c.fm,c.body))
        self.cmd('health','capture','--card',cid)
        doc.write_text('Updated rule')
        state=json.loads(self.cmd('health','scan'))
        self.assertTrue(any(x['cardId']==cid and x['reason']=='sourceChanged' for x in state['items']))
        stored=next(self.root.glob('sources/*document-rule.json')).read_text()
        self.assertNotIn(str(self.root),stored)

    def test_context_budget_and_possible_conflicts_are_explicit(self):
        a=self.add('cache-a');b=self.add('cache-b')
        for cid,body in [(a,'允许直接提交组织绩效与个人绩效'),(b,'禁止直接提交组织绩效与个人绩效')]:
            c=self.cards()[cid];Path(c.path).write_text(loader.dump_card(c.fm,c.body+body*30))
        result=json.loads(self.cmd('context','cache','--status','all','--max-chars','100'))
        self.assertLessEqual(sum(len(x['body']) for x in result['items']),100)
        self.assertTrue(result['warnings'])
        pairs=json.loads(self.cmd('similar','--card',a))
        self.assertTrue(next(x for x in pairs['items'] if x['id']==b)['possibleConflict'])

    def test_obsolete_revision_can_be_archived_before_starting_fresh(self):
        from kbcli import ops
        candidate=self.revision();c=self.cards()[ACTIVE]
        with self.assertRaisesRegex(SystemExit,'修订稿'):
            ops.rename(str(self.root),ACTIVE,'kb/platform/logging/renamed')
        Path(c.path).write_text(loader.dump_card(c.fm,c.body+'\nCurrent live edit.\n'))
        self.cmd('revise',ACTIVE,'--discard','--reason','Reconcile newer live version')
        self.assertFalse(candidate.exists())
        restarted=json.loads(self.cmd('revise',ACTIVE,'--reason','Fresh baseline'))
        self.assertTrue(Path(restarted['path']).exists())

    def test_missing_evidence_verification_is_visible_in_quality_details(self):
        from kbcli import knowledge
        quality=knowledge.evidence_quality(self.cards()[ACTIVE])
        self.assertIn('warnings',quality)

if __name__=='__main__':unittest.main(verbosity=2)
