#!/usr/bin/env python3
"""Requirement pre-review and portable, incremental analysis in disposable roots."""
import json
from pathlib import Path
import unittest
import zipfile
import subprocess
import prd_test
from kbcli import review, loader

class AnalysisTests(unittest.TestCase):
    setUp=prd_test.PrdTests.setUp
    cmd=prd_test.PrdTests.cmd
    ingest=prd_test.PrdTests.ingest
    mapping=prd_test.PrdTests.mapping
    show=prd_test.PrdTests.show
    sid=prd_test.PrdTests.sid
    split=prd_test.PrdTests.split
    plan=prd_test.PrdTests.plan
    req=prd_test.PrdTests.req
    card=prd_test.PrdTests.card
    def payload(self,cid,purpose):
        _,base,_=review.build(str(self.root),'all',purpose=purpose)
        data=json.loads(Path(base,'review.template.json').read_text());data['reviewers']=[{'erp':'tester'}]
        data['items']=[i for i in data['items'] if i['cardId']==cid]
        self.assertEqual(1,len(data['items']))
        for i in data['items']:i.update(action='approve',checks=dict.fromkeys(i['checks'],True))
        return data

    def test_new_requirement_preapproval_enters_development_without_closing(self):
        self.ingest();self.mapping();r=self.req('proposal');self.split([r])
        self.assertEqual('proposal',self.card(r['id']).fm['requirementStage'])
        data=self.payload(r['id'],'requirements-pre')
        self.cmd('review','apply',self.plan('pre',data),'--dry-run')
        self.assertEqual('draft',self.card(r['id']).status)
        self.cmd('review','apply',self.plan('pre',data))
        card=self.card(r['id']);self.assertEqual(('active','open','development'),(card.status,card.fm['workStatus'],card.fm['requirementStage']))
        retrieved=self.cmd('context','proposal')['items']
        self.assertTrue(any('不代表已有实现' in w for item in retrieved if item['id']==r['id'] for w in item['warnings']))
        p=self.plan('delivery',{'deliveryEvidence':'Verified implementation and acceptance','changes':[],'noChangeReason':'Existing knowledge remains valid'})
        self.cmd('prd','reconcile',r['id'],'--file',p,'--apply');self.cmd('prd','integrate',r['id'],'--by','tester')
        self.cmd('review','apply',self.plan('test',self.payload(r['id'],'requirements')))
        self.assertEqual('closed',self.card(r['id']).fm['workStatus'])

    def test_analysis_findings_need_human_decision_and_preserve_history(self):
        self.ingest();self.mapping();r=self.req('proposal');self.split([r]);sid=self.sid('提交流程')
        p={'version':self.show()['version'],'retrieval':[{'query':'permissions','scope':{'repositories':[],'modules':['workflow']},'outcome':'unknown','limitations':['No source repository supplied']}],
           'findings':[{'id':'permission','sections':[sid],'text':'Confirm role boundary','verification':'pending','blocking':True,'evidence':[{'kind':'prd','section':sid}]}]}
        self.cmd('prd','analyze','demo','--file',self.plan('analysis',p))
        data=self.payload(r['id'],'requirements-pre')
        self.cmd('review','apply',self.plan('undecided',data),ok=1)
        data['items'][0]['findings']={'permission':{'verdict':'reject','reason':'User confirms this role is outside the request'}}
        self.cmd('review','apply',self.plan('decided',data))
        result=self.cmd('prd','analysis','demo')
        self.assertEqual('reject',result['findings'][0]['decision']['verdict'])
        self.assertEqual(1,len(result['findings'][0]['history']))

    def test_analysis_package_records_unknown_and_includes_snapshots(self):
        self.ingest();self.mapping()
        p={'version':self.show()['version'],'retrieval':[{'query':'not-found','scope':{'modules':['workflow']},'outcome':'unknown','limitations':['No hit is not absence']}],'findings':[]}
        self.cmd('prd','analyze','demo','--file',self.plan('analysis',p))
        out=self.cmd('prd','package','demo')
        with zipfile.ZipFile(out['path']) as archive:
            self.assertIn('report.md',archive.namelist());self.assertIn('manifest.json',archive.namelist())
            data=json.loads(archive.read('manifest.json'));self.assertEqual('unknown',data['analysis']['retrieval'][0]['outcome'])
            self.assertIn('prd/source.md',archive.namelist())

    def test_anchor_change_only_invalidates_related_findings(self):
        self.file.write_text('# PRD\n\n## 提交流程\n第一条要求。\n\n第二条要求。\n')
        self.ingest();sid=self.sid('提交流程');anchors=self.cmd('prd','anchors','demo')['items']
        self.assertEqual(2,len(anchors));a,b=anchors
        p={'version':self.show()['version'],'retrieval':[],'findings':[{'id':'first','sections':[sid],'anchors':[a['id']],'text':'First','evidence':[{'kind':'prd','anchor':a['id']}]},{'id':'second','sections':[sid],'anchors':[b['id']],'text':'Second','evidence':[{'kind':'prd','anchor':b['id']}]}]}
        self.cmd('prd','analyze','demo','--file',self.plan('analysis',p))
        self.file.write_text(self.file.read_text().replace('第二条要求','第二条新要求'));self.ingest()
        result=self.cmd('prd','analysis','demo');by={f['id']:f for f in result['findings']}
        self.assertFalse(by['first']['stale']);self.assertTrue(by['second']['stale'])
        self.assertEqual(['second'],result['affectedFindings'])

    def test_partial_mapping_reuses_only_unchanged_sections(self):
        self.ingest();self.mapping();self.file.write_text(self.file.read_text().replace('您可以提交','您可以重新提交'));self.ingest()
        result=self.cmd('prd','compare','demo');changed=[r for r in result['items'] if not r['reusable']]
        self.assertEqual([self.sid('文案')],[r['section'] for r in changed])
        p={'version':self.show()['version'],'partial':True,'items':[{'section':r['section'],'disposition':'planned','note':'Changed scope checked'} for r in changed]}
        self.cmd('prd','map','demo','--file',self.plan('partial',p))
        self.assertTrue(self.show()['mappingCurrent'])

    def test_explicit_alignment_preserves_identity_but_invalidates_changed_content(self):
        self.ingest();old=self.cmd('prd','anchors','demo')['items'];a=next(x for x in old if x['section']==self.sid('文案'))
        self.file.write_text(self.file.read_text().replace('您可以提交','你必须提交'));self.ingest()
        b=next(x for x in self.cmd('prd','anchors','demo')['items'] if x['section']==self.sid('文案'))
        alignment=self.plan('alignment',{'anchors':{b['id']:a['id']}})
        self.cmd('prd','ingest','demo','--file',str(self.file),'--alignment',alignment)
        updated=next(x for x in self.cmd('prd','anchors','demo')['items'] if x['id']==a['id'])
        self.assertNotEqual(a['intentHash'],updated['intentHash'])
        self.assertTrue(self.cmd('prd','refresh','demo')['reused'])

    def test_code_evidence_freezes_commit_and_dirty_source(self):
        self.ingest();repo=Path(self.tmp.name)/'service';repo.mkdir();source=repo/'Submit.java';source.write_text('class Submit {}\n')
        for args in [('init',),('add','Submit.java'),('-c','user.name=Test','-c','user.email=test@example.org','commit','-m','fixture')]:
            subprocess.run(['git','-C',str(repo),*args],check=True,capture_output=True)
        source.write_text('class Submit { /* changed */ }\n');(self.root/'repos.local.yaml').write_text('repos:\n  service: ../service\n')
        p={'version':self.show()['version'],'retrieval':[],'findings':[{'id':'code','sections':[self.sid('提交流程')],'text':'Review change','evidence':[{'kind':'code','repo':'service','path':'Submit.java','start':1,'end':1}]}]}
        saved=self.cmd('prd','analyze','demo','--file',self.plan('code',p));metadata=saved['repositories']['service']
        self.assertEqual(40,len(metadata['commit']));self.assertTrue(metadata['dirty']);self.assertIn('Submit.java',metadata['workingFiles'])
        source.write_text('class Submit { /* later */ }\n')
        current=self.cmd('prd','analysis','demo');self.assertTrue(current['findings'][0]['stale'])
        self.assertIn('changed',current['findings'][0]['evidence'][0]['text'])

    def test_not_implemented_requires_evidence_and_unknown_is_accepted(self):
        self.ingest();p={'version':self.show()['version'],'retrieval':[{'query':'none','scope':{'modules':['workflow']},'outcome':'not-implemented'}],'findings':[]}
        self.cmd('prd','analyze','demo','--file',self.plan('absent',p),ok=1)
        p['retrieval'][0]['outcome']='unknown';self.cmd('prd','analyze','demo','--file',self.plan('unknown',p))

    def test_repository_snapshot_includes_staged_added_and_deleted_files(self):
        from kbcli import preanalysis
        repo=Path(self.tmp.name)/'service';repo.mkdir()
        for name in ('edited.txt','deleted.txt'):(repo/name).write_text('original')
        for args in [('init',),('add','.'),('-c','user.name=Test','-c','user.email=test@example.org','commit','-m','fixture')]:
            subprocess.run(['git','-C',str(repo),*args],check=True,capture_output=True)
        (repo/'edited.txt').write_text('updated');(repo/'deleted.txt').unlink();(repo/'added.txt').write_text('new')
        subprocess.run(['git','-C',str(repo),'add','.'],check=True,capture_output=True)
        (repo/'untracked.txt').write_text('pending')
        data=preanalysis.repositories({'service':repo})['service']
        self.assertTrue(data['dirty']);self.assertEqual({'edited.txt','deleted.txt','added.txt','untracked.txt'},set(data['workingFiles']))
        self.assertIsNone(data['workingFiles']['deleted.txt'])

    def test_retrieval_evidence_is_rechecked_without_erasing_historical_outcome(self):
        self.ingest();card=self.card('kb/engineering/workflow/commit-actions')
        plan={'version':self.show()['version'],'findings':[],'retrieval':[{'query':'approval','scope':{'modules':['workflow']},'outcome':'not-implemented','evidence':[{'kind':'card','cardId':card.id}]}]}
        first=self.cmd('prd','analyze','demo','--file',self.plan('analysis',plan))
        self.assertFalse(first['retrieval'][0]['stale'])
        Path(card.path).write_text(loader.dump_card(card.fm,card.body+'\nApproval is now implemented.\n'))
        current=self.cmd('prd','analysis','demo')['retrieval'][0]
        self.assertTrue(current['stale']);self.assertEqual('not-implemented',current['outcome']);self.assertEqual('unknown',current['currentOutcome'])
        self.cmd('prd','analyze','demo','--file',self.plan('partial',{'version':self.show()['version'],'partial':True,'findings':[]}))
        package=self.cmd('prd','package','demo')
        with zipfile.ZipFile(package['path']) as z:
            self.assertTrue(json.loads(z.read('manifest.json'))['analysis']['retrieval'][0]['stale'])
            self.assertIn('需重新核对',z.read('report.md').decode())

    def test_absence_record_detects_new_files_and_partial_analysis_keeps_original_baseline(self):
        self.ingest();repo=Path(self.tmp.name)/'service';repo.mkdir();(repo/'Submit.java').write_text('class Submit {}\n')
        for args in [('init',),('add','.'),('-c','user.name=Test','-c','user.email=test@example.org','commit','-m','fixture')]:
            subprocess.run(['git','-C',str(repo),*args],check=True,capture_output=True)
        (self.root/'repos.local.yaml').write_text('repos:\n  service: ../service\n')
        plan={'version':self.show()['version'],'findings':[],'retrieval':[{'query':'approval','scope':{'repositories':['service']},'outcome':'not-implemented','evidence':[{'kind':'code','repo':'service','path':'Submit.java'}]}]}
        first=self.cmd('prd','analyze','demo','--file',self.plan('analysis',plan))
        self.assertFalse(first['retrieval'][0]['stale'])
        (repo/'Approval.java').write_text('class Approval {}\n')
        current=self.cmd('prd','analysis','demo');self.assertTrue(current['retrieval'][0]['stale'])
        partial=self.cmd('prd','analyze','demo','--file',self.plan('partial',{'version':self.show()['version'],'partial':True,'findings':[]}))
        self.assertTrue(partial['retrieval'][0]['stale'])
        self.assertEqual(first['retrieval'][0]['repositories'],partial['retrieval'][0]['repositories'])

    def test_anchored_requirement_is_not_blocked_by_unrelated_paragraph_change(self):
        self.file.write_text('# PRD\n\n## 提交流程\n第一条要求。\n\n第二条要求。\n');self.ingest();self.mapping()
        a=self.cmd('prd','anchors','demo')['items'][0];r=self.req('scoped',anchors=[a['id']]);self.split([r])
        self.file.write_text(self.file.read_text().replace('第二条要求','第二条其他要求'));self.ingest()
        self.cmd('review','apply',self.plan('pre',self.payload(r['id'],'requirements-pre')))
        self.assertEqual('development',self.card(r['id']).fm['requirementStage'])

    def test_stale_finding_cannot_be_approved_with_old_decision(self):
        self.ingest();self.mapping();r=self.req('proposal');self.split([r]);sid=self.sid('提交流程')
        p={'version':self.show()['version'],'retrieval':[],'findings':[{'id':'scope','sections':[sid],'text':'Confirm scope','evidence':[{'kind':'prd','section':sid}]}]}
        self.cmd('prd','analyze','demo','--file',self.plan('analysis',p));data=self.payload(r['id'],'requirements-pre')
        data['items'][0]['findings']={'scope':{'verdict':'accept','reason':'User confirmed'}}
        p['findings'][0]['text']='Changed question';self.cmd('prd','analyze','demo','--file',self.plan('analysis2',p))
        self.cmd('review','apply',self.plan('stale',data),ok=1)
        self.assertEqual('proposal',self.card(r['id']).fm['requirementStage'])

    def test_search_and_context_recall_terms_and_record_unknown_without_writing(self):
        c=self.card('kb/engineering/workflow/commit-actions');c.fm['terms']=['unique-business-term'];Path(c.path).write_text(loader.dump_card(c.fm,c.body))
        before=Path(c.path).read_bytes()
        result=self.cmd('search','unique-business-term','--status','all');self.assertEqual(c.id,result['items'][0]['id'])
        self.assertEqual('found',result['retrievalRecord']['outcome'])
        context=self.cmd('context','unique-business-term','--status','all');self.assertEqual(c.id,context['items'][0]['id'])
        missing=self.cmd('search','unmatched-zzzzzz','--status','all');self.assertEqual('unknown',missing['retrievalRecord']['outcome'])
        self.assertEqual(before,Path(c.path).read_bytes())

    def test_retired_proposals_are_not_offered_for_pre_review(self):
        self.ingest();self.mapping();r=self.req('retired');self.split([r]);c=self.card(r['id'])
        c.fm['status']='deprecated';Path(c.path).write_text(loader.dump_card(c.fm,c.body))
        _,_,data=review.build(str(self.root),'all',purpose='requirements-pre')
        self.assertNotIn(r['id'],[i['cardId'] for i in data['items']])

if __name__=='__main__':unittest.main(verbosity=2)
