#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""知识基座 · 本地卡片可视化生成器（纯静态，无服务）

用法：
  python3 build.py                 # 默认以本工具上两级目录为知识基座根
  python3 build.py --root <dir>    # 指定知识基座根（包含 packs/ 与 core/）
  python3 build.py --open          # 生成后尝试用系统默认浏览器打开

产物（只写这里，不改任何卡片/文档）：
  <root>/generated/viewer/index.html   # 自包含单页（内联数据/CSS/JS，无网络请求）
  <root>/generated/viewer/data.json    # 同源数据快照（便于审计/排错）

依赖：Python 3.8+ 与 PyYAML（pip install pyyaml）。
历史来源（优先级）：events/cards/<id>.jsonl > Git 提交历史 > 文件 mtime（标注为推断）。
"""
import argparse
import datetime as dt
import glob
import html
import json
from pathlib import Path
import os
import re
import subprocess
import sys

try:
    import yaml
except Exception:  # pragma: no cover
    print('ERROR: 需要 PyYAML，请先执行：pip install pyyaml', file=sys.stderr)
    sys.exit(2)


KB_TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'kb'))
if KB_TOOLS not in sys.path:
    sys.path.insert(0, KB_TOOLS)
from kbcli.loader import read_text, parse_card, derive_confidence, load_cards
from kbcli import knowledge, sources, revisions, loader, prd, delivery, todo_review, workbench, review, rework, preanalysis, anchors
from kbcli.aggregate import describe
from kbcli.events import read_events as load_events
from kbcli.markdown import render_md
from kbcli.overlay import resolve_cards


def esc(s):
    return html.escape('' if s is None else str(s), quote=True)


_GIT_ROOT = None


def git_root(root):
    global _GIT_ROOT
    if _GIT_ROOT is not None:
        return _GIT_ROOT or None
    try:
        r = subprocess.run(['git', '-C', root, 'rev-parse', '--show-toplevel'],
                           capture_output=True, text=True, timeout=5)
        _GIT_ROOT = r.stdout.strip() if r.returncode == 0 else ''
    except Exception:
        _GIT_ROOT = ''
    return _GIT_ROOT or None


def load_git_history(root, path, limit=50):
    gr = git_root(root)
    if not gr:
        return []
    rel = os.path.relpath(path, gr)
    try:
        r = subprocess.run(['git', '-C', gr, 'log', '--follow', '--format=%h%x1f%an%x1f%ad%x1f%s',
                            '--date=iso', '-n', str(limit), '--', rel],
                           capture_output=True, text=True, timeout=8)
        if r.returncode != 0:
            return []
    except Exception:
        return []
    out = []
    for line in r.stdout.splitlines():
        parts = line.split('\x1f')
        if len(parts) == 4:
            out.append({'commit': parts[0], 'by': parts[1], 'at': parts[2], 'message': parts[3]})
    return out


def scan(root, project=None, legacy_patches=False, include_restricted=False):
    cards = []
    loaded, errors = load_cards(root)
    resolved, meta = resolve_cards(root, loaded, project=project, legacy_patches=legacy_patches)
    errors.extend(meta['issues'])
    visible = {c.id: c for c in resolved if include_restricted or c.fm.get('acl') != 'restricted'}
    pending_cards = {c.id: c for c in revisions.pending(root)[0] if c.id in visible and visible[c.id].project is None and (include_restricted or c.fm.get('acl') != 'restricted')}
    health_items = sources.scan(root, list(visible.values()), loader.repo_mapping(root))['items']
    for card in resolved:
        fm, body, path, rel, cid = card.fm, card.body, card.path, card.rel, card.id
        if fm.get('acl') == 'restricted' and not include_restricted:
            continue
        events = load_events(root, cid, card.project)
        git = load_git_history(root, path)
        mtime = dt.datetime.fromtimestamp(os.stat(path).st_mtime).astimezone().isoformat(timespec='seconds')
        cards.append({
            'id': cid,
            'type': fm.get('type'),
            'facets': fm.get('facets') or [],
            'title': fm.get('title'),
            'domain': fm.get('domain'),
            'module': fm.get('module'),
            'status': fm.get('status'),
            'workStatus': fm.get('workStatus'),
            'requirementStage': fm.get('requirementStage'),
            'question':fm.get('question'), 'answerHistory':fm.get('answerHistory',[]),
            'todoBaseline':todo_review.baseline(root,card) if card.type=='todo' and card.project is None else None,
            'todoContext':[{'title':s['title'],'text':s['text']} for s in prd.show(root,fm['prdRef']['document'])['sections'] if '*' in fm['prdRef']['sections'] or s['id'] in fm['prdRef']['sections']] if card.type=='todo' and fm.get('prdRef') else [],
            'todoStatus': fm.get('todoStatus'), 'assignee': fm.get('assignee'), 'prdRef': fm.get('prdRef'),
            'delivery': delivery.visible_record(root,card.id,visible) if fm.get('prdRef') and card.type=='requirement' else None,
            'closedAt': str(fm.get('closedAt') or ''),
            'aggregation': describe(card, visible, recursive=True),
            'quality': knowledge.evidence_quality(card),
            'health': [x for x in health_items if x['cardId'] == cid],
            'pendingRevision': {'path': pending_cards[cid].rel, 'revision': pending_cards[cid].fm['revision'], 'bodyHtml': render_md(pending_cards[cid].body)} if cid in pending_cards else None,
            'owner': fm.get('owner'),
            'reviewers': fm.get('reviewers') or [],
            'summary': fm.get('summary'),
            'scope': fm.get('scope') or {},
            'version': fm.get('version'),
            'schemaVersion': fm.get('schemaVersion'),
            'revision': fm.get('revision'),
            'acl': fm.get('acl'),
            'reviewIntervalDays': fm.get('reviewIntervalDays'),
            'validUntil': str(fm.get('validUntil') or ''),
            'confidence': derive_confidence(fm),
            'refs': fm.get('refs') or {},
            'evidence': fm.get('evidence') or {},
            'relations': loader.resolve_relations(card, loader.card_lookup(visible.values())),
            'reviewFeedback': fm.get('reviewFeedback') or [],
            'aliases': fm.get('aliases') or [],
            'supersedes': fm.get('supersedes') or [],
            'splitFrom': fm.get('splitFrom') or '',
            'splitInto': fm.get('splitInto') or [],
            'mergedFrom': fm.get('mergedFrom') or [],
            'mergedInto': fm.get('mergedInto') or '',
            'migratedFrom': fm.get('migratedFrom') or '',
            'migratedTo': fm.get('migratedTo') or '',
            'deprecatedAt': str(fm.get('deprecatedAt') or ''),
            'deletedAt': str(fm.get('deletedAt') or ''),
            'bodyHtml': render_md(body),
            'bodyText': body or '',
            'path': rel,
            'mtime': mtime,
            'history': {'events': events, 'git': git},
        })
    return cards, errors


def counts(cards, key):
    out = {}
    for c in cards:
        k = c.get(key) or '(未设置)'
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


def build(root, out_dir, project=None, legacy_patches=False, include_restricted=False, scene="browse"):
    cards, errors = scan(root, project, legacy_patches, include_restricted)
    rules_count = 0
    rules_path = os.path.join(root, 'core', 'lint', 'rules.yaml')
    if os.path.exists(rules_path):
        try:
            rules_count = len((yaml.safe_load(read_text(rules_path)) or {}).get('rules') or [])
        except Exception:
            rules_count = 0
    packs = []
    for p in sorted(glob.glob(os.path.join(root, 'packs', '*', 'pack.yaml'))):
        try:
            packs.append(yaml.safe_load(read_text(p)))
        except Exception:
            pass
    type_counts = counts(cards, 'type')
    status_counts = counts(cards, 'status')
    domain_counts = counts(cards, 'domain')
    confidence_counts = counts(cards, 'confidence')
    documents=[]
    all_cards=load_cards(root)[0]
    hidden={c.id for c in all_cards if c.fm.get('acl')=='restricted'} if not include_restricted else set()
    for document in sorted((Path(root)/'documents').glob('*/state.json')):
        doc=document.parent.name
        associated=[c for c in all_cards if c.fm.get('prdRef',{}).get('document')==doc]
        # A source document may contain the full restricted context; omit it as a unit.
        if any(c.id in hidden for c in associated): continue
        current=prd.show(root,doc)
        current['analysis']=preanalysis.view(root,doc)
        current['anchors']=anchors.current(root,doc)
        if any(cid in hidden for row in (current.get('mapping') or {}).get('items',[]) for cid in row.get('cards',[])):continue
        current['history']=[]
        for version in sorted((document.parent/'versions').glob('v[0-9]*')):
            manifest=prd.read(version/'manifest.json')
            manifest['cleaned']=(version/'clean.md').read_text(encoding='utf-8')
            manifest['diff']=(version/'diff.patch').read_text(encoding='utf-8')
            current['history'].append(manifest)
        documents.append(current)
    data = {
        'documents':documents,
        'reviewSessions':workbench.review_sessions(root,resolve_cards(root,all_cards,project,legacy_patches)[0],project,legacy_patches,include_restricted),
        'reviewTemplate':review.PAGE,
        'reworkQueue':rework.queue(root,include_restricted)['items'],
        'meta': {
            'generatedAt': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
            'root': root,
            'todoExportHint': os.path.join(root, 'generated', 'todo', 'exports'),
            'project': project,
            'initialScene': scene,
            'cards': len(cards),
            'errors': errors,
            'rules': rules_count,
            'packs': packs,
            'counts': {'type': type_counts, 'status': status_counts,
                       'domain': domain_counts, 'confidence': confidence_counts,
                       'workStatus': counts([c for c in cards if c['type'] == 'requirement'], 'workStatus')},
            'git': bool(git_root(root)),
        },
        'cards': cards,
        'report': knowledge.report(root, [c for c in resolve_cards(root, load_cards(root)[0], project, legacy_patches)[0] if include_restricted or c.fm.get('acl') != 'restricted'], True),
    }
    os.makedirs(data['meta']['todoExportHint'], exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, 'data.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1, default=str)
    html_doc = PAGE.replace('__DATA__', json.dumps(data, ensure_ascii=False, default=str).replace('<', chr(92) + 'u003c'))
    out_html = os.path.join(out_dir, 'index.html')
    with open(out_html, 'w', encoding='utf-8') as f:
        f.write(html_doc)
    return out_html, data


PAGE = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<title>知识基座 · 卡片视图</title>
<style>
:root{--bg:#f7f8fa;--panel:#fff;--line:#e5e7eb;--text:#1f2328;--muted:#6b7280;--brand:#2563eb;--ok:#16a34a;--warn:#d97706;--bad:#dc2626;--chip:#eef2ff}
@media (prefers-color-scheme:dark){:root{--bg:#0f1115;--panel:#161a21;--line:#2a2f3a;--text:#e6e8eb;--muted:#9aa4b2;--brand:#60a5fa;--chip:#1e2a44}}
*{box-sizing:border-box}body{margin:0;font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--text)}
header{position:sticky;top:0;z-index:5;background:var(--panel);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
h1{font-size:16px;margin:0 8px 0 0;white-space:nowrap}
.stats{display:flex;gap:8px;flex-wrap:wrap;color:var(--muted);font-size:12px}
.stats b{color:var(--text)}
input[type=search]{flex:1;min-width:220px;padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--text)}
.layout{display:grid;grid-template-columns:250px 360px 1fr;gap:0;height:calc(100vh - 55px)}
aside{padding:12px;overflow:auto;border-right:1px solid var(--line);background:var(--panel)}
.list{border-right:1px solid var(--line);overflow:auto;background:var(--panel)}
main{overflow:auto;padding:16px 20px}
.group-title{font-size:12px;color:var(--muted);margin:14px 0 6px;text-transform:uppercase;letter-spacing:.04em}
.facet{margin:0 0 12px}.facet h3{font-size:12px;color:var(--muted);margin:10px 0 6px}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{border:1px solid var(--line);background:var(--chip);color:var(--text);border-radius:999px;padding:3px 10px;cursor:pointer;font-size:12px}
.chip.on{background:var(--brand);border-color:var(--brand);color:#fff}
.chip .n{opacity:.75;margin-left:4px}
.card{padding:10px 12px;border-bottom:1px solid var(--line);cursor:pointer}
.card:hover{background:color-mix(in srgb,var(--brand) 6%,transparent)}
.card.sel{background:color-mix(in srgb,var(--brand) 12%,transparent)}
.card .t{font-weight:600;margin-bottom:2px}
.card .id{font-size:11px;color:var(--muted);word-break:break-all}
.badge{display:inline-block;font-size:11px;padding:1px 7px;border-radius:6px;border:1px solid var(--line);margin-right:4px;color:var(--muted)}
.badge.type{border-color:var(--brand);color:var(--brand)}
.badge.high{color:var(--ok);border-color:var(--ok)}.badge.medium{color:var(--warn);border-color:var(--warn)}.badge.low{color:var(--bad);border-color:var(--bad)}
.badge.draft{color:var(--warn);border-color:var(--warn)}.badge.active{color:var(--ok);border-color:var(--ok)}
.badge.stale,.badge.deprecated,.badge.archived{color:var(--bad);border-color:var(--bad)}
.detail h2{margin:0 0 4px;font-size:20px}.detail .sub{color:var(--muted);font-size:12px;margin-bottom:12px;word-break:break-all}
details.card-field{margin:14px 0;padding:0;border:0;background:transparent}
details.card-field>summary{display:flex;align-items:center;justify-content:space-between;gap:10px;list-style:none;padding:9px 12px;border-left:3px solid var(--brand);border-radius:6px;background:var(--chip);font-size:16px;font-weight:650;color:var(--text);cursor:pointer}
details.card-field>summary::-webkit-details-marker{display:none}
details.card-field>summary::after{content:'';flex:none;width:7px;height:7px;border-right:1.5px solid var(--muted);border-bottom:1.5px solid var(--muted);transform:rotate(45deg)}
details.card-field[open]>summary::after{transform:rotate(225deg)}
.card-field-body{margin:4px 0 8px 12px;padding:6px 0 2px 12px;border-left:2px solid var(--line);min-width:0}
.card-field-body:not(.plain) ul{padding-left:24px}
.card-field-body.plain{margin:0;padding:9px 12px 2px;border-left:0}
.card-field-body.empty{display:none}
/* 子块用更轻的次级标题，避免和父级章节标题长得一样 */
.card-field-body details.card-field{margin:4px 0 10px;padding:0;border:0;background:transparent}
.card-field-body details.card-field>summary{position:relative;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:5px 2px 5px 17px;border:0;border-bottom:1px solid var(--line);border-radius:0;background:transparent;font-size:14px;line-height:1.5;font-weight:600;color:var(--text)}
.card-field-body details.card-field>summary::after{display:none}
.card-field-body details.card-field>summary:hover{background:var(--bg);border-radius:6px}
.card-field-body details.card-field>summary::before{content:'';position:absolute;left:3px;top:50%;width:0;height:0;border-top:4px solid transparent;border-bottom:4px solid transparent;border-left:5px solid var(--muted);transform:translateY(-50%)}
.card-field-body details.card-field[open]>summary::before{transform:translateY(-50%) rotate(90deg)}
.card-field-body details.card-field>.card-field-body{margin:6px 0 0 3px;padding:4px 0 2px 12px;border-left:1px solid var(--line)}
table{width:100%;border-collapse:collapse;margin:8px 0;font-size:13px}
th,td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{background:color-mix(in srgb,var(--brand) 5%,transparent);font-weight:600}
code{background:color-mix(in srgb,var(--brand) 8%,transparent);padding:1px 4px;border-radius:4px;font-size:12px}
pre.code{background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px;overflow:auto}
.empty{color:var(--muted);padding:24px;text-align:center}
.timeline{list-style:none;padding:0;margin:8px 0}
.timeline li{border-left:2px solid var(--line);padding:0 0 10px 12px;margin-left:6px}
.timeline .when{font-size:11px;color:var(--muted)}
.hint{font-size:12px;color:var(--muted)}
a{color:var(--brand);text-decoration:none;cursor:pointer}
@media (max-width:1100px){.layout{grid-template-columns:1fr}.list{max-height:32vh}aside{max-height:28vh}}
</style>
</head>
<body>
<header>
  <h1>知识基座 · 卡片视图</h1>
  <div class="stats" id="stats"></div>
  <button onclick="renderDocuments()">需求文档工作台</button>
  <input id="q" type="search" placeholder="搜索标题 / id / 摘要 / 正文（按 / 聚焦）">
</header>
<div class="layout">
  <aside id="filters"></aside>
  <div class="list" id="list"></div>
  <main id="detail"><div class="empty">从左侧选择一张卡片，或查看维护概览</div></main>
</div>
<script id="kb-data" type="application/json">__DATA__</script>
<script>
const DATA = JSON.parse(document.getElementById('kb-data').textContent);
const state = {q:'', types:new Set(), domains:new Set(), statuses:new Set(), confidences:new Set(), workStatuses:new Set(), sel:null};
const types = Object.keys(DATA.meta.counts.type||{});
const domains = Object.keys(DATA.meta.counts.domain||{});
const statuses = Object.keys(DATA.meta.counts.status||{});
const confidences = Object.keys(DATA.meta.counts.confidence||{});
function el(tag, attrs, ...kids){const e=document.createElement(tag); for(const [k,v] of Object.entries(attrs||{})){ if(k==='class') e.className=v; else if(k==='html') e.innerHTML=v; else if(k.startsWith('on')) e.addEventListener(k.slice(2),v); else e.setAttribute(k,v);} for(const k of kids){ if(k==null) continue; e.appendChild(typeof k==='string'?document.createTextNode(k):k);} return e;}
function badge(text, cls){return el('span',{class:'badge '+(cls||'')}, text);}
function renderStats(){
  const m=DATA.meta; const s=document.getElementById('stats'); s.innerHTML='';
  const items=[['卡片',m.cards],['规则',m.rules],['类型',Object.keys(m.counts.type).length],['域',Object.keys(m.counts.domain).length],['Git',m.git?'可用':'无'],['生成',m.generatedAt.replace('T',' ')]];
  for(const [k,v] of items){ s.appendChild(el('span',{}, k+' ', el('b',{}, String(v)))); }
  const dist=(counts)=>Object.entries(counts||{}).map(([k,v])=>k+' '+v).join(' · ');
  s.appendChild(el('span',{}, '类型 ', el('b',{}, dist(m.counts.type))));
  s.appendChild(el('span',{}, '状态 ', el('b',{}, dist(m.counts.status))));
  if((m.errors||[]).length) s.appendChild(el('span',{class:'badge low'}, '解析失败 '+m.errors.length));
}
function chip(text, on, n, onclick){const c=el('button',{class:'chip'+(on?' on':''),onclick},text); if(n!=null) c.appendChild(el('span',{class:'n'},'('+n+')')); return c;}
function renderFilters(){
  const f=document.getElementById('filters'); f.innerHTML='';
  const mk=(title, vals, set, counts)=>{const box=el('div',{class:'facet'}, el('h3',{},title)); const cs=el('div',{class:'chips'});
    for(const v of vals){ cs.appendChild(chip(v, set.has(v), counts[v], ()=>{ set.has(v)?set.delete(v):set.add(v); renderFilters(); renderList(); })); }
    box.appendChild(cs); f.appendChild(box);};
  mk('类型', types, state.types, DATA.meta.counts.type);
  mk('状态', statuses, state.statuses, DATA.meta.counts.status);
  mk('需求进度', Object.keys(DATA.meta.counts.workStatus||{}), state.workStatuses, DATA.meta.counts.workStatus||{});
  mk('置信度', confidences, state.confidences, DATA.meta.counts.confidence);
  mk('域', domains, state.domains, DATA.meta.counts.domain);
  const clear=el('button',{class:'chip',onclick:()=>{state.types.clear();state.domains.clear();state.statuses.clear();state.confidences.clear();state.workStatuses.clear();state.q='';document.getElementById('q').value='';renderFilters();renderList();}},'清空筛选');
  f.appendChild(clear);
  f.appendChild(el('button',{class:'chip',onclick:renderMaintenance},'维护与使用概览'));
}
function match(c){
  if(state.types.size && !state.types.has(c.type)) return false;
  if(state.domains.size && !state.domains.has(c.domain)) return false;
  if(state.statuses.size && !state.statuses.has(c.status)) return false;
  if(state.workStatuses.size && !state.workStatuses.has(c.workStatus)) return false;
  if(state.confidences.size && !state.confidences.has(c.confidence)) return false;
  if(state.q){ const q=state.q.toLowerCase(); const hay=(c.title+' '+c.id+' '+(c.summary||'')+' '+(c.bodyText||'')).toLowerCase(); if(!hay.includes(q)) return false; }
  return true;
}
function renderList(){
  const list=document.getElementById('list'); list.innerHTML='';
  const cards=DATA.cards.filter(match);
  const groups={};
  for(const c of cards){ const k=(c.domain||'')+' / '+(c.module||''); (groups[k]=groups[k]||[]).push(c); }
  for(const k of Object.keys(groups).sort()){
    list.appendChild(el('div',{class:'group-title'}, k+' ('+groups[k].length+')'));
    for(const c of groups[k].sort((a,b)=>a.title.localeCompare(b.title,'zh'))){
      const item=el('div',{class:'card'+(state.sel===c.id?' sel':''), 'data-id':c.id, onclick:()=>select(c.id)},
        el('div',{class:'t'}, c.title||'(无标题)'),
        el('div',{class:'id'}, c.id),
        el('div',{style:'display:flex;flex-wrap:wrap;gap:4px;align-items:center;margin-top:6px'}, badge(c.type,'type ty-'+c.type), badge(c.status,'status st-'+c.status), c.workStatus?badge(c.workStatus==='closed'?'已完成':c.requirementStage==='proposal'?'待预评审':c.requirementStage==='development'?'开发中':c.workStatus,'work w-'+c.workStatus):null, c.todoStatus?badge('待办 '+c.todoStatus):null));
      list.appendChild(item);
    }
  }
  if(!cards.length) list.appendChild(el('div',{class:'empty'},'没有匹配的卡片'));
}
function hasContent(node){
  if(node==null) return false;
  if(typeof node==='string') return /\S/.test(node);
  if(node.nodeType===3) return /\S/.test(node.data||'');
  const tag=String(node.tagName||node.tag||'').toUpperCase();
  if(['INPUT','SELECT','TEXTAREA','IMG','SVG','VIDEO','AUDIO','IFRAME','CANVAS'].includes(tag)) return true;
  if(node.textContent && /\S/.test(node.textContent)) return true;
  const html=node.innerHTML;
  if(typeof html==='string' && /\S/.test(html.replace(/<[^>]*>/g,''))) return true;
  const kids=node.childNodes||node.children||[];
  for(const kid of kids) if(hasContent(kid)) return true;
  return false;
}
function section(title, node, plain){ if(!node) return null; const empty=!hasContent(node), box=el('details',{class:'card-field',open:'open'}, el('summary',{},title)), body=el('div',{class:'card-field-body'+(plain?' plain':'')+(empty?' empty':'')}); if(typeof node==='string') body.appendChild(el('p',{html:node})); else body.appendChild(node); box.appendChild(body); return box; }
function fold(title, node, plain){ if(!node) return null; const empty=!hasContent(node), box=el('details',{class:'card-field'}, el('summary',{},title)), body=el('div',{class:'card-field-body'+(plain?' plain':'')+(empty?' empty':'')}); if(typeof node==='string') body.appendChild(el('p',{html:node})); else body.appendChild(node); box.appendChild(body); return box; }
function metaItem(k,v){return el('div',{class:'card-meta-item'},el('dt',{},k),el('dd',{},v==null||v===''?'—':String(v)));}
function select(id){ state.sel=id; location.hash='#/card/'+encodeURIComponent(id); renderList(); renderDetail(); }
function renderMaintenance(){
  state.sel=null;renderList();const d=document.getElementById('detail');d.innerHTML='';
  const r=DATA.report||{};d.appendChild(el('h2',{},'维护与使用概览'));
  d.appendChild(section('反馈统计',el('pre',{},JSON.stringify(r.feedback||{},null,2))));
  d.appendChild(section('待处理反馈 / 知识缺口',el('ul',{},...(r.unresolvedFeedback||[]).map(x=>el('li',{},x.kind+' · '+(x.query||x.note)+' · '+(x.task||'未关联任务')+' · '+x.id)))));
  for(const [label,ids] of [['待审修订',r.pendingRevisions||[]],['孤立知识候选',r.orphans||[]]])
    d.appendChild(section(label,el('ul',{},...ids.map(id=>el('li',{},el('a',{onclick:()=>select(id)},id))))));
  d.appendChild(section('实际使用',el('ul',{},...(r.knowledgeUse||[]).filter(x=>x.useful||x.errors).map(x=>el('li',{},el('a',{onclick:()=>select(x.cardId)},x.cardId),' · 有用 '+x.useful+' · 错误反馈 '+x.errors)))));
}
function renderDocuments(selected){
  state.sel=null;renderList();const d=document.getElementById('detail');d.innerHTML='';
  append(d,el('h2',{},'需求文档工作台'),el('p',{},'先清洗与澄清，再对照现状知识，最后拆分可分配需求。页面为离线快照；修改、答复和更新通过对话完成。'));
  if(!(DATA.documents||[]).length)d.appendChild(el('p',{},'尚未导入需求文档。向 Agent 提供 JoySpace 链接、Markdown 或 PDF 即可开始。'));
  for(const doc of DATA.documents||[]){
    if(selected && doc.document!==selected)continue;
    const box=el('div',{});box.appendChild(el('h3',{},doc.document+' · '+doc.version));
    box.appendChild(section('版本与变更',el('pre',{},JSON.stringify(doc.changes,null,2))));
    box.appendChild(section('长期修正（每次处理均汇报）',el('pre',{},JSON.stringify(doc.corrections,null,2))));
    box.appendChild(section('待用户处理',el('ul',{},...(doc.todos||[]).map(t=>el('li',{},el('a',{onclick:()=>select(t.cardId)},t.question),' · '+t.status)))));
    box.appendChild(section('知识对照 · '+(doc.mappingCurrent?'本版已记录':'本版待核对'),el('pre',{},JSON.stringify(doc.mapping||{},null,2))));
    box.appendChild(section('需求分工与来源变化',el('ul',{},...(doc.requirements||[]).map(r=>el('li',{},el('a',{onclick:()=>select(r.cardId)},r.title),' · '+(r.assignee||'未分配')+' · '+r.workStatus+(r.changedSections.length?' · 来源变化待核对':''))))));
    const versions=el('select',{});const text=el('pre',{style:'white-space:pre-wrap'});const diff=el('pre',{style:'white-space:pre-wrap'});
    for(const v of doc.history)versions.appendChild(el('option',{value:v.version},v.version+' · '+v.createdAt));
    versions.value=doc.version;
    const update=()=>{const v=doc.history.find(x=>x.version===versions.value);text.textContent=v.cleaned;diff.textContent=v.diff||'无原文变化';};
    versions.addEventListener('change',update);update();
    append(box,section('清洗稿及历史版本',el('div',{},versions,text)),section('原文差异',diff));d.appendChild(box);
  }
}
function renderDetail(){
  const d=document.getElementById('detail');
  const c=DATA.cards.find(x=>x.id===state.sel); if(!c){ d.innerHTML='<div class="empty">从左侧选择一张卡片</div>'; return; }
  d.innerHTML=''; const wrap=el('div',{class:'detail'});
  wrap.appendChild(el('div',{class:'detail-head',id:'detail-head'},el('h2',{},c.title||'(无标题)')));
  wrap.appendChild(el('div',{class:'sub'}, c.id+'　'+c.path));
  wrap.appendChild(el('div',{}, badge(c.type,'type'), ...(c.facets||[]).map(f=>badge('+'+f)), badge(c.status,c.status), badge('置信 '+c.confidence,c.confidence), c.workStatus?badge(c.workStatus==='closed'?'已完成':c.requirementStage==='proposal'?'待预评审':c.requirementStage==='development'?'开发中':'需求 '+c.workStatus):null));
  wrap.appendChild(el('p',{class:'card-summary'},el('strong',{},'摘要'),el('span',{},c.summary||'—')));
  const meta=el('dl',{class:'card-meta'});
  const sc=c.scope||{};
  const fields=[['域 / 模块',(c.domain||'')+' / '+(c.module||'')],['负责人',c.owner],['复审人',(c.reviewers||[]).join(', ')],['版本',c.version],['修订号',c.revision],['schema',c.schemaVersion],['可见性',c.acl],['复审周期',c.reviewIntervalDays?c.reviewIntervalDays+' 天':''],['有效期至',c.validUntil],['文件时间',c.mtime]];
  if((sc.products||[]).length)fields.splice(1,0,['产品',sc.products.join('、')]);
  if((c.aliases||[]).length)fields.push(['别名',c.aliases.join('、')]);
  for(const [k,v] of fields)meta.appendChild(metaItem(k,v));
  wrap.appendChild(meta);
  if(c.todoStatus)wrap.appendChild(el('p',{},'待办：'+c.todoStatus+'；请在对话中答复，用户确认后由 Agent 记录。'));
  if(c.assignee)wrap.appendChild(el('p',{},'开发负责人：'+c.assignee));
  if(c.prdRef)wrap.appendChild(section('来源需求文档',el('div',{},el('pre',{},JSON.stringify(c.prdRef,null,2)),el('button',{onclick:()=>renderDocuments(c.prdRef.document)},'查看清洗稿与版本'))));
  if(c.delivery)wrap.appendChild(section('知识融合记录',el('pre',{},JSON.stringify(c.delivery,null,2))));
  wrap.appendChild(section('正文', el('div',{html:c.bodyHtml||''}), true));
  if(c.pendingRevision){const rev=fold('待审修订稿（当前正式版继续生效）',el('div',{},el('p',{},c.pendingRevision.path),el('div',{html:c.pendingRevision.bodyHtml||''})));wrap.appendChild(section('知识修订',rev));}
  if((c.health||[]).length)wrap.appendChild(section('来源与维护待办',el('ul',{},...c.health.map(x=>el('li',{},x.reason+' · '+(typeof x.detail==='string'?x.detail:JSON.stringify(x.detail))+' · '+x.next)))));

  const refs=(c.refs||{}).codeRefs||[];
  if(refs.length){const t=el('table',{},el('thead',{},el('tr',{},...['kind','repo','ref','note'].map(h=>el('th',{},h)))),el('tbody',{},...refs.map(r=>el('tr',{},el('td',{},r.kind||''),el('td',{},r.repo||''),el('td',{},r.ref||''),el('td',{},r.note||''))))); wrap.appendChild(section('代码引用 ('+refs.length+')', t, true));}
  const tests=(c.refs||{}).tests||[]; if(tests.length) wrap.appendChild(section('测试引用', el('ul',{},...tests.map(t=>el('li',{},t)))));
  const items=((c.evidence||{}).items)||[];
  if(items.length){const t=el('table',{},el('thead',{},el('tr',{},...['kind','ref','status','verifiedAt'].map(h=>el('th',{},h)))),el('tbody',{},...items.map(r=>el('tr',{},el('td',{},r.kind||''),el('td',{},r.ref||''),el('td',{},r.status||''),el('td',{},r.verifiedAt?String(r.verifiedAt):''))))); wrap.appendChild(section('证据 ('+items.length+')', t, true));}
  const agg=c.aggregation||{};
  if(['module','requirement'].includes(c.type)){
    const box=el('div',{}), members=agg.members||[];
    box.appendChild(el('p',{class:'hint'},'成员保留各自状态；包含关系递归展开并去重。'));
    if(!members.length)box.appendChild(el('p',{},'尚未关联成员'));
    const groups=[['直接成员',members.filter(x=>x.depth===0)],['子级展开',members.filter(x=>x.depth>0)]];
    for(const [label,rows] of groups){if(!rows.length)continue;
      const list=el('ul',{},...rows.map(m=>el('li',{},el('a',{onclick:()=>select(m.id)},m.title||m.id),' ',badge(m.type),badge(m.status),m.workStatus?badge(m.workStatus):null,' · '+m.relation)));
      const block=fold(label+' ('+rows.length+')',list);box.appendChild(block);
    }
    wrap.appendChild(section(c.type==='module'?'模块成员':'需求关联与子需求',box));
  }
  const incoming=agg.incoming||[];
  if(incoming.length)wrap.appendChild(section('所属模块 / 涉及需求',el('ul',{},...incoming.map(m=>el('li',{},el('a',{onclick:()=>select(m.id)},m.title||m.id),' · '+m.relation)))));
  const rels=c.relations||[];
  if(rels.length){ const ul=el('ul',{}); for(const r of rels){ const a=el('a',{onclick:()=>select(r.targetId)}, r.targetId); ul.appendChild(el('li',{}, r.type+' → ', a, r.note?el('span',{class:'hint'},'（'+r.note+'）'):null)); } wrap.appendChild(section('关系', ul)); }
  if((c.reviewFeedback||[]).length){ const ul=el('ul',{class:'timeline'}); for(const f of c.reviewFeedback){ ul.appendChild(el('li',{}, el('div',{}, f.action||''), el('div',{class:'when'}, (f.at||'')+' · '+(f.by||'')), el('div',{}, f.comment||''))); } wrap.appendChild(section('评审意见', ul, true)); }
  const evs=(c.history||{}).events||[]; const gits=(c.history||{}).git||[];
  const tl=el('ul',{class:'timeline'});
  for(const e of evs){ tl.appendChild(el('li',{}, el('div',{}, (e.op||'event')+'　'+(e.result||'')), el('div',{class:'when'}, (e.at||'')+' · '+(e.by||'')+' · '+(e.source||'')), el('div',{}, e.reason||''))); }
  for(const gitem of gits){ tl.appendChild(el('li',{}, el('div',{}, 'commit '+gitem.commit), el('div',{class:'when'}, (gitem.at||'')+' · '+(gitem.by||'')), el('div',{}, gitem.message||''))); }
  if(!evs.length && !gits.length) tl.appendChild(el('li',{}, el('div',{class:'hint'},'未发现事件日志或 Git 历史'), el('div',{class:'when'}, '文件时间：'+c.mtime+'（推断）')));
  wrap.appendChild(section('操作历史（事件 / Git / 文件时间）', tl, true));
  if(c.acl==='restricted')wrap.prepend(el('p',{style:'color:#dc2626'},'受限内容：请勿分发页面'));
  d.appendChild(wrap);
}
document.getElementById('q').addEventListener('input', e=>{state.q=e.target.value; renderList();});
document.addEventListener('keydown', e=>{ const target=e.target||document.activeElement;if(target&&(['INPUT','TEXTAREA','SELECT'].includes(target.tagName)||target.isContentEditable))return; if(e.key==='/' && document.activeElement!==document.getElementById('q')){e.preventDefault();document.getElementById('q').focus();} if(e.key==='Escape'){state.q='';document.getElementById('q').value='';renderList();} });
function fromHash(){
  const m=location.hash.match(/^#\/card\/(.+)$/); if(!m) return;
  const id=decodeURIComponent(m[1]); if(DATA.cards.some(c=>c.id===id)){ state.sel=id; renderList(); renderDetail(); }
}
window.addEventListener('hashchange', fromHash);
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
renderStats(); renderFilters(); renderList(); fromHash();
</script>
</body>
</html>
'''


PAGE = PAGE.replace('</style>', workbench.CSS+'\n</style>',1)
PAGE = PAGE.replace("img-src data:","img-src data:; frame-src 'self' about:",1)
PAGE = PAGE.replace('<title>知识基座 · 卡片视图</title>','<title>知识基座 · 离线工作台</title>')
PAGE = PAGE.replace('<h1>知识基座 · 卡片视图</h1>','<h1>知识基座 · 离线工作台</h1>')
PAGE = PAGE.replace('<div class="stats" id="stats"></div>','<details class="stats-panel"><summary>知识概览</summary><div class="stats" id="stats"></div></details>',1)
PAGE = PAGE.replace('<button onclick="renderDocuments()">需求文档工作台</button>', '<nav aria-label="使用场景">'+''.join('<button id="nav-'+key+'">'+title+'</button>' for key,title in [('browse','知识浏览'),('review','知识评审'),('todos','待办处理'),('documents','需求文档'),('maintenance','维护概览')])+'</nav>')
PAGE = PAGE.replace('<header>','<header id="app-header">',1).replace('<input id="q"','<button id="filters-toggle" type="button" aria-expanded="false">筛选条件</button><input id="q"',1)
PAGE = PAGE.replace('<div class="layout">','<div class="layout" id="layout">',1)
PAGE = PAGE.replace('<script id="kb-data"','<div id="notice" role="status" aria-live="polite"></div>\n<script id="kb-data"',1)
PAGE = PAGE.replace('renderStats(); renderFilters(); renderList(); fromHash();',workbench.JS+'\nbootWorkbench();')


def main():
    default_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    ap = argparse.ArgumentParser(description='知识基座本地卡片视图生成器（纯静态）')
    ap.add_argument('--root', default=default_root, help='知识基座根目录（含 packs/ 与 core/）')
    ap.add_argument('--out', default=None, help='输出目录，默认 <root>/generated/viewer')
    ap.add_argument('--project', help='显式选择项目覆盖')
    ap.add_argument('--legacy-patches', action='store_true', help='兼容旧字段补丁')
    ap.add_argument('--include-restricted', action='store_true')
    ap.add_argument('--scene', choices=['browse','review','todos','documents','maintenance'],default='browse')
    ap.add_argument('--open', action='store_true', help='生成后尝试用默认浏览器打开')
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    out_dir = os.path.abspath(args.out or os.path.join(root, 'generated', 'viewer'))
    if not os.path.isdir(os.path.join(root, 'packs')):
        print('ERROR: %s 下未找到 packs/，请用 --root 指定知识基座根' % root, file=sys.stderr)
        sys.exit(2)
    out_html, data = build(root, out_dir, args.project, args.legacy_patches, args.include_restricted, args.scene)
    print('已生成：%s' % out_html)
    print('卡片 %d 张；解析失败 %d；规则 %d 条；数据快照 %s' % (
        data['meta']['cards'], len(data['meta']['errors']), data['meta']['rules'],
        os.path.join(out_dir, 'data.json')))
    if args.open:
        try:
            if sys.platform == 'darwin':
                subprocess.run(['open', out_html], check=False)
            elif os.name == 'nt':
                os.startfile(out_html)  # type: ignore[attr-defined]
            else:
                subprocess.run(['xdg-open', out_html], check=False)
        except Exception as e:
            print('（自动打开失败：%s，请手动打开上面的 HTML）' % e, file=sys.stderr)


if __name__ == '__main__':
    main()
