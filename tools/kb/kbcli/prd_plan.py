"""Agent-authored knowledge mapping and bounded requirement decomposition."""
import copy
import re
from pathlib import Path
from . import prd, loader, card_write, revisions


def current(root,doc,plan):
    d=prd.show(root,doc)
    if plan.get('version')!=d['version']:raise ValueError('分析版本过期，请先对照当前清洗稿')
    return d


def scope(d,ids):
    sections={s['id']:s for s in d['sections']}
    if not isinstance(ids,list) or not ids or set(ids)-sections.keys():raise ValueError('需关联有效原文条款')
    if any(sections[s]['blocked'] for s in ids):raise ValueError('条款仍有待用户澄清事项')
    return {s:sections[s].get('intentHash',sections[s]['hash']) for s in ids}


def batch(root,payloads,by):
    """Preflight a small batch before writing any card."""
    existing=prd.cards(root);seen=set();result=[];aliases={a for c in existing.values() for a in c.fm.get('aliases',[])}
    for payload,update in payloads:
        c=card_write.prepare(root,payload)
        if c.id in seen or c.id in aliases:raise ValueError('重复或别名冲突: '+c.id)
        seen.add(c.id);old=existing.get(c.id)
        if old and (not update or old.type!=c.type or old.status not in ('active','stale','draft')):raise ValueError('不允许覆盖已有卡: '+c.id)
        if old and by not in [old.fm['owner'],*old.fm.get('reviewers',[])]:raise ValueError('仅 owner/reviewer 可提出此卡修订: '+c.id)
        if old and revisions.directory(root,c.id).exists():raise ValueError('已有待评审修订: '+c.id)
        if not old and Path(c.path).exists():raise ValueError('卡片目标路径已被占用')
        result.append((c,update))
    return result


def compare(root,doc,include_restricted=False):
    d=prd.show(root,doc)
    from . import knowledge
    known=prd.cards(root)
    available=[c for c in known.values() if c.type not in ('requirement','todo','module') and (include_restricted or c.fm.get('acl')!='restricted')]
    rows=[];previous={r['section']:r for r in (prd.read(prd.folder(root,doc)/'mapping.json') or {}).get('items',[])}
    for s in d['sections']:
        if s['blocked']:continue
        candidates=knowledge.similar(available,None,s['title']+' '+s['text'],6,include_restricted)
        saved=previous.get(s['id']);reusable=bool(saved and saved.get('basis')==s['intentHash'])
        if reusable:
            reusable=all(cid in known and known[cid].content_hash==h for cid,h in saved.get('cardBasis',{}).items())
        rows.append({'section':s['id'],'title':s['title'],'candidates':candidates,'reusable':reusable,'previous':saved,'disposition':'unassessed','note':'候选不是实现证据；读取候选全文及当前代码后确认复用、修订、缺失或计划新增'})
    return {'document':doc,'version':d['version'],'items':rows,'blocked':[s['id'] for s in d['sections'] if s['blocked']]}


def mapping(root,doc,plan,apply=False):
    d=current(root,doc,plan);known=prd.cards(root);st=prd.state(root,doc);payloads=[];seen=set()
    plan=copy.deepcopy(plan)
    required={s['id'] for s in d['sections'] if not s['blocked']}
    if plan.get('partial') or {r['section'] for r in plan.get('items',[])} != required:
        supplied={r['section'] for r in plan.get('items',[])}
        reusable={r['section']:r['previous'] for r in compare(root,doc)['items'] if r['reusable'] and r['section'] not in supplied}
        plan['items']=list(reusable.values())+plan.get('items',[])
    choices={'reuse','create','revise','planned','no-evidence','skip'}
    for row in plan.get('items',[]):
        sid=row.get('section');scope(d,[sid])
        if sid in seen:raise ValueError('条款映射重复')
        seen.add(sid)
        if row.get('disposition') not in choices or not row.get('note','').strip():raise ValueError('需明确对照结论及理由')
        targets=row.get('cards',[])
        if set(targets)-known.keys():raise ValueError('对照卡片不存在')
        if any(known[x].type in ('requirement','todo','module') for x in targets):raise ValueError('现状对照需基础知识卡片')
        if row['disposition']=='reuse' and not targets:raise ValueError('复用结论需要已有卡片')
        if row['disposition'] in ('reuse','create','revise') and not row.get('implementationEvidence','').strip():raise ValueError('现状结论需实际实现依据，不得以 PRD 代替')
        for p in row.get('outputs',[]):
            if row['disposition'] not in ('create','revise') or p.get('type') in ('requirement','todo','module'):raise ValueError('对照阶段只补充现状基础知识')
            payloads.append((p,row['disposition']=='revise'))
        if row['disposition'] in ('create','revise') and not row.get('outputs') and not targets:raise ValueError('需提供补充草稿或已建立卡片')
        row['basis']=next(s['intentHash'] for s in d['sections'] if s['id']==sid)
        row['cardBasis']={cid:known[cid].content_hash for cid in targets}
    plan['coverage'] = {'mapped':len(seen),'available':len(required),'remaining':sorted(required-seen)}
    staged=batch(root,payloads,st['owner'])
    if staged and not apply:raise ValueError('含卡片变更的对照需要 --apply；仅分析请勿携带 outputs')
    plan=copy.deepcopy(plan);plan['clarifications']=prd.clarification_hash(root,doc)
    plan['cards']=[c.id for c,_ in staged]
    resulting=dict(known,**{c.id:c for c,_ in staged})
    for row in plan['items']:
        row['cards']=list(dict.fromkeys(row.get('cards',[])+[p['id'] for p in row.pop('outputs',[])]))
        row['cardBasis']={cid:resulting[cid].content_hash for cid in row['cards']}
    plan['baseline']={cid:resulting[cid].content_hash for row in plan['items'] for cid in row.get('cards',[])}
    for c,update in staged:card_write.stage(root,c,st['owner'],'PRD 现状知识对照',update)
    dest=prd.folder(root,doc)
    prd.write(dest/'analyses'/(d['version']+'.json'),plan)
    prd.write(dest/'mapping.json',plan);prd.write(dest/'analyses'/(d['version']+'-'+prd.digest(plan)[:12]+'.json'),plan)
    return plan


def targets_of(relations, kind):
    return [r['targetId'] for r in relations if r['type']==kind]


def requirement_body(row, old):
    fields = (
        ('goal', '## 需求说明\n', r'.*?(?=\n+(?:范围：|#{1,6} )|\Z)', ''),
        ('scope', '范围：', r'[^\n]*', '见关联条款'),
        ('acceptance', '## 验收与完成总结\n', r'- [^\n]*(?:\n- [^\n]*)*', []),
        ('knowledgeImpact', '知识影响（待交付后核对）：', r'[^\n]*', '依据实际实现分析，关闭时完成知识融合'),
    )
    body = old.body if old else ''
    if old and not any(key in row for key, *_ in fields):
        return body
    for key, label, pattern, default in fields:
        if old and key not in row:
            continue
        value = row.get(key, default)
        if key == 'acceptance':
            if not isinstance(value,list) or not value or any(not isinstance(x,str) or not x.strip() for x in value):
                raise ValueError('请填写独立验收标准')
            value = '\n'.join('- '+x for x in value)
        if key == 'goal' and not value.strip():
            raise ValueError('请填写需求目标')
        replacement = label + value
        body, count = re.subn('^'+re.escape(label)+pattern, lambda _: replacement, body,
                              count=1, flags=re.M | re.S)
        if not count:
            body = body.rstrip()+'\n\n'+replacement+'\n'
    return body.strip()+'\n'


def split(root,doc,plan,apply=False):
    d=current(root,doc,plan);st=prd.state(root,doc);existing=prd.cards(root)
    m=d.get('mapping')
    mapped = {item['section']:item for item in (m or {}).get('items',[])}
    rows=plan.get('requirements',[])
    if not rows:raise ValueError('拆分计划不能为空')
    ids=[r['id'] for r in rows]
    if len(set(ids))!=len(ids):raise ValueError('需求 ID 重复')
    by_id={r['id']:r for r in rows}
    lookup=loader.card_lookup(existing.values())
    previous = {c.id:loader.resolve_relations(c, lookup) for c in existing.values() if c.type=='requirement'}
    parents = {}
    for parent, relations in previous.items():
        for relation in relations:
            if relation['type']=='contains':
                parents.setdefault(relation['targetId'],set()).add(parent)
    for row in rows:
        if 'parent' in row:
            affected = parents.get(row['id'],set()) | ({row['parent']} if row['parent'] else set())
            if affected - by_id.keys():
                raise ValueError('调整父子关系请同时更新原父项和新父项')
    changes = []
    signature=prd.digest(plan);record=prd.read(prd.folder(root,doc)/'splits'/(signature+'.json'))
    if record:
        if any(cid not in existing for cid in record['cards']):raise ValueError('拆分记录中的卡片已缺失')
        return dict(record,reused=True)
    payloads=[];cancel=[]
    for row in rows:
        cid=row['id'];old=existing.get(cid);action=row.get('action','create')
        if not cid.startswith(st['cardPrefix']+'/'):raise ValueError('需求应位于本文档的卡片前缀内')
        if action not in ('create','update','cancel'):raise ValueError('需求 action 仅支持 create/update/cancel')
        if old:
            if old.type!='requirement' or old.fm.get('prdRef',{}).get('document')!=doc:raise ValueError('不是本文档的需求')
            if old.fm.get('workStatus')=='closed':raise ValueError('已关闭需求保持历史，请另建后续需求')
            if row.get('baseHash')!=old.content_hash:raise ValueError('修改已有需求需要当前 baseHash')
            if action=='create':raise ValueError('已有需求需显式 update')
            if st['owner'] not in [old.fm['owner'],*old.fm.get('reviewers',[])]:raise ValueError('无权修订需求')
        elif action!='create':raise ValueError('需先建立需求')
        if action=='cancel':
            if not row.get('reason','').strip():raise ValueError('取消需说明原因')
            cancel.append((old,row['reason']));continue
        old_ref = old.fm.get('prdRef',{}) if old else {}
        sections = row.get('sections',old_ref.get('sections',[]))
        hashes = scope(d,sections)
        for sid in sections:
            item = mapped.get(sid)
            if not item or item.get('basis') != hashes[sid]:
                raise ValueError('先完成本次所用条款的知识对照: '+sid)
            if any(key not in existing or existing[key].content_hash!=value
                   for key,value in item.get('cardBasis',{}).items()):
                raise ValueError('本条款的对照知识已变化，请刷新对照: '+sid)
        relations = previous.get(cid,[])
        children = targets_of(relations,'contains')
        for child in rows:
            if child.get('parent')==cid and child.get('action')!='cancel':
                if child['id'] not in children:children.append(child['id'])
            elif child['id'] in children and ('parent' in child or child.get('action')=='cancel'):
                children.remove(child['id'])
        deps=row.get('dependsOn',targets_of(relations,'dependsOn'));involves=row.get('involves',targets_of(relations,'involves'))
        if cid in deps or set(deps)-set(ids)-existing.keys():raise ValueError('依赖需求不存在或自依赖')
        if any(x not in by_id and existing[x].type!='requirement' for x in deps):raise ValueError('依赖需为需求卡片')
        if set(involves)-existing.keys() or any(existing[x].type in ('todo','requirement') for x in involves):raise ValueError('involves 应关联已有知识或模块')
        wanted = {'contains':children, 'dependsOn':deps, 'involves':involves}
        rel = [r for r in relations if r['type'] not in wanted or r['targetId'] in wanted[r['type']]]
        kept = {(r['type'],r['targetId']) for r in rel}
        for kind, members in wanted.items():
            rel.extend({'type':kind,'targetId':member} for member in members if (kind,member) not in kept)
        payload = copy.deepcopy(old.fm) if old else {'owner':st['owner']}
        payload.update(id=cid,type='requirement',status='draft',relations=rel,body=requirement_body(row,old),
                       title=row.get('title',payload.get('title','')),
                       prdRef={'document':doc,'version':d['version'],'sections':sections,'sectionHashes':hashes})
        if 'goal' in row:payload['summary']=row['goal'][:200]
        evidence = payload.setdefault('evidence',{'items':[]})['items']
        evidence[:] = [e for e in evidence if not (e.get('kind')=='doc' and old_ref and
                     e.get('ref')==str((prd.folder(root,doc)/'versions'/old_ref['version']/'source.md').relative_to(root)))]
        evidence.append({'kind':'doc','ref':d['sourcePath'],'status':'valid'})
        if 'assignee' in row:
            if row['assignee']:payload['assignee']=row['assignee']
            else:payload.pop('assignee',None)
        ids_to_check = row.get('anchors',old_ref.get('anchors',[]))
        if ids_to_check:
            from . import anchors
            payload['prdRef'].update(anchors=ids_to_check,anchorHashes=anchors.hashes(root,doc,ids_to_check,sections))
        payloads.append((payload,action=='update'))
        before={(r['type'],r['targetId']) for r in relations}
        after={(r['type'],r['targetId']) for r in rel}
        changes.append({'id':cid,'added':sorted(after-before),'removed':sorted(before-after),
                        'previousAssignee':old.fm.get('assignee') if old else None,'assignee':payload.get('assignee')})
    graph = dict(previous)
    graph.update({p['id']:p['relations'] for p,_ in payloads})
    def visit(node,path,kind):
        if node in path:raise ValueError('需求关系成环: '+node)
        if kind=='contains' and len(path)>=3:raise ValueError('需求最多三层：大需求—中需求—小需求')
        for rel in graph.get(node,[]):
            if rel['type']==kind:visit(rel['targetId'],path|{node},kind)
    changed_parents = {p['id'] for p,_ in payloads if
                       targets_of(p['relations'],'contains') != targets_of(previous.get(p['id'],[]),'contains')}
    ancestors = set(changed_parents)
    queue = list(ancestors)
    for child in queue:
        for parent in parents.get(child, set()) - ancestors:
            ancestors.add(parent)
            queue.append(parent)
    for cid in ancestors:
        visit(cid,set(),'contains')
    for cid in ids:
        visit(cid,set(),'dependsOn')
    staged=batch(root,payloads,st['owner'])
    result={'document':doc,'version':d['version'],'cards':ids,'changes':changes,'reused':False,'applied':apply}
    if apply:
        for c,update in staged:card_write.stage(root,c,st['owner'],'需求拆分或显式修订',update)
        for old,reason in cancel:
            old.fm.update(status='archived');old.body+='\n### 取消原因\n'+reason+'\n';prd.save_card(root,old,st['owner'],reason)
        prd.write(prd.folder(root,doc)/'splits'/(signature+'.json'),result)
    return result
