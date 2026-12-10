"""Task feedback and knowledge gaps as portable append-only local records."""
import datetime
import json
from pathlib import Path
import uuid

from . import loader


def items(root):
    out=[]
    for path in sorted((Path(root)/'events/feedback').glob('*.jsonl')):
        state={}
        for line in path.read_text(encoding='utf-8').splitlines():
            event=json.loads(line)
            state.update(event)
        if state:
            out.append(state)
    return out


def _append(root, item):
    path=Path(root)/'events/feedback'/(item['id']+'.jsonl')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a',encoding='utf-8') as f:
        f.write(json.dumps(item,ensure_ascii=False)+'\n')


def add(root, kind, note, cards=(), query='', task='', module='', by='unknown'):
    known={c.id for c in loader.load_cards(root)[0]}
    if not note.strip() or (kind in ('useful','error') and not cards):
        raise SystemExit('请填写实际说明；useful/error 需关联卡片')
    if kind=='miss' and not query.strip():
        raise SystemExit('未命中反馈需提供 query')
    if set(cards)-known or (module and module not in known):
        raise SystemExit('反馈关联卡片不存在')
    item={'id':'fb-'+uuid.uuid4().hex[:16],'kind':kind,'note':note,'cards':list(dict.fromkeys(cards)),
          'query':query,'task':task,'module':module,'by':by,
          'at':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
          'resolved':kind=='useful'}
    _append(root,item)
    if kind=='useful':
        from .ops import record_usage
        for cid in item['cards']:
            record_usage(root,cid,'cite','feedback:'+item['id'])
    return item


def resolve(root, fid, note, cards=(), by='unknown'):
    current=next((x for x in items(root) if x['id']==fid),None)
    if not current:
        raise SystemExit('反馈不存在')
    if not note.strip():
        raise SystemExit('解决反馈需说明验证结果或处理去向')
    known={c.id for c in loader.load_cards(root)[0]}
    if set(cards)-known:
        raise SystemExit('成果卡片不存在')
    update={'id':fid,'resolved':True,'resolution':note,'resolutionCards':list(cards),
            'resolvedBy':by,'resolvedAt':datetime.datetime.now().astimezone().isoformat(timespec='seconds')}
    _append(root,update)
    return dict(current,**update)


def visible_items(root,cards):
    lookup = loader.card_lookup(cards)
    visible = []
    for item in items(root):
        refs = item.get('cards', []) + item.get('resolutionCards', [])
        if item.get('module'):
            refs.append(item['module'])
        if any(ref not in lookup for ref in refs):
            continue
        for key in ('cards', 'resolutionCards'):
            if key in item:
                item[key] = list(dict.fromkeys(lookup[ref].id for ref in item[key]))
        if item.get('module'):
            item['module'] = lookup[item['module']].id
        visible.append(item)
    return visible
