"""Opinion-led reconstruction queue. The agent writes content; no automatic approval."""
import copy
import datetime
import hashlib
from pathlib import Path
from . import loader,prd,revisions,card_write,events


def path(root,cid,project=None):
    prefix=hashlib.sha256(project.encode()).hexdigest()[:12]+'__' if project else ''
    return Path(root)/'review-work'/(prefix+cid.replace('/','__')+'.json')

def get(root,cid,project=None,aliases=()):
    for candidate in (cid,*aliases):
        record=prd.read(path(root,candidate,project))
        if record:
            return dict(record,cardId=cid)
    return None


def feedback(root,card,entry,state):
    data=get(root,card.id,card.project,card.fm.get('aliases',[])) or {'cardId':card.id,'project':card.project,'history':copy.deepcopy(card.fm.get('reviewFeedback',[]))}
    data['history'].append(copy.deepcopy(entry));data.update(status=state,lastReview=entry)
    prd.write(path(root,card.id,card.project),data)


def queue(root,include_restricted=False):
    known=prd.cards(root);pending={c.id:c for c in revisions.pending(root)[0]};items=[]
    records=[get(root,c.id,aliases=c.fm.get('aliases',[])) for c in known.values()]
    records=[r for r in records if r]
    recorded={r['cardId'] for r in records}
    # Older retained needsChange feedback remains usable without a migration write.
    for cid,c in dict(known,**pending).items():
        history=c.fm.get('reviewFeedback',[])
        if cid not in recorded and history and c.status in ('draft','active','stale') and (history[-1]['action']=='needsChange' or history[-1].get('disposition')=='retain'):
            records.append({'cardId':cid,'status':'pending','history':history})
    for data in records:
        live=known.get(data['cardId']);c=pending.get(data['cardId'],live)
        if not c or not live or data['status'] not in ('pending','staged') or (not include_restricted and (c.fm.get('acl')=='restricted' or live.fm.get('acl')=='restricted')):continue
        items.append({'cardId':c.id,'title':c.fm['title'],'status':data['status'],'path':c.rel,'baseRevision':c.fm['revision'],
                      'baseContentHash':c.content_hash,'sourceHash':loader.source_hash(c.path),'feedback':data['history'],
                      'response':data.get('response'),'body':c.body,'card':c.fm,'isRevision':c.id in pending})
    return {'items':items}


def rebuild(root,plan,by,dry_run=False,include_restricted=False):
    items=plan.get('items') if isinstance(plan,dict) else None
    if not isinstance(items,list) or not items:raise ValueError('请提供要重建的保留卡片及逐项处理说明')
    available={x['cardId']:x for x in queue(root,include_restricted)['items']};known=prd.cards(root);pending={c.id:c for c in revisions.pending(root)[0]}
    staged=[];seen=set()
    for row in items:
        cid=row.get('cardId');current=available.get(cid)
        if not current or cid in seen:raise ValueError('卡片不在待处理清单中或 ID 重复')
        seen.add(cid);live=known[cid];source=pending.get(cid,live)
        if by not in [live.fm['owner'],*live.fm.get('reviewers',[])]:raise ValueError('无权修订该卡片: '+cid)
        if any(row.get(k)!=current[k] for k in ('baseRevision','baseContentHash','sourceHash')):raise ValueError('卡片或意见已变化，请重新读取待重建清单: '+cid)
        if not isinstance(row.get('response'),str) or not row['response'].strip():raise ValueError('每张卡需要说明如何处理用户意见')
        payload=copy.deepcopy(row.get('card',{}))
        if payload.get('id')!=cid or payload.get('type')!=source.type:raise ValueError('重建保留原 ID 和类型；结构性拆分/合并另行处理')
        payload['owner']=live.fm['owner'];payload['reviewFeedback']=copy.deepcopy(source.fm.get('reviewFeedback',[]))
        if source.type=='requirement':payload['workStatus']='open';payload.pop('closedAt',None)
        candidate=card_write.prepare(root,payload)
        if candidate.content_hash==source.content_hash:raise ValueError('重建内容未变化；不能只勾选已处理意见')
        if live.status not in ('draft','active','stale'):raise ValueError('删除或归档的卡片不参与重建')
        staged.append((source,candidate,row))
    result={'cards':[c.id for _,c,_ in staged],'applied':not dry_run,'next':'重新生成人工评审；修订稿使用 revisions 范围'}
    if dry_run:return result
    for source,candidate,row in staged:
        if source.id in pending:
            revisions.archive(root,source,keep_pending=True)
            candidate.path=source.path;candidate.fm['revision']=source.fm['revision']+1
            Path(candidate.path).write_text(loader.dump_card(candidate.fm,candidate.body),encoding='utf-8')
            events.append_event(root,events.make_event(root,known[source.id],'revision-rebuilt',known[source.id].status,known[source.id].status,by,row['response'],'rework',before_hash=source.content_hash,after_hash=candidate.content_hash))
        else:card_write.stage(root,candidate,by,row['response'],update=True,source='rework')
        data=get(root,source.id,aliases=source.fm.get('aliases',[])) or {'cardId':source.id,'project':None,'history':copy.deepcopy(source.fm.get('reviewFeedback',[]))};data.update(status='staged',response=row['response'],rebuiltAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),rebuiltBy=by)
        data.setdefault('rebuildHistory',[]).append({'response':row['response'],'at':data['rebuiltAt'],'by':by,'contentHash':candidate.content_hash})
        prd.write(path(root,source.id),data)
    return result
