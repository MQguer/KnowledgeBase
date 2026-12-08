"""Knowledge closeout plans, staged changes and approval-gated retirement."""
import copy
import datetime
from pathlib import Path
from . import loader, events, revisions, card_write, prd, prd_plan


def path(root,cid):return Path(root)/'delivery'/(cid.replace('/','__')+'.json')


def record(root,cid):return prd.read(path(root,cid))


def requirement(root,cid):
    c=prd.cards(root).get(cid)
    if not c or c.type!='requirement':raise ValueError('需要需求卡片')
    if c.fm.get('workStatus')=='closed' or c.status=='archived':raise ValueError('已关闭/取消需求保持历史')
    return c


def source_blockers(root,c):
    ref=c.fm.get('prdRef')
    if not ref:return []
    d=prd.show(root,ref['document']);secs={s['id']:s for s in d['sections']};issues=[]
    if ref.get('anchors'):
        from . import anchors
        try:
            current=anchors.hashes(root,ref['document'],ref['anchors'])
            if current!=ref.get('anchorHashes'):issues.append('来源锚点变化，需显式核对需求')
        except ValueError as e:issues.append(str(e))
        return issues
    for sid in ref['sections']:
        if sid not in secs:issues.append('来源条款已删除: '+sid)
        elif secs[sid]['blocked']:issues.append('来源条款待澄清: '+sid)
        elif ref.get('sectionHashes',{}).get(sid)!=secs[sid].get('intentHash',secs[sid]['hash']):issues.append('来源条款变化，需显式核对并修订需求: '+sid)
    return issues


def reconcile(root,cid,plan,apply=False):
    req=requirement(root,cid);issues=source_blockers(root,req)
    if req.fm.get('requirementStage')=='proposal':raise ValueError('先通过需求预评审，再分析开发后的知识变更')
    if issues:raise ValueError('; '.join(issues))
    if not str(plan.get('deliveryEvidence','')).strip():raise ValueError('需记录已交付实现及验收依据')
    changes=plan.get('changes')
    if not isinstance(changes,list):raise ValueError('changes 必须为数组')
    if not changes and not str(plan.get('noChangeReason','')).strip():raise ValueError('无知识变更时需说明原因')
    previous=record(root,cid);signature=prd.digest(plan)
    if previous and previous.get('signature')==signature and previous.get('requirementHash')==req.content_hash:
        return dict(previous,reused=True)
    before=prd.cards(root);payloads=[];retire=[];used=set()
    for row in changes:
        action=row.get('action');outs=row.get('outputs',[]);sources=row.get('sources',[])
        if action not in ('create','revise','merge','split','archive','delete'):raise ValueError('未知知识变更动作')
        if action=='merge' and (len(sources)<2 or len(outs)!=1):raise ValueError('合并需多个来源和一个输出')
        if action=='split' and (len(sources)!=1 or len(outs)<2):raise ValueError('拆分需一个来源和多个输出')
        if action in ('create','revise') and not outs:raise ValueError('创建/修订需知识草稿')
        if action in ('archive','delete') and (not sources or outs or not row.get('reason','').strip()):raise ValueError('归档需来源和原因；删除保留归档历史')
        for sid in sources:
            c=before.get(sid)
            if not c or c.type in ('todo','requirement','module') or c.status not in ('active','stale','draft'):raise ValueError('无效知识来源: '+sid)
            if sid in used:raise ValueError('变更来源重复')
            if req.fm['owner'] not in [c.fm['owner'],*c.fm.get('reviewers',[])]:raise ValueError('仅知识 owner/reviewer 可安排撤下')
            if revisions.directory(root,sid).exists():raise ValueError('来源卡片有未完成修订')
            used.add(sid)
        if action in ('merge','split','archive','delete'):
            retire.append({'action':action,'sources':sources,'outputs':[p['id'] for p in outs],'reason':row.get('reason','交付后的知识融合'),'baseline':{s:before[s].content_hash for s in sources}})
        for p in outs:
            if p.get('type') in ('todo','requirement','module'):raise ValueError('收尾输出应为现状基础知识')
            payloads.append((p,action=='revise'))
    if set(p['id'] for p,_ in payloads)&used:raise ValueError('替代输出不能覆盖待撤下的来源')
    staged=prd_plan.batch(root,payloads,req.fm['owner'])
    previous=record(root,cid);signature=prd.digest(plan)
    if previous and previous.get('signature')==signature and previous.get('requirementHash')==req.content_hash:
        return dict(previous,reused=True)
    result={'cardId':cid,'requirementHash':req.content_hash,'signature':signature,'plan':copy.deepcopy(plan),'outputs':{},'retire':retire,'integrated':False}
    for c,update in staged:
        result['outputs'][c.id]=c.content_hash
    if apply:
        for c,update in staged:card_write.stage(root,c,req.fm['owner'],'交付后的知识整理',update)
        # Revision number is excluded from the hash; staged facts stay drafts.
        prd.write(path(root,cid),result)
        prd.write(Path(root)/'delivery/history'/cid.replace('/','__')/(signature+'.json'),result)
    return dict(result,applied=apply)


def output_blockers(root,data):
    known=prd.cards(root);issues=[]
    for cid,h in data.get('outputs',{}).items():
        c=known.get(cid)
        if not c or c.status!='active' or c.content_hash!=h or revisions.directory(root,cid).exists():issues.append('知识成果尚未评审通过或已变化: '+cid)
    return issues


def closure_blockers(root,card):
    if (not card.fm.get('prdRef') and not card.fm.get('requirementStage')) or card.fm.get('workStatus')=='closed':return []
    issues=source_blockers(root,card);data=record(root,card.id)
    if not data: return issues+['尚未分析交付后的知识变更']
    if data.get('requirementHash')!=card.content_hash:issues.append('需求变化，需重新分析知识融合')
    issues.extend(output_blockers(root,data))
    if not data.get('integrated'):issues.append('知识融合尚未完成')
    known=prd.cards(root)
    for row in data.get('retire',[]):
        for cid in row['sources']:
            c=known.get(cid)
            if not c or c.status!='archived':issues.append('知识来源尚未完成归档: '+cid)
    for rel in loader.resolve_relations(card,loader.card_lookup(known.values())):
        if rel['type']=='dependsOn' and (rel['targetId'] not in known or known[rel['targetId']].fm.get('workStatus')!='closed'):issues.append('依赖需求未关闭: '+rel['targetId'])
    return issues


def integrate(root,cid,by):
    req=requirement(root,cid);data=record(root,cid)
    if by not in [req.fm['owner'],*req.fm.get('reviewers',[])]:raise ValueError('仅需求 owner/reviewer 可融合')
    if not data:raise ValueError('先分析交付后的知识变更')
    issues=source_blockers(root,req)+output_blockers(root,data)
    if data['requirementHash']!=req.content_hash:issues.append('需求已变化')
    known=prd.cards(root)
    if data.get('integrated'):
        issues+=closure_blockers(root,req)
        if issues:raise ValueError('; '.join(issues))
        return data
    for row in data['retire']:
        for sid,h in row['baseline'].items():
            c=known.get(sid)
            if not c or c.content_hash!=h or revisions.directory(root,sid).exists():issues.append('来源知识已变化: '+sid)
            elif by not in [c.fm['owner'],*c.fm.get('reviewers',[])]:issues.append('无权归档来源知识: '+sid)
    if issues:raise ValueError('; '.join(issues))
    # Preflight complete; replacements are approved before originals leave retrieval.
    for row in data['retire']:
        for sid in row['sources']:
            c=known[sid]
            backup=Path(root)/'delivery/history'/cid.replace('/','__')/(data['signature']+'-'+sid.replace('/','__')+'.md')
            backup.parent.mkdir(parents=True,exist_ok=True);backup.write_text(loader.dump_card(c.fm,c.body),encoding='utf-8')
            c.fm['status']='archived'
            if row['action']=='merge':c.fm['mergedInto']=row['outputs'][0];c.fm['replacedBy']=row['outputs'][0]
            if row['action']=='split':c.fm['splitInto']=row['outputs']
            if row['action']=='delete':c.fm['deletedAt']=datetime.date.today().isoformat()
            prd.save_card(root,c,by,row['reason'])
    data.update(integrated=True,integratedBy=by,integratedAt=datetime.datetime.now(datetime.timezone.utc).isoformat())
    data['inboundReferences']=[{'cardId':c.id,'targetId':r['targetId']} for c in known.values() for r in c.relations if any(r['targetId'] in row['sources'] for row in data['retire'])]
    prd.write(path(root,cid),data)
    return data


def visible_record(root,cid,visible_ids):
    data=record(root,cid)
    if not data:return None
    linked=set(data.get('outputs',{}))|{s for row in data.get('retire',[]) for s in row.get('sources',[])}
    if linked-set(visible_ids):return {'hidden':True,'notice':'融合记录涉及未展示知识；明确要求包含受限内容后查看'}
    return data
