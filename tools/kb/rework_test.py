"""Review rejection dispositions and opinion-led reconstruction on synthetic cards."""
import copy,json,sys,unittest
from pathlib import Path
import prd_test
from kbcli import loader,review,revisions
CID='kb/engineering/workflow/commit-actions'
class ReworkTests(unittest.TestCase):
    setUp=prd_test.PrdTests.setUp
    cmd=prd_test.PrdTests.cmd
    card=prd_test.PrdTests.card
    plan=prd_test.PrdTests.plan
    def result(self,cid=CID,action='reject',disposition='retain',scope='draft'):
        _,base,_=review.build(str(self.root),scope)
        data=json.loads(Path(base,'review.template.json').read_text());data['reviewers']=[{'erp':'tester'}]
        data['items']=[i for i in data['items'] if i['cardId']==cid]
        for i in data['items']:i.update(action=action,disposition=disposition,comment='补充实际事务边界，当前表述不准确',checks=dict.fromkeys(i['checks'],True))
        return self.plan('result',data)
    def test_reject_can_retain_and_feedback_is_available_for_batch_work(self):
        self.cmd('review','apply',self.result());self.assertEqual('draft',self.card(CID).status)
        rows=self.cmd('review','rework')['items'];self.assertEqual(CID,rows[0]['cardId']);self.assertIn('事务边界',rows[0]['feedback'][-1]['comment'])
    def test_delete_archives_without_losing_review_history(self):
        self.cmd('review','apply',self.result(disposition='delete'));c=self.card(CID)
        self.assertEqual('archived',c.status);self.assertEqual('delete',c.fm['reviewFeedback'][-1]['disposition'])
        self.assertEqual([],self.cmd('review','rework')['items'])
    def test_retain_wrong_active_fact_marks_it_stale(self):
        cid='kb/platform/logging/structured-logs';self.cmd('review','apply',self.result(cid,action='needsChange',scope='active'))
        self.assertEqual('stale',self.card(cid).status)
        from kbcli.events import read_events
        self.assertEqual('stale',read_events(str(self.root),cid)[-1]['afterStatus'])
    def rework(self):
        row=self.cmd('review','rework')['items'][0];c=self.card(row['cardId']);payload=copy.deepcopy(c.fm);payload['body']=c.body+'\n已核对实际事务边界并修正文案。\n';payload['status']='draft'
        return {'cardId':c.id,'baseRevision':row['baseRevision'],'baseContentHash':row['baseContentHash'],'sourceHash':row['sourceHash'],'response':'依据当前代码补充事务边界，逐条处理评审意见','card':payload}
    def test_batch_rebuild_preserves_comments_and_waits_for_human_review(self):
        self.cmd('review','apply',self.result());item=self.rework();p=self.plan('rework',{'items':[item]})
        self.cmd('review','rework','--file',p,'--by','tester','--dry-run');self.assertNotIn('已核对实际事务边界',self.card(CID).body)
        self.cmd('review','rework','--file',p,'--by','tester');c=self.card(CID)
        self.assertEqual('draft',c.status);self.assertIn('已核对实际事务边界',c.body);self.assertEqual(1,len(c.fm['reviewFeedback']))
        _,_,data=review.build(str(self.root),'draft');shown=next(i for i in data['items'] if i['cardId']==CID)
        self.assertTrue(shown['reviewFeedback']);self.assertIn('事务边界',shown['rework']['response'])
        self.cmd('review','apply',self.result(action='approve',disposition=None));self.assertEqual('active',self.card(CID).status)
        self.assertEqual([],self.cmd('review','rework')['items']);self.assertEqual(2,len(self.card(CID).fm['reviewFeedback']))
    def test_batch_rejects_stale_input_before_writing_anything(self):
        self.cmd('review','apply',self.result());item=self.rework();item['sourceHash']='stale'
        before=Path(self.card(CID).path).read_bytes();self.cmd('review','rework','--file',self.plan('bad',{'items':[item]}),'--by','tester',ok=1)
        self.assertEqual(before,Path(self.card(CID).path).read_bytes())
    def test_failed_revision_can_be_retained_then_rebuilt_without_replacing_live(self):
        cid='kb/platform/logging/structured-logs';old=self.card(cid).body;revisions.start(str(self.root),cid,'Revise actual rule','tester')
        self.cmd('review','apply',self.result(cid,scope='revisions'));pending=revisions.pending(str(self.root))[0][0]
        self.assertEqual(old,self.card(cid).body);self.assertTrue(pending.fm['reviewFeedback'])
        row=self.cmd('review','rework')['items'][0];payload=copy.deepcopy(pending.fm);payload['body']=pending.body+'\n修订已处理意见。\n'
        p=self.plan('rewrite',{'items':[dict(cardId=cid,baseRevision=row['baseRevision'],baseContentHash=row['baseContentHash'],sourceHash=row['sourceHash'],response='核对实际规则并修正',card=payload)]})
        self.cmd('review','rework','--file',p,'--by','tester');self.assertEqual(old,self.card(cid).body)
        self.assertIn('修订已处理意见',revisions.pending(str(self.root))[0][0].body)
    def test_deleted_revision_keeps_its_latest_rejection_comment(self):
        cid='kb/platform/logging/structured-logs';revisions.start(str(self.root),cid,'Revise','tester')
        self.cmd('review','apply',self.result(cid,disposition='delete',scope='revisions'))
        self.assertEqual('active',self.card(cid).status);self.assertEqual([],revisions.pending(str(self.root))[0])
        archived=list((self.root/'revisions/archive').rglob('card.md'));self.assertTrue(any('事务边界' in p.read_text() for p in archived))

    def test_explicit_disposition_required_for_new_ui_results(self):
        file=self.result();data=json.loads(Path(file).read_text());data['dispositionRequired']=True;data['items'][0].pop('disposition')
        self.cmd('review','apply',self.plan('missing-choice',data),ok=1)
        self.assertEqual('draft',self.card(CID).status)
    def test_deleting_formal_card_retires_its_pending_revision(self):
        cid='kb/platform/logging/structured-logs';revisions.start(str(self.root),cid,'Revise','tester')
        self.cmd('review','apply',self.result(cid,disposition='delete',scope='active'))
        self.assertEqual('archived',self.card(cid).status);self.assertEqual([],revisions.pending(str(self.root))[0])
    def test_rebuilding_twice_retains_every_round_of_feedback(self):
        self.cmd('review','apply',self.result());self.cmd('review','rework','--file',self.plan('first',{'items':[self.rework()]}),'--by','tester')
        self.cmd('review','apply',self.result(action='needsChange'));self.cmd('review','rework','--file',self.plan('second',{'items':[self.rework()]}),'--by','tester')
        self.assertEqual(2,len(self.card(CID).fm['reviewFeedback']))
        self.assertTrue(list((self.root/'revisions/archive').rglob('previous.md')))

    def test_preexisting_feedback_is_kept_when_starting_rebuild_queue(self):
        c=self.card(CID);c.fm['reviewFeedback']=[{'at':'2026-01-01T00:00:00+00:00','by':'tester','action':'needsChange','comment':'Earlier reviewer opinion','sessionId':'old-session'}]
        Path(c.path).write_text(loader.dump_card(c.fm,c.body))
        self.cmd('review','apply',self.result())
        history=self.cmd('review','rework')['items'][0]['feedback']
        self.assertEqual(2,len(history));self.assertEqual('Earlier reviewer opinion',history[0]['comment'])

    def test_legacy_retained_opinions_can_be_rebuilt_without_migration(self):
        c=self.card(CID);c.fm['reviewFeedback']=[{'at':'2026-01-01T00:00:00+00:00','by':'tester','action':'needsChange','comment':'Legacy retained issue','sessionId':'legacy'}]
        Path(c.path).write_text(loader.dump_card(c.fm,c.body));before=Path(c.path).read_bytes()
        self.assertEqual(1,len(self.cmd('review','rework')['items']));self.assertEqual(before,Path(c.path).read_bytes())
        self.cmd('review','rework','--file',self.plan('legacy-rebuild',{'items':[self.rework()]}),'--by','tester')
        self.assertEqual('Legacy retained issue',self.card(CID).fm['reviewFeedback'][0]['comment'])
if __name__=='__main__':unittest.main(verbosity=2)
