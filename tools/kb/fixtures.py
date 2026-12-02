"""Synthetic test knowledge; contains no project or production facts."""
import datetime
from pathlib import Path
import shutil

import yaml

from kbcli import events, loader

SOURCE = Path(__file__).resolve().parents[2]


def populate_fixture(destination):
    root = Path(destination)
    for directory in ('core/schema', 'core/lint', 'tools/kb/kbcli', 'tools/kb/ci'):
        shutil.copytree(SOURCE / directory, root / directory, ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for name in ('tools/kb/kb.py', 'tools/card-viewer/build.py'):
        dest = root / name; dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / name, dest)
    pack = root / 'packs/demo'
    pack.mkdir(parents=True)
    (pack / 'pack.yaml').write_text('name: demo\nidPrefix: kb\nversion: 1.0.0\n', encoding='utf-8')
    vocab = pack / 'vocab'; vocab.mkdir()
    for name, values in {
        'domains': ['engineering', 'platform', 'access'],
        'modules': ['validation', 'workflow', 'query', 'logging', 'authorization'],
        'tags': [],
    }.items():
        (vocab / (name + '.yaml')).write_text(yaml.safe_dump({'values': values}), encoding='utf-8')
    cases = [
        ('engineering/validation/missing-record', 'pitfall', 'ValidationService#validate',
         ['现象', '根因', '排查路径', '方案', '影响', '验证']),
        ('engineering/workflow/request-flow', 'flow', 'RequestService#submit',
         ['链路步骤', '事务边界', '失败与回滚']),
        ('engineering/workflow/commit-actions', 'decision', 'RequestService#afterCommit',
         ['背景', '备选方案', '取舍', '后续影响']),
        ('engineering/query/batch-read', 'interface', 'QueryService#readBatch',
         ['契约', '内部执行逻辑', '边界与兼容']),
        ('platform/logging/structured-logs', 'rule', 'Logger#record',
         ['结论', '依据', '反例', '怎么校验']),
        ('access/authorization/access-model', 'concept', 'AccessService#getPermissions',
         ['定义', '边界', '与相近概念的区别']),
    ]
    for suffix, kind, ref, sections in cases:
        fm = loader.with_defaults({
            'id': 'kb/' + suffix, 'type': kind, 'title': 'Synthetic ' + kind,
            'summary': 'Synthetic fixture for tool behavior verification.', 'owner': 'tester',
            'refs': {'codeRefs': [{'repo': 'sample-service', 'kind': 'method', 'ref': ref}], 'tests': []},
            'evidence': {'items': [{'kind': 'code', 'ref': 'sample-service:' + ref, 'status': 'valid'}]},
            'relations': [],
        })
        if kind == 'flow':
            fm['relations'] = [{'type': 'dependsOn', 'targetId': 'kb/engineering/workflow/commit-actions'}]
        if kind == 'rule':
            fm.update(status='active', reviewers=['tester'], lastReviewedAt=datetime.date.today().isoformat())
        body = '\n' + '\n\n'.join('## ' + section + '\nSynthetic content.' for section in sections) + '\n'
        path = pack / 'cards' / (suffix + '.md'); path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(loader.dump_card(fm, body), encoding='utf-8')
        card = loader.Card(str(root), str(path), fm, body)
        if kind == 'rule':
            for op, result in (('transition', None), ('reviewed', 'approve')):
                events.append_event(str(root), events.make_event(str(root), card, op, 'draft', 'active',
                                    'tester', 'Synthetic fixture', 'fixture', result=result))
        elif kind == 'interface':
            events.append_event(str(root), events.make_event(str(root), card, 'reviewed', 'draft', 'draft',
                                'tester', 'Synthetic fixture', 'fixture', result='needsChange'))
    return str(root)
