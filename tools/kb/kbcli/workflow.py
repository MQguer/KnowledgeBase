"""CLI adapters for sustainable knowledge workflows."""
import getpass
import json
from pathlib import Path

from . import loader, overlay, knowledge, sources, revisions, feedback, cases


def cards(root,args):
    raw,errors=loader.load_cards(root)
    resolved,meta=overlay.resolve_cards(root,raw,getattr(args,'project',None))
    if errors or any(i.get('severity') != 'warn' for i in meta['issues']):
        raise SystemExit('知识目录解析失败，请先 lint')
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
    if args.cmd == 'wiki':
        from . import wiki
        result = wiki.build(root, available, args.status, args.project)
    elif args.cmd=='revise':
        if args.project:raise SystemExit('独立修订针对基础卡；项目覆盖请维护对应覆盖卡')
        find(available,args.card_id)
        result=revisions.discard(root,args.card_id,args.reason,args.by) if args.discard else revisions.start(root,args.card_id,args.reason,args.by)
    elif args.cmd=='context':
        result=knowledge.context(root,available,args.query,args.module,args.requirement,args.product,args.period_type,args.environment,args.status,args.limit,args.include_restricted, args.max_chars, intent=args.intent, related=args.related, project=args.project, with_sources=args.sources)
    elif args.cmd=='similar':
        card=find(available,args.card) if args.card else None
        if not card and not args.query:raise SystemExit('请提供 --card 或 --query')
        result=knowledge.similar(available,card,args.query,args.limit,True)
    elif args.cmd=='closeout':
        result=knowledge.closeout(root,available,args.card_id,True,loader.repo_mapping(root,args.repo_root,args.repo),args.project)
    elif args.cmd=='feedback':
        if args.feedback_cmd=='add':
            lookup=loader.card_lookup(available)
            if any(cid not in lookup for cid in args.card+([args.module] if args.module else [])):
                raise SystemExit('反馈关联卡片不存在或不可见')
            result=feedback.add(root,args.kind,args.note,[lookup[cid].id for cid in args.card],args.query,args.task,
                                lookup[args.module].id if args.module else '',args.by,
                                trace=json.loads(Path(args.trace).read_text(encoding='utf-8')) if args.trace else None,
                                answer=args.answer, correction=args.correction, cause=args.cause,
                                project=args.project, available=available)
        elif args.feedback_cmd=='import':
            result=feedback.import_file(root,args.file,available,args.project,args.by)
        elif args.feedback_cmd=='resolve':
            allowed=loader.card_lookup(available)
            entry=next((x for x in feedback.visible_items(root,available,args.project) if x['id']==args.feedback_id),None)
            if entry is None:raise SystemExit('反馈不存在或不可见')
            if set(args.card)-allowed.keys():raise SystemExit('成果卡片不存在或不可见')
            result=feedback.resolve(root,args.feedback_id,args.note,[allowed[cid].id for cid in args.card],args.by)
        else:result={'items':[x for x in feedback.visible_items(root,available,args.project) if not args.open or not x.get('resolved')]}
    elif args.cmd == 'cases':
        if args.cases_cmd == 'add':
            scope = {k: getattr(args, v, None) for k, v in cases.FILTERS.items()}
            result = cases.add(root, available, args.query, args.expect, args.avoid, args.abstain,
                               args.top, args.expected_answer, args.feedback, scope, args.project, args.by)
        elif args.cases_cmd == 'import':
            result = cases.import_file(root, available, args.file, args.project)
        elif args.cases_cmd == 'judge':
            result = cases.judge(root, available, args.case_id, args.answer, args.verdict, args.by,
                                 args.note, args.project, args.fingerprint)
        else:
            result = cases.run(root, available, args.preview, args.card, args.project,
                               args.include_restricted, args.case_id)
            if args.check:
                stats = result['summary']
                passed = stats['previewPassed' if args.preview else 'passed']
                output(result, args)
                return int(not stats['total'] or passed < stats['total'] or bool(result['skipped']))
    elif args.cmd=='health':
        if args.health_cmd=='scan':
            mapping=loader.repo_mapping(root,getattr(args,'repo_root',None),getattr(args,'repo',None))
            result=sources.scan(root,available,mapping,args.project)
        else:
            card=find(available,args.card)
            result=sources.capture(root,card,symbols_factory(root,args),args.health_cmd=='confirm',args.note,args.by)
    else:result=knowledge.report(root,available,args.include_restricted,args.project)
    return output(result,args)


def register(sub,root_fn,symbols_fn):
    def attach(p):
        p.add_argument('--project');p.add_argument('--include-restricted',action='store_true')
        p.add_argument('--format',choices=['json','markdown'],default='json')
        p.add_argument('--out',help='同时保存 JSON 报告，默认只读输出')
        p.set_defaults(func=lambda a:run(root_fn(a),a,symbols_fn))
    p = sub.add_parser('wiki', help='生成可迁移的 Markdown 主题目录、反向引用与变更记录')
    p.add_argument('--status', default='active,stale'); attach(p)
    p=sub.add_parser('revise',help='基于正式卡创建独立修订稿，保留当前有效版本')
    p.add_argument('card_id');p.add_argument('--discard',action='store_true',help='归档放弃已有修订，保留正式版');p.add_argument('--reason',required=True);p.add_argument('--by',default=getpass.getuser());attach(p)
    p=sub.add_parser('context',help='按任务与适用范围整理知识上下文和可追溯引用')
    p.add_argument('query');p.add_argument('--module');p.add_argument('--requirement')
    p.add_argument('--product');p.add_argument('--period-type');p.add_argument('--environment')
    p.add_argument('--status',default='active,stale');p.add_argument('--limit',type=int,default=12)
    p.add_argument('--intent', choices=['all', 'current', 'plan'], default='all')
    p.add_argument('--sources', action='store_true', help='另查可见普通资料的最新版原文，不计入正式知识命中')
    p.add_argument('--related', action='store_true', help='附同范围内的直接引用与反向引用')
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
    a.add_argument('--trace',help='原检索输出 JSON（只保存检索记录）')
    a.add_argument('--answer',default='');a.add_argument('--correction',default='')
    a.add_argument('--cause',choices=feedback.CAUSES,default='unknown')
    a.add_argument('--by',default=getpass.getuser());attach(a)
    a=fb.add_parser('import',help='导入工作台的反馈文件，保留原引用版本')
    a.add_argument('file');a.add_argument('--by',default=getpass.getuser());attach(a)
    a=fb.add_parser('resolve');a.add_argument('feedback_id');a.add_argument('--note',required=True)
    a.add_argument('--card',action='append',default=[]);a.add_argument('--by',default=getpass.getuser());attach(a)
    a=fb.add_parser('list');a.add_argument('--open',action='store_true');attach(a)
    p = sub.add_parser('cases', help='沉淀问题、检索复测、候选预演与答案核对')
    cs = p.add_subparsers(dest='cases_cmd', required=True)
    a = cs.add_parser('add', help='记录原题或变体，可继承反馈的范围与修正')
    a.add_argument('query', nargs='?', default='')
    a.add_argument('--feedback'); a.add_argument('--expected-answer', default='')
    a.add_argument('--expect', action='append', default=[]); a.add_argument('--avoid', action='append', default=[])
    a.add_argument('--abstain', action='store_true'); a.add_argument('--top', type=int, default=3)
    a.add_argument('--module'); a.add_argument('--product'); a.add_argument('--requirement')
    a.add_argument('--environment'); a.add_argument('--period-type', dest='period')
    a.add_argument('--intent', choices=['all', 'current', 'plan'])
    a.add_argument('--by', default=getpass.getuser()); attach(a)
    a = cs.add_parser('run', help='对照正式知识，--preview 同时模拟候选稿')
    a.add_argument('--preview', action='store_true'); a.add_argument('--card', action='append', default=[])
    a.add_argument('--case-id'); a.add_argument('--check', action='store_true', help='空集、跳过或未通过时退出码为 1')
    attach(a)
    a = cs.add_parser('import', help='导入工作台的人工答案核对记录')
    a.add_argument('file'); attach(a)
    a = cs.add_parser('judge', help='记录实际回答及人工核对结论')
    a.add_argument('case_id'); a.add_argument('--answer', required=True)
    a.add_argument('--verdict', choices=['pass', 'fail'], required=True)
    a.add_argument('--by', default=getpass.getuser()); a.add_argument('--note', default='')
    a.add_argument('--fingerprint', help='可选，核对之前复测的指纹')
    attach(a)
    p=sub.add_parser('health',help='来源跟踪、失效候选与显式核对')
    hs=p.add_subparsers(dest='health_cmd',required=True)
    for name in ('capture','scan','confirm'):
        a=hs.add_parser(name);a.add_argument('--repo-root');a.add_argument('--repo',action='append')
        if name!='scan':
            a.add_argument('--card',required=True);a.add_argument('--note',required=name=='confirm',default='')
            a.add_argument('--by',default=getpass.getuser())
        attach(a)
