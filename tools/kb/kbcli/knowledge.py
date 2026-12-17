"""Task-oriented local retrieval, quality hints and requirement closeout reports."""
import datetime
import re
from pathlib import Path

from . import aggregate, feedback, loader, revisions, sources, retrieval

terms = retrieval.keywords


def vocabulary(card):
    return ' '.join(str(x) for key in ('terms','similarConcepts','triggerKeywords','aliases') for x in card.fm.get(key,[]))


def search_names(card):
    return ' '.join([vocabulary(card)] + [r.get('ref','') for r in card.code_refs])


def evidence_quality(card):
    warnings=[];executed=[];accepted=[]
    for e in card.evidence_items:
        if e.get('kind') in ('test','run'):
            if e.get('verification')=='executed' and e.get('result')=='passed' and e.get('verifiedAt') and e.get('status')=='valid':
                executed.append(e['ref'])
                if not e.get('scope'):warnings.append('执行证据未说明覆盖场景: '+e['ref'])
            else:warnings.append('仅凭测试/运行引用不能认定已执行通过: '+e.get('ref',''))
        if e.get('verification')=='accepted' and e.get('status')=='valid':accepted.append(e.get('ref'))
    return {'executedEvidence':executed,'acceptedEvidence':accepted,'warnings':warnings,
            'scopeCoverage':'只覆盖证据中明确说明的场景；人工评审不等同执行验证'}


def _visible(cards,include_restricted):return [c for c in cards if include_restricted or c.fm.get('acl')!='restricted']


def _scope(card,product=None,period=None,environment=None):
    sc=card.fm.get('scope') or {}
    for key,wanted in [('products',product),('periodTypes',period),('environments',environment)]:
        values=sc.get(key) or []
        if wanted and values and 'all' not in values and wanted not in values:return False
    return True


def _warnings(card):
    out=[]
    if card.type=='requirement' and card.fm.get('workStatus')!='closed':out.append('需求目标尚未交付，不代表已有实现；请核对实际代码与验证结果')
    if card.status!='active':out.append('知识状态: '+card.status)
    if card.fm.get('validUntil') and str(card.fm['validUntil'])<datetime.date.today().isoformat():out.append('已超过有效期')
    if (card.fm.get('scope') or {}).get('conditions'):out.append('需核对正文中的额外适用条件')
    if card.type=='decision':out.append('决策/建议需核实是否已采纳及其适用范围')
    return out+evidence_quality(card)['warnings']


def citation(card):
    return {'cardId': card.id, 'path': card.rel, 'revision': card.fm['revision'],
            'contentHash': card.content_hash, 'snapshot': loader.snapshot_hash(card)}


def eligible(cards, module=None, requirement=None, product=None, period=None, environment=None,
             kind=None, work_status=None, intent='all'):
    known = {c.id: c for c in cards}
    lookup = loader.card_lookup(cards)
    allowed = set(known)
    for anchor, expected in ((module, 'module'), (requirement, 'requirement')):
        if not anchor:
            continue
        if anchor in lookup:
            parent = lookup[anchor]
            if parent.type != expected:
                raise ValueError(expected + ' 必须指向对应的聚合卡')
            members = aggregate.describe(parent, known, True)['members']
            allowed &= {parent.id} | {x['id'] for x in members}
        elif '/' in anchor or expected == 'requirement':
            raise ValueError('范围卡片不存在或不可见')
        else:
            allowed &= {c.id for c in cards if c.fm.get('module') == anchor}
    for c in cards:
        if c.id not in allowed or not _scope(c, product, period, environment):
            continue
        if (kind and kind != c.type) or (work_status and c.fm.get('workStatus') != work_status):
            continue
        if intent == 'current' and c.type in ('requirement', 'todo'):
            continue
        if intent == 'plan' and c.type not in ('requirement', 'todo'):
            continue
        yield c


def context(root, cards, query, module=None, requirement=None, product=None, period=None,
            environment=None, status='active,stale', limit=12, include_restricted=False, max_chars=24000,
            *, kind=None, work_status=None, intent='all', related=False, index=None, project=None, with_sources=False):
    if not query.strip() or limit < 1 or (max_chars is not None and max_chars < 1):
        raise ValueError('请提供实际任务关键词和正数 limit、max-chars')
    cards = _visible(cards, include_restricted)
    selected, drafts = [], []
    for card in eligible(cards, module, requirement, product, period, environment, kind, work_status, intent):
        if status == 'all' or card.status in status.split(','):
            selected.append(card)
        elif status == 'active,stale' and card.status == 'draft':
            drafts.append(card)
    # Drafts cannot change the ordering of approved knowledge.
    if index is None:
        # Scope limits the eligible hits. Compute document frequencies over the same
        # status set as the MCP library and saved questions, regardless of the filter.
        statuses = set(status.split(','))
        index = retrieval.SearchIndex(c for c in cards if status == 'all' or c.status in statuses)
    ranked = index.rank(query, {c.id for c in selected})
    neighbors = retrieval.links(selected) if related else {}
    q = terms(query)
    results, matched = [], set()
    budget = max_chars // max(1, min(limit, len(ranked))) if max_chars is not None else None
    for c, score, hits in ranked[:limit]:
        matched.update(hits)
        warnings = _warnings(c)
        if len(hits) * 2 < len(q):
            warnings.append(f'仅匹配 {len(hits)}/{len(q)} 个查询词项，需回到原文核对问题中的条件')
        text, line = retrieval.excerpt(c.body, set(hits), budget) if budget is not None else (c.body, 1)
        if text != c.body:
            warnings.append('已按上下文预算截取相关片段，请按引用读取完整卡片')
        row = {'id': c.id, 'title': c.fm.get('title'), 'type': c.type, 'status': c.status,
               'score': score, 'matchedKeywords': hits, 'summary': c.fm.get('summary'),
               'body': text, 'bodyStartLine': line, 'scope': c.fm.get('scope'), 'refs': c.code_refs,
               'evidence': c.evidence_items, 'warnings': warnings, 'citation': citation(c)}
        if related:
            row['related'] = neighbors.get(c.id, [])
        results.append(row)
    groups = {}
    for item in results:
        groups.setdefault(item['type'], []).append(item['id'])
    warnings = sorted({w for x in results for w in x['warnings']})
    gaps = [] if results else ['未找到符合状态与适用范围的知识，请核对源码或资料']
    if results and q - matched:
        gaps.append('以下词项未在结果中出现，仅作核查线索：' + ', '.join(sorted(q - matched)))
    record = {'query': query,
              'scope': {'module': module, 'requirement': requirement, 'product': product,
                        'periodType': period, 'environment': environment, 'statuses': status,
                        'type': kind, 'workStatus': work_status, 'intent': intent, 'project': project,
                        'visibleCards': len(cards), 'eligibleCards': len(selected),
                        'restrictedIncluded': include_restricted},
              'outcome': 'found' if results else 'unknown', 'keywords': sorted(q),
              'termCoverage': {'matched': sorted(matched), 'missing': sorted(q - matched)},
              'matches': [x['citation'] for x in results], 'candidateCount': len(ranked),
              'truncated': len(ranked) > limit, 'limit': limit,
              'limitations': ['仅检索本地知识卡片，未命中不等于系统未实现']}
    if not results and drafts:
        count = len(retrieval.SearchIndex(drafts).rank(query))
        if count:
            record['draftHint'] = draft_hint(count)
    extra = {}
    if with_sources:
        from . import materials
        extra['sourceLeads'] = materials.search_latest(root, query, limit, include_restricted)
        record['limitations'].append('另查的普通资料原文不计入卡片命中，检索记录只保存卡片引用')
    return {**extra, 'query': query, 'items': results, 'groups': groups, 'warnings': warnings, 'gaps': gaps,
            'retrievalRecord': record, 'truncated': record['truncated'],
            'retrieval': '本地分字段词项检索，匹配结果需结合适用条件和原始证据判断'}


def draft_hint(count):
    return f'有 {count} 张相关草稿可核对；可用 --status draft 查看'


def overlap_scope(a,b):
    for key in ('products','periodTypes','environments'):
        x=set((a.fm.get('scope') or {}).get(key) or []);y=set((b.fm.get('scope') or {}).get(key) or [])
        if x and y and 'all' not in x|y and not x&y:return False
    return True


def similar(cards,card=None,query='',limit=10,include_restricted=False):
    cards=_visible(cards,include_restricted)
    lookup=loader.card_lookup(cards)
    text=(card.fm.get('title','')+' '+card.fm.get('summary','')+' '+card.body) if card else query
    q=terms(text);out=[]
    refs={(r.get('repo'),r.get('kind'),r.get('ref')) for r in card.code_refs} if card else set()
    for c in cards:
        if card and c.id==card.id:continue
        t=terms(c.fm.get('title','')+' '+c.fm.get('summary','')+' '+c.body+' '+vocabulary(c))
        share=q&t;score=len(share)/max(1,len(q|t) if card else len(q))
        declared=False
        shared_refs=refs&{(r.get('repo'),r.get('kind'),r.get('ref')) for r in c.code_refs}
        # Check both directions explicitly; a stated conflict is a candidate even without textual similarity.
        if card:declared=any(r.get('type')=='contradicts' and r.get('targetId')==c.id for r in loader.resolve_relations(card,lookup)) or any(r.get('type')=='contradicts' and r.get('targetId')==card.id for r in loader.resolve_relations(c,lookup))
        if score<0.18 and not shared_refs and not declared:continue
        reasons=[]
        if share:reasons.append('共享词项: '+', '.join(sorted(share)[:12]))
        if shared_refs:reasons.append('共享代码来源')
        if declared:reasons.append('已声明 contradicts 关系，需核对双方结论')
        same_scope=not card or overlap_scope(card,c)
        if not same_scope:reasons.append('适用范围不同，应分别判断')
        neg=lambda s:bool(re.search(r'禁止|不得|无需|不允许|\bnever\b|\bmust not\b',s))
        possible=bool(card and same_scope and len(share)>=3 and neg(card.body)!=neg(c.body))
        if possible:reasons.append('存在相反约束措辞，可能是条件差异；需人工核实')
        out.append({'id':c.id,'title':c.fm.get('title'),'status':c.status,'score':round(score+bool(shared_refs),3),
                    'reasons':reasons,'possibleConflict':possible or declared,'scopeOverlap':same_scope,
                    'exactContentMatch':bool(card and re.sub(r'\s+','',card.body)==re.sub(r'\s+','',c.body))})
    out.sort(key=lambda x:(-x['score'],x['id']))
    return {'items':out[:limit],'notice':'相似/冲突候选仅供核查，不自动合并、废弃或改写结论'}


def closeout(root,cards,cid,include_restricted=False,repos=None,project=None):
    cards=_visible(cards,include_restricted);known={c.id:c for c in cards};req=known.get(cid)
    if req is None or req.type!='requirement':raise SystemExit('请指定可见需求卡')
    members=aggregate.describe(req,known,True)['members'];ids={x['id'] for x in members}
    current_revisions={c.id for c in revisions.pending(root)[0]}
    issues=[];actions=[]
    for member in members:
        c=known[member['id']];warnings=_warnings(c)
        if c.id in current_revisions:warnings.append('有未应用修订稿')
        if warnings:issues.append({'id':c.id,'warnings':warnings,'owner':c.fm.get('owner')})
        if c.id in current_revisions:actions.append({'action':'reviewRevision','id':c.id})
        elif c.status=='draft':actions.append({'action':'reviewDraft','id':c.id})
        elif c.status=='stale':actions.append({'action':'verifyOrRevise','id':c.id})
    candidates=[]
    q=terms(req.fm.get('title','')+' '+req.fm.get('summary','')+' '+req.body)
    for c in cards:
        if c.id in ids or c.id==req.id:continue
        same_module=c.fm.get('domain')==req.fm.get('domain') and c.fm.get('module')==req.fm.get('module')
        shared=q&terms(c.fm.get('title','')+' '+c.fm.get('summary',''))
        if same_module and shared:
            candidates.append({'id':c.id,'title':c.fm.get('title'),'reason':'同模块且共享需求词项；可能遗漏，也可能不在范围内'})
    relevant=[f for f in feedback.visible_items(root,cards,project) if not f.get('resolved') and (f.get('module') in ids|{cid} or bool(set(f.get('cards',[]))&ids) or (f.get('query') and bool(terms(f['query'])&q)))]
    source_issues=sources.scan(root,[known[cid] for cid in ids],repos if repos is not None else loader.repo_mapping(root),project)['items']
    for issue in source_issues:
        if issue['reason'] in ('sourceChanged','materialChanged','sourceUnavailable','sourceUnresolved','sourceUntracked','expired','reviewDue'):
            actions.append({'action':'verifySource','id':issue['cardId'],'reason':issue['reason']})
    previous=next((e for e in reversed(events_for(root,cid)) if e.get('op')=='closed'),None)
    old=(previous or {}).get('members',{})
    now=aggregate.member_hashes(req,known)
    delta={'added':sorted(set(now)-set(old)),'removed':sorted(set(old)-set(now)),
           'changed':[x for x in set(old)&set(now) if old[x]!=now[x]],'baseline':'lastClosed' if previous else 'none'}
    if not previous:delta['notice']='首次收尾无历史完成基线，不能据此判断全部实现变化'
    for f in relevant:actions.append({'action':'createOrLocateCard' if f['kind']=='miss' else 'resolveFeedback','feedbackId':f['id']})
    for c in candidates:actions.append({'action':'confirmMembership','id':c['id']})
    from . import delivery
    return {'deliveryPlan':delivery.visible_record(root,cid,known) if req.fm.get('prdRef') else None, 'deliveryBlockers':delivery.closure_blockers(root,req), 'requirement':cid,'workStatus':req.fm.get('workStatus'),'members':members,'openChildren':aggregate.open_children(req,known),
            'issues':issues,'sourceIssues':source_issues,'candidates':candidates,'feedback':relevant,'membershipChanges':delta,'actions':actions,
            'completionChecklist':['核对实际验收结果与最终实现','确认新增行为是否需要新卡片','梳理遗漏/多余关联','处理临时结论与待确认建议','记录未完成事项去向'],
            'notice':'报告辅助人工收尾；候选与草稿不自动阻断，子需求关闭及人工验收仍按完成评审执行'}


def events_for(root,cid):
    from .events import read_events
    return read_events(root,cid)


def report(root,cards,include_restricted=False,project=None):
    from . import cases, materials
    cards=_visible(cards,include_restricted);known={c.id for c in cards}
    records=feedback.visible_items(root,cards,project)
    counts={kind:sum(f['kind']==kind for f in records) for kind in ('useful','error','miss')}
    counts['open']=sum(not f.get('resolved') for f in records)
    pending_cards,_=revisions.pending(root)
    lookup=loader.card_lookup(cards)
    referenced={r.get('targetId') for c in cards for r in loader.resolve_relations(c,lookup)}
    causes = {key: sum(f.get('cause','unknown') == key and not f.get('resolved') for f in records)
              for key in feedback.CAUSES}
    return {'cards':len(cards),'feedback':counts,'unresolvedFeedback':[f for f in records if not f.get('resolved')],
            'causes':causes, 'cases':cases.run(root,cards,True,project=project,include_restricted=include_restricted),
            'materials':materials.inventory(root,cards,include_restricted),
            'pendingRevisions':[c.id for c in pending_cards if c.id in known],
            'orphans':[c.id for c in cards if c.id not in referenced and not c.relations],
            'knowledgeUse':[{'cardId':c.id,'useful':sum(c.id in f.get('cards',[]) and f['kind']=='useful' for f in records),'errors':sum(c.id in f.get('cards',[]) and f['kind']=='error' for f in records)} for c in cards],
            'qualityWarnings':[{'cardId':c.id,**evidence_quality(c)} for c in cards if evidence_quality(c)['warnings']],
            'notice':'反馈按实际使用显式记录；引用次数和卡片数量不等同知识价值或正确性'}


def markdown(data):
    """Render the same evidence as JSON in a form suitable for a task hand-off."""
    from .wiki import inline
    if 'query' in data and 'groups' in data:
        record = data['retrievalRecord']
        lines = ['# 任务知识上下文', '', inline(data['query']), '',
                 f"检索范围中有 {record['scope']['eligibleCards']} 张卡片，返回 {len(data['items'])} 张。", '']
        for item in data['items']:
            cite = item['citation']
            lines += ['## ' + inline(item['title']), '',
                      f"- `{cite['cardId']}` · revision={cite['revision']} · {item['status']}",
                      f"- `{cite['path']}` · 正文第 {item['bodyStartLine'] or 1} 行起",
                      '- 引用指纹 `' + cite['snapshot'] + '`',
                      '- 匹配词项 · ' + inline('、'.join(item['matchedKeywords']))]
            for key, label in [('products','产品'),('environments','环境'),('periodTypes','周期'),('conditions','条件')]:
                values = item['scope'].get(key)
                if values:
                    lines.append('- ' + label + ' · ' + inline('、'.join(map(str, values)) if isinstance(values, list) else values))
            for e in [*item['refs'], *item['evidence']]:
                parts = [e.get(k) for k in ('kind','repo','ref','scope','status') if e.get(k)]
                if parts:
                    lines.append('- 依据 · ' + ' · '.join(map(inline, parts)))
            for r in item.get('related', []):
                lines.append('- ' + ('引用' if r['direction']=='out' else '反向引用') + ' · ' +
                             inline(r['title']) + ' · `' + r['id'] + '`')
            lines += ['', *['> ' + inline(w) for w in item['warnings']], '', item['body'], '']
        leads = data.get('sourceLeads')
        if leads:
            lines += ['## 原文线索（待核对）', '', leads['notice'], '']
            for s in leads['items']:
                lines += ['### ' + inline(s['title']), '',
                          f"- {inline(s['origin'])} · {s['version']} · `{s['path']}`",
                          f"- 章节 {s['section']} · 第 {s['firstLine']}–{s['lastLine']} 行 · 摘录从第 {s['excerptLine']} 行开始",
                          '', *['> ' + inline(line) for line in s['excerpt'].splitlines()], '']
            if not leads['items']:
                lines.append('未找到匹配的资料章节。')
            if leads['unavailable']:
                lines.append('需恢复或核对的资料 · ' + '、'.join(leads['unavailable']))
        gaps = data['gaps'] + ([record['draftHint']] if record.get('draftHint') else [])
        if gaps:
            lines += ['## 仍需核对', '', *['- ' + inline(g) for g in gaps]]
        return '\n'.join(lines)+'\n'
    if 'cases' in data and 'unresolvedFeedback' in data:
        n = data['cases']['summary']
        lines = ['# 知识维护报告', '', f"{data['cards']} 张卡片 · {data['feedback']['open']} 条反馈待处理", '',
                 '## 问题复测', '', f"正式检索通过 {n['passed']}/{n['total']}，候选预演通过 {n['previewPassed']}/{n['total']}。"
                 f"人工核对通过 {n['answerPassed']} 题，{n['answerOutdated']} 题需重新核对。", '']
        for row in data['cases']['items']:
            outcome = lambda key: '通过' if row[key]['passed'] else '未通过'
            lines.append(f"- {inline(row['query'])} · {outcome('live')} → {outcome('preview')} · `{row['id']}`")
        for title, entries in [('反馈与知识缺口', [inline(f['note'])+' · `'+f['id']+'`' for f in data['unresolvedFeedback']]),
                               ('待审修订', data['pendingRevisions']), ('孤立知识候选', data['orphans'])]:
            if entries:
                lines += ['', '## ' + title, '', *['- ' + s for s in entries]]
        return '\n'.join(lines)+'\n'
    return '# 知识维护报告\n\n```json\n'+__import__('json').dumps(data,ensure_ascii=False,indent=2,default=str)+'\n```\n'
