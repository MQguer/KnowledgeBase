#!/usr/bin/env python3
"""Aggregation behavior in isolated synthetic knowledge roots."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import subprocess
import datetime
import unittest

sys.path.insert(0, str(Path(__file__).parent))
from fixtures import populate_fixture
from kbcli import loader, lint, review, ops, index

ROOT = Path(__file__).resolve().parents[2]

class AggregationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='kb-aggregate-')
        self.addCleanup(self.temp.cleanup)
        self.root = populate_fixture(Path(self.temp.name)/'knowledge')
        self.leaf = 'kb/engineering/workflow/commit-actions'

    def add(self, slug, typ, relations=(), **extra):
        fm = loader.with_defaults(dict(id='kb/engineering/workflow/'+slug, type=typ,
             title=slug, owner='tester', summary='Synthetic aggregation.',
             refs={'codeRefs': []}, evidence={'items':[{'kind':'doc','ref':'fixture','status':'valid'}]},
             relations=list(relations), **extra))
        path=Path(self.root)/'packs/demo/cards/engineering/workflow'/ (slug+'.md')
        body='\n## 模块说明\nSynthetic.\n## 模块边界\nSynthetic.\n## 需求说明\nSynthetic.\n## 验收与完成总结\nSynthetic.\n'
        path.write_text(loader.dump_card(fm,body))
        return fm['id']

    def get(self,cid):
        return next(c for c in loader.load_cards(self.root)[0] if c.id==cid)

    def rel(self,typ,cid): return {'type':typ,'targetId':cid}

    def test_renamed_child_stays_visible_and_blocks_parent_until_completed(self):
        from kbcli import aggregate
        child=self.add('child','requirement',workStatus='open')
        parent=self.add('parent','requirement',[self.rel('contains',child)],workStatus='open')
        renamed=child.rsplit('/',1)[0]+'/renamed-child';ops.rename(self.root,child,renamed)
        known={c.id:c for c in loader.load_cards(self.root)[0]}
        self.assertEqual([renamed],[m['id'] for m in aggregate.describe(known[parent],known)['members']])
        self.assertEqual([renamed],aggregate.open_children(known[parent],known))
        self.assertEqual([parent],[m['id'] for m in aggregate.describe(known[renamed],known)['incoming']])
        self.assertEqual({renamed},set(aggregate.member_hashes(known[parent],known)))
        self.assertFalse([i.message for i in self.issues() if i.severity=='error'])
        result=self.apply(self.payload([parent]));self.assertEqual(1,result['invalid'])
        self.assertEqual('open',self.get(parent).fm['workStatus'])
        # Parent first in the exported file must still process the renamed child first.
        result=self.apply(self.payload([parent,renamed]),dry=True);self.assertEqual(0,result['invalid'])
        result=self.apply(self.payload([parent,renamed]));self.assertEqual(2,result['applied'])
        with self.assertRaisesRegex(SystemExit,'父需求'):
            ops.reopen(self.root,renamed,'tester','Changed scope')

    def test_relations_using_aliases_still_detect_cycles(self):
        a=self.add('module-a','module');b=self.add('module-b','module',[self.rel('contains',a)])
        ops.rename(self.root,a,a+'-renamed')
        card=self.get(a+'-renamed');card.fm['relations']=[self.rel('contains',b)]
        Path(card.path).write_text(loader.dump_card(card.fm,card.body))
        self.assertTrue(any(i.rule=='KB-REL-002' for i in self.issues()))

    def issues(self): return lint.run_lint(self.root,loader.load_cards(self.root)[0])

    def payload(self,ids):
        _,base,_=review.build(self.root,'all')
        p=json.loads(Path(base,'review.template.json').read_text())
        p['reviewers']=[{'erp':'tester'}]
        p['items']=[i for i in p['items'] if i['cardId'] in ids]
        p['items'].sort(key=lambda i:ids.index(i['cardId']))
        for i in p['items']:
            i['action']='approve'; i['checks']=dict.fromkeys(review.CHECK_KEYS,True)
            if self.get(i['cardId']).type=='requirement':
                i['checks'].update(acceptance=True,membership=True)
        return p

    def apply(self,p,dry=False):
        path=Path(self.temp.name)/'review.json';path.write_text(json.dumps(p))
        return review.apply(self.root,str(path),dry_run=dry)

    def test_aggregate_types_are_valid_without_invented_code_references(self):
        self.add('module','module',[self.rel('contains',self.leaf)])
        req=self.add('requirement','requirement',[self.rel('involves',self.leaf)])
        self.assertEqual([], [i.as_dict() for i in self.issues() if i.severity=='error'])
        self.assertEqual('open',self.get(req).fm.get('workStatus'))

    def test_containment_cycles_and_duplicate_links_are_rejected(self):
        a=self.add('a','module'); b=self.add('b','module',[self.rel('contains',a)])
        c=self.get(a); c.fm['relations']=[self.rel('contains',b)]*2
        Path(c.path).write_text(loader.dump_card(c.fm,c.body))
        messages=' '.join(i.message for i in self.issues() if i.severity=='error')
        self.assertIn('成环',messages); self.assertIn('重复',messages)

    def test_requirement_cannot_contain_ordinary_knowledge_as_subrequirement(self):
        r=self.add('req','requirement',[self.rel('contains',self.leaf)])
        self.assertTrue(any(i.card==r and '子需求' in i.message for i in self.issues()))

    def test_approval_closes_requirement_without_approving_related_card(self):
        r=self.add('req','requirement',[self.rel('involves',self.leaf)])
        p=self.payload([r]); before=Path(self.get(r).path).read_bytes()
        self.assertEqual(1,self.apply(p,True)['applied']); self.assertEqual(before,Path(self.get(r).path).read_bytes())
        self.assertEqual(1,self.apply(p)['applied'])
        self.assertEqual(('active','closed'),(self.get(r).status,self.get(r).fm.get('workStatus')))
        self.assertTrue(self.get(r).fm.get('closedAt'))
        self.assertEqual('draft',self.get(self.leaf).status)
        self.assertFalse([i.as_dict() for i in self.issues() if i.severity=='error'])

    def test_requirement_needs_explicit_completion_checks(self):
        r=self.add('req','requirement');p=self.payload([r]);p['items'][0]['checks'].pop('membership')
        self.assertEqual(1,self.apply(p)['invalid'])

    def test_parent_cannot_close_with_open_subrequirement(self):
        child=self.add('child','requirement'); parent=self.add('parent','requirement',[self.rel('contains',child)])
        self.assertEqual(1,self.apply(self.payload([parent]))['invalid'])
        self.assertEqual('open',self.get(parent).fm.get('workStatus'))

    def test_same_batch_closes_children_before_parent_in_both_dry_and_real_apply(self):
        child=self.add('child','requirement');parent=self.add('parent','requirement',[self.rel('contains',child)])
        p=self.payload([parent,child])
        self.assertEqual(2,self.apply(p,True)['applied'])
        self.assertEqual(2,self.apply(p)['applied'])
        self.assertEqual('closed',self.get(parent).fm.get('workStatus'))

    def test_changed_requirement_review_context_requires_new_session(self):
        r=self.add('req','requirement',[self.rel('involves',self.leaf)]); p=self.payload([r])
        c=self.get(self.leaf);Path(c.path).write_text(loader.dump_card(c.fm,c.body+'\nUpdated source.\n'))
        self.assertEqual(1,self.apply(p)['conflict'])

    def test_reopen_invalidates_old_review_and_preserves_ordinary_card_hashes(self):
        r=self.add('req','requirement'); self.apply(self.payload([r]));p=self.payload([r])
        ops.reopen(self.root,r,'tester','New scope')
        c=self.get(r);self.assertEqual(('draft','open'),(c.status,c.fm.get('workStatus')))
        self.assertNotIn('closedAt',c.fm);self.assertEqual(1,self.apply(p)['conflict'])
        fm=self.get(self.leaf).fm; body=self.get(self.leaf).body
        old=loader.canonical_hash(fm,body)
        self.assertEqual(old,loader.canonical_hash(dict(fm, unrelated='ignored'),body))
        a=dict(c.fm,workStatus='closed');self.assertNotEqual(c.content_hash,loader.canonical_hash(a,c.body))

    def test_reopening_child_requires_closed_parent_to_be_reopened_first(self):
        child=self.add('child','requirement');parent=self.add('parent','requirement',[self.rel('contains',child)])
        self.apply(self.payload([parent,child]))
        with self.assertRaisesRegex(SystemExit,'父需求'):
            ops.reopen(self.root,child,'tester','New scope')
        ops.reopen(self.root,parent,'tester','New scope')
        ops.reopen(self.root,child,'tester','New scope')
        self.assertFalse([i.as_dict() for i in self.issues() if i.severity=='error'])

    def test_split_and_merge_completed_requirements_create_open_drafts(self):
        r=self.add('req','requirement');self.apply(self.payload([r]))
        targets=['kb/engineering/workflow/split-a','kb/engineering/workflow/split-b']
        ops.split(self.root,r,targets)
        for cid in targets:
            self.assertEqual('open',self.get(cid).fm.get('workStatus'))
            self.assertNotIn('closedAt',self.get(cid).fm)
        self.apply(self.payload(targets))
        merged='kb/engineering/workflow/merged'
        ops.merge(self.root,targets,merged)
        self.assertEqual('open',self.get(merged).fm.get('workStatus'))
        self.assertNotIn('closedAt',self.get(merged).fm)
        self.assertFalse([i.as_dict() for i in self.issues() if i.severity=='error'])

    def test_yaml_closure_date_has_the_same_hash_as_iso_text(self):
        r=self.add('req','requirement')
        c=self.get(r)
        fm=dict(c.fm,closedAt='2026-01-01',workStatus='closed')
        self.assertEqual(loader.canonical_hash(fm,c.body),loader.canonical_hash(dict(fm,closedAt=datetime.date(2026,1,1)),c.body))

    def test_related_and_contained_cards_keep_their_own_lifecycle_metadata(self):
        from kbcli import aggregate
        child=self.add('development-child','requirement',workStatus='open',requirementStage='development')
        parent=self.add('proposal-parent','requirement',[self.rel('contains',child)],workStatus='open',requirementStage='proposal')
        module=self.add('linked-module','module',[self.rel('involves',child)])
        known={c.id:c for c in loader.load_cards(self.root)[0]}
        description=aggregate.describe(known[parent],known)
        self.assertEqual('development',description['members'][0]['requirementStage'])
        self.assertEqual('development',description['tree'][0]['requirementStage'])
        incoming=aggregate.describe(known[child],known)['incoming']
        self.assertEqual('proposal',next(row for row in incoming if row['id']==parent)['requirementStage'])
        self.assertEqual('module',next(row for row in incoming if row['id']==module)['type'])

    def test_containment_tree_preserves_paths_aliases_cycles_and_visibility(self):
        from kbcli import aggregate
        leaf=self.add('tree-leaf','concept')
        left=self.add('tree-left','module',[self.rel('contains',leaf)])
        right=self.add('tree-right','module',[self.rel('contains',leaf)])
        parent=self.add('tree-parent','module',[self.rel('contains',left),self.rel('contains',right),self.rel('involves',self.leaf)])
        ops.rename(self.root,leaf,leaf+'-renamed')
        known={c.id:c for c in loader.load_cards(self.root)[0]}
        tree=aggregate.describe(known[parent],known)['tree']
        self.assertEqual([left,right],[n['id'] for n in tree])
        self.assertEqual(leaf+'-renamed',tree[0]['children'][0]['id'])
        self.assertEqual(tree[0]['children'],tree[1]['children'])
        known[leaf+'-renamed'].fm['relations']=[self.rel('contains',parent)]
        cycle=aggregate.containment_tree(known[parent],known)[0]['children'][0]['children'][0]
        self.assertTrue(cycle['cycle']);self.assertEqual([],cycle['children'])
        del known[leaf+'-renamed']
        self.assertEqual([],aggregate.containment_tree(known[parent],known)[0]['children'])

    def test_index_and_viewer_expose_members_and_backlinks(self):
        child=self.add('child','module',[self.rel('contains',self.leaf)])
        parent=self.add('parent','module',[self.rel('contains',child),self.rel('contains',self.leaf)])
        req=self.add('req','requirement',[self.rel('involves',parent)])
        cards=loader.load_cards(self.root)[0]
        forward,_,_=index.card_indexes(cards)
        self.assertEqual('open',forward[req].get('workStatus'))
        from kbcli import aggregate
        d=aggregate.describe(self.get(parent),{c.id:c for c in cards},recursive=True)
        self.assertEqual(2,len(d['members']))
        self.assertEqual(0,next(m for m in d['members'] if m['id']==self.leaf)['depth'])
        self.assertEqual(req,d['incoming'][0]['id'])
        spec=importlib.util.spec_from_file_location('viewer',ROOT/'tools/card-viewer/build.py')
        v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
        _,data=v.build(self.root,str(Path(self.temp.name)/'viewer'))
        out=next(c for c in data['cards'] if c['id']==parent)
        self.assertEqual(2,len(out['aggregation']['members']))
        result=subprocess.run(['node',str(ROOT/'tools/kb/aggregate-ui-test.js'),str(Path(self.temp.name)/'viewer/index.html'),parent,self.leaf,req],capture_output=True,text=True)
        self.assertEqual(0,result.returncode,result.stdout+result.stderr)

if __name__=='__main__': unittest.main(verbosity=2)
