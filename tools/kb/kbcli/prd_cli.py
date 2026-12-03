"""PRD command routing. See Skill references/prd.md for payload contracts."""
import getpass
import json
from . import prd, prd_plan, delivery


def run(root,a):
    name=a.prd_cmd
    if name=='ingest':result=prd.ingest(root,a.document,a.file,a.card_prefix,a.owner,a.origin,a.source_version,a.original,prd.read(a.alignment) if a.alignment else None)
    elif name=='refresh':result=prd.ingest(root,a.document)
    elif name=='show':result=prd.show(root,a.document,a.version)
    elif name=='correction':
        result=prd.correction(root,a.document,a.action,**{k:v for k,v in vars(a).items() if k in ('section','old','new','reason','by','rule_id')})
    elif name=='todo':
        if a.action=='apply':
            from . import todo_review
            result=todo_review.apply(root,prd.read(a.file),a.dry_run)
        elif a.action=='add':result=prd.todo_add(root,a.document,a.section,a.question,a.key)
        else:result=prd.todo_resolve(root,a.card_id,a.answer if a.action=='resolve' else a.reason,a.by,a.action=='cancel')
    elif name=='compare':result=prd_plan.compare(root,a.document,a.include_restricted)
    elif name in ('analyze','analysis','package','anchors'):
        from . import preanalysis, anchors
        if name=='analyze':result=preanalysis.save(root,a.document,prd.read(a.file))
        elif name=='analysis':result=preanalysis.view(root,a.document)
        elif name=='package':result=preanalysis.package(root,a.document,a.out)
        else:result={'items':anchors.current(root,a.document)}
    elif name in ('map','split'):
        result=(prd_plan.mapping if name=='map' else prd_plan.split)(root,a.document,prd.read(a.file),a.apply)
    elif name=='organize':result=prd.organize(root,a.document,prd.read(a.file))
    elif name=='reconcile':result=delivery.reconcile(root,a.card_id,prd.read(a.file),a.apply)
    else:result=delivery.integrate(root,a.card_id,a.by)
    print(json.dumps(result,ensure_ascii=False,indent=2,default=str))
    return 1 if name=='todo' and a.action=='apply' and (result['conflict'] or result['invalid']) else 0


def register(sub,root_fn):
    p=sub.add_parser('prd',help='需求文档版本、澄清、现状对照、拆分与交付知识融合')
    ps=p.add_subparsers(dest='prd_cmd',required=True)
    def attach(p):p.set_defaults(func=lambda a:run(root_fn(a),a))
    def actor(p):p.add_argument('--by',default=getpass.getuser())
    p=ps.add_parser('ingest');p.add_argument('document');p.add_argument('--file',required=True);p.add_argument('--card-prefix');p.add_argument('--owner');p.add_argument('--origin');p.add_argument('--source-version');p.add_argument('--original');p.add_argument('--alignment');attach(p)
    for name in ('analyze','analysis','package','anchors'):
        p=ps.add_parser(name);p.add_argument('document')
        if name=='analyze':p.add_argument('--file',required=True)
        if name=='package':p.add_argument('--out')
        attach(p)
    p=ps.add_parser('refresh');p.add_argument('document');attach(p)
    p=ps.add_parser('show');p.add_argument('document');p.add_argument('--version');attach(p)
    p=ps.add_parser('compare');p.add_argument('document');p.add_argument('--include-restricted',action='store_true');attach(p)
    p=ps.add_parser('correction');cs=p.add_subparsers(dest='action',required=True)
    for name in ('add','list','disable','enable'):
        a=cs.add_parser(name);a.add_argument('document')
        if name=='add':
            for key in ('section','old','new'):a.add_argument('--'+key,required=True)
        if name in ('disable','enable'):a.add_argument('rule_id')
        if name!='list':a.add_argument('--reason',required=True);actor(a)
        attach(a)
    p=ps.add_parser('todo');ts=p.add_subparsers(dest='action',required=True)
    a=ts.add_parser('add');a.add_argument('document');a.add_argument('--section',required=True);a.add_argument('--question',required=True);a.add_argument('--key');attach(a)
    a=ts.add_parser('apply');a.add_argument('file');a.add_argument('--dry-run',action='store_true');attach(a)
    for name in ('resolve','cancel'):
        a=ts.add_parser(name);a.add_argument('card_id');a.add_argument('--answer' if name=='resolve' else '--reason',required=True);actor(a);attach(a)
    a=ps.add_parser('organize');a.add_argument('document');a.add_argument('--file',required=True);attach(a)
    for name in ('map','split','reconcile'):
        a=ps.add_parser(name);a.add_argument('card_id' if name=='reconcile' else 'document');a.add_argument('--file',required=True);a.add_argument('--apply',action='store_true');attach(a)
    a=ps.add_parser('integrate');a.add_argument('card_id');actor(a);attach(a)
