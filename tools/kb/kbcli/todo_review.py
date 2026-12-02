"""Apply explicit offline human answers against the displayed source baseline."""
from . import loader, prd


def baseline(root,card):
    ref=card.fm['prdRef'];d=prd.show(root,ref['document'])
    sections={s['id']:s['intentHash'] for s in d['sections'] if '*' in ref['sections'] or s['id'] in ref['sections']}
    return {'cardId':card.id,'baseRevision':card.fm['revision'],'baseContentHash':card.content_hash,
            'sourceHash':loader.source_hash(card.path),'document':ref['document'],
            'documentVersion':d['version'],'sourceSections':sections}


def apply(root,data,dry_run=False):
    if not isinstance(data,dict) or data.get('kind')!='todo-decisions' or data.get('schemaVersion')!='1.0.0':
        raise ValueError('请提供待办页面导出的处理结果，不是填写草稿或评审文件')
    actor=data.get('actor');items=data.get('items')
    if not isinstance(actor,str) or not actor.strip() or not isinstance(items,list) or not items:
        raise ValueError('需填写处理人和至少一条待办结论')
    known=prd.cards(root);checked=[];seen=set()
    report={'ready':0,'applied':0,'conflict':0,'invalid':0,'details':[],'dryRun':dry_run}
    for item in items:
        cid=item.get('cardId');card=known.get(cid);reason=None;kind='invalid'
        if cid in seen:reason='同一待办重复填写'
        elif not card or card.type!='todo' or card.status=='archived':reason='待办不存在或已经归档'
        elif item.get('action') not in ('resolve','cancel') or not isinstance(item.get('answer'),str) or not item['answer'].strip():reason='需明确选择解决/取消并填写用户答复或原因'
        else:
            current=baseline(root,card)
            keys=('baseRevision','baseContentHash','sourceHash','document','sourceSections')
            if card.fm.get('todoStatus')!='open' or any(item.get(k)!=current[k] for k in keys):
                reason='待办或相关来源已变化；请刷新页面后重新确认';kind='conflict'
            else:checked.append(item)
        seen.add(cid)
        if reason:report[kind]+=1;report['details'].append({'cardId':cid,'result':kind,'reason':reason})
    # Preflight the entire user file before changing any card.
    if report['conflict'] or report['invalid']:return report
    report['ready']=len(checked)
    for item in checked:
        if not dry_run:
            prd.todo_resolve(root,item['cardId'],item['answer'].strip(),actor.strip(),item['action']=='cancel');report['applied']+=1
        report['details'].append({'cardId':item['cardId'],'result':'ready' if dry_run else 'applied'})
    return report
