#!/usr/bin/env python3
"""Check that the public repository is independent of local-only material."""
import getpass
from html.parser import HTMLParser
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def public_files():
    result = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
                            cwd=ROOT, capture_output=True, check=True)
    return [Path(p.decode()) for p in result.stdout.split(b'\0') if p]


class OfflinePage(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = []
        self.ids = set()
        self.feed(path.read_text(encoding='utf-8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if fields.get('id'):
            self.ids.add(fields['id'])
        if tag in ('a', 'link', 'script', 'img'):
            href = fields.get('href') or fields.get('src') or ''
            if href and not re.match(r'^[a-z]+:', href):
                self.links.append(href)


class RepositoryTests(unittest.TestCase):
    def test_offline_guide_links(self):
        import build_manual
        self.assertEqual((ROOT / 'docs/manual.html').read_text(encoding='utf-8'),
                         build_manual.render(), '请运行 python3 tools/build_manual.py 同步手册')
        pages = {p.name: OfflinePage(p) for p in (ROOT / 'docs').glob('*.html')}
        for name, page in pages.items():
            for href in page.links:
                file, _, section = href.partition('#')
                file = file or name
                self.assertTrue((ROOT / 'docs' / file).is_file(), f'{name} -> {href}')
                if section and file in pages and not section.startswith('/'):
                    self.assertIn(section, pages[file].ids, f'{name} -> {href}')

    def test_local_material_is_not_a_git_candidate(self):
        files = public_files()
        forbidden = {'_local', '.changes', 'packs', 'events', 'generated'}
        old_docs = {'data-model-v1.0.md', 'deployment-design-v1.0.md', 'schema-fields-v1.0.md',
                    'card-templates-v1.0.md', 'VERIFICATION.md'}
        bad = [str(p) for p in files if set(p.parts) & forbidden or p.name in old_docs or p.parts[:2] == ('core', 'vocab')]
        self.assertEqual([], bad)
        for p in files:
            if p.suffix in ('.py', '.md', '.json', '.yaml', '.sh', '.cjs', '.html', '.js', '.css'):
                text = (ROOT / p).read_text(encoding='utf-8')
                self.assertNotIn(getpass.getuser(), text, str(p))
                self.assertIsNone(re.search(r'/Users/[A-Za-z0-9_.-]+/', text), str(p))

    def test_source_bundle_excludes_local_archive(self):
        spec = importlib.util.spec_from_file_location('bundle', ROOT / 'tools/bundle.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp, 'source'); (root / '_local/design').mkdir(parents=True)
            (root / '_local/design/private.md').write_text('local material')
            (root / 'public.txt').write_text('public')
            archive = module.bundle(root, Path(temp, 'source.zip'))
            with zipfile.ZipFile(archive) as z:
                self.assertEqual(['public.txt'], z.namelist())

    def test_markdown_file_links_exist(self):
        for p in public_files():
            if p.suffix != '.md':
                continue
            for href in re.findall(r'\]\(([^)]+)\)', (ROOT / p).read_text(encoding='utf-8')):
                if ':' in href or href.startswith('#') or '$' in href:
                    continue
                target = href.split('#')[0].strip('<>')
                self.assertTrue((ROOT / p.parent / target).exists(), str(p) + ': ' + href)

    def test_backup_restores_business_directories_and_archived_attachments(self):
        spec = importlib.util.spec_from_file_location('bundle', ROOT / 'tools/bundle.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp, 'knowledge')
            contents = {
                'packs/general/cards/design/build/example.md': b'knowledge',
                'packs/general/cards/design/dist/example.md': b'more knowledge',
                'documents/prd/versions/v0001/assets/build/materials.zip': b'archive attachment',
                'documents/prd/versions/v0001/assets/generated/spec.dmg': b'original attachment',
                'events/example.jsonl': b'history', 'revisions/example/card.md': b'pending revision'}
            excluded = ['generated/view/index.html', 'packs/general/generated/index.yaml',
                        '_local/private.md', 'repos.local.yaml', '.env']
            for name, data in {**contents, **dict.fromkeys(excluded, b'local')}.items():
                target = root / name; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(data)
            archive = module.bundle(root, root / 'backup.zip')
            with zipfile.ZipFile(archive) as z:
                self.assertEqual(set(contents), set(z.namelist()))
                restored = Path(temp, 'restored'); z.extractall(restored)
            self.assertEqual(contents, {str(p.relative_to(restored)): p.read_bytes() for p in restored.rglob('*') if p.is_file()})

    def test_workshop_has_paired_demo_and_integrity_list(self):
        from hashlib import sha256
        import json
        import package_kit
        with tempfile.TemporaryDirectory(prefix='kb-kit-') as temp:
            # Archive wiring only. Actual wheel installation is a separate release check.
            folder = Path(temp)
            (folder/'test.whl').write_bytes(b'fixture')
            with zipfile.ZipFile(package_kit.build(folder, folder)) as z:
                manifest = next(p for p in z.namelist() if p.endswith('/SHA256SUMS.txt'))
                prefix = manifest.split('/')[0] + '/'
                files = {}
                for line in z.read(manifest).decode().splitlines():
                    expected, name = line.split('  ', 1)
                    files[name] = z.read(prefix + name)
                    self.assertEqual(expected, sha256(files[name]).hexdigest(), name)
                self.assertEqual(len(z.namelist()), len(files) + 1)
                self.assertTrue({'index.html', 'manual.html', 'report.html', 'knowledge-base/SKILL.md',
                                 'knowledge-demo/.kb-demo', 'knowledge-base/wheels/test.whl'} <= files.keys())
                payload = files['demo.html'].decode().split('<script id="kb-data" type="application/json">')[1]
                sessions = json.loads(payload.split('</script>')[0])['reviewSessions']
                sid = next(r for r in sessions if r['key'] == 'revisions')['data']['meta']['sessionId']
                self.assertIn(f'knowledge-demo/generated/review/{sid}/manifest.json', files)

    def test_clean_public_copy_runs_core_tests(self):
        with tempfile.TemporaryDirectory(prefix='kb-public-copy-') as temp:
            for p in public_files():
                source = ROOT / p
                if source.is_file() and not source.is_symlink():
                    dest = Path(temp) / p; dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, dest)
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
            for script in ('tools/kb/regression.py', 'tools/kb/selftest.py', 'tools/card-viewer/smoke.py'):
                result = subprocess.run([sys.executable, script], cwd=temp, env=env,
                                        capture_output=True, text=True, timeout=120)
                self.assertEqual(0, result.returncode, script + '\n' + result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
