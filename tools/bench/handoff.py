#!/usr/bin/env python3
"""Check an actual browser download against its corresponding portable demo. No live library."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from journey import ENTRY


def fingerprint(root):
    return {p.relative_to(root): hashlib.sha256(p.read_bytes()).digest()
            for p in root.rglob('*') if p.is_file()}


def concurrent_read(apps, roots, published=False):
    """Eight read-only clients of two WSGI mounts. No network or timing claim."""
    before = [fingerprint(r) for r in roots]

    def client(i):
        mount = i % 2
        updated = published and mount == 0
        invoice = 'demo/office/travel/invoice'

        def call(name, status=200, **args):
            body = json.dumps(args).encode()
            environ = {'PATH_INFO': '/tools/' + name, 'REQUEST_METHOD': 'POST',
                       'wsgi.input': io.BytesIO(body), 'CONTENT_LENGTH': str(len(body))}
            codes = []
            payload = b''.join(apps[mount](environ, lambda s, h: codes.append(int(s[:3]))))
            assert codes == [status], (codes, payload)
            return json.loads(payload)

        for _ in range(4):
            assert call('kb_catalog')['cards'] == 4
            hits = call('kb_search', query='数电票')['items']
            assert [h['id'] for h in hits] == ([invoice] if updated else [])
            assert call('kb_source', cardId=invoice, index=0)['version'] == ('v0002' if updated else 'v0001')
            assert call('kb_links', cardId=invoice)['links']
            assert 'error' in call('kb_read', status=400, cardId='demo/office/travel/ticket')

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(client, range(8)))
    assert [fingerprint(r) for r in roots] == before


def verify(entry, archive, decision):
    runtime = entry.resolve().parent / 'runtime'
    sys.path.insert(0, str((runtime if runtime.is_dir() else entry.resolve().parents[3]) / 'tools/kb'))
    from kbcli.gateway import create_app
    with tempfile.TemporaryDirectory(prefix='kb-review-handoff-') as temp:
        root = Path(temp) / '异地体验库'
        with zipfile.ZipFile(archive) as z:
            if '.kb-demo' not in z.namelist():
                raise ValueError('仅适用于虚构示例')
            z.extractall(root)

        def command(*sub):
            result = subprocess.check_output([sys.executable, str(entry.resolve()), '--root', str(root), *sub])
            return json.loads(result)

        frozen = Path(temp) / '旧版只读库'
        shutil.copytree(root, frozen)
        roots = [root, frozen]
        apps = [create_app(path) for path in roots]
        initial = command('search', '数电票', '--sources')
        assert not initial['items'] and initial['sourceLeads']['items'][0]['version'] == 'v0002'
        command('review', 'apply', decision, '--dry-run')
        assert not command('search', '数电票')['items']
        concurrent_read(apps, roots)
        command('review', 'apply', decision)
        concurrent_read(apps, roots, published=True)
        print('两份独立库，8 个模拟客户端，发布前后 320 次进程内 WSGI 调用，读取未改动文件。')
        assert command('search', '数电票')['items'][0]['id'] == 'demo/office/travel/invoice'
        assert command('cases', 'run', '--check')['summary']['passed'] == 3
        print('浏览器导出 → 异地恢复 → 预检 → 应用 → 正式检索命中，复测 3/3。')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path, help='ZIP produced with the demo HTML')
    p.add_argument('decision', type=Path, help='demo-decision.json exported by layout.cjs')
    p.add_argument('--entry', type=Path, default=ENTRY, help='installed scripts/kb.py')
    opts = p.parse_args()
    verify(opts.entry, opts.archive, opts.decision.resolve())
