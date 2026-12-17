#!/usr/bin/env python3
"""Verify the distributed skill in a fresh directory, without business samples."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


class SkillPackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='kb-skill-test-')
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        builder = ROOT / 'tools/package_skill.py'
        self.assertTrue(builder.exists(), 'Missing distributable knowledge-base skill builder')
        result = subprocess.run([sys.executable, str(builder), '--out', str(self.base / 'dist')], capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        with zipfile.ZipFile(self.base / 'dist/knowledge-base.skill.zip') as z:
            z.extractall(self.base / 'unpacked')
        self.skill = self.base / 'unpacked/knowledge-base'
        self.entry = self.skill / 'scripts/kb.py'
        self.data = self.base / 'knowledge with spaces'

    def run_kb(self, *args, expect=0, root=True, cwd=None):
        command = [sys.executable, str(self.entry)]
        if root:
            command += ['--root', str(self.data)]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1'); env.pop('KB_ROOT', None)
        r = subprocess.run(command + list(args), capture_output=True, text=True, env=env, cwd=cwd or self.base)
        self.assertEqual(expect, r.returncode, r.stdout + r.stderr)
        return r

    def init(self):
        self.run_kb('init', '--pack', 'general')

    def draft(self):
        self.init()
        payload = {'id': 'general/design/cache/lru', 'type': 'decision', 'title': '采用 LRU 缓存淘汰策略',
                   'summary': '缓存满时优先淘汰最近最少使用的条目。', 'owner': 'tester',
                   'refs': {'codeRefs': []}, 'evidence': {'items': [{'kind': 'doc', 'ref': 'fixture-note', 'status': 'valid'}]},
                   'body': '## 背景\n缓存容量有限。\n## 备选方案\nLRU 或 FIFO。\n## 取舍\n选择 LRU。\n## 后续影响\n维护访问顺序。\n'}
        self.payload = self.base / 'card.json'; self.payload.write_text(json.dumps(payload, ensure_ascii=False))
        self.run_kb('draft', str(self.payload))

    def test_new_install_help_and_backup_need_no_site_packages(self):
        command = [sys.executable, '-I', '-S', str(self.entry), '--root', str(self.data)]
        for name in ('init', 'demo', 'draft', 'search', 'bundle'):
            result = subprocess.run(command + [name, '--help'], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('kb ' + name, result.stdout.decode('utf-8'))
        subprocess.run(command + ['init'], capture_output=True, check=True)
        archive = self.base / '备份.zip'
        subprocess.run(command + ['bundle', '--out', str(archive)], capture_output=True, check=True)
        with zipfile.ZipFile(archive) as z:
            self.assertIn('packs/general/pack.yaml', z.namelist())

    def test_unicode_agent_pipes_do_not_depend_on_system_encoding(self):
        self.draft()
        command = [sys.executable, str(self.entry), '--root', str(self.data), 'search',
                   '缓存', '--status', 'all']
        result = subprocess.run(command, capture_output=True, env=dict(os.environ, PYTHONIOENCODING='ascii'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['items'][0]['id'], 'general/design/cache/lru')

    def test_distribution_is_minimal_and_self_contained(self):
        names = [str(p.relative_to(self.skill)) for p in self.skill.rglob('*') if p.is_file()]
        self.assertIn('SKILL.md', names)
        self.assertIn('LICENSE', names)
        self.assertIn('scripts/runtime/tools/card-viewer/build.py', names)
        self.assertIn('scripts/runtime/tools/kb/kbcli/review.py', names)
        self.assertIn('scripts/runtime/tools/kb/kbcli/relation_tree.py', names)
        for name in names:
            self.assertFalse(set(Path(name).parts) & {'packs', 'events', 'generated', 'dist', '__pycache__', '.venv'})
            self.assertNotIn('design-v1.0', name)
            self.assertFalse(name.endswith(('selftest.py', 'regression.py', '.app', '.dmg')))
            if Path(name).suffix in ('.py', '.md', '.yaml', '.txt'):
                text = (self.skill / name).read_text()
                self.assertNotIn(__import__('getpass').getuser(), text)

    def test_installed_analysis_and_package_need_no_author_workspace(self):
        self.init();source=self.base/'prd.md';source.write_text('# PRD\n\n## 提交\n允许提交。\n')
        self.run_kb('prd','ingest','demo','--file',str(source),'--card-prefix','general/design/cache','--owner','tester')
        data=json.loads(self.run_kb('prd','show','demo').stdout)
        anchors=json.loads(self.run_kb('prd','anchors','demo').stdout)['items'];self.assertTrue(anchors)
        plan=self.base/'analysis.json';plan.write_text(json.dumps({'version':data['version'],'retrieval':[{'query':'submit','scope':{'modules':['cache']},'outcome':'unknown'}],'findings':[{'id':'boundary','sections':[anchors[0]['section']],'anchors':[anchors[0]['id']],'text':'Confirm boundary','evidence':[{'kind':'prd','anchor':anchors[0]['id']}]}]}))
        self.run_kb('prd','analyze','demo','--file',str(plan))
        result=json.loads(self.run_kb('prd','package','demo').stdout)
        self.assertTrue(Path(result['path']).is_file());self.run_kb('view')

    def test_init_is_empty_and_does_not_replace_existing_data(self):
        self.init()
        self.assertFalse(list(self.data.glob('packs/*/cards/**/*.md')))
        pack = self.data / 'packs/general/pack.yaml'
        pack.write_text(pack.read_text() + '\n# local note\n')
        before = pack.read_bytes()
        self.init()
        self.assertEqual(before, pack.read_bytes())
        self.run_kb('doctor')
        self.run_kb('index', '--no-symbols')
        self.run_kb('lint', '--index', '--no-symbols')

    def test_draft_search_review_and_visualization(self):
        self.draft()
        self.run_kb('lint', '--no-symbols')
        self.assertEqual([], json.loads(self.run_kb('search', 'LRU').stdout)['items'])
        found = json.loads(self.run_kb('search', 'LRU', '--status', 'all', '--full').stdout)
        self.assertEqual(1, len(found['items']))
        self.assertIn('缓存容量有限', found['items'][0]['body'])
        self.run_kb('review', 'build', '--scope', 'draft', '--no-symbols')
        template = next(self.data.glob('generated/review/*/review.template.json'))
        p = json.loads(template.read_text()); p['reviewers'] = [{'erp': 'tester'}]
        p['items'][0]['action'] = 'approve'
        p['items'][0]['checks'] = dict.fromkeys(p['items'][0]['checks'], True)
        payload = self.base / 'review.json'; payload.write_text(json.dumps(p))
        self.run_kb('review', 'apply', str(payload), '--dry-run')
        self.run_kb('review', 'apply', str(payload))
        self.run_kb('review', 'apply', str(payload), expect=1)
        self.assertEqual('active', json.loads(self.run_kb('search', 'LRU').stdout)['items'][0]['status'])
        self.run_kb('view')
        data = json.loads((self.data / 'generated/viewer/data.json').read_text())
        self.assertEqual(1, len(data['cards']))
        self.assertTrue(data['cards'][0]['history']['events'])
        self.assertIn('LRU', (self.data / 'generated/viewer/index.html').read_text())
        self.run_kb('lint', '--index', '--no-symbols')

    def test_aggregate_requirement_completion_and_legacy_schema_upgrade(self):
        self.draft()
        original=next(self.data.glob('packs/*/cards/**/*.md')).read_bytes()
        schema=self.data/'core/schema/card.schema.yaml'
        schema.write_text('type: object\n')
        self.run_kb('upgrade')
        self.assertTrue(list(self.data.glob('generated/schema-upgrades/*/card.schema.yaml')))
        self.assertEqual(original,next(self.data.glob('packs/*/cards/**/*.md')).read_bytes())
        self.run_kb('upgrade')
        p=json.loads(self.payload.read_text())
        p.update(id='general/design/cache/cache-module',type='module',title='Cache module',
                 relations=[{'type':'contains','targetId':'general/design/cache/lru'}],
                 body='## 模块说明\nCache scope.\n## 模块边界\nLocal caching.\n')
        self.payload.write_text(json.dumps(p));self.run_kb('draft',str(self.payload))
        p.update(id='general/design/cache/cache-request',type='requirement',title='Cache request',
                 relations=[{'type':'involves','targetId':'general/design/cache/cache-module'}],
                 body='## 需求说明\nCache behavior.\n## 验收与完成总结\nFixture verified.\n')
        self.payload.write_text(json.dumps(p));self.run_kb('draft',str(self.payload))
        members=json.loads(self.run_kb('members','general/design/cache/cache-module','--recursive','--candidates').stdout)
        self.assertEqual(1,len(members['members']));self.assertEqual(1,len(members['incoming']))
        self.assertEqual(1,len(json.loads(self.run_kb('search','Cache','--type','requirement','--work-status','open','--status','all').stdout)['items']))
        self.run_kb('review','build','--scope','card:general/design/cache/cache-request','--no-symbols')
        template=next(self.data.glob('generated/review/*/review.template.json'))
        r=json.loads(template.read_text());r['reviewers']=[{'erp':'tester'}]
        r['items'][0].update(action='approve',checks=dict.fromkeys(r['items'][0]['checks'],True))
        output=self.base/'review.json';output.write_text(json.dumps(r))
        self.run_kb('review','apply',str(output),'--dry-run');self.run_kb('review','apply',str(output))
        self.assertEqual('open',json.loads(self.run_kb('search','Cache','--type','requirement','--work-status','open').stdout)['items'][0]['workStatus'])
        plan=self.base/'delivery.json';plan.write_text(json.dumps({'deliveryEvidence':'Fixture implementation verified','noChangeReason':'Existing facts cover it','changes':[]}))
        self.run_kb('prd','reconcile','general/design/cache/cache-request','--file',str(plan),'--apply')
        self.run_kb('prd','integrate','general/design/cache/cache-request','--by','tester')
        self.run_kb('review','build','--scope','all','--purpose','requirements','--no-symbols')
        template=next(p.parent/'review.template.json' for p in self.data.glob('generated/review/*/data.json') if json.loads(p.read_text())['meta']['purpose']=='requirements')
        r=json.loads(template.read_text());r['reviewers']=[{'erp':'tester'}]
        for item in r['items']:item.update(action='approve',checks=dict.fromkeys(item['checks'],True))
        output.write_text(json.dumps(r));self.run_kb('review','apply',str(output))
        found=json.loads(self.run_kb('search','Cache','--type','requirement','--work-status','closed').stdout)['items']
        self.assertEqual(1,len(found))
        self.run_kb('view');self.run_kb('lint','--index','--no-symbols')
        self.run_kb('reopen','general/design/cache/cache-request','--reason','Scope expanded')
        self.run_kb('lint','--index','--no-symbols')

    def test_installed_sustainable_workflow_promotes_revision_and_records_feedback(self):
        self.draft();cid='general/design/cache/lru'
        self.run_kb('review','build','--scope','draft','--no-symbols')
        template=next(self.data.glob('generated/review/*/review.template.json'))
        r=json.loads(template.read_text());r['reviewers']=[{'erp':'tester'}]
        r['items'][0].update(action='approve',checks=dict.fromkeys(r['items'][0]['checks'],True))
        output=self.base/'review.json';output.write_text(json.dumps(r));self.run_kb('review','apply',str(output))
        draft=json.loads(self.run_kb('revise',cid,'--reason','New cache behavior').stdout)
        candidate=Path(draft['path']);candidate.write_text(candidate.read_text()+'\nNew cache behavior verified.\n')
        before=json.loads(self.run_kb('context','LRU').stdout)
        self.assertNotIn('New cache behavior',before['items'][0]['body'])
        self.run_kb('lint','--revisions','--no-symbols')
        self.run_kb('review','build','--scope','revisions','--no-symbols')
        template=next(p.parent/'review.template.json' for p in self.data.glob('generated/review/*/data.json') if json.loads(p.read_text())['meta']['scope']=='revisions')
        r=json.loads(template.read_text());r['reviewers']=[{'erp':'tester'}]
        r['items'][0].update(action='approve',checks=dict.fromkeys(r['items'][0]['checks'],True))
        output.write_text(json.dumps(r));self.run_kb('review','apply',str(output),'--dry-run');self.run_kb('review','apply',str(output))
        after=json.loads(self.run_kb('context','LRU').stdout);self.assertIn('New cache behavior',after['items'][0]['body'])
        feedback=json.loads(self.run_kb('feedback','add','--kind','miss','--query','cache concurrency','--note','Missing scenario').stdout)
        self.run_kb('feedback','resolve',feedback['id'],'--card',cid,'--note','Verified updated scope')
        self.run_kb('similar','--card',cid);self.run_kb('similar','--query','cache');self.run_kb('health','scan');self.run_kb('report');self.run_kb('view')
        self.run_kb('lint','--index','--no-symbols')

    def test_draft_does_not_overwrite_or_activate(self):
        self.draft()
        original = next(self.data.glob('packs/*/cards/**/*.md')).read_bytes()
        self.run_kb('draft', str(self.payload), expect=1)
        self.assertEqual(original, next(self.data.glob('packs/*/cards/**/*.md')).read_bytes())
        p = json.loads(self.payload.read_text()); p['status'] = 'active'; self.payload.write_text(json.dumps(p))
        self.run_kb('draft', str(self.payload), expect=1)

    def test_search_is_read_only_and_backup_retains_events(self):
        self.draft()
        self.run_kb('search', 'LRU', '--status', 'all')
        self.assertFalse(list(self.data.glob('events/usage/*.jsonl')))
        (self.data / 'repos.local.yaml').write_text('repos: {private: /private/only-local}')
        backup = self.base / 'backup.zip'
        self.run_kb('bundle', '--out', str(backup))
        with zipfile.ZipFile(backup) as z:
            self.assertNotIn('repos.local.yaml', z.namelist())
            self.assertTrue(any(n.startswith('packs/general/cards/') for n in z.namelist()))
            z.extractall(self.base / 'migrated')
        self.data = self.base / 'migrated'
        self.run_kb('lint', '--no-symbols')

    def test_root_discovery_and_missing_root(self):
        self.run_kb('search', 'x', root=False, expect=1)
        self.data = self.base / '.kb'
        self.init()
        nested = self.base / 'project/sub'; nested.mkdir(parents=True)
        result = self.run_kb('doctor', root=False, cwd=nested)
        self.assertTrue(json.loads(result.stdout)['ok'])


    def test_installed_prd_flow_is_self_contained(self):
        self.init();source=self.base/'prd.md';source.write_text('# Checkout\n## 提交\n允许用户提交。\n',encoding='utf-8')
        ingested=json.loads(self.run_kb('prd','ingest','checkout','--file',str(source),'--card-prefix','general/business/checkout','--owner','tester').stdout)
        shown=json.loads(self.run_kb('prd','show','checkout').stdout)
        self.assertEqual(ingested['version'],shown['version'])
        sid=shown['sections'][-1]['id']
        todo=json.loads(self.run_kb('prd','todo','add','checkout','--section',sid,'--question','Which role?').stdout)
        self.run_kb('prd','todo','resolve',todo['cardId'],'--answer','Owner only','--by','tester')
        self.run_kb('view','--scene','todos')
        ui=json.loads((self.data/'generated/viewer/data.json').read_text());self.assertEqual('todos',ui['meta']['initialScene']);self.assertIn('reviewSessions',ui)
        self.assertTrue((self.skill/'references/prd.md').is_file())
        self.assertTrue((self.skill/'assets/templates/prd-clean.md').is_file())


    def test_installed_review_rebuild_keeps_human_feedback(self):
        self.draft();self.run_kb('review','build','--scope','draft','--no-symbols')
        template=next((self.data/'generated/review').glob('*/review.template.json'))
        data=json.loads(template.read_text());data['reviewers']=[{'erp':'tester'}]
        for row in data['items']:row.update(action='reject',disposition='retain',comment='补充实际取舍依据')
        result=self.base/'review.json';result.write_text(json.dumps(data))
        self.run_kb('review','apply',str(result))
        queue=json.loads(self.run_kb('review','rework').stdout);row=queue['items'][0]
        payload=dict(row['card'],body=row['body']+'\n已根据实际依据补充取舍说明。\n')
        item={k:row[k] for k in ('cardId','baseRevision','baseContentHash','sourceHash')};item.update(response='核对实际依据并补充取舍说明',card=payload)
        plan=self.base/'rebuild.json';plan.write_text(json.dumps({'items':[item]}))
        self.run_kb('review','rework','--file',str(plan),'--by','tester')
        self.run_kb('view','--scene','review')
        ui=json.loads((self.data/'generated/viewer/data.json').read_text())
        self.assertEqual('staged',ui['reworkQueue'][0]['status'])
        self.assertIn('补充实际取舍依据',ui['reworkQueue'][0]['feedback'][0]['comment'])

if __name__ == '__main__':
    unittest.main(verbosity=2)
