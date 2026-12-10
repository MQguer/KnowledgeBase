"""CLI adapters for sustainable knowledge workflows."""
import getpass
import json
from pathlib import Path

from . import loader, overlay, knowledge, sources, revisions, feedback


def cards(root,args):
    raw,errors=loader.load_cards(root)
    resolved,meta=overlay.resolve_cards(root,raw,getattr(args,'project',None))
    if errors or meta['issues']:raise SystemExit('知识目录解析失败，请先 lint')
    return resolved


def visible(root,args):return knowledge._visible(cards(root,args),getattr(args,'include_restricted',False))


def find(items,cid):
    card=next((c for c in items if c.id==cid),None)
    if card is None:raise SystemExit('卡片不存在或不可见')
    return card


def output(data,args):
    text=knowledge.markdown(data) if getattr(args,'format','json')=='markdown' else json.dumps(data,ensure_ascii=False,indent=2,default=str)
    if getattr(args,'out',None):
        path=Path(args.out);path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text+'\n',encoding='utf-8')
    print(text)
    return 0


def run(root,args,symbols_factory=None):
    available=visible(root,args)
    if args.cmd=='revise':
        if args.project:raise SystemExit('独立修订针对基础卡；项目覆盖请维护对应覆盖卡')
        find(available,args.card_id)
        result=revisions.discard(root,args.card_id,args.reason,args.by) if args.discard else revisions.start(root,args.card_id,args.reason,args.by)
    elif args.cmd=='context':
        result=knowledge.context(root,available,args.query,args.module,args.requirement,args.product,args.period_type,args.environment,args.status,args.limit,args.include_restricted,args.max_chars)
    elif args.cmd=='similar':
        card=find(available,args.card) if args.card else None
        if not card and not args.query:raise SystemExit('请提供 --card 或 --query')
        result=knowledge.similar(available,card,args.query,args.limit,True)
    elif args.cmd=='closeout':
        result=knowledge.closeout(root,available,args.card_id,True,loader.repo_mapping(root,args.repo_root,args.repo))
    elif args.cmd=='feedback':
        if args.feedback_cmd=='add':
            lookup=loader.card_lookup(available)
            if any(cid not in lookup for cid in args.card+([args.module] if args.module else [])):
                raise SystemExit('反馈关联卡片不存在或不可见')
            result=feedback.add(root,args.kind,args.note,[lookup[cid].id for cid in args.card],args.query,args.task,
                                lookup[args.module].id if args.module else '',args.by)
        elif args.feedback_cmd=='resolve':
            allowed=loader.card_lookup(available)
            entry=next((x for x in feedback.visible_items(root,available) if x['id']==args.feedback_id),None)
            if entry is None:raise SystemExit('反馈不存在或不可见')
            if set(args.card)-allowed.keys():raise SystemExit('成果卡片不存在或不可见')
            result=feedback.resolve(root,args.feedback_id,args.note,[allowed[cid].id for cid in args.card],args.by)
        else:result={'items':[x for x in feedback.visible_items(root,available) if not args.open or not x.get('resolved')]}
    elif args.cmd=='health':
        if args.health_cmd=='scan':
            mapping=loader.repo_mapping(root,getattr(args,'repo_root',None),getattr(args,'repo',None))
            result=sources.scan(root,available,mapping)
        else:
            card=find(available,args.card)
            result=sources.capture(root,card,symbols_factory(root,args),args.health_cmd=='confirm',args.note,args.by)
    else:result=knowledge.report(root,available,True)
    return output(result,args)


def register(sub,root_fn,symbols_fn):
    def attach(p):
        p.add_argument('--project');p.add_argument('--include-restricted',action='store_true')
        p.add_argument('--format',choices=['json','markdown'],default='json')
        p.add_argument('--out',help='同时保存 JSON 报告，默认只读输出')
        p.set_defaults(func=lambda a:run(root_fn(a),a,symbols_fn))
    p=sub.add_parser('revise',help='基于正式卡创建独立修订稿，保留当前有效版本')
    p.add_argument('card_id');p.add_argument('--discard',action='store_true',help='归档放弃已有修订，保留正式版');p.add_argument('--reason',required=True);p.add_argument('--by',default=getpass.getuser());attach(p)
    p=sub.add_parser('context',help='按任务与适用范围整理知识上下文和可追溯引用')
    p.add_argument('query');p.add_argument('--module');p.add_argument('--requirement')
    p.add_argument('--product');p.add_argument('--period-type');p.add_argument('--environment')
    p.add_argument('--status',default='active,stale');p.add_argument('--limit',type=int,default=12)
    p.add_argument('--max-chars',type=int,default=24000);attach(p)
    p=sub.add_parser('similar',help='相似、重复与可能冲突候选（不自动合并）')
    p.add_argument('--card');p.add_argument('--query',default='');p.add_argument('--limit',type=int,default=10);attach(p)
    p=sub.add_parser('closeout',help='需求完成前的知识变更、遗漏与待处理清单')
    p.add_argument('card_id');p.add_argument('--repo-root');p.add_argument('--repo',action='append');attach(p)
    p=sub.add_parser('report',help='使用反馈、知识缺口、待修订与孤立知识报告');attach(p)
    p=sub.add_parser('feedback',help='实际使用反馈与知识缺口处理')
    fb=p.add_subparsers(dest='feedback_cmd',required=True)
    a=fb.add_parser('add');a.add_argument('--kind',choices=['useful','error','miss'],required=True)
    a.add_argument('--card',action='append',default=[]);a.add_argument('--query',default='')
    a.add_argument('--task',default='');a.add_argument('--module',default='');a.add_argument('--note',required=True)
    a.add_argument('--by',default=getpass.getuser());attach(a)
    a=fb.add_parser('resolve');a.add_argument('feedback_id');a.add_argument('--note',required=True)
    a.add_argument('--card',action='append',default=[]);a.add_argument('--by',default=getpass.getuser());attach(a)
    a=fb.add_parser('list');a.add_argument('--open',action='store_true');attach(a)
    p=sub.add_parser('health',help='来源跟踪、失效候选与显式核对')
    hs=p.add_subparsers(dest='health_cmd',required=True)
    for name in ('capture','scan','confirm'):
        a=hs.add_parser(name);a.add_argument('--repo-root');a.add_argument('--repo',action='append')
        if name!='scan':
            a.add_argument('--card',required=True);a.add_argument('--note',required=name=='confirm',default='')
            a.add_argument('--by',default=getpass.getuser())
        attach(a)
