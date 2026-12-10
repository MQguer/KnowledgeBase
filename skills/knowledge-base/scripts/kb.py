#!/usr/bin/env python3
"""Portable knowledge skill entry; tools live here, user data lives in --root."""
import argparse
import getpass
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

SKILL = Path(__file__).resolve().parents[1]


def runtime_root():
    bundled = SKILL / 'scripts/runtime'
    if (bundled / 'tools/kb/kbcli').is_dir():
        return bundled
    source = SKILL.parent.parent
    if (source / 'tools/kb/kbcli').is_dir():
        return source
    raise ValueError('运行工具不完整，请重新安装完整 knowledge-base Skill')


def setup():
    import venv
    target = SKILL / '.venv'
    venv.EnvBuilder(with_pip=True).create(target)
    python = target / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    return subprocess.call([str(python), '-m', 'pip', 'install', '-r', str(runtime_root() / 'requirements.txt')])


def dependencies():
    if all(importlib.util.find_spec(n) for n in ('yaml', 'jsonschema')):
        return
    python = SKILL / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if python.exists() and Path(sys.prefix).resolve() != (SKILL / '.venv').resolve():
        os.execv(str(python), [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])
    raise ValueError('缺少依赖；请先运行 python3 "%s" setup' % (SKILL / 'scripts/kb.py'))


def knowledge_root(explicit=None, initialize=False):
    explicit = explicit or os.environ.get('KB_ROOT')
    if explicit:
        result = Path(explicit).expanduser().resolve()
    else:
        result = None
        current = Path.cwd().resolve()
        for parent in (current, *current.parents):
            for candidate in (parent, parent / '.kb'):
                if (candidate / 'core').is_dir() and (candidate / 'packs').is_dir():
                    result = candidate; break
            if result:
                break
        if not result and initialize:
            result = current / '.kb'
    if not result or (not initialize and not ((result / 'core').is_dir() and (result / 'packs').is_dir())):
        raise ValueError('未找到知识目录；请传 --root /path/to/kb，或先 init（默认创建当前目录下 .kb）')
    # Skill files and knowledge contents must have independent lifetimes.
    if result == SKILL or SKILL in result.parents:
        raise ValueError('知识目录不能放在 Skill 安装目录内，请选择独立目录')
    return result


def initialize(root, args):
    parser = argparse.ArgumentParser(prog='kb init')
    parser.add_argument('--pack', default='general')
    parser.add_argument('--prefix')
    opts = parser.parse_args(args)
    prefix = opts.prefix or opts.pack
    if not all(re.fullmatch(r'[a-z0-9][a-z0-9-]*', s) for s in (opts.pack, prefix)):
        raise ValueError('pack/prefix 仅使用小写字母、数字和连字符')
    for rel in ('core/schema/card.schema.yaml', 'core/lint/rules.yaml'):
        dest = root / rel
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(runtime_root() / rel, dest)
    pack = root / 'packs' / opts.pack
    (pack / 'cards').mkdir(parents=True, exist_ok=True)
    config = pack / 'pack.yaml'
    if not config.exists():
        config.write_text(json.dumps({'name': opts.pack, 'idPrefix': prefix, 'version': '1.0.0',
                                      'schemaVersion': '1.0.0'}, indent=2) + '\n', encoding='utf-8')
    for name in ('domains', 'modules', 'tags'):
        path = pack / 'vocab' / (name + '.yaml')
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            path.write_text('values: []\n', encoding='utf-8')
    (root / 'events').mkdir(exist_ok=True)
    print(json.dumps({'root': str(root), 'pack': str(pack), 'cardsCreated': 0}, ensure_ascii=False))
    return 0


def draft(root, args):
    from kbcli import card_write
    parser = argparse.ArgumentParser(prog='kb draft')
    parser.add_argument('payload', help='JSON 文件或 -（标准输入），含卡片字段及 body')
    opts = parser.parse_args(args)
    data = json.load(sys.stdin) if opts.payload == '-' else json.loads(Path(opts.payload).read_text(encoding='utf-8'))
    if not isinstance(data, dict):raise ValueError('草稿 JSON 必须是对象')
    data = dict(data);data['revision'] = 1
    card = card_write.prepare(root, data)
    card_write.stage(root, card, card.fm['owner'], '起草知识卡片')
    print(json.dumps({'cardId': card.id, 'status': 'draft', 'path': card.path, 'next': 'lint'}, ensure_ascii=False))
    return 0


def search(root, args):
    from kbcli import loader, overlay, knowledge
    parser = argparse.ArgumentParser(prog='kb search')
    parser.add_argument('query')
    parser.add_argument('--status', default='active,stale', help='逗号分隔，或 all')
    parser.add_argument('--type')
    parser.add_argument('--work-status', choices=['open', 'closed'])
    parser.add_argument('--product')
    parser.add_argument('--project')
    parser.add_argument('--legacy-patches', action='store_true')
    parser.add_argument('--include-restricted', action='store_true')
    parser.add_argument('--full', action='store_true')
    parser.add_argument('--limit', type=int, default=10)
    opts = parser.parse_args(args)
    tokens = opts.query.casefold().split()
    if not tokens or opts.limit < 1:
        raise ValueError('请提供非空关键词，limit 必须大于零')
    cards, errors = loader.load_cards(str(root))
    cards, meta = overlay.resolve_cards(str(root), cards, opts.project, opts.legacy_patches)
    result = []
    keywords = knowledge.terms(opts.query)
    draft_count = 0
    for c in cards:
        fm = c.fm
        if opts.type and c.type != opts.type:
            continue
        if opts.work_status and fm.get('workStatus') != opts.work_status:
            continue
        if fm.get('acl') == 'restricted' and not opts.include_restricted:
            continue
        products = (fm.get('scope') or {}).get('products') or []
        if opts.product and products and 'all' not in products and opts.product not in products:
            continue
        score, _ = knowledge.match_query(c, opts.query, keywords)
        if not score:
            continue
        if opts.status != 'all' and c.status not in opts.status.split(','):
            draft_count += c.status == 'draft'
            continue
        item = {k: fm.get(k) for k in ('id', 'title', 'type', 'status', 'summary', 'scope', 'validUntil', 'lastReviewedAt', 'reviewIntervalDays', 'workStatus', 'closedAt', 'todoStatus', 'assignee', 'prdRef')}
        item.update(confidence=loader.derive_confidence(fm), path=str(Path(c.path).resolve()), score=score,revision=fm['revision'],contentHash=c.content_hash,requirementStage=fm.get('requirementStage'),warnings=knowledge._warnings(c))
        if opts.full:
            item.update(body=c.body, refs=c.code_refs, evidence=c.evidence_items, relations=c.relations)
        result.append(item)
    result.sort(key=lambda x: (-x['score'], x['id']))
    retrieval={'query':opts.query,'scope':{'statuses':opts.status,'type':opts.type,'product':opts.product,'project':opts.project,'workStatus':opts.work_status,'restrictedIncluded':opts.include_restricted},'outcome':'found' if result else 'unknown','keywords':tokens,'candidateCount':len(result),'truncated':len(result)>opts.limit,'matches':[{'cardId':i['id'],'revision':i['revision'],'contentHash':i['contentHash']} for i in result[:opts.limit]],'limitations':['仅检索知识卡片；未命中不等于系统未实现']}
    if not result and draft_count and opts.status == 'active,stale':
        retrieval['draftHint'] = knowledge.draft_hint(draft_count)
    if errors or meta['issues']:retrieval['limitations'].append('存在解析或覆盖问题，检索范围不完整；请核对输出中的错误')
    print(json.dumps({'items': result[:opts.limit], 'parseErrors': errors, 'overlayIssues': meta['issues'],'retrievalRecord':retrieval},
                     ensure_ascii=False, indent=2, default=str))
    return 0


def bundle(root, args):
    parser = argparse.ArgumentParser(prog='kb bundle')
    parser.add_argument('--out', required=True)
    opts = parser.parse_args(args)
    spec = importlib.util.spec_from_file_location('kb_bundle', runtime_root() / 'tools/bundle.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    print(module.bundle(root, opts.out))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False,
        description='知识基座 Skill：setup/init/draft/search/lint/index/audit/review/view/doctor/bundle，以及 prd 生命周期与原 CLI 维护命令')
    parser.add_argument('--root', help='独立知识目录；也支持 KB_ROOT 或向上查找 .kb')
    parser.add_argument('command', nargs='?')
    opts, rest = parser.parse_known_args(argv)
    if not opts.command:
        parser.print_help(); return 0
    if sys.version_info < (3, 9):
        raise ValueError('需要 Python 3.9 或更新版本')
    if opts.command == 'setup':
        return setup()
    runtime = runtime_root()
    sys.path.insert(0, str(runtime / 'tools/kb'))
    root = knowledge_root(opts.root, initialize=opts.command == 'init')
    if opts.command == 'init':
        return initialize(root, rest)
    dependencies()
    if opts.command in ('draft', 'search', 'bundle'):
        return globals()[opts.command](root, rest)
    from kbcli.cli import main as cli
    return cli(['--root', str(root), opts.command, *rest])


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError) as e:
        print('ERROR: ' + str(e), file=sys.stderr)
        sys.exit(1)
