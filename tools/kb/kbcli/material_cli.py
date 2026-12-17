"""Small CLI for bringing approved-to-use text into the local library."""
import getpass
from pathlib import Path
import sys

from . import materials, workflow


def run(root, args):
    action = args.material_cmd
    if action == 'sync':
        result = materials.sync(root, args.name, args.directory, args.dry_run, args.acl, args.include_restricted)
        workflow.output(result, args)
        return int(bool(result['errors']))
    cards = workflow.visible(root, args)
    if action == 'list':
        return workflow.output({'items': materials.inventory(root, cards, args.include_restricted)}, args)
    if action == 'import':
        raw = sys.stdin.buffer.read() if args.file == '-' else Path(args.file).read_bytes()
        origin = args.origin or (Path(args.file).name if args.file != '-' else '手动提供')
        if materials.versions(root, args.name):
            materials.get(root, args.name, include_restricted=args.include_restricted)
        row = materials.ingest(root, args.name, raw, origin, args.kind, args.acl)
        if not args.draft:
            return workflow.output(row, args)
        if len(row['sections']) > 1 and not args.section:
            return workflow.output(dict(row, next='已存档多段资料，用 material stage --section 选取要沉淀的章节'), args)
    else:
        row = materials.get(root, args.name, args.version, args.include_restricted)
    if action == 'compare':
        result = materials.compare(root, cards, row, args.product, args.changed_only)
    elif action == 'diff':
        result = materials.difference(root, row, args.before, args.include_restricted)
    elif action == 'show':
        parts = materials.read(root, row)
        result = dict(row, sections=[materials.part_for(parts, args.section)] if args.section else parts)
    else:
        if args.replace and not args.into:
            raise ValueError('--replace 只用于指定 --into 的目标')
        body = Path(args.body).read_text(encoding='utf-8') if args.body else None
        result = materials.stage(root, cards, row, args.section, args.id, args.into, body,
                                 args.title, args.summary, args.product, args.keyword, args.type,
                                 args.replace, args.by)
    return workflow.output(result, args)


def register(sub, root_fn):
    p = sub.add_parser('material', help='导入资料、定位版本和章节、对照已有卡片、暂存草稿')
    children = p.add_subparsers(dest='material_cmd', required=True)
    for cmd in ('import', 'sync', 'list', 'show', 'compare', 'diff', 'stage'):
        child = children.add_parser(cmd)
        if cmd != 'list':
            child.add_argument('name')
        if cmd == 'sync':
            child.add_argument('directory', help='递归归档指定目录的 Markdown 和 TXT，不自动改动卡片')
            child.add_argument('--dry-run', action='store_true', help='只列变化，不保存快照')
            child.add_argument('--acl', choices=['internal', 'public', 'restricted'])
        if cmd not in ('import', 'list', 'sync'):
            child.add_argument('--version')
        if cmd == 'import':
            child.add_argument('file', help='UTF-8 文本、Markdown，或 - 从标准输入读取')
            child.add_argument('--origin')
            child.add_argument('--kind', choices=['document', 'chat', 'note'], default='document')
            child.add_argument('--acl', choices=['internal', 'public', 'restricted'])
            child.add_argument('--draft', action='store_true', help='同时暂存单个章节')
        if cmd in ('show', 'stage', 'import'):
            child.add_argument('--section')
        if cmd == 'diff':
            child.add_argument('--before', help='对照版本，默认上一版')
        if cmd == 'compare':
            child.add_argument('--changed-only', action='store_true')
        if cmd in ('import', 'stage', 'compare'):
            child.add_argument('--product', action='append', default=[])
        if cmd in ('import', 'stage'):
            target = child.add_mutually_exclusive_group()
            target.add_argument('--id', help='新卡 ID，单内容包可自动生成')
            target.add_argument('--into', help='指定已有卡片，默认追加到草稿或修订稿')
            child.add_argument('--replace', action='store_true', help='改用新正文，正式版仍保留至评审通过')
            child.add_argument('--title'); child.add_argument('--summary')
            child.add_argument('--keyword', action='append', default=[])
            child.add_argument('--type', choices=['concept', 'decision', 'rule', 'flow', 'pitfall'], default='concept')
            child.add_argument('--body', help='提炼后的正文文件，默认摘录选中段落')
            child.add_argument('--by', default=getpass.getuser())
        child.add_argument('--out')
        child.add_argument('--include-restricted', action='store_true')
        child.set_defaults(func=lambda args: run(root_fn(args), args))
