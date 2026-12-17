#!/usr/bin/env python3
"""Repeat a complete feedback → revision → re-test → restore cycle on a disposable library.

The only approval is a synthetic reviewer in the newly generated fixture. No user data is read.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile

ENTRY = Path(__file__).resolve().parents[2] / 'skills/knowledge-base/scripts/kb.py'


def run(entry):
    checks = []
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix='kb-journey-') as tmp:
        base = Path(tmp)
        root = base / '体验 库'
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        env.pop('KB_ROOT', None)

        def cli(*args, raw=False, status=0):
            process = subprocess.run([sys.executable, str(entry), '--root', str(root), *map(str, args)],
                                     cwd=base, capture_output=True, encoding='utf-8', env=env)
            if process.returncode != status:
                raise RuntimeError(str(args)+'\n'+process.stdout+'\n'+process.stderr)
            return process.stdout.strip() if raw else json.loads(process.stdout)

        def check(label, condition):
            if not condition:
                raise AssertionError(label)
            checks.append(label)

        def digest(file):
            return hashlib.sha256(file.read_bytes()).hexdigest()

        def read(path):
            return json.loads(path.read_text(encoding='utf-8'))

        page = Path(cli('demo', raw=True))
        ready = time.perf_counter() - start
        check('体验库可直接打开', page.is_file() and (root / '.kb-demo').is_file())
        doc = read(page.with_name('data.json'))
        check('来源章节对照', len(doc['materialReader']['handbook']['history']) == 2)
        cid = 'demo/office/travel/invoice'
        live = root / next(c['citation']['path'] for c in doc['cards'] if c['id'] == cid)
        initial = digest(live)
        check('正式检索保留未命中', not cli('search', '数电票')['items'])
        check('按变化定位章节', len(cli('material', 'compare', 'handbook', '--changed-only')['items']) == 1)
        check('能查看旧版原文', '数电票' not in cli('material', 'show', 'handbook', '--version', 'v0001',
                                                       '--section', '电子发票')['sections'][0]['text'])
        rows = cli('cases', 'run', '--preview', '--card', cid, '--check')
        summary = rows['summary']
        check('两题命中，一题改善', (summary['total'], summary['passed'], summary['improved'],
                                    summary['regressed']) == (3, 2, 1, 0))
        row = next(r for r in rows['items'] if r['query'] == '数电票')
        check('保留原始检索现场', next(f for f in cli('feedback', 'list')['items']
                                     if f['id'] == row['feedbackId'])['trace']['outcome'] == 'unknown')
        cli('cases', 'judge', row['id'], '--by', 'demo', '--verdict', 'fail',
            '--answer', '模拟旧答复：没有对应票种。', '--fingerprint', row['live']['fingerprint'])
        session = next(s for s in doc['reviewSessions'] if s['key'] == 'revisions')
        form = read(Path(session['directory']) / 'review.template.json')
        check('演练只涉及示例发票卡', [i['cardId'] for i in form['items']] == [cid])
        form['reviewers'] = [{'erp': 'demo'}]
        item = form['items'][0]
        item.update(action='approve', checks=dict.fromkeys(item['checks'], True), comment='虚构场景测试')
        result = base / 'decision.json'
        result.write_text(json.dumps(form, ensure_ascii=False), encoding='utf-8')
        cli('review', 'apply', result, '--dry-run')
        check('预演和预检未改动正式卡', digest(live) == initial)
        cli('review', 'apply', result)
        refreshed = cli('cases', 'run', '--check')
        check('模拟通过后正式检索命中', cli('search', '数电票')['items'][0]['id'] == cid)
        check('只标记受影响回答过时', refreshed['summary']['answerOutdated'] == 1)
        check('旧版可追溯', initial in [digest(p) for p in (root/'revisions/archive').rglob('previous.md')])
        cli('cases', 'judge', row['id'], '--by', 'demo', '--verdict', 'pass',
            '--answer', row['expectedAnswer'])
        cli('feedback', 'resolve', row['feedbackId'], '--by', 'demo', '--note', '虚构问答核对', '--card', cid)
        check('关闭反馈并保留记录', not cli('feedback', 'list', '--open')['items'])
        check('评审落地后正式版本已更新', digest(live) != initial)
        last = digest(live)
        cli('review', 'apply', result, status=1)
        check('重复应用未改写', last == digest(live))
        archive = base / 'backup.zip'
        cli('bundle', '--out', archive, raw=True)
        root = base / '还原后的知识库'
        with zipfile.ZipFile(archive) as pack:
            pack.extractall(root)
        final = cli('cases', 'run', '--check')['summary']
        check('迁移后复测结果一致', final['passed'] == final['total'] == 3 and final['answerPassed'] == 1)
        check('迁移后可重建索引和工作台', Path(cli('wiki')['index']).is_file() and
              Path(cli('view', raw=True)).is_file())
    return {'fixture': 'demo · 虚构评审与回答，仅验证流程', 'version': cli_version(entry),
            'readySeconds': round(ready, 3), 'elapsedSeconds': round(time.perf_counter()-start, 3),
            'initialPassed': summary['passed'], 'previewPassed': summary['previewPassed'],
            'restoredPassed': final['passed'], 'total': final['total'], 'checks': checks}


def cli_version(entry):
    return subprocess.check_output([sys.executable, str(entry), 'version'], encoding='utf-8').strip()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--entry', type=Path, default=ENTRY, help='unpacked skill scripts/kb.py')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    report = run(args.entry.resolve())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.out:
        args.out.parent.mkdir(exist_ok=True, parents=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
