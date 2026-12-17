"""Task feedback and knowledge gaps as portable append-only local records."""
import datetime
import hashlib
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


CAUSES = {'source': '核对来源版本', 'missing': '补充缺失知识', 'retrieval': '核对检索范围与叫法',
          'reasoning': '核对回答的推理与引用', 'scope': '补清适用条件', 'unknown': '待定位原因'}


def add(root, kind, note, cards=(), query='', task='', module='', by='unknown', *,
        trace=None, answer='', correction='', cause='unknown', project=None, available=None,
        cited=None, import_key=None):
    from .knowledge import citation
    lookup = loader.card_lookup(available if available is not None else loader.load_cards(root)[0])
    if trace is not None:
        trace = trace.get('retrievalRecord', trace) if isinstance(trace, dict) else None
        if not isinstance(trace, dict) or not trace.get('query') or not isinstance(trace.get('matches'), list):
            raise ValueError('请提供 search 或 context 输出的 JSON 检索记录')
        if query and query != trace['query']:
            raise ValueError('问题和检索记录不一致')
        if trace.get('scope', {}).get('project') != project:
            raise ValueError('请在原检索项目中记录反馈')
        query = trace['query']
        if any(m.get('cardId') not in lookup for m in trace['matches']):
            raise ValueError('检索记录包含不存在或不可见的卡片')
    if not note.strip() or (kind == 'useful' and not cards) or (kind == 'error' and not (cards or query)):
        raise SystemExit('请填写实际说明，有用反馈需关联卡片，错误反馈请提供问题或卡片')
    if kind=='miss' and not query.strip():
        raise SystemExit('未命中反馈需提供 query')
    if set(cards)-lookup.keys() or (module and module not in lookup):
        raise SystemExit('反馈关联卡片不存在')
    if cause not in CAUSES:
        raise ValueError('未知的反馈原因')
    item={'id':'fb-'+uuid.uuid4().hex[:16],'kind':kind,'note':note,'cards':list(dict.fromkeys(cards)),
          'query':query,'task':task,'module':module,'by':by,
          'at':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
          'resolved':kind=='useful', 'answer':answer, 'correction':correction, 'cause':cause,
          'project':project, 'citedAtFeedback':cited if cited is not None else [citation(lookup[cid]) for cid in cards]}
    if import_key:
        item['importKey'] = import_key
        item['citationChanged'] = any(c.get('snapshot') != citation(lookup[c['cardId']])['snapshot'] for c in cited)
    if trace is not None:
        item['trace'] = trace
    _append(root,item)
    if kind=='useful':
        from .ops import record_usage
        for cid in item['cards']:
            record_usage(root,cid,'cite','feedback:'+item['id'])
    return item


def import_file(root, path, available, project=None, by='unknown'):
    """Keep the evidence from the exported page, even after a card is revised or renamed."""
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict) or data.get('kind') != 'knowledge-feedback' or data.get('version') != 1:
        raise ValueError('请选择工作台下载的反馈文件')
    fields = data.get('feedback')
    if not isinstance(fields, dict) or fields.get('kind') not in ('useful', 'miss', 'error'):
        raise ValueError('请核对反馈类型')
    if fields.get('project') != project:
        raise ValueError('请在原项目中导入反馈')
    cid = fields.get('cardId')
    cited = fields.get('citation')
    lookup = loader.card_lookup(available)
    if cid and (not isinstance(cid, str) or cid not in lookup):
        raise ValueError('请在包含原卡片的知识库中导入反馈')
    if cid and (not isinstance(cited, dict) or cited.get('cardId') != cid or not cited.get('snapshot')):
        raise ValueError('请核对反馈文件的卡片与引用版本')
    key = hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    old = next((f for f in items(root) if f.get('importKey') == key), None)
    if old:
        return {'id': old['id'], 'duplicate': True, 'resolved': old['resolved']}
    text = {k: fields.get(k, '') for k in ('query', 'note', 'answer', 'correction')}
    if not all(isinstance(x, str) for x in text.values()):
        raise ValueError('请核对反馈内容')
    return add(root, fields['kind'], cards=[lookup[cid].id] if cid else [], by=by,
               cause=fields.get('cause', 'unknown'), project=project, available=available,
               cited=[cited] if cid else [], import_key=key, **text)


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


def visible_items(root, cards, project=None):
    lookup = loader.card_lookup(cards)
    visible = []
    for item in items(root):
        if item.get('project') != project:
            continue
        refs = item.get('cards', []) + item.get('resolutionCards', [])
        trace = item.get('trace', {})
        refs += [m['cardId'] for m in trace.get('matches', [])]
        refs += [v for k, v in trace.get('scope', {}).items()
                 if k in ('module', 'requirement') and v and '/' in v]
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
