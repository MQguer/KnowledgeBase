"""Stable exact-match paragraph, list and table-row anchors; explicit alignment for edits."""
import re
from collections import Counter
from . import prd


def build(sections, previous=(), alignment=None):
    rows=[]
    for section in sections:
        block=[]
        def flush():
            if block:
                rows.append({'section':section['id'],'kind':'paragraph','text':'\n'.join(block)});block.clear()
        fence=None
        for line in section['text'].splitlines():
            mark=re.match(r'^\s*(`{3,}|~{3,})',line)
            if mark:
                token=mark[1][0];fence=None if fence==token else token
            if fence or mark:
                block.append(line);continue
            if not line.strip() or re.match(r'^#{1,6}\s',line):flush();continue
            kind='table-row' if line.lstrip().startswith('|') else 'list-item' if re.match(r'^\s*(?:[-*+] |\d+[.)] )',line) else None
            if kind:
                flush()
                if not re.match(r'^\s*\|?\s*:?-{3}',line):rows.append({'section':section['id'],'kind':kind,'text':line})
            else:block.append(line)
        flush()
    counts=Counter();old={(a['section'],a['kind'],a['text'],a.get('occurrence',1)):a['id'] for a in previous}
    for row in rows:
        key=(row['section'],row['kind'],row['text']);counts[key]+=1;row['occurrence']=counts[key]
        row['id']=old.get((*key,counts[key]),'a-'+prd.digest([*key,counts[key]])[:16]);row['hash']=prd.digest(row['text'])
    alignment=alignment or {};by={a['id']:a for a in rows};prior={a['id'] for a in previous}
    if set(alignment)-by.keys() or set(alignment.values())-prior:raise ValueError('锚点对齐需引用本版候选 ID 与上版 ID')
    for key,value in alignment.items():by[key]['id']=value
    if len({a['id'] for a in rows})!=len(rows):raise ValueError('锚点对齐不是一对一关系')
    return rows


def current(root,doc,version=None):
    d=prd.show(root,doc,version);items=prd.read(prd.folder(root,doc)/'versions'/d['version']/'anchors.json',[])
    sections={s['id']:s for s in d['sections']}
    for a in items:
        a['intentHash']=prd.intent_hash(root,doc,a['section'],a['hash'],d['corrections'])
        a['blocked']=sections.get(a['section'],{}).get('blocked',True)
    return items


def hashes(root,doc,ids,sections=None):
    items={a['id']:a for a in current(root,doc)}
    if not isinstance(ids,list) or not ids or set(ids)-items.keys():raise ValueError('需关联有效需求锚点')
    if any(items[x]['blocked'] for x in ids):raise ValueError('锚点仍有待澄清事项')
    if sections is not None and any(items[x]['section'] not in sections for x in ids):raise ValueError('锚点不属于所选来源章节')
    return {x:items[x]['intentHash'] for x in ids}
