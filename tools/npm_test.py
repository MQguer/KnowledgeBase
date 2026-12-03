#!/usr/bin/env python3
"""Test the actual npm tarball and installed executable without publishing."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NpmDistributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='kb-npm-test-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        builder = ROOT / 'tools/package_npm.py'
        self.assertTrue(builder.exists(), 'Missing npm distribution builder')
        self.env = dict(os.environ, CODEX_HOME=str(self.base / 'codex'),
                        KB_SKILL_PYTHON=sys.executable, PYTHONDONTWRITEBYTECODE='1')
        self.env.pop('KB_ROOT', None)
        self.call([sys.executable, str(builder), '--out', str(self.base / 'dist')])
        package = self.base / 'dist/package'
        packed = self.call(['npm', 'pack', '--json', '--ignore-scripts', '--cache', str(self.base / 'cache'),
                            '--pack-destination', str(self.base)], cwd=package)
        self.tgz = self.base / json.loads(packed.stdout)[0]['filename']
        prefix = self.base / 'global'
        self.call(['npm', 'install', '-g', str(self.tgz), '--prefix', str(prefix), '--offline',
                   '--ignore-scripts', '--no-audit', '--no-fund', '--cache', str(self.base / 'cache')])
        self.bin = prefix / 'bin/kb-skill'
        self.assertTrue(self.bin.exists(), 'npm must link the executable')
        self.skill = self.base / 'codex/skills/knowledge-base'
        self.data = self.base / 'knowledge'

    def call(self, argv, cwd=None, expected=0):
        r = subprocess.run([str(x) for x in argv], cwd=cwd or self.base, env=self.env,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(expected, r.returncode, r.stdout + r.stderr)
        return r

    def run_bin(self, *args, expected=0):
        return self.call([self.bin, *args], expected=expected)

    def install(self):
        self.run_bin('install', '--skip-setup')

    def test_tarball_contains_only_runtime_and_instructions(self):
        with tarfile.open(self.tgz) as t:
            names = t.getnames()
            package = json.load(t.extractfile('package/package.json'))
            self.assertEqual('@gagerain/knowledge-base-skill', package['name'])
            self.assertEqual('MIT', package['license'])
            self.assertIn('package/LICENSE', names)
            self.assertIn('package/skill/LICENSE', names)
            self.assertEqual('https://registry.npmjs.org/', package['publishConfig']['registry'])
            self.assertFalse(package.get('dependencies'))
            self.assertFalse(package.get('scripts'))
            for name in names:
                self.assertFalse(set(Path(name).parts) & {'.venv', 'packs', 'events', 'generated', '.changes'})
                self.assertNotIn('design-v1.0', name)
            self.assertIn('package/skill/scripts/runtime/tools/card-viewer/build.py', names)

    def test_install_is_explicit_and_updates_preserve_environment(self):
        self.run_bin('--help')
        self.assertFalse(self.skill.exists())
        self.install()
        self.assertTrue((self.skill / 'SKILL.md').exists())
        self.run_bin('install', '--skip-setup', expected=1)
        sentinel = self.skill / '.venv/sentinel'; sentinel.parent.mkdir(); sentinel.write_text('keep')
        self.run_bin('install', '--update', '--skip-setup')
        self.assertEqual('keep', sentinel.read_text())

    def test_forwards_cli_and_generates_empty_visualization(self):
        self.install()
        self.run_bin('--root', self.data, 'init')
        self.run_bin('--root', self.data, 'doctor')
        self.run_bin('--root', self.data, 'index', '--no-symbols')
        self.run_bin('--root', self.data, 'lint', '--index', '--no-symbols')
        self.run_bin('--root', self.data, 'view')
        data = json.loads((self.data / 'generated/viewer/data.json').read_text())
        self.assertEqual([], data['cards'])
        self.assertIn(json.loads((ROOT/'npm/package.json').read_text())['version'], self.run_bin('--version').stdout)

    def test_custom_target_and_unrelated_existing_directory(self):
        custom = self.base / 'custom skill'
        custom.mkdir(); (custom / 'notes.txt').write_text('keep')
        self.run_bin('install', '--target', custom, '--update', '--skip-setup', expected=1)
        self.assertEqual('keep', (custom / 'notes.txt').read_text())
        empty = self.base / 'another skill'
        self.run_bin('install', '--target', empty, '--skip-setup')
        self.run_bin('--skill-dir', empty, '--root', self.data, 'init')
        self.assertTrue((self.data / 'packs/general/pack.yaml').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
