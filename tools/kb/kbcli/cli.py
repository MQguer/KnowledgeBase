# -*- coding: utf-8 -*-
"""kb 命令行入口。"""
import argparse
import json
import os
import sys

from . import index as kb_index
from . import lint as kb_lint
from . import loader, __version__
from . import ops as kb_ops
from . import overlay as kb_overlay
from . import review as kb_review
from . import symbols as kb_symbols


def _root(args):
    root = loader.find_root(getattr(args, 'root', None))
    if not root:
        raise SystemExit('未找到知识基座根（需包含 packs/ 与 core/），请用 --root 指定')
    return root


def _symbols(root, args):
    if getattr(args, 'no_symbols', False):
        return None
    repo_root = getattr(args, 'repo_root', None) or os.path.dirname(root)
    repos = loader.repo_mapping(root, repo_root, getattr(args, 'repo', None))
    if not repos:
        print('WARN: 未发现可解析的仓库（--repo-root 或 --repo name=path），引用解析将跳过', file=sys.stderr)
        return None
    idx = kb_symbols.SymbolIndex(repos).build()
    return idx


def cmd_lint(args):
    root = _root(args)
    cards, errors = loader.load_cards(root)
    if getattr(args, 'revisions', False):
        from . import revisions
        pending, pending_errors = revisions.pending(root)
        errors.extend(pending_errors)
        candidates = {c.id: c for c in pending}
        cards = [candidates.get(c.id, c) for c in cards]
    if getattr(args, 'changed', False) or getattr(args, 'staged', False):
        print('INFO: --staged/--changed 兼容参数：当前全量校验卡片（含关系目标）', file=sys.stderr)
    sym = _symbols(root, args)
    issues = kb_lint.run_lint(root, cards, symbols=sym, check_index=getattr(args, 'index', False) and not getattr(args, 'revisions', False),
                              project=getattr(args, 'project', None), legacy_patches=getattr(args, 'legacy_patches', False))
    summary = kb_lint.summarize(issues)
    if errors:
        summary['parseErrors'] = len(errors)
        summary['errors'] = summary.get('errors', 0) + len(errors)
    out = {'root': root, 'cards': len(cards), 'parseErrors': errors,
           'summary': summary, 'issues': [i.as_dict() for i in issues],
           'symbols': None if sym is None else {'repos': sym.known_repos(), 'files': sym.files}}
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        for e in errors:
            print('[parse] %s: %s' % (e['path'], e['error']))
        for i in issues:
            print('[%s] %s %s: %s' % (i.severity.upper(), i.rule, i.card, i.message))
        print('cards=%d errors=%d warnings=%d' % (len(cards), summary['errors'], summary['warnings']))
        if sym is not None:
            print('symbols: repos=%s files=%d' % (','.join(sym.known_repos()), sym.files))
    if summary['errors'] or (args.fail_on_warn and summary['warnings']):
        return 1
    return 0


def cmd_index(args):
    root = _root(args)
    cards, errors = loader.load_cards(root)
    for e in errors:
        print('[parse] %s: %s' % (e['path'], e['error']), file=sys.stderr)
    if errors:
        return 1
    issues = kb_lint.run_lint(root, cards, project=args.project, legacy_patches=args.legacy_patches)
    if any(i.severity == 'error' for i in issues):
        print('索引未更新：请先运行 lint 修复错误', file=sys.stderr)
        return 1
    sym = _symbols(root, args)
    resolved, meta = kb_overlay.resolve_cards(root, cards, args.project, args.legacy_patches)
    results = kb_index.build_index(root, resolved, symbols=sym, overlay_meta=meta)
    print(json.dumps({'root': root, 'packs': results}, ensure_ascii=False, indent=1))
    return 0 if results else 1


def cmd_audit(args):
    root = _root(args)
    cards, _ = loader.load_cards(root)
    repos = loader.repo_mapping(root, args.repo_root, args.repo)
    if args.repo:
        names = {item.split('=',1)[0] for item in args.repo}
        missing = names - repos.keys()
        if missing:
            raise SystemExit('找不到指定的代码仓库目录：'+', '.join(sorted(missing)))
        repos = {name:repos[name] for name in sorted(names)}
    changes = {}
    if not repos and args.revision_range:
        raise SystemExit('请用 --repo 名称=目录 指定要比较分支的代码仓库')
    for name,path in repos.items():
        files = args.file if args.file else kb_index.changed_paths(path,args.revision_range)
        if files is None:
            print('WARN: 仓库无法获取 Git 变化: '+name,file=sys.stderr)
        changes[name] = files or []
    if not repos and not args.file:
        print('WARN: 未配置业务仓库；仅比较卡片与上次评审快照',file=sys.stderr)
    if not repos and args.file:
        print('未配置业务仓库，按文件名与卡片引用查找候选。',file=sys.stderr)
    hits = kb_index.audit_changed(root,cards,changed_files=args.file,repos=repos,changes_by_repo=changes)
    if hits is None:
        print('WARN: 无法获取 Git 变更（知识基座不在 Git 仓库内）', file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({'changed': hits}, ensure_ascii=False, indent=1))
    else:
        for h in hits:
            print('%s <- %s' % (h['cardId'], ', '.join(h['files'])))
            if h.get('conclusion'):print('  待核对：'+h['conclusion'])
        print('受影响卡片: %d' % len(hits))
    return 0


def cmd_review_build(args):
    root = _root(args)
    sym = _symbols(root, args)
    html, base, data = kb_review.build(root, args.scope, symbols=sym, use_index=args.index, project=args.project,
                                     legacy_patches=args.legacy_patches, include_restricted=args.include_restricted,
                                     purpose=getattr(args, 'purpose', None))
    print('评审页：%s' % html)
    print('数据：%s' % os.path.join(base, 'data.json'))
    print('模板：%s' % os.path.join(base, 'review.template.json'))
    print('卡片=%d 会话=%s lint=%s' % (data['meta']['cards'], data['meta']['sessionId'], data['meta']['lint']))
    return 0


def cmd_review_apply(args):
    root = _root(args)
    path = args.file
    if not path and not getattr(args, 'latest', False):
        raise SystemExit('请提供 review.json 路径，或用 --latest 自动定位最新导出')
    if getattr(args, 'latest', False):
        path = kb_review.latest_export(root, getattr(args, 'from_dir', None))
        if not path:
            raise SystemExit('未找到可应用的评审结果：请先在评审页点「导出到知识库」，或用 review apply <文件> 指定路径')
        print('使用最新评审结果：%s' % path)
    report = kb_review.apply(root, path, dry_run=args.dry_run)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    bad = report['conflict'] + report['invalid'] + report['unauthorized'] + report['notFound']
    return 1 if bad else 0


def cmd_doctor(args):
    import importlib.util
    root = _root(args)
    deps = {name: importlib.util.find_spec(name) is not None for name in ('yaml', 'jsonschema')}
    checks = {'python': sys.version.split()[0], 'dependencies': deps,
              'core': os.path.isdir(os.path.join(root, 'core')),
              'packs': os.path.isdir(os.path.join(root, 'packs')),
              'repos': loader.repo_mapping(root)}
    good = sys.version_info >= (3, 9) and all(deps.values()) and checks['core'] and checks['packs']
    print(json.dumps({'ok': good, **checks}, ensure_ascii=False, indent=2))
    return 0 if good else 1


def cmd_view(args):
    import importlib.util
    import webbrowser
    root = _root(args)
    path = os.path.join(os.path.dirname(__file__), '..', '..', 'card-viewer', 'build.py')
    spec = importlib.util.spec_from_file_location('kb_viewer', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    html, _ = module.build(root, args.out or os.path.join(root, 'generated', 'viewer'),
                           args.project, args.legacy_patches, args.include_restricted, args.scene)
    print(html)
    if args.open:
        from pathlib import Path
        webbrowser.open(Path(html).as_uri())
    return 0


def cmd_members(args):
    from . import aggregate
    root = _root(args)
    cards, errors = loader.load_cards(root)
    cards, meta = kb_overlay.resolve_cards(root, cards, args.project)
    if errors or meta['issues']:
        raise SystemExit('卡片或项目覆盖解析失败，请先 lint')
    visible = {c.id: c for c in cards if args.include_restricted or c.fm.get('acl') != 'restricted'}
    card = visible.get(args.card_id)
    if card is None:
        raise SystemExit('卡片不存在或不可见')
    data = aggregate.describe(card, visible, args.recursive)
    data.update(id=card.id, type=card.type, workStatus=card.fm.get('workStatus'))
    if args.candidates and card.type == 'module':
        linked = {m['id'] for m in aggregate.describe(card, visible, True)['members']}
        data['candidates'] = [{'id': c.id, 'title': c.fm.get('title'), 'type': c.type} for c in visible.values()
                              if c.id != card.id and c.id not in linked
                              and c.fm.get('domain') == card.fm.get('domain')
                              and c.fm.get('module') == card.fm.get('module')]
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def cmd_upgrade(args):
    from pathlib import Path
    import datetime
    import shutil
    root = Path(_root(args))
    source = Path(__file__).resolve().parents[3] / 'core/schema/card.schema.yaml'
    target = root / 'core/schema/card.schema.yaml'
    changed = target.read_bytes() != source.read_bytes()
    backup = None
    if changed:
        backup = root / 'generated/schema-upgrades' / datetime.datetime.now().strftime('%Y%m%d%H%M%S%f') / target.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
        shutil.copy2(source, target)
    print(json.dumps({'schemaUpdated': changed, 'backup': str(backup) if backup else None,
                      'next': 'lint --no-symbols; index --no-symbols; view'}, ensure_ascii=False))
    return 0


def build_parser():
    ap = argparse.ArgumentParser(prog='kb', description='知识基座 CLI（工具链）')
    ap.add_argument('--root', help='知识基座根（包含 packs/ 与 core/）')
    sub = ap.add_subparsers(dest='cmd')

    p = sub.add_parser('lint', help='schema/规则/引用/索引校验')
    p.add_argument('--json', action='store_true')
    p.add_argument('--index', action='store_true', help='校验索引一致性')
    p.add_argument('--revisions', action='store_true', help='以待审修订稿代入正式卡校验，不修改正式版')
    p.add_argument('--changed', action='store_true', help='兼容参数；当前全量校验卡片')
    p.add_argument('--staged', action='store_true')
    p.add_argument('--no-symbols', action='store_true')
    p.add_argument('--repo-root', help='仓库父目录（默认知识基座父目录）')
    p.add_argument('--repo', action='append', help='name=path，可重复')
    p.add_argument('--fail-on-warn', action='store_true')
    p.set_defaults(func=cmd_lint)

    p = sub.add_parser('index', help='生成 forward/reverse/alias/queue/metrics')
    p.add_argument('--repo-root'); p.add_argument('--repo', action='append')
    p.add_argument('--no-symbols', action='store_true')
    p.set_defaults(func=cmd_index)

    p = sub.add_parser('audit', help='代码变更 → 受影响卡片')
    inputs = p.add_mutually_exclusive_group()
    inputs.add_argument('--changed', action='store_true', help='检查工作区变更（默认）')
    inputs.add_argument('--range', dest='revision_range', metavar='BASE...HEAD', help='比较分支或两个提交')
    inputs.add_argument('--file', action='append', help='仓库相对文件路径，可重复')
    p.add_argument('--json', action='store_true')
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser('review', help='评审页生成与回写')
    rsub = p.add_subparsers(dest='review_cmd')
    pb = rsub.add_parser('build')
    pb.add_argument('--scope', default='draft', help='draft|stale|active|all|changed|revisions|card:<id>')
    pb.add_argument('--purpose', choices=['knowledge', 'requirements', 'requirements-pre', 'knowledge-review'],
                    help='knowledge=知识草稿；requirements-pre=需求预评审（通过进入开发）；requirements=需求提测（通过关闭）；knowledge-review=正式/待复核知识')
    pb.add_argument('--index', action='store_true')
    pb.add_argument('--no-symbols', action='store_true')
    pb.add_argument('--repo-root'); pb.add_argument('--repo', action='append')
    pb.set_defaults(func=cmd_review_build)
    pa = rsub.add_parser('apply')
    pa.add_argument('file', nargs='?')
    pa.add_argument('--dry-run', action='store_true')
    pa.add_argument('--latest', action='store_true', help='自动定位最新导出（知识库 exports → --from → ~/Downloads）')
    pa.add_argument('--from', dest='from_dir', help='额外搜索目录')
    pa.set_defaults(func=cmd_review_apply)

    pr = rsub.add_parser('rework',help='列出保留的评审问题，或按意见批量暂存重建稿')
    pr.add_argument('--file');pr.add_argument('--by',default=__import__('getpass').getuser());pr.add_argument('--dry-run',action='store_true');pr.add_argument('--include-restricted',action='store_true')
    def rework_command(a):
        from . import rework
        result=rework.rebuild(_root(a),json.loads(open(a.file,encoding='utf-8').read()),a.by,a.dry_run,a.include_restricted) if a.file else rework.queue(_root(a),a.include_restricted)
        print(json.dumps(result,ensure_ascii=False,indent=2,default=str));return 0
    pr.set_defaults(func=rework_command)

    p = sub.add_parser('transition', help='状态迁移（active 需人工评审；关闭需求重开用 reopen）')
    p.add_argument('card_id'); p.add_argument('--to', required=True)
    p.add_argument('--by', default=__import__('getpass').getuser()); p.add_argument('--reason', default='manual')
    p.add_argument('--by-human', action='store_true'); p.add_argument('--replacement')
    p.set_defaults(func=lambda a: print(kb_ops.transition(_root(a), a.card_id, a.to, a.by, a.reason, a.by_human, a.replacement)) or 0)

    p = sub.add_parser('members', help='聚合成员、反向引用及模块遗漏候选（只读）')
    p.add_argument('card_id'); p.add_argument('--recursive', action='store_true')
    p.add_argument('--candidates', action='store_true')
    p.add_argument('--project'); p.add_argument('--include-restricted', action='store_true')
    p.set_defaults(func=cmd_members)

    p = sub.add_parser('reopen', help='重新打开已关闭需求，恢复 draft/open')
    p.add_argument('card_id'); p.add_argument('--reason', required=True)
    p.add_argument('--by', default=__import__('getpass').getuser())
    p.set_defaults(func=lambda a: print(kb_ops.reopen(_root(a), a.card_id, a.by, a.reason)) or 0)

    p = sub.add_parser('upgrade', help='更新知识目录 Schema（保留旧文件备份，不改卡片）')
    p.set_defaults(func=cmd_upgrade)

    p = sub.add_parser('rename', help='重命名卡片 id（写 aliases）')
    p.add_argument('card_id'); p.add_argument('new_id')
    p.set_defaults(func=lambda a: print(kb_ops.rename(_root(a), a.card_id, a.new_id)) or 0)

    p = sub.add_parser('split', help='拆分卡片（子卡为副本，内容需人工整理）')
    p.add_argument('card_id'); p.add_argument('--into', required=True, help='逗号分隔的新 id')
    p.add_argument('--title', action='append', help='子卡标题，可重复')
    p.set_defaults(func=lambda a: print(kb_ops.split(_root(a), a.card_id, [x for x in a.into.split(',') if x], a.title)) or 0)

    p = sub.add_parser('merge', help='融合同类型卡片')
    p.add_argument('ids', nargs='+'); p.add_argument('--into', required=True)
    p.add_argument('--title')
    p.set_defaults(func=lambda a: print(kb_ops.merge(_root(a), a.ids, a.into, a.title)) or 0)

    p = sub.add_parser('usage', help='记录卡片使用事件（供 metrics 使用）')
    p.add_argument('--card', required=True); p.add_argument('--kind', choices=['read', 'cite'], default='read')
    p.add_argument('--source', default='cli')
    p.set_defaults(func=lambda a: print(kb_ops.record_usage(_root(a), a.card, a.kind, a.source)) or 0)

    p = sub.add_parser('doctor', help='检查依赖、目录与本地仓库映射')
    p.add_argument('--json', action='store_true')
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser('view', help='生成离线工作台')
    p.add_argument('--scene',choices=['browse','review','todos','documents','maintenance'],default='browse')
    p.add_argument('--out'); p.add_argument('--open', action='store_true')
    p.add_argument('--include-restricted', action='store_true')
    p.set_defaults(func=cmd_view)

    from . import workflow
    workflow.register(sub, _root, _symbols)
    from . import material_cli
    material_cli.register(sub, _root)
    def mcp_command(args):
        from . import mcp
        return mcp.serve(_root(args), args.project, args.config or bool(args.client), args.client or 'json')
    p = sub.add_parser('mcp', help='通过标准输入输出提供只读 MCP 工具，不开放网络端口')
    p.add_argument('--config', action='store_true', help='输出客户端配置示例')
    p.add_argument('--project')
    p.add_argument('--client', choices=['json', 'codex'], help='直接输出标准 JSON 或 Codex TOML 配置')
    p.set_defaults(func=mcp_command)
    from . import prd_cli
    prd_cli.register(sub, _root)

    p = sub.add_parser('version')
    p.set_defaults(func=lambda a: print('kb ' + __version__) or 0)
    for parser in (sub.choices['lint'], sub.choices['index'], pb, sub.choices['view']):
        parser.add_argument('--project', help='显式选择 overlays/<project>')
        parser.add_argument('--legacy-patches', action='store_true', help='兼容旧字段 patch（不支持回写）')
    sub.choices['audit'].add_argument('--repo-root')
    sub.choices['audit'].add_argument('--repo', action='append', help='name=path，可重复')
    pb.add_argument('--include-restricted', action='store_true')
    return ap


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    if not getattr(args, 'func', None):
        ap.print_help()
        return 0
    return args.func(args)
