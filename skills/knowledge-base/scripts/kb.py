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


def setup(args):
    import venv
    parser = argparse.ArgumentParser(prog='kb setup', description='准备本 Skill 独立的 Python 环境')
    parser.add_argument('--wheelhouse', type=Path, help='离线安装所用的本地 .whl 目录')
    opts = parser.parse_args(args)
    wheels = opts.wheelhouse or SKILL / 'wheels'
    offline = []
    if opts.wheelhouse or wheels.exists():
        if not any(wheels.glob('*.whl')):
            raise ValueError('未找到依赖包，请提供与本机 Python 与系统匹配的 .whl 目录')
        offline = ['--no-index', '--find-links', str(wheels.resolve())]
    target = SKILL / '.venv'
    venv.EnvBuilder(with_pip=True).create(target)
    python = target / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    return subprocess.call([str(python), '-m', 'pip', 'install', '--disable-pip-version-check', *offline, '-r', str(runtime_root() / 'requirements.txt')])


def dependencies():
    # Prefer the environment prepared by setup even when the host has older packages.
    python = SKILL / '.venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if python.exists() and Path(sys.prefix).resolve() != (SKILL / '.venv').resolve():
        os.execv(str(python), [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])
    if all(importlib.util.find_spec(n) for n in ('yaml', 'jsonschema')):
        return
    raise ValueError('缺少依赖，请先运行 python3 "%s" setup' % (SKILL / 'scripts/kb.py'))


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


def initialize(root, args, quiet=False):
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
    if not quiet:
        print(json.dumps({'root': str(root), 'pack': str(pack), 'cardsCreated': 0}, ensure_ascii=False))
    return 0


def draft(root, args):
    parser = argparse.ArgumentParser(prog='kb draft')
    parser.add_argument('payload', help='JSON 文件或 -（标准输入），含卡片字段及 body')
    opts = parser.parse_args(args)
    from kbcli import card_write
    data = json.load(sys.stdin) if opts.payload == '-' else json.loads(Path(opts.payload).read_text(encoding='utf-8'))
    if not isinstance(data, dict):raise ValueError('草稿 JSON 必须是对象')
    data = dict(data);data['revision'] = 1
    card = card_write.prepare(root, data)
    card_write.stage(root, card, card.fm['owner'], '起草知识卡片', source='draft')
    print(json.dumps({'cardId': card.id, 'status': 'draft', 'path': card.path, 'next': 'lint'}, ensure_ascii=False))
    return 0


def search(root, args):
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
    parser.add_argument('--out', help='同时写入 JSON，供反馈引用')
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--module')
    parser.add_argument('--requirement')
    parser.add_argument('--period-type')
    parser.add_argument('--environment')
    parser.add_argument('--intent', choices=['all', 'current', 'plan'], default='all')
    parser.add_argument('--related', action='store_true')
    parser.add_argument('--sources', action='store_true', help='另查可见普通资料的最新版原文，不计入正式知识命中')
    opts = parser.parse_args(args)
    from kbcli import loader, overlay, knowledge
    cards, errors = loader.load_cards(str(root))
    cards, meta = overlay.resolve_cards(str(root), cards, opts.project, opts.legacy_patches)
    answer = knowledge.context(str(root), cards, opts.query, module=opts.module, requirement=opts.requirement, product=opts.product,
        environment=opts.environment, period=opts.period_type, status=opts.status, limit=opts.limit,
        include_restricted=opts.include_restricted, kind=opts.type, work_status=opts.work_status,
        intent=opts.intent, related=opts.related, project=opts.project, max_chars=None, with_sources=opts.sources)
    lookup = loader.card_lookup(knowledge._visible(cards, opts.include_restricted))
    result = []
    for hit in answer['items']:
        c = lookup[hit['id']]
        fm = c.fm
        item = {k: fm.get(k) for k in ('id', 'title', 'type', 'status', 'summary', 'scope',
                'validUntil', 'lastReviewedAt', 'reviewIntervalDays', 'workStatus', 'closedAt',
                'todoStatus', 'assignee', 'prdRef', 'requirementStage', 'revision')}
        item.update(confidence=loader.derive_confidence(fm), path=str(Path(c.path).resolve()),
                    score=hit['score'], contentHash=c.content_hash, warnings=hit['warnings'],
                    matchedKeywords=hit['matchedKeywords'], citation=hit['citation'])
        if opts.full:
            item.update(body=c.body, refs=c.code_refs, evidence=c.evidence_items, relations=[r for r in c.relations if r.get('targetId') in lookup])
        if opts.related:
            item['related'] = hit['related']
        result.append(item)
    retrieval = answer['retrievalRecord']
    if errors or meta['issues']:retrieval['limitations'].append('存在解析或覆盖问题，检索范围不完整；请核对输出中的错误')
    payload = json.dumps({'items': result, 'parseErrors': errors, 'overlayIssues': meta['issues'],
                          'retrievalRecord': retrieval, **({'sourceLeads': answer['sourceLeads']} if opts.sources else {})},
                          ensure_ascii=False, indent=2, default=str)
    if opts.out:
        dest = Path(opts.out)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(payload + '\n', encoding='utf-8')
    print(payload)
    return 0


def bundle(root, args):
    parser = argparse.ArgumentParser(prog='kb bundle')
    parser.add_argument('--out', required=True)
    opts = parser.parse_args(args)
    spec = importlib.util.spec_from_file_location('kb_bundle', runtime_root() / 'tools/bundle.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    print(module.bundle(root, opts.out))
    return 0


def runtime_version():
    sys.path.insert(0, str(runtime_root() / 'tools/kb'))
    from kbcli import __version__
    return __version__


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False,
        description='知识基座 · 可离线使用的卡片、评审和检索工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""快速体验    demo [--open]                 在独立目录生成虚构示例
首次使用    setup / init / doctor          准备环境、新建知识库、检查安装
资料沉淀    material / draft / wiki        保存版本、提出草稿、生成主题目录
查询        search / context / similar     查找、组装上下文、发现相似内容
协作        view / review / revise         工作台、人工评审、修订
需求        prd / todo / closeout          需求分析、待办与收尾
维护        feedback / cases / health      收集反馈、复测和来源检查
集成        mcp --config / bundle          多客户端配置和迁移
查看用法    命令 --help                    查看子命令与选项""")
    parser.add_argument('--root', help='独立知识目录；也支持 KB_ROOT 或向上查找 .kb')
    parser.add_argument('command', nargs='?')
    opts, rest = parser.parse_known_args(argv)
    if not opts.command or opts.command == 'help':
        if '--version' in rest:
            print('kb ' + runtime_version()); return 0
        parser.print_help(); return 0
    if sys.version_info < (3, 9):
        raise ValueError('需要 Python 3.9 或更新版本')
    if opts.command == 'setup':
        return setup(rest)
    runtime = runtime_root()
    sys.path.insert(0, str(runtime / 'tools/kb'))
    if opts.command == 'version':
        print('kb ' + runtime_version())
        return 0
    if opts.command == 'demo':
        parser = argparse.ArgumentParser(prog='kb demo', description='独立体验库，模拟评审人 demo')
        parser.add_argument('--open', action='store_true')
        args = parser.parse_args(rest)
        dependencies()
        from kbcli import demo
        from kbcli.cli import main as cli
        root = knowledge_root(opts.root or str(Path.cwd() / 'knowledge-demo'), initialize=True)
        if not (root / '.kb-demo').is_file():
            if root.exists() and any(root.iterdir()):
                raise ValueError('请选择空目录创建体验库，现有内容不会被覆盖')
            initialize(root, ['--pack', 'demo'], quiet=True)
            demo.seed(root)
        return cli(['--root', str(root), 'view'] + (['--open'] if args.open else []))
    if any(flag in rest for flag in ('--help', '-h')) and opts.command != 'init':
        if opts.command in ('draft', 'search', 'bundle'):
            return globals()[opts.command](None, rest)
        dependencies()
        from kbcli.cli import main as cli
        return cli([opts.command, *rest])
    root = knowledge_root(opts.root, initialize=opts.command == 'init')
    if opts.command == 'init':
        return initialize(root, rest)
    if opts.command == 'bundle':
        return bundle(root, rest)
    dependencies()
    if opts.command in ('draft', 'search'):
        return globals()[opts.command](root, rest)
    from kbcli.cli import main as cli
    return cli(['--root', str(root), opts.command, *rest])


if __name__ == '__main__':
    # The wire format for agent input and output is UTF-8, including Windows pipes.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding='utf-8')
    try:
        sys.exit(main())
    except (ValueError, OSError) as e:
        print('ERROR: ' + str(e), file=sys.stderr)
        sys.exit(1)
