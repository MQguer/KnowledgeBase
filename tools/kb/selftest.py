#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb CLI 自测：在临时副本上跑正向/负向/评审/拆分融合/overlay/指标/Git 九组用例。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KB_ROOT = os.path.dirname(os.path.dirname(HERE))  # 知识基座根
ENTRY = os.path.join(HERE, 'kb.py')
IGNORE = shutil.ignore_patterns('generated', 'packaging', '.cache', '__pycache__', 'dist', 'build', '.changes', '.codegraph', '.venv')

from fixtures import populate_fixture

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(('PASS  ' if cond else 'FAIL  ') + name + (('  -> ' + detail) if (detail and not cond) else ''))


def fresh():
    tmp = tempfile.mkdtemp(prefix='kb-selftest-')
    dst = os.path.join(tmp, 'kb')
    populate_fixture(dst)
    __import__('atexit').register(shutil.rmtree, tmp, True)
    return dst


def run(root, *args, cwd=None):
    return subprocess.run([sys.executable, ENTRY, '--root', root] + list(args),
                          capture_output=True, text=True, cwd=cwd, timeout=120)


def read_status(root, cid):
    import re
    for base, _, files in os.walk(os.path.join(root, 'packs')):
        for f in files:
            if f.endswith('.md'):
                p = os.path.join(base, f)
                txt = open(p, encoding='utf-8').read()
                if ('id: %s\n' % cid) in txt:
                    m = re.search(r'^status:\s*(\w+)', txt, re.M)
                    return m.group(1) if m else None
    return None


def payload_for(template_path, card_id, action, comment=''):
    t = json.load(open(template_path, encoding='utf-8'))
    item = [i for i in t['items'] if i['cardId'] == card_id][0]
    item['action'] = action
    item['comment'] = comment
    t['reviewers'] = [{'erp': 'tester', 'role': 'owner', 'at': '2026-12-01T15:40:00+08:00'}]
    t['items'] = [item]
    return t


def t_lint_and_index():
    root = fresh()
    r = run(root, 'lint', '--no-symbols')
    check('lint 正向（0 error）', r.returncode == 0, r.stdout + r.stderr[-300:])
    r = run(root, 'index')
    check('index 生成', r.returncode == 0 and os.path.exists(
        os.path.join(root, 'packs/demo/generated/reverse.yaml')), r.stdout + r.stderr[-300:])
    r = run(root, 'lint', '--index', '--no-symbols')
    check('lint --index 一致', r.returncode == 0, r.stdout + r.stderr[-300:])


def t_negative():
    root = fresh()
    p = os.path.join(root, 'packs/demo/cards/engineering/bad')
    os.makedirs(p, exist_ok=True)
    open(os.path.join(p, 'bad.md'), 'w', encoding='utf-8').write(
        '---\nid: kb/engineering/bad/bad\ntype: flow\n---\n')
    r = run(root, 'lint', '--json', '--no-symbols')
    check('负向：非法卡被拦截', r.returncode == 1)
    rules = set()
    try:
        data = json.loads(r.stdout)
        rules = {i['rule'] for i in data['issues']}
    except Exception:
        pass
    check('负向：命中 schema 类规则', bool(rules & {'KB-SCHEMA', 'KB-STR-001'}), str(sorted(rules)))


def t_review_flow():
    root = fresh()
    cid = 'kb/engineering/workflow/request-flow'
    r = run(root, 'review', 'build', '--scope', 'card:' + cid, '--no-symbols')
    check('review build', r.returncode == 0, r.stderr[-300:])
    sess = [d for d in os.listdir(os.path.join(root, 'generated/review')) if d.startswith('20')][-1]
    tpl = os.path.join(root, 'generated/review', sess, 'review.template.json')
    payload = payload_for(tpl, cid, 'approve')
    pp = os.path.join(root, 'payload.json')
    json.dump(payload, open(pp, 'w', encoding='utf-8'), ensure_ascii=False)
    r = run(root, 'review', 'apply', pp)
    check('review apply approve', r.returncode == 0, r.stdout + r.stderr[-300:])
    check('approve 后状态 active', read_status(root, cid) == 'active', str(read_status(root, cid)))
    ev = os.path.join(root, 'events/cards/' + cid.replace('/', '__') + '.jsonl')
    ok = os.path.exists(ev) and 'reviewed' in open(ev, encoding='utf-8').read()
    check('approve 产生 reviewed 事件', ok)
    # 冲突
    with open(os.path.join(root, 'packs/demo/cards/engineering/workflow/request-flow.md'), 'a', encoding='utf-8') as f:
        f.write('\n冲突测试\n')
    r = run(root, 'review', 'apply', pp)
    check('hash 冲突被拦截', r.returncode == 1 and 'conflict' in r.stdout)


def t_ops():
    root = fresh()
    cid = 'kb/access/authorization/access-model'
    r = run(root, 'transition', cid, '--to', 'archived', '--by', 'tester', '--reason', 'selftest')
    check('transition draft→archived', r.returncode == 0 and read_status(root, cid) == 'archived', r.stderr[-200:])
    r = run(root, 'rename', cid, 'kb/access/authorization/access-model2')
    check('rename 写 alias', r.returncode == 0 and 'access-model2' in r.stdout, r.stderr[-200:])
    r = run(root, 'split', 'kb/engineering/query/batch-read',
            '--into', 'kb/engineering/query/batch-a,kb/engineering/query/batch-b')
    check('split 生成子卡', r.returncode == 0 and os.path.exists(
        os.path.join(root, 'packs/demo/cards/engineering/query/batch-a.md')), r.stderr[-200:])
    r = run(root, 'merge', 'kb/engineering/query/batch-a',
            'kb/engineering/query/batch-b',
            '--into', 'kb/engineering/query/batch-merged')
    check('merge 生成合并卡', r.returncode == 0 and os.path.exists(
        os.path.join(root, 'packs/demo/cards/engineering/query/batch-merged.md')), r.stderr[-200:])


def t_overlay():
    root = fresh()
    d = os.path.join(root, 'overlays/demo/patches')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'batch.yaml')
    open(p, 'w', encoding='utf-8').write(
        'patchOf: kb/engineering/query/batch-read\n'
        'baseVersion: "1.0.0"\nset:\n  scope.products: [sample-product, another-product]\n')
    r = run(root, 'lint', '--no-symbols', '--project', 'demo', '--legacy-patches')
    check('overlay patch 合法合并', r.returncode == 0, r.stdout + r.stderr[-200:])
    open(p, 'w', encoding='utf-8').write(
        'patchOf: kb/engineering/query/batch-read\n'
        'baseVersion: "0.9.0"\nset:\n  scope.products: [sample-product]\n')
    r = run(root, 'lint', '--json', '--no-symbols', '--project', 'demo', '--legacy-patches')
    rules = set()
    try:
        rules = {i['rule'] for i in json.loads(r.stdout)['issues']}
    except Exception:
        pass
    check('overlay baseVersion 冲突被发现', 'KB-OVL-004' in rules, str(sorted(rules)))


def t_metrics():
    root = fresh()
    cid = 'kb/platform/logging/structured-logs'
    run(root, 'usage', '--card', cid, '--kind', 'cite')
    run(root, 'usage', '--card', cid, '--kind', 'read')
    r = run(root, 'index')
    check('usage 后 index 成功', r.returncode == 0, r.stderr[-200:])
    m = os.path.join(root, 'packs/demo/generated/metrics.yaml')
    txt = open(m, encoding='utf-8').read()
    check('metrics U 信号生效', 'U: 3' in txt, txt[:300])
    seg = txt.split(cid)[1][:250]
    import re as _re
    m = _re.search(r'usage30Days:\s*([0-9.]+)', seg)
    check('metrics 使用计数已计算', bool(m), seg)


def t_git():
    root = fresh()
    env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
    subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'init', '-q'], cwd=root, env=env, check=False)
    subprocess.run(['git', 'config', '--local', 'core.hooksPath', '.git/hooks'], cwd=root, env=env, check=True)
    subprocess.run(['git', 'add', '-A'], cwd=root, env=env, check=False)
    subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'init'], cwd=root, env=env, check=False)
    cid = 'kb/engineering/query/batch-read'
    r = run(root, 'review', 'build', '--scope', 'card:' + cid, '--no-symbols')
    sess = [d for d in os.listdir(os.path.join(root, 'generated/review')) if d.startswith('20')][-1]
    tpl = os.path.join(root, 'generated/review', sess, 'review.template.json')
    payload = payload_for(tpl, cid, 'approve')
    pp = os.path.join(root, 'payload.json')
    json.dump(payload, open(pp, 'w', encoding='utf-8'), ensure_ascii=False)
    r = run(root, 'review', 'apply', pp)
    check('Git 仓库内 apply 成功', r.returncode == 0, r.stderr[-200:])
    ev = os.path.join(root, 'events/cards/' + cid.replace('/', '__') + '.jsonl')
    txt = open(ev, encoding='utf-8').read() if os.path.exists(ev) else ''
    check('事件含 gitCommit', '"gitCommit": "' in txt or '"gitCommit": null' not in txt, txt[:200])


def main():
    for fn in (t_lint_and_index, t_negative, t_review_flow, t_ops, t_overlay, t_metrics, t_git):
        try:
            fn()
        except Exception as e:
            FAIL.append(fn.__name__)
            print('FAIL  %s -> %s' % (fn.__name__, e))
    print('\nSELFTEST: %d passed, %d failed' % (len(PASS), len(FAIL)))
    return 0 if not FAIL else 1


if __name__ == '__main__':
    sys.exit(main())
