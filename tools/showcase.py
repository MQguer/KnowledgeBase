#!/usr/bin/env python3
"""Generate the static tour from the real workbench. Never use a personal knowledge directory."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT/'skills/knowledge-base/scripts/kb.py'


def build(page, bundle=None):
    # Only synthetic inputs. The optional bundle must keep the same cases and review sessions.
    env = dict(os.environ, USER='demo', USERNAME='demo', LOGNAME='demo')
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp).resolve()/'knowledge-demo'
        def run(*commands):
            subprocess.run([sys.executable, str(ENTRY), '--root', str(directory), *commands],
                           cwd=tmp, env=env, check=True, stdout=subprocess.PIPE)
        run('demo')
        text = (directory/'generated/viewer/index.html').read_text(encoding='utf-8')
        text = text.replace(json.dumps(str(directory), ensure_ascii=False)[1:-1], 'knowledge-demo')
        data = json.loads(text.split('<script id="kb-data" type="application/json">')[1].split('</script>')[0])
        if not data['meta'].get('demo') or not all(c['id'].startswith('demo/') for c in data['cards']):
            raise ValueError('体验页只能包含虚构示例')
        if bundle:
            run('bundle', '--out', str(Path(bundle).resolve()))
            with zipfile.ZipFile(bundle) as archive:
                for name in archive.namelist():
                    if str(directory).encode() in archive.read(name):
                        raise ValueError('示范库中存在绝对目录 ' + name)
        if str(directory) in text or re.search(r'/(Users|home)/[^/]+/|/var/folders/|[A-Z]:\\+Users', text):
            raise ValueError('示范页中存在本机路径')
        page = Path(page)
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(text, encoding='utf-8')
        print('已更新示范页', page, len(data['cards']), '张合成卡片')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default=ROOT/'docs/demo.html')
    parser.add_argument('--bundle', help='另存可使用本页评审结果的配套体验库 ZIP')
    opts = parser.parse_args()
    build(opts.out, opts.bundle)
