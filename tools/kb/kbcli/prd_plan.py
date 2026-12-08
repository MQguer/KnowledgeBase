"""Agent-authored knowledge mapping and bounded requirement decomposition."""
import copy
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
    available=[c for c in prd.cards(root).values() if c.type not in ('requirement','todo','module') and (include_restricted or c.fm.get('acl')!='restricted')]
    rows=[];previous={r['section']:r for r in (d.get('mapping') or {}).get('items',[])}
    for s in d['sections']:
        if s['blocked']:continue
        candidates=knowledge.similar(available,None,s['title']+' '+s['text'],6,include_restricted)
        saved=previous.get(s['id']);reusable=bool(saved and saved.get('basis')==s['intentHash'])
        if reusable:
            known=prd.cards(root)
            reusable=all(cid in known and known[cid].content_hash==h for cid,h in saved.get('cardBasis',{}).items())
        rows.append({'section':s['id'],'title':s['title'],'candidates':candidates,'reusable':reusable,'previous':saved,'disposition':'unassessed','note':'候选不是实现证据；读取候选全文及当前代码后确认复用、修订、缺失或计划新增'})
    return {'document':doc,'version':d['version'],'items':rows,'blocked':[s['id'] for s in d['sections'] if s['blocked']]}


def mapping(root,doc,plan,apply=False):
    d=current(root,doc,plan);known=prd.cards(root);st=prd.state(root,doc);payloads=[];seen=set()
    plan=copy.deepcopy(plan)
    if plan.get('partial'):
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
    required={s['id'] for s in d['sections'] if not s['blocked']}
    if seen!=required:raise ValueError('需覆盖所有未阻塞条款；无业务含义的章节可显式 skip')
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
    prd.write(dest/'mapping.json',plan);prd.write(dest/'analyses'/(d['version']+'-'+prd.digest(plan)[:12]+'.json'),plan)
    return plan


def split(root,doc,plan,apply=False):
    d=current(root,doc,plan);st=prd.state(root,doc);existing=prd.cards(root)
    m=d.get('mapping')
    if not d['mappingCurrent']:raise ValueError('先完成当前版本知识对照，答复变化后也需重新核对')
    if any(existing.get(cid) is None or existing[cid].content_hash!=h for cid,h in m.get('baseline',{}).items()):raise ValueError('对照知识已变化，请刷新对照')
    rows=plan.get('requirements',[])
    if not rows:raise ValueError('拆分计划不能为空')
    ids=[r['id'] for r in rows]
    if len(set(ids))!=len(ids):raise ValueError('需求 ID 重复')
    by_id={r['id']:r for r in rows};parents={r['id']:r.get('parent') for r in rows}
    # Include existing requirement hierarchy, so partial updates cannot bypass depth/cycles.
    lookup=loader.card_lookup(existing.values())
    for c in existing.values():
        if c.type=='requirement':
            for rel in loader.resolve_relations(c,lookup):
                if rel['type']=='contains':parents.setdefault(rel['targetId'],c.id)
    for cid in ids:
        chain=set();node=cid
        while node:
            if node in chain:raise ValueError('需求包含关系成环')
            chain.add(node);node=parents.get(node)
        if len(chain)>3:raise ValueError('需求最多三层：大需求—中需求—小需求')
    signature=prd.digest(plan);record=prd.read(prd.folder(root,doc)/'splits'/(signature+'.json'))
    if record:
        if any(cid not in existing for cid in record['cards']):raise ValueError('拆分记录中的卡片已缺失')
        return dict(record,reused=True)
    payloads=[];cancel=[]
    for row in rows:
        cid=row['id'];hashes=scope(d,row.get('sections',[]));old=existing.get(cid);action=row.get('action','create')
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
        if not row.get('goal','').strip() or not isinstance(row.get('acceptance'),list) or not row['acceptance'] or any(not isinstance(x,str) or not x.strip() for x in row['acceptance']):raise ValueError('可分配需求需目标和独立验收标准')
        parent=row.get('parent')
        if parent and parent not in by_id:raise ValueError('修改父子关系需将父需求一起纳入本次计划')
        deps=row.get('dependsOn',[]);involves=row.get('involves',[])
        if cid in deps or set(deps)-set(ids)-existing.keys():raise ValueError('依赖需求不存在或自依赖')
        if any((by_id.get(x) is None and existing[x].type!='requirement') for x in deps):raise ValueError('依赖需为需求卡片')
        if set(involves)-existing.keys() or any(existing[x].type in ('todo','requirement') for x in involves):raise ValueError('involves 应关联已有知识或模块')
        rel=[{'type':'contains','targetId':r['id']} for r in rows if r.get('parent')==cid and r.get('action')!='cancel']
        rel += [{'type':'dependsOn','targetId':x} for x in deps]+[{'type':'involves','targetId':x} for x in involves]
        payload={'id':cid,'type':'requirement','title':row.get('title',''),'summary':row['goal'][:200],'owner':st['owner'],'prdRef':{'document':doc,'version':d['version'],'sections':row['sections'],'sectionHashes':hashes},'relations':rel,'evidence':{'items':[{'kind':'doc','ref':d['sourcePath'],'status':'valid'}]},'body':'## 需求说明\n'+row['goal']+'\n\n范围：'+row.get('scope','见关联条款')+'\n\n## 验收与完成总结\n'+'\n'.join('- '+a for a in row['acceptance'])+'\n\n知识影响（待交付后核对）：'+row.get('knowledgeImpact','依据实际实现分析，关闭时完成知识融合')+'\n'}
        if row.get('assignee'):payload['assignee']=row['assignee']
        if row.get('anchors'):
            from . import anchors
            payload['prdRef']['anchors']=row['anchors'];payload['prdRef']['anchorHashes']=anchors.hashes(root,doc,row['anchors'],row['sections'])
        payloads.append((payload,action=='update'))
    # Validate dependency cycles across existing and planned requirements.
    edges={c.id:[r['targetId'] for r in loader.resolve_relations(c,lookup) if r['type']=='dependsOn'] for c in existing.values() if c.type=='requirement'}
    edges.update({r['id']:r.get('dependsOn',[]) for r in rows})
    def visit(n,path):
        if n in path:raise ValueError('需求依赖成环')
        for x in edges.get(n,[]):visit(x,path|{n})
    for cid in ids:visit(cid,set())
    staged=batch(root,payloads,st['owner'])
    result={'document':doc,'version':d['version'],'cards':ids,'reused':False,'applied':apply}
    if apply:
        for c,update in staged:card_write.stage(root,c,st['owner'],'需求拆分或显式修订',update)
        for old,reason in cancel:
            old.fm.update(status='archived');old.body+='\n### 取消原因\n'+reason+'\n';prd.save_card(root,old,st['owner'],reason)
        prd.write(prd.folder(root,doc)/'splits'/(signature+'.json'),result)
    return result
