#!/usr/bin/env python3
"""Knowledge tool behavior tests; all writes stay in temporary copies."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from kbcli import events, index, lint, loader, ops, overlay, review
from fixtures import populate_fixture

ROOT = Path(__file__).resolve().parents[2]
CID = 'kb/access/authorization/access-model'
spec = importlib.util.spec_from_file_location('viewer', ROOT / 'tools/card-viewer/build.py')
viewer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(viewer)


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='kb-regression-')
        self.addCleanup(self.temp.cleanup)
        self.root = str(Path(self.temp.name) / 'kb')
        populate_fixture(self.root)

    def cards(self):
        return loader.load_cards(self.root)[0]

    def card(self):
        return next(c for c in self.cards() if c.id == CID)

    def write(self, fm, body=None):
        c = self.card()
        Path(c.path).write_text(loader.dump_card(fm, c.body if body is None else body))

    def payload(self):
        _, base, _ = review.build(self.root, 'card:' + CID)
        p = json.loads(Path(base, 'review.template.json').read_text())
        p['reviewers'] = [{'erp': self.card().fm['owner']}]
        p['items'][0]['action'] = 'approve'
        p['items'][0]['checks'] = dict.fromkeys(review.CHECK_KEYS, True)
        return p

    def apply(self, payload, **kwargs):
        p = Path(self.temp.name, 'review.json')
        p.write_text(json.dumps(payload))
        return review.apply(self.root, str(p), **kwargs)

    def test_confidence_only_moves_down(self):
        fm = {'evidence': {'items': [{'kind': 'code', 'status': 'valid'}]}, 'confidenceOverride': 'high'}
        self.assertEqual('medium', loader.derive_confidence(fm))
        fm['evidence']['items'].append({'kind': 'test', 'status': 'valid'})
        fm['confidenceOverride'] = 'low'
        self.assertEqual('low', loader.derive_confidence(fm))

    def test_review_checks_revision(self):
        p = self.payload(); p['items'][0]['baseRevision'] = 999
        self.assertEqual(1, self.apply(p)['conflict'])

    def test_review_requires_existing_session(self):
        p = self.payload(); p['sessionId'] = 'unknown'
        with self.assertRaises(SystemExit):
            self.apply(p)

    def test_review_replay_does_not_write(self):
        p = self.payload(); old = self.card().fm['revision']
        self.assertEqual(1, self.apply(p)['applied'])
        self.assertEqual(old + 1, self.card().fm['revision'])
        self.assertEqual(1, self.apply(p)['conflict'])

    def test_review_preserves_plain_body_and_event_hash(self):
        c = self.card()
        Path(c.path).write_text('---\n' + yaml.safe_dump(c.fm, allow_unicode=True) + '---\nPlain body without a leading blank line.')
        before = self.card().body
        self.assertEqual(1, self.apply(self.payload())['applied'])
        self.assertEqual(before, self.card().body)
        self.assertEqual(self.card().content_hash, events.read_events(self.root, CID)[-1]['afterHash'])

    def test_review_rejects_archived_and_invalid_card(self):
        fm = dict(self.card().fm); fm['status'] = 'archived'; self.write(fm)
        self.assertEqual(1, self.apply(self.payload())['invalid'])
        fm['status'] = 'draft'; fm['title'] = ''; self.write(fm)
        self.assertEqual(1, self.apply(self.payload())['invalid'])

    def test_review_detects_evidence_edit(self):
        p = self.payload(); fm = copy.deepcopy(self.card().fm)
        fm['evidence']['items'][0]['status'] = 'stale'; self.write(fm)
        self.assertEqual(1, self.apply(p)['conflict'])

    def test_review_checks_are_per_card(self):
        c = self.card(); fm = copy.deepcopy(c.fm); fm['id'] = CID + '-other'
        fm['refs']['codeRefs'] = []
        Path(c.path).with_name('other.md').write_text(loader.dump_card(fm, c.body))
        _, _, data = review.build(self.root, 'all')
        self.assertTrue(next(i for i in data['items'] if i['cardId'] == CID)['checks']['refs'])

    def test_restricted_excluded_unless_explicit(self):
        fm = dict(self.card().fm); fm['acl'] = 'restricted'; self.write(fm)
        self.assertFalse(review.build(self.root, 'all')[2]['items'] and
                         any(i['cardId'] == CID for i in review.build(self.root, 'all')[2]['items']))
        self.assertTrue(any(i['cardId'] == CID for i in review.build(self.root, 'all', include_restricted=True)[2]['items']))

    def test_duplicate_id_rejected(self):
        c = self.card(); Path(c.path).with_name('duplicate.md').write_text(Path(c.path).read_text())
        self.assertTrue(any(i.severity == 'error' for i in lint.run_lint(self.root, self.cards())))

    def test_index_detects_corruption_and_missing_files(self):
        index.build_index(self.root, self.cards())
        p = Path(self.root, 'packs/demo/generated/index.yaml')
        d = yaml.safe_load(p.read_text()); d['forward'][CID]['contentHash'] = 'bad'
        p.write_text(yaml.safe_dump(d))
        self.assertTrue(any(i.rule == 'KB-IDX-001' for i in lint.run_lint(self.root, self.cards(), check_index=True)))
        p.unlink()
        self.assertTrue(any(i.rule == 'KB-IDX-001' for i in lint.run_lint(self.root, self.cards(), check_index=True)))

    def test_index_checks_reverse_and_alias(self):
        index.build_index(self.root, self.cards())
        p = Path(self.root, 'packs/demo/generated/reverse.yaml'); p.write_text('reverse: {}\n')
        self.assertTrue(any(i.rule == 'KB-IDX-001' for i in lint.run_lint(self.root, self.cards(), check_index=True)))

    def test_viewer_reads_same_events(self):
        cid = 'kb/platform/logging/structured-logs'
        self.assertEqual(events.read_events(self.root, cid), viewer.load_events(self.root, cid))

    def test_render_unsupported_markdown_terminates(self):
        for directory, module in [('tools/kb', 'kbcli.review'), ('tools/card-viewer', 'build')]:
            code = "import sys;sys.path.insert(0,%r);from %s import render_md;assert 'standalone' in render_md('| standalone')" % (str(ROOT / directory), module)
            subprocess.run([sys.executable, '-c', code], timeout=3, check=True)

    def test_metadata_defaults_and_free_tags(self):
        fm = dict(self.card().fm)
        for k in ('domain', 'module', 'status', 'revision', 'version', 'schemaVersion', 'scope', 'acl', 'reviewIntervalDays'):
            fm.pop(k, None)
        fm['tags'] = ['new-project-tag']; self.write(fm, 'A useful plain paragraph.')
        self.assertEqual('draft', self.card().status)
        self.assertFalse([i.message for i in lint.run_lint(self.root, self.cards()) if i.severity == 'error'])

    def test_ops_increment_revision(self):
        c = self.card(); ops.transition(self.root, CID, 'archived', c.fm['owner'], 'test')
        self.assertEqual(c.fm['revision'] + 1, self.card().fm['revision'])

    def test_overlay_selection_and_override_precedence(self):
        c = self.card()
        for project in ('one', 'two'):
            d = Path(self.root, 'overlays', project, 'cards'); d.mkdir(parents=True)
            fm = dict(c.fm, overrideOf=CID, title=project)
            (d / 'card.md').write_text(loader.dump_card(fm, c.body))
        resolved, _ = overlay.resolve_cards(self.root, self.cards())
        self.assertEqual(c.fm['title'], next(x for x in resolved if x.id == CID).fm['title'])
        resolved, _ = overlay.resolve_cards(self.root, self.cards(), project='one')
        self.assertEqual('one', next(x for x in resolved if x.id == CID).fm['title'])

    def test_patch_conflict_never_changes_view(self):
        d = Path(self.root, 'overlays/one/patches'); d.mkdir(parents=True)
        (d / 'x.yaml').write_text(yaml.safe_dump({'patchOf': CID, 'baseVersion': '0.0.0', 'set': {'title': 'bad'}}))
        resolved, meta = overlay.resolve_cards(self.root, self.cards(), project='one', legacy_patches=True)
        self.assertEqual(self.card().fm['title'], next(x for x in resolved if x.id == CID).fm['title'])
        self.assertTrue(meta['issues'])

    def test_audit_uses_mapped_repo(self):
        repo = Path(self.temp.name, 'business'); repo.mkdir()
        source = repo / 'AccessService.java'; source.write_text('class AccessService {}')
        subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'init', '-q', str(repo)], check=True)
        # Keep this disposable repository independent from workstation post-index hooks.
        subprocess.run(['git', '-C', str(repo), 'config', '--local', 'core.hooksPath', '.git/hooks'], check=True)
        subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(repo), '-c', 'core.hooksPath=/dev/null', '-c', 'user.name=test', '-c', 'user.email=t@t', 'commit', '-qm', 'fixture'], check=True)
        source.write_text('class AccessService { int changed; }')
        hits = index.audit_changed(self.root, self.cards(), repos={'sample-service': str(repo)})
        self.assertIn(CID, [h['cardId'] for h in hits])

    def test_branch_diff_and_provided_files_point_to_same_knowledge(self):
        repo = Path(self.temp.name, 'feature-repo')
        repo.mkdir()
        git = ['git','-C',str(repo),'-c','core.hooksPath=/dev/null','-c','user.name=test','-c','user.email=t@t']
        subprocess.run(git+['init','-q'],check=True)
        subprocess.run(git+['config','--local','core.hooksPath','.git/hooks'],check=True)
        java = repo/'AccessService.java'
        for stage in ('before','after'):
            java.write_text('class AccessService { int '+stage+'; }')
            subprocess.run(git+['add','.'],check=True)
            subprocess.run(git+['commit','-qm',stage],check=True)
        cli = [sys.executable,str(ROOT/'skills/knowledge-base/scripts/kb.py'),'--root',self.root,
               'audit','--repo','sample-service='+str(repo),'--json']
        def matches(*args):
            return json.loads(subprocess.check_output(cli+list(args),text=True))['changed']
        result = matches('--range','HEAD~1...HEAD')
        self.assertEqual(result,matches('--file',java.name))
        self.assertEqual([CID],[row['cardId'] for row in result])
        self.assertTrue(result[0]['refs'])
        self.assertEqual([],matches('--changed'))

    def test_reference_mapping_excludes_prose(self):
        from kbcli.symbols import SymbolIndex
        repo = Path(self.temp.name, 'business'); repo.mkdir()
        (repo / 'notes.md').write_text('config.key and a log keyword')
        symbols = SymbolIndex({'business': str(repo)}).build()
        self.assertEqual(set(), symbols.ref_files('business', 'config', 'config.key'))

    def test_metrics_are_counts_without_score(self):
        index.build_index(self.root, self.cards())
        data = Path(self.root, 'packs/demo/generated/metrics.yaml').read_text()
        self.assertNotIn('valueScore', data)
        self.assertNotIn('tier:', data)
        self.assertIn('usage', data)

    def test_ci_default_root(self):
        index.build_index(self.root, self.cards())
        env = dict(os.environ, PYTHON=sys.executable); env.pop('KB_ROOT', None)
        r = subprocess.run(['bash', str(Path(self.root, 'tools/kb/ci/lint.sh'))], env=env, capture_output=True, text=True)
        self.assertEqual(0, r.returncode, r.stdout + r.stderr)

    def test_bundle_is_portable_and_keeps_review_events(self):
        import zipfile
        bundle_spec = importlib.util.spec_from_file_location('bundle', ROOT / 'tools/bundle.py')
        module = importlib.util.module_from_spec(bundle_spec); bundle_spec.loader.exec_module(module)
        Path(self.root, 'repos.local.yaml').write_text('repos: {private: /private/local/path}')
        archive = module.bundle(self.root, Path(self.temp.name, 'source.zip'))
        with zipfile.ZipFile(archive) as z:
            self.assertNotIn('repos.local.yaml', z.namelist())
            self.assertTrue(any(n.startswith('events/cards/') for n in z.namelist()))
            self.assertIn('packs/demo/vocab/modules.yaml', z.namelist())
            moved = Path(self.temp.name, 'moved'); z.extractall(moved)
        cards, errors = loader.load_cards(str(moved))
        self.assertFalse(errors)
        self.assertFalse([i for i in lint.run_lint(str(moved), cards) if i.severity == 'error'])
        r = subprocess.run([sys.executable, str(moved / 'tools/kb/kb.py'), '--root', str(moved), 'doctor'], capture_output=True)
        self.assertEqual(0, r.returncode)

    def test_index_covers_another_pack(self):
        c = self.card(); pack = Path(self.root, 'packs/other'); pack.mkdir()
        (pack / 'pack.yaml').write_text('name: other\nidPrefix: other\nversion: 1.0.0\n')
        (pack / 'cards').mkdir()
        fm = dict(c.fm, id='other/access/authorization/card')
        (pack / 'cards/card.md').write_text(loader.dump_card(fm, c.body))
        index.build_index(self.root, self.cards())
        (pack / 'generated/alias.yaml').write_text('aliases: {missing: nonexistent}\n')
        self.assertTrue(any(i.rule == 'KB-IDX-001' and i.card == 'other' for i in lint.run_lint(self.root, self.cards(), check_index=True)))

    def test_override_is_shared_by_viewer_and_review(self):
        d = Path(self.root, 'overlays/one/cards'); d.mkdir(parents=True)
        c = self.card(); fm = dict(c.fm, title='Project title', overrideOf=CID)
        (d / 'card.md').write_text(loader.dump_card(fm, c.body))
        visible = next(x for x in viewer.scan(self.root, project='one')[0] if x['id'] == CID)
        self.assertEqual('Project title', visible['title'])
        _, base, data = review.build(self.root, 'card:' + CID, project='one')
        self.assertEqual('Project title', data['items'][0]['title'])
        payload = json.loads(Path(base, 'review.template.json').read_text())
        payload['reviewers'] = [{'erp': fm['owner']}]; payload['items'][0]['action'] = 'approve'
        self.assertEqual(1, self.apply(payload)['applied'])
        self.assertEqual('active', loader.parse_card(str(d / 'card.md'))[0]['status'])
        self.assertEqual('draft', self.card().status)

    def test_inline_data_preserves_script_like_text(self):
        c = self.card(); fm = dict(c.fm, summary='Text </script> <example>')
        self.write(fm)
        html, _, _ = review.build(self.root, 'card:' + CID)
        import re
        data = re.search(r'<script id="kb-data" type="application/json">(.*?)</script>', Path(html).read_text(), re.S).group(1)
        self.assertEqual(fm['summary'], json.loads(data)['items'][0]['summary'])

    def test_ui_explicit_selection_and_boolean_properties(self):
        p = Path(self.temp.name, 'page.html'); p.write_text(review.PAGE)
        subprocess.run(['node', str(ROOT / 'tools/kb/review-ui-test.js'), str(p)], check=True, capture_output=True, text=True)


    def test_review_page_exposes_export_state(self):
        html, base, data = review.build(self.root, 'card:' + CID)
        text = Path(html).read_text(encoding='utf-8')
        self.assertIn('导出到知识库', text)
        self.assertIn('id="export-state"', text)
        self.assertIn("'review-'+DATA.meta.sessionId+'.json'", text)
        for marker in ('segmented', 'purpose-notice', 'export-result', 'fill-dot', '复制提示语'):
            self.assertIn(marker, text)
        hint = data['meta']['exportHint']
        self.assertTrue(hint.endswith(os.path.join('generated', 'review', 'exports')))
        self.assertTrue(os.path.isdir(hint))

    def test_review_build_splits_knowledge_and_requirements(self):
        path = Path(self.root, 'packs/perf/cards/access/authorization/requirement-demo.md')
        path.parent.mkdir(parents=True, exist_ok=True)
        fm = {'id': 'perf/access/authorization/requirement-demo', 'type': 'requirement',
              'title': '需求示例', 'summary': '示例', 'owner': 'owner', 'domain': 'access',
              'module': 'authorization', 'status': 'draft', 'workStatus': 'open',
              'refs': {'codeRefs': []},
              'evidence': {'items': [{'kind': 'doc', 'ref': 'doc.md', 'status': 'valid'}]}}
        path.write_text(loader.dump_card(fm, '## 需求说明\n示例。\n'))
        _, _, knowledge = review.build(self.root, 'draft', purpose='knowledge')
        _, _, requirements = review.build(self.root, 'draft', purpose='requirements')
        self.assertFalse(any(i['type'] == 'requirement' for i in knowledge['items']))
        self.assertTrue(requirements['items'])
        self.assertTrue(all(i['type'] == 'requirement' for i in requirements['items']))
        self.assertEqual('requirements', requirements['meta']['purpose'])

    def test_latest_export_picks_newest_valid_session(self):
        from unittest import mock
        _, base, data = review.build(self.root, 'card:' + CID)
        session = data['meta']['sessionId']
        exports = Path(self.root, 'generated/review/exports')
        exports.mkdir(parents=True, exist_ok=True)
        old = exports / 'review-old.json'
        old.write_text(json.dumps({'schemaVersion': review.SCHEMA_VERSION, 'sessionId': session, 'reviewers': [{'erp': 'owner'}], 'items': [{'cardId': CID, 'action': 'needsChange', 'comment': 'Revise'}]}), encoding='utf-8')
        os.utime(old, (1, 1))
        stale = exports / 'review-stale.json'
        stale.write_text(json.dumps({'sessionId': '20200101000000-deadbeef', 'items': []}), encoding='utf-8')
        new = exports / 'review-new.json'
        new.write_text(json.dumps({'schemaVersion': review.SCHEMA_VERSION, 'sessionId': session, 'reviewers': [{'erp': 'owner'}], 'items': [{'cardId': CID, 'action': 'needsChange', 'comment': 'Revise'}]}), encoding='utf-8')
        with mock.patch('os.path.expanduser', side_effect=lambda p: p.replace('~', self.temp.name)):
            self.assertEqual(os.path.realpath(str(new)), os.path.realpath(review.latest_export(self.root)))
            old.unlink(); new.unlink()
            self.assertIsNone(review.latest_export(self.root), 'unknown session ids must not be applied')
        self.assertTrue(str(base).endswith(session))


    def test_latest_export_ignores_drafts_templates_and_non_object_json(self):
        from unittest import mock
        _, _, data = review.build(self.root, 'card:' + CID)
        session=data['meta']['sessionId'];exports=Path(self.root,'generated/review/exports')
        result={'schemaVersion':review.SCHEMA_VERSION,'sessionId':session,'reviewers':[{'erp':'owner'}],'items':[{'cardId':CID,'action':'needsChange','comment':'Revise'}]}
        actual=exports/'review-result.json';actual.write_text(json.dumps(result));os.utime(actual,(1,1))
        for name,payload in [('review-draft.json',dict(result,kind='review-draft')),('review-autosave.json',dict(result,kind='review-autosave')),('review-template.json',dict(result,items=[{'cardId':CID,'action':None}]))]:
            (exports/name).write_text(json.dumps(payload))
        with mock.patch('os.path.expanduser',side_effect=lambda p:p.replace('~',self.temp.name)):
            self.assertEqual(str(actual),review.latest_export(self.root))
            for value in ([],None,'text',42):
                (exports/'other.json').write_text(json.dumps(value))
                self.assertEqual(str(actual),review.latest_export(self.root))

    def test_body_warns_cross_module_prose(self):
        c = self.card()
        self.write(dict(c.fm), c.body + '\n具体规则见子模块「指标库」。\n')
        issues = lint.run_lint(self.root, self.cards())
        self.assertTrue(any(i.rule == 'KB-BODY-003' and i.severity == 'warn' and i.card == CID for i in issues))

    def test_body_warns_analysis_process_prose(self):
        c = self.card()
        self.write(dict(c.fm), c.body + '\n以上是本次分析过程。\n')
        issues = lint.run_lint(self.root, self.cards())
        self.assertTrue(any(i.rule == 'KB-BODY-003' and i.card == CID for i in issues))


if __name__ == '__main__':
    unittest.main(verbosity=2)
