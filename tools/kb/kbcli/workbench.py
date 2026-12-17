"""A serverless workbench around existing cards, review sessions and human answers."""
import json
from pathlib import Path

from . import review, ui_tokens


def pending_exports(root, cards):
    """Find saved decisions still awaiting application in the library's export folders."""
    directory = Path(root)
    visible = {c['id']:c for c in cards}
    pending = []
    for pattern in ('generated/review/exports/*.json','generated/review/*/exports/*.json',
                    'generated/todo/exports/*.json','review_result/*.json'):
        for path in sorted(directory.glob(pattern)):
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
            except (OSError,ValueError):
                continue
            if not isinstance(data,dict) or not isinstance(data.get('items'),list):
                continue
            rows = data['items']
            if not rows or any(not isinstance(r,dict) or r.get('cardId') not in visible for r in rows):
                continue
            session = data.get('sessionId')
            if data.get('kind')=='todo-decisions':
                ids = [r['cardId'] for r in rows if visible[r['cardId']]['todoStatus']=='open'
                       and r.get('action') in ('resolve','cancel')]
            elif isinstance(session,str) and all(r.get('action') in ('approve','needsChange','reject') for r in rows):
                ids = [r['cardId'] for r in rows if not any(e.get('source')=='review:'+session
                       for e in visible[r['cardId']]['history']['events'])]
            else:
                continue
            if ids:
                pending.append({'path':path.relative_to(directory).as_posix(),'cards':ids})
    return pending


def review_sessions(root,cards,project=None,legacy_patches=False,include_restricted=False,snapshot=None,report=None):
    from . import cases, knowledge
    replay = cases.review_evidence(root, knowledge._visible(cards, include_restricted),
                                   project, include_restricted, report)
    sessions=[]
    shared_lint = None
    specs=[('draft','知识草稿','draft','knowledge'),('revisions','修订评审','revisions',None),
           ('stale','知识复核','all','knowledge-review'),('requirements-pre','需求预评审','all','requirements-pre'),('requirements','需求提测','all','requirements')]
    for key,title,scope,purpose in specs:
        if key=='revisions':
            if project:continue
            from . import revisions
            available=revisions.pending(root)[0]
        else:available=cards
        if not any((include_restricted or c.fm.get('acl')!='restricted') and c.type!='todo'
                   and (scope in ('all','revisions') or c.status==scope)
                   and (purpose!='knowledge' or c.type!='requirement')
                   and (purpose!='knowledge-review' or c.type!='requirement' and c.status in ('active','stale'))
                   and (purpose!='requirements-pre' or c.type=='requirement' and c.status=='draft' and c.fm.get('requirementStage')=='proposal' and c.fm.get('workStatus')!='closed')
                   and (purpose!='requirements' or c.type=='requirement' and c.fm.get('requirementStage')!='proposal' and c.fm.get('workStatus')!='closed' and c.status in ('draft','active','stale')) for c in available):continue
        if scope!='revisions' and shared_lint is None:
            shared_lint = review.kb_lint.run_lint(root,cards,project=project,legacy_patches=legacy_patches)
        _,directory,data=review.build(root,scope,project=project,legacy_patches=legacy_patches,include_restricted=include_restricted,purpose=purpose,snapshot=snapshot,issues=shared_lint if scope!='revisions' else None, replay=replay)
        visible={c.id for c in cards if include_restricted or c.fm.get('acl')!='restricted'}
        data['lintAll']=[x for x in data['lintAll'] if x['card'] in visible]
        sessions.append({'key':key,'title':title,'directory':directory,'data':data})
    return sessions


CSS=r'''
nav{display:flex;align-items:center;flex-wrap:wrap}
nav button{border-radius:8px;color:var(--muted)}
nav button[aria-current=page]{font-weight:600}
button:disabled{opacity:.5;cursor:default}
.scene-intro p{color:var(--muted);max-width:75ch}.toolbar{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0;align-items:center}
.callout{border-left:3px solid var(--brand);padding:12px 16px;margin:14px 0}
.empty{padding:28px;color:var(--muted)}.muted{color:var(--muted)}.stack{display:grid;gap:12px}.field{display:grid;gap:7px;margin:14px 0}
.field textarea{min-height:120px}section{margin:20px 0}section h3{font-size:15px;margin:0 0 10px}
pre{font-size:12px}details{border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin:12px 0}
summary{cursor:pointer;color:var(--muted)}.entry{border-bottom:1px solid var(--line);padding:12px 0}.entry:last-child{border:0}
#review-frame{border:1px solid var(--line);background:var(--panel)}
#notice{color:var(--brand)}.status-strip{display:flex;gap:10px;flex-wrap:wrap;margin:8px 0;font-size:12px;color:var(--muted)}

''' + ui_tokens.SURFACE_CSS + r'''
/* The header grows with navigation and search instead of taking space from a fixed-height view. */
header{display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:24px;row-gap:12px;padding:16px 24px}
header h1{font-size:19px;margin:0;align-self:center}
header .stats{margin:0;justify-content:flex-end;align-self:center}
nav{grid-column:1/-1;gap:4px;padding:4px;background:var(--bg);border-radius:11px;width:max-content;max-width:100%}
nav button{white-space:nowrap;border:0;background:transparent;padding:8px 14px}
nav button[aria-current=page]{background:var(--panel);color:var(--brand);border:0;box-shadow:0 1px 5px #20284018}
#q{grid-column:1/-1;width:100%;max-width:none;min-width:0;margin:0;padding:10px 13px;background:var(--panel)}
.layout{grid-template-columns:220px 310px minmax(0,1fr)}
aside{padding:18px;border-right:1px solid var(--line)}
aside h3{margin:0 0 12px;font-size:14px}
.list{border-right:1px solid var(--line)}
main{padding:28px clamp(20px,3vw,48px)}
.detail{max-width:960px;margin:0 auto}
.detail h2,.scene-intro h2{font-size:23px}
.detail-head{display:flex;align-items:flex-start;flex-wrap:wrap;gap:8px 16px;margin-bottom:5px}
.resume-row{display:flex;align-items:center;flex-wrap:wrap;gap:4px 12px;padding:5px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}.resume-row button{margin-inline-start:auto}
.detail-head h2{flex:1 1 340px;margin:0}
.detail-review-action{flex:none;min-height:34px;padding:5px 12px;border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--brand);font-size:13px;font-weight:600}
.detail-review-action:hover{background:var(--chip);border-color:var(--brand)}
main details.card-field{margin:14px 0;padding:0;border:0;background:transparent}
main details.card-field>summary{display:flex;align-items:center;justify-content:space-between;gap:10px;list-style:none;margin:0;padding:9px 12px;border-left:3px solid var(--brand);border-radius:6px;background:var(--chip);font-size:16px;line-height:1.4;font-weight:650;color:var(--text)}
main details.card-field>summary::-webkit-details-marker{display:none}
main details.card-field>summary::after{content:'';flex:none;width:7px;height:7px;border-right:1.5px solid var(--muted);border-bottom:1.5px solid var(--muted);transform:rotate(45deg);transition:transform .15s}
main details.card-field[open]>summary::after{transform:rotate(225deg)}
.card-summary{display:grid;grid-template-columns:72px minmax(0,1fr);gap:12px;margin:20px 0 12px;line-height:1.7}
.card-summary strong{font-size:12px;color:var(--muted);font-weight:600;padding-top:2px}
.card-summary span{font-size:14px;overflow-wrap:anywhere}
.card-meta{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 24px;margin:12px 0 16px;border-top:1px solid var(--line)}
.card-meta-item{display:grid;grid-template-columns:100px minmax(0,1fr);align-items:baseline;gap:10px;min-width:0;padding:8px 0;border-bottom:1px solid var(--line)}
.card-meta-item dt{font-size:12px;color:var(--muted)}
.card-meta-item dd{margin:0;font-size:13px;line-height:1.5;overflow-wrap:anywhere}
.card-meta::after{content:'';grid-column:1/-1;height:1px;margin-top:-1px;background:var(--line)}
@media(max-width:720px){.card-meta{grid-template-columns:minmax(0,1fr)}.card-summary{grid-template-columns:64px minmax(0,1fr)}.card-meta-item{grid-template-columns:90px minmax(0,1fr)}}
.scene-intro{margin-bottom:12px}
.scene-intro p{margin:7px 0 0}
.group-title{margin:0;padding:11px 16px;background:var(--bg);border-bottom:1px solid var(--line);letter-spacing:.02em}
.card{padding:14px 16px;border-bottom:1px solid var(--line)}
.card:hover{background:var(--chip)}
.facet{margin-bottom:20px}.facet h3{font-size:12px;margin-bottom:8px}
aside .facet h3{padding:0 11px}
.chips{gap:6px}.chip{padding:4px 10px}
.callout{border-radius:9px;background:var(--chip);border-left-color:var(--brand)}
.field input,.field select,.field textarea{width:100%;padding:9px 11px}
.toolbar button,.stack button{padding:8px 12px}
details{background:var(--panel)}
#notice{padding:0 24px;flex:none;min-height:0}
#notice:empty{display:none}
#notice:not(:empty){padding-top:10px;padding-bottom:10px;border-top:1px solid var(--line);background:var(--panel)}
#review-frame{display:block;width:100%;height:max(700px,78dvh);min-height:0;max-width:100%;border-radius:12px;box-shadow:var(--shadow)}
@media(max-width:1100px){header .stats{justify-content:flex-start} .layout{grid-template-columns:190px minmax(0,1fr)}.layout>.list{grid-column:2;max-height:34dvh;overflow:auto}.layout>main{grid-column:2}aside{grid-row:span 2}main{padding:22px}}
@media(max-width:700px){header{position:static;padding:14px;display:flex;flex-wrap:wrap;gap:12px}header h1,header .stats,nav,#q{width:100%}header .stats{display:flex;font-size:11px}nav{flex-wrap:wrap}nav button{flex:none;padding:8px 11px}.layout{display:block!important}.layout>.list{max-height:min(36dvh,320px);overflow:auto}aside{max-height:none;border-right:0;border-bottom:1px solid var(--line);padding:14px}main{padding:20px 16px}#notice{padding-left:16px;padding-right:16px}#review-frame{height:max(740px,85dvh)}}
/* Compact shell: browse filters are on demand; review modes sit above the full-width form. */
header{display:flex;align-items:center;flex-wrap:wrap;gap:6px 16px;padding:8px 18px}
header h1{font-size:17px;white-space:nowrap}
nav{order:2;grid-column:auto;width:auto;max-width:100%;padding:3px;gap:2px}
nav button{min-height:32px;padding:5px 10px;font-size:13px}
.stats-panel{order:3;margin:0 0 0 auto;padding:0;border:0;background:transparent}
.stats-panel summary{list-style:none;font-size:12px;color:var(--muted);padding:8px 10px;border-radius:7px}
.stats-panel summary::-webkit-details-marker{display:none}
.stats-panel summary:hover{background:var(--chip)}
.stats-panel[open]{flex:1 0 100%;order:6;padding:6px 10px 10px;border-top:1px solid var(--line)}
.stats-panel .stats{justify-content:flex-start;margin-top:6px}
#filters-toggle{order:4;border:1px solid var(--line);background:var(--panel);border-radius:8px;padding:6px 11px;font-size:13px}
#filters-toggle[aria-expanded=true]{color:var(--brand);background:var(--chip);border-color:var(--brand)}
#q{order:5;flex:1 0 100%;padding:8px 12px}
.layout.scene-browse{grid-template-columns:var(--card-nav-width) minmax(0,1fr)}
.scene-browse>aside{display:none}
.scene-browse.filters-open>aside{display:flex;grid-column:1/-1;gap:12px 22px;align-items:flex-start;flex-wrap:wrap;max-height:230px;overflow:auto;border-right:0;border-bottom:1px solid var(--line);padding:14px 18px}
.scene-browse.filters-open>aside .facet{margin:0;min-width:120px;max-width:260px}
.scene-browse.filters-open>aside>.chip{align-self:end}
.scene-browse>.list{grid-column:1}
.scene-browse>main{grid-column:2}
.layout.scene-documents{grid-template-columns:200px minmax(0,1fr)}
.scene-documents>main{grid-column:2}
.layout.scene-todos{grid-template-columns:300px minmax(0,1fr);grid-template-rows:max-content minmax(0,1fr)}
.scene-todos>aside{grid-column:1/-1;grid-row:1;display:flex;align-items:end;gap:8px 12px;flex-wrap:wrap;max-height:none;overflow:visible;padding:10px 18px;border-right:0;border-bottom:1px solid var(--line)}
.scene-todos>.list{grid-column:1;grid-row:2;max-height:none}
.scene-todos>main{grid-column:2;grid-row:2;padding:20px clamp(18px,3vw,44px)}
.scene-todos .todo-control{display:grid;gap:4px;min-width:0;color:var(--muted);font-size:11px;font-weight:600}
.scene-todos .todo-control .todo-control-label{padding:0 11px}
.scene-todos .todo-control input{height:38px;margin:0;padding:7px 10px;color:var(--text);font-size:13px}
.scene-todos .todo-actor{width:190px}.scene-todos .todo-status{width:170px}.scene-todos .todo-search{flex:1 1 220px;max-width:360px}
.scene-todos .todo-control .choice-select{min-width:0;width:100%}.scene-todos .todo-control .choice-trigger{min-height:38px;padding:7px 10px;font-size:13px}
.scene-todos .todo-actions{display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin:0 0 1px auto}
.scene-todos .todo-actions button{min-height:36px;padding:6px 10px;border:1px solid transparent;border-radius:7px;background:transparent;color:var(--muted);font-size:13px;white-space:nowrap}
.scene-todos .todo-actions button:hover{background:var(--chip);color:var(--text)}
.scene-todos .todo-actions .primary{background:var(--brand);border-color:var(--brand);color:#fff}
.scene-todos .todo-actions .todo-export-state{color:var(--muted);font-size:11px;white-space:nowrap}
.scene-todos .todo-actions .todo-export-state.pending{color:var(--warn)}
.scene-todos .todo-actions .todo-export-state.done{color:var(--ok)}
.scene-todos .todo-export-result{display:flex;align-items:center;gap:5px 10px;flex:1 0 100%;min-width:0;padding:4px 0 0;color:var(--muted);font-size:11px}
.scene-todos .todo-export-result[hidden]{display:none}
.scene-todos .todo-export-result span{color:var(--ok);font-weight:600}
.scene-todos .todo-export-result code{min-width:0;overflow-wrap:anywhere}
.scene-todos .todo-export-result button{min-height:28px;padding:3px 7px;color:var(--brand)}
.scene-todos .todo-export-result .dismiss{margin-left:auto;color:var(--muted);font-size:18px;line-height:1}
.scene-todos>.list .card{display:block;width:100%;min-height:0;padding:13px 15px;border:0;border-bottom:1px solid var(--line);border-radius:0;background:transparent;color:var(--text);text-align:left}
.scene-todos>.list .card:hover{background:var(--chip)}
.scene-todos>.list .card.sel{background:var(--chip);box-shadow:inset 3px 0 var(--brand)}
.scene-todos>.list .card .t{font-size:var(--card-nav-title-size);line-height:1.45}
.scene-todos>.list .todo-list-meta{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:7px;font-size:var(--card-nav-meta-size);color:var(--muted)}
.scene-todos>.list .todo-list-meta .hint{overflow-wrap:anywhere}
.todo-detail-meta{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:8px 0 16px;font-size:12px;color:var(--muted)}
.todo-detail-meta .todo-doc-open{padding:3px 7px;border:1px solid var(--line);border-radius:6px;background:transparent;color:var(--brand);font-size:11px}
.todo-detail-meta .todo-doc-open:hover{background:var(--chip)}
.scene-todos .toolbar button{padding:6px 10px;border:1px solid var(--line);border-radius:7px;background:transparent;color:var(--muted);font-size:12px}
.scene-todos .toolbar button:hover{background:var(--chip);color:var(--text)}
.todo-empty{padding:24px 0;text-align:left}
.scene-todos #q,header.scene-todos #q{display:none!important}
.layout.scene-maintenance{grid-template-columns:minmax(0,1fr)}
.scene-maintenance>aside{display:none}
.scene-maintenance>main{grid-column:1}
.layout.scene-review{grid-template-columns:minmax(0,1fr);grid-template-rows:max-content minmax(0,1fr)}
.scene-review>aside{grid-column:1;display:flex;align-items:center;gap:4px;flex-wrap:wrap;overflow:visible;padding:3px 18px;border-right:0;border-bottom:1px solid var(--line)}
.scene-review>aside h3{font-size:12px;color:var(--muted);font-weight:500;margin:0 16px 0 0;white-space:nowrap}
.scene-tab{border:0;border-bottom:2px solid transparent;border-radius:0;background:transparent;color:var(--muted);padding:7px 12px;font-size:13px;white-space:nowrap}
.scene-tab:hover{color:var(--text);background:var(--bg)}
.scene-tab.on{border-bottom-color:var(--brand);color:var(--brand);font-weight:650}
.scene-review>main{grid-column:1;padding:14px 18px}
.scene-review .scene-intro{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 12px;margin-bottom:8px}
.scene-review .scene-intro h2{font-size:17px}
.scene-review .scene-intro p{font-size:12px;margin:0}
.scene-review main>.hint{margin:6px 0 10px}
.scene-review>main{padding-top:8px}
.scene-review>main:has(> #review-frame){padding:0}
.scene-review .review-help{margin:0 0 8px;padding:0;border:0;background:transparent}
.scene-review .review-help summary{width:max-content;max-width:100%;font-size:12px;color:var(--muted);padding:3px 0}
.scene-review .review-help[open]{padding:8px 12px;border:1px solid var(--line);border-radius:8px;background:var(--panel)}
.scene-review .review-help p{margin:6px 0;font-size:12px;color:var(--muted)}
#review-frame{box-shadow:none;border-radius:9px;height:max(760px,calc(100dvh - 148px))}
#review-frame{border:0;border-radius:0;background:var(--bg)}
.rework-card{margin:12px 0;padding:14px 16px;border:1px solid var(--line);border-radius:10px;background:var(--panel)}
.rework-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap}
.rework-head h3{margin:0;font-size:16px;line-height:1.45}
.rework-head .hint{margin-top:5px;overflow-wrap:anywhere}
.rework-open{flex:none;padding:6px 10px;border:1px solid var(--line);border-radius:7px;background:transparent;color:var(--brand);font-size:12px}
.rework-open:hover{background:var(--chip)}
.rework-card .card-field{margin:12px 0 0}
.rework-card .card-field>summary{font-size:14px}
.rework-prompt{display:flex;align-items:center;justify-content:space-between;gap:10px 20px;flex-wrap:wrap;margin:14px 0;padding:10px 14px;border:1px solid var(--line);border-radius:9px;background:var(--panel)}
.rework-prompt span{flex:1 1 340px;min-width:0;overflow-wrap:anywhere}
.rework-prompt button{flex:none;padding:6px 10px;border:1px solid var(--line);border-radius:7px;background:var(--chip);color:var(--brand);font-size:12px}
.rework-prompt button:hover{border-color:var(--brand)}
@media(max-width:1100px){.layout.scene-browse{grid-template-columns:var(--card-nav-width) minmax(0,1fr)}.scene-browse>.list{grid-column:1;max-height:none}.scene-browse>main,.scene-review>main{grid-column:auto}.scene-review>aside{grid-row:auto}.scene-review>main,.scene-maintenance>main{grid-column:1}.scene-documents>main{grid-column:2}}
@media(max-width:700px){header{padding:10px 12px}header h1{width:auto;font-size:16px}nav{order:4;width:100%;flex-wrap:wrap}nav button{padding:6px 9px}.stats-panel{order:2;margin-left:auto}.stats-panel[open]{order:5}#filters-toggle{order:3}#q{order:6}.scene-browse.filters-open>aside{display:flex;max-height:none}.scene-browse>.list{max-height:min(36dvh,320px)}.scene-review>aside{padding:5px 12px}.scene-review>aside h3{width:100%;margin:4px 0 0}.scene-tab{padding:8px 10px}.scene-review>main{padding:12px}#review-frame{height:max(760px,85dvh)}}
@media(max-width:700px){.scene-todos>aside{padding:10px 12px}.scene-todos .todo-actor,.scene-todos .todo-status{flex:1 1 150px;width:auto}.scene-todos .todo-search{flex:1 1 100%;max-width:none}.scene-todos .todo-actions{margin-left:0}.scene-todos>.list{max-height:min(36dvh,320px);overflow:auto}.scene-todos>main{padding:18px 14px}}
@media(prefers-color-scheme:dark){nav button[aria-current=page]{box-shadow:none}}
@media(prefers-color-scheme:dark){.scene-todos .todo-actions .primary{color:#171c2d}}
''' + ui_tokens.BADGE_CSS

JS=ui_tokens.SELECT_JS + r'''
function append(parent,...nodes){for(const node of nodes)if(node!=null)parent.appendChild(node);}
const labels={rule:'规则',interface:'接口',flow:'流程',concept:'概念',pitfall:'问题经验',decision:'决策',module:'模块',requirement:'需求',todo:'待办',draft:'草稿',active:'正式',stale:'待复核',deprecated:'已废弃',archived:'已归档',open:'待处理',closed:'已完成',resolved:'已解决',cancelled:'已取消',high:'高',medium:'中',low:'低'};
const label=x=>labels[x]||x;
const plainBadge=badge;badge=(text,cls)=>plainBadge(label(text),cls);
const plainChip=chip;chip=(text,on,n,click)=>plainChip(label(text),on,n,click);
const browseList=renderList,browseFilters=renderFilters,browseDetail=renderDetail,oldSelect=select,oldMaintenance=renderMaintenance;
Object.assign(state,{scene:'browse',queries:{},todoFilter:'open',todoForm:{},actor:'',reviewKey:null,reviewDrafts:{},todoEditVersion:0,todoExportVersion:-1,todoExport:null});
for(const c of DATA.cards.filter(c=>c.type==='todo'))state.todoForm[c.id]={action:null,answer:''};
function layout(wide){document.getElementById('layout').className='layout scene-'+state.scene+(state.filtersOpen?' filters-open':'');document.getElementById('app-header').className='scene-'+state.scene;document.getElementById('list').style.display=wide?'none':'';document.getElementById('filters-toggle').style.display=state.scene==='browse'?'':'none';}
function announce(text){document.getElementById('notice').textContent=text;}
function intro(title,text){return el('div',{class:'scene-intro'},el('h2',{title:text},title));}
function setScene(scene,render=true){
  if(state.scene==='todos')state.actor=document.getElementById('todo-actor').value||state.actor;
  state.queries[state.scene]=state.q;state.scene=scene;state.q=state.queries[scene]||'';document.getElementById('q').value=state.q;
  for(const name of ['browse','review','todos','documents','maintenance'])document.getElementById('nav-'+name).setAttribute('aria-current',scene===name?'page':'false');
  layout(!['browse','todos'].includes(scene));document.getElementById('q').style.display=['review','maintenance','todos'].includes(scene)?'none':'';document.getElementById('q').setAttribute('placeholder',scene==='documents'?'搜索需求文档':'搜索知识标题、摘要或正文');announce('');
  if(!render)return;
  if(scene!=='review'&&scene!=='documents'){location.hash='#/'+scene;state.lastHash=location.hash;}
  if(scene==='review')openReviews(state.reviewKey);
  else if(scene==='todos')renderTodos();
  else if(scene==='documents')renderDocuments();
  else if(scene==='maintenance')renderMaintenance();
  else{browseFilters();renderList();if(state.sel)renderDetail();}
}
const browseMatch=match;
match=function(c){return (state.scene!=='browse'||c.type!=='todo')&&(!c.deletedAt||state.statuses.has('archived'))&&browseMatch(c);};
renderList=function(){if(state.scene==='todos')renderTodoList();else if(state.scene==='documents')renderDocumentsList();else if(state.scene==='browse')browseList();};
renderDetail=function(){
  const c=DATA.cards.find(x=>x.id===state.sel);
  if(c?.type==='todo'){renderTodoDetail(c);return;}
  browseDetail();
  if(!c)return;
  const head=document.getElementById('detail-head');
  if((DATA.reviewSessions||[]).some(s=>s.data.items.some(i=>i.cardId===c.id))){
    head.appendChild(el('button',{class:'detail-review-action',type:'button',onclick:()=>reviewCard(c.id)},
      c.type==='requirement'?(c.requirementStage==='proposal'?'需求预评审':'评审需求完成'):'评审此卡'));
  }
  head.appendChild(el('button',{class:'copy-ref',type:'button',onclick:e=>copyCardReference(c,e.currentTarget)},'复制引用'));
};
select=function(id){
  const c=DATA.cards.find(x=>x.id===id);
  if(!c){setScene('browse');announce('此卡当前不可用，请检查快照或访问范围。');return;}
  const scene=c.type==='todo'?'todos':'browse';
  if(state.scene!==scene)setScene(scene,false);
  if(scene==='todos'){
    if(state.todoFilter!=='all'&&state.todoFilter!==c.todoStatus)state.todoFilter=c.todoStatus;
    if(state.q&&!searchableText(state.q,[c.question,c.title,c.id,c.searchTerms,c.summary]))state.q='';
    renderTodoTools();
  }else{
    if(!match(c)){
      for(const key of ['types','domains','statuses','workStatuses','confidences'])state[key].clear();
      if(c.deletedAt)state.statuses.add('archived');
      if(!match(c)){state.q='';document.getElementById('q').value='';}
    }
    browseFilters();
  }
  oldSelect(id);state.lastHash=location.hash;document.getElementById('detail').scrollTop=0;
};
function downloadObject(data,name){const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function importObject(accept){const input=el('input',{type:'file',accept:'.json,application/json'});input.addEventListener('change',async()=>{try{const file=input.files[0];if(file)accept(JSON.parse(await file.text()));}catch(e){alert('无法读取填写文件：'+e.message);}});input.click();}
function todoExportStatus(){
  const node=document.getElementById('todo-export-state');if(!node)return;
  const count=DATA.cards.filter(c=>c.type==='todo'&&state.todoForm[c.id]?.action).length;
  node.className='todo-export-state'+(count&&(state.todoExportVersion!==state.todoEditVersion)?' pending':state.todoExport?' done':'');
  node.textContent=count?(state.todoExportVersion===state.todoEditVersion?'已导出 '+count+' 项':'已填写 '+count+' 项，未导出'):'尚未填写';
}
function todoChanged(){state.todoEditVersion++;todoExportStatus();}
function todoExportData(){
  const data=collectTodos();
  if(!data.actor||!data.items.length||data.items.some(i=>!i.answer)){alert('请填写处理人，明确选择结论并补充答复或取消原因。');return null;}
  return data;
}
function todoExportName(){return 'todo-decisions.json';}
function todoPrompt(path){return '请应用待办处理结果：'+path;}
function todoExportPath(dir,name){const hint=DATA.meta.todoExportHint||'';return hint&&dir.name===hint.split('/').pop()?hint+'/'+name:(dir.name?dir.name+'/':'')+name;}
let todoDirectoryHandle=null;
function todoHandleDb(){return new Promise((resolve,reject)=>{
  const request=indexedDB.open('kb-todo-export',1);
  request.onupgradeneeded=()=>request.result.createObjectStore('handles');
  request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error);
});}
async function todoRememberedDirectory(){
  if(todoDirectoryHandle)return todoDirectoryHandle;
  if(typeof indexedDB==='undefined')return null;
  try{const db=await todoHandleDb();return await new Promise((resolve,reject)=>{
    const request=db.transaction('handles','readonly').objectStore('handles').get('dir');
    request.onsuccess=()=>resolve(request.result||null);request.onerror=()=>reject(request.error);
  });}catch(e){return null;}
}
async function todoChooseDirectory(){
  let dir=await todoRememberedDirectory();
  if(dir&&dir.queryPermission){let permission=await dir.queryPermission({mode:'readwrite'});if(permission!=='granted'&&dir.requestPermission)permission=await dir.requestPermission({mode:'readwrite'});if(permission!=='granted')dir=null;}
  if(!dir){dir=await window.showDirectoryPicker({id:'kb-todo-exports',mode:'readwrite'});
    if(typeof indexedDB!=='undefined')try{const db=await todoHandleDb();await new Promise((resolve,reject)=>{const request=db.transaction('handles','readwrite').objectStore('handles').put(dir,'dir');request.onsuccess=resolve;request.onerror=()=>reject(request.error);});}catch(e){}
  }
  todoDirectoryHandle=dir;return dir;
}
function renderTodoExportResult(){
  const node=document.getElementById('todo-export-result');if(!node)return;
  node.innerHTML='';node.hidden=!state.todoExport;
  if(!state.todoExport)return;
  const result=state.todoExport;
  append(node,el('span',{},result.download?'已下载结果文件':'已写入知识库目录'),el('code',{},result.path),
    el('button',{type:'button',onclick:event=>copyPrompt(result.prompt,event.currentTarget)},'复制提示词'),
    el('button',{class:'dismiss',type:'button','aria-label':'关闭导出提示',onclick:()=>{state.todoExport=null;renderTodoExportResult();}},'×'));
}
async function todoDownload(data){
  const name=todoExportName();downloadObject(data,name);
  const prompt=todoPrompt('刚下载的 '+name);const copied=await copyPrompt(prompt);
  state.todoExport={path:name,prompt,download:true};renderTodoExportResult();
  announce(copied?'结果已下载，应用提示词已复制。':'结果已下载；可点击“复制提示词”交给 Agent 应用。');
}
async function todoSubmitExport(){
  const data=todoExportData();if(!data)return;
  const version=state.todoEditVersion,name=todoExportName();
  if(!('showDirectoryPicker' in window)){await todoDownload(data);return;}
  let dir;
  try{dir=await todoChooseDirectory();}catch(e){if(e?.name==='AbortError'){announce('已取消导出，未写入文件。');return;}await todoDownload(data);return;}
  try{const file=await dir.getFileHandle(name,{create:true});const writable=await file.createWritable();await writable.write(JSON.stringify(data,null,2));await writable.close();
    state.todoExportVersion=version;const path=todoExportPath(dir,name),prompt=todoPrompt(path),copied=await copyPrompt(prompt);
    state.todoExport={path,prompt,download:false};renderTodoExportResult();todoExportStatus();
    announce(copied?'结果已写入，应用提示词已复制。':'结果已写入；可点击“复制提示词”交给 Agent 应用。');
  }catch(e){announce('写入失败，已改为下载：'+(e?.message||e));await todoDownload(data);}
}
function collectTodos(){
  return {kind:'todo-decisions',schemaVersion:'1.0.0',actor:document.getElementById('todo-actor').value.trim(),items:DATA.cards.filter(c=>c.type==='todo'&&state.todoForm[c.id]?.action).map(c=>({...c.todoBaseline,action:state.todoForm[c.id].action,answer:state.todoForm[c.id].answer.trim()}))};
}
function todoDraft(){return {...collectTodos(),kind:'todo-draft',items:DATA.cards.filter(c=>c.type==='todo').map(c=>({...c.todoBaseline,...state.todoForm[c.id]}))};}
function restoreTodoDraft(data){
  if(data.kind!=='todo-draft'||data.schemaVersion!=='1.0.0'||!Array.isArray(data.items))throw Error('请选择“保存填写”导出的待办文件');
  let restored=0,stale=0;
  for(const item of data.items){const c=DATA.cards.find(c=>c.id===item.cardId&&c.type==='todo');
    if(!c||c.todoStatus!=='open'||c.todoBaseline.sourceHash!==item.sourceHash||JSON.stringify(c.todoBaseline.sourceSections)!==JSON.stringify(item.sourceSections)){if(item.action||item.answer)stale++;continue;}
    if(item.action!==null&&!['resolve','cancel'].includes(item.action))throw Error('填写结论不正确');
    state.todoForm[c.id]={action:item.action,answer:typeof item.answer==='string'?item.answer:''};restored++;
  }
  state.actor=typeof data.actor==='string'?data.actor:'';todoChanged();renderTodoTools();renderTodoList();if(state.sel)renderDetail();announce('已恢复 '+restored+' 条填写'+(stale?'；'+stale+' 条来源已变化，请重新填写':'')+'。');
}
function renderTodoTools(){
  const f=document.getElementById('filters');f.innerHTML='';
  const actor=el('input',{id:'todo-actor',placeholder:'填写你的姓名或账号',value:state.actor});actor.value=state.actor;actor.addEventListener('input',()=>{state.actor=actor.value;todoChanged();});
  const status=choicePicker([['open','待处理'],['resolved','已解决'],['cancelled','已取消'],['all','全部待办']],state.todoFilter,value=>{state.todoFilter=value;renderTodoList();},'待办状态');
  const search=el('input',{type:'search',placeholder:'搜索待办问题',value:state.q,'aria-label':'搜索待办问题'});search.value=state.q;search.addEventListener('input',()=>{state.q=search.value;renderTodoList();});
  append(f,el('label',{class:'todo-control todo-actor'},el('span',{class:'todo-control-label'},'处理人'),actor),el('div',{class:'todo-control todo-status'},el('span',{class:'todo-control-label'},'处理状态'),status),el('label',{class:'todo-control todo-search'},el('span',{class:'todo-control-label'},'搜索'),search));
  f.appendChild(el('div',{class:'todo-actions'},el('span',{id:'todo-export-state',class:'todo-export-state'}),
    el('button',{class:'primary',type:'button',onclick:todoSubmitExport},'导出到知识库'),
    el('button',{type:'button',onclick:()=>{const data=todoExportData();if(data)todoDownload(data);}},'下载一份'),
    el('button',{type:'button',onclick:()=>downloadObject(todoDraft(),'todo-draft.json')},'保存填写'),
    el('button',{type:'button',onclick:()=>importObject(restoreTodoDraft)},'继续填写'),
    el('div',{id:'todo-export-result',class:'todo-export-result',hidden:true})));
  todoExportStatus();renderTodoExportResult();
}
function renderTodoList(){
  const list=document.getElementById('list');list.innerHTML='';const todos=DATA.cards.filter(c=>c.type==='todo'&&(state.todoFilter==='all'||c.todoStatus===state.todoFilter)&&(!state.q||searchableText(state.q,[c.question,c.title,c.id,c.searchTerms,c.summary])));
  if(!todos.some(t=>t.id===state.sel)){
    state.sel=todos[0]?.id||null;
    if(todos.length)renderTodoDetail(todos[0]);
    else document.getElementById('detail').innerHTML='<div class="empty">当前筛选条件下没有待办。</div>';
  }
  list.appendChild(el('div',{class:'group-title'},'待办 '+todos.length+' 项'));
  list.appendChild(cardNavigation(todos,'id',c=>el('button',{class:'card'+(state.sel===c.id?' sel':''),type:'button',onclick:()=>select(c.id)},el('div',{class:'t'},c.question||c.title),el('div',{class:'meta todo-list-meta'},badge(c.todoStatus),state.todoForm[c.id]?.action?badge('已填写，待导出'):null,el('span',{class:'hint'},c.prdRef?.document||'')))));
  if(!todos.length)list.appendChild(el('div',{class:'empty'},state.todoFilter==='open'?'当前没有待处理事项。可切换状态查看处理记录。':'没有匹配的待办。'));
}
function renderTodos(){renderTodoTools();renderTodoList();const c=DATA.cards.find(c=>c.id===state.sel&&c.type==='todo');if(c)renderTodoDetail(c);else{const d=document.getElementById('detail');d.innerHTML='';d.appendChild(el('div',{class:'empty todo-empty'},'从左侧选择一项待办，阅读问题后填写处理结论。'));}}
function renderTodoDetail(c){
  const d=document.getElementById('detail');d.innerHTML='';d.scrollTop=0;const form=state.todoForm[c.id];
  // The generated template repeats the question. Keep custom details open.
  const details=c.bodyText?.startsWith('## 待澄清问题\n'+c.question+'\n## 处理记录\n')?fold:section;
  append(d,intro(c.question||c.title,'待澄清问题'),el('div',{class:'todo-detail-meta'},badge(c.todoStatus),el('span',{},'来源需求：'+(c.prdRef?.document||'—')),c.prdRef?el('button',{class:'todo-doc-open',type:'button',onclick:()=>renderDocuments(c.prdRef.document)},'查看完整需求文档'):null),details('问题详情',el('div',{html:c.bodyHtml}),true));
  const context=c.todoContext||[];
  if(context.length)d.appendChild(section('关联原文与影响范围',el('div',{},...context.map(s=>fold(s.title,el('pre',{},s.text))))));
  if(c.answerHistory?.length)d.appendChild(section('历史处理记录',el('ul',{},...c.answerHistory.map(a=>el('li',{},a.by+' · '+label(a.status)+' · '+a.answer)))));
  if(c.todoStatus!=='open'){d.appendChild(el('div',{class:'callout'},'此项已处理。若来源更新或需重新确认，请让助手更新并刷新页面。'));return;}
  if(!c.todoBaseline){d.appendChild(el('p',{},'此待办无法确定来源，请让 Agent 核对后再处理。'));return;}
  const action=choicePicker([['','请选择处理方式'],['resolve','已澄清：记录用户确认的答复'],['cancel','取消此项：记录原因']],form.action||'',value=>{form.action=value||null;todoChanged();renderTodoList();},'待办处理结论');
  const answer=el('textarea',{rows:'5',placeholder:'填写确认的答复，取消时说明原因。', 'aria-label':'用户确认的答复或取消原因'});answer.value=form.answer;answer.addEventListener('input',()=>{form.answer=answer.value;todoChanged();renderTodoList();});
  d.appendChild(section('记录用户确认',el('div',{},el('div',{class:'field'},'处理方式',action),el('label',{class:'field'},'答复或取消原因',answer),el('div',{class:'toolbar'},el('button',{onclick:()=>{state.todoForm[c.id]={action:null,answer:''};todoChanged();renderTodoList();renderTodoDetail(c);}},'清除本项填写')),el('p',{class:'hint'},'中途离开可保存填写。导出并交给助手应用后，待办状态才会更新。')),true));
}
function reviewCard(cid){const sessions=DATA.reviewSessions||[];const session=sessions.find(s=>s.key==='revisions'&&s.data.items.some(i=>i.cardId===cid))||sessions.find(s=>s.data.items.some(i=>i.cardId===cid));if(session)openReviews(session.key,cid);}
function openReviews(key,cardId=null){
  setScene('review',false);state.reviewKey=key||state.reviewKey||(DATA.reviewSessions||[])[0]?.key;location.hash='#/review/'+(state.reviewKey||'draft')+(cardId?'/'+encodeURIComponent(cardId):'');state.lastHash=location.hash;
  const f=document.getElementById('filters'),d=document.getElementById('detail');f.innerHTML='';d.innerHTML='';f.appendChild(el('h3',{},'评审场景'));
  for(const [k,t] of [['draft','知识草稿'],['revisions','修订评审'],['stale','知识复核'],['requirements-pre','需求预评审'],['requirements','需求提测']]){const s=(DATA.reviewSessions||[]).find(x=>x.key===k);f.appendChild(el('button',{class:'scene-tab'+(state.reviewKey===k?' on':''),'aria-current':state.reviewKey===k?'page':'false',onclick:()=>openReviews(k)},t+' · '+(s?.data.items.length||0)));}
  f.appendChild(el('button',{class:'scene-tab'+(state.reviewKey==='rework'?' on':''),'aria-current':state.reviewKey==='rework'?'page':'false',onclick:()=>openReviews('rework')},'保留待重建 · '+(DATA.reworkQueue||[]).filter(x=>x.status==='pending').length));
  if(state.reviewKey==='rework'){renderRework(d);return;}
  const session=(DATA.reviewSessions||[]).find(x=>x.key===state.reviewKey);
  const title={draft:'知识草稿',revisions:'修订评审',stale:'知识复核','requirements-pre':'需求预评审',requirements:'需求提测'}[state.reviewKey]||'知识评审';
  if(!session){d.appendChild(el('div',{class:'empty'},'此场景目前没有待评审内容。内容更新后请让 Agent 刷新工作台。'));return;}
  const frame=el('iframe',{id:'review-frame',title:title+'评审表单',sandbox:'allow-scripts allow-same-origin allow-downloads'});
  frame.srcdoc=DATA.reviewTemplate.replace('__'+'DATA__',()=>JSON.stringify({...session.data,embedded:true,initialDraft:state.reviewDrafts[session.data.meta.sessionId],initialCard:cardId}).replace(/</g,String.fromCharCode(92)+'u003c'));d.appendChild(frame);
}
function renderRework(d){
  d.appendChild(intro('保留卡片的修订与复审','查看用户意见及处理进度。让 Agent 结合实际依据批量复核、修订或重建，再生成新一轮人工评审。'));
  const rows=DATA.reworkQueue||[];
  if(!rows.length)d.appendChild(el('p',{class:'empty'},'没有保留待处理的评审问题。'));
  for(const row of rows)d.appendChild(el('article',{class:'rework-card'},
    el('div',{class:'rework-head'},el('div',{},el('h3',{},row.title),el('div',{class:'hint'},row.cardId+' · '+(row.status==='pending'?'待按意见重建':'已重建，等待再次审核'))),el('button',{class:'rework-open',type:'button',onclick:()=>select(row.cardId)},'查看卡片')),
    section('评审意见 · '+row.feedback.length,el('ul',{},...row.feedback.map(f=>el('li',{},f.by+' · '+(f.comment||'通过'))))),
    row.response?section('本轮处理说明',el('p',{},row.response)):null));
  const prompt='按用户意见批量复核并重建保留的卡片，准备再次审核，保留历史意见。';
  d.appendChild(el('div',{class:'rework-prompt'},el('span',{},'交给 Agent：'+prompt),el('button',{type:'button',onclick:event=>copyPrompt(prompt,event.currentTarget)},'复制提示词')));
}
async function copyPrompt(text,button){
  let copied=false;
  try{if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(text);copied=true;}}catch(e){}
  if(!copied){let area;try{area=el('textarea',{});area.value=text;area.style.position='fixed';area.style.left='-9999px';document.body.appendChild(area);area.select();copied=!!document.execCommand('copy');}catch(e){copied=false;}finally{if(area?.parentNode)area.parentNode.removeChild(area);}}
  if(button){
    const original=button.copyLabel||button.textContent;
    button.copyLabel=original;
    if(button.copyTimer)clearTimeout(button.copyTimer);
    button.textContent=copied?'已复制':'请手动复制';
    if(!copied)window.prompt?.('复制以下内容',text);
    button.copyTimer=setTimeout(()=>button.textContent=original,2200);
  }
  return copied;
}
function receiveReviewDraft(event){
  const frame=document.getElementById('review-frame');const data=event.data;
  if(state.scene!=='review'||!frame||event.source!==frame.contentWindow)return;
  if(data?.kind==='kb-review-height'){const height=Math.max(320,Math.min(40000,Math.round(Number(data.height)||0)));if(height)frame.style.height=height+'px';return;}
  if(data?.kind==='kb-review-select'&&data.cardId){const hash='#/review/'+(state.reviewKey||'draft')+'/'+encodeURIComponent(data.cardId);if(location.hash!==hash){if(typeof history!=='undefined'&&history.replaceState)history.replaceState(null,'',hash);else location.hash=hash;state.lastHash=hash;}return;}
  if(data?.kind!=='kb-review-draft')return;
  const session=(DATA.reviewSessions||[]).find(x=>x.key===state.reviewKey);
  if(session&&data.draft?.sessionId===session.data.meta.sessionId)state.reviewDrafts[data.draft.sessionId]=data.draft;
}
function renderDocumentsList(){
  const f=document.getElementById('filters');f.innerHTML='';
  document.getElementById('q').setAttribute('placeholder','搜索资料、需求或章节');
  let count=0;
  for(const [title,rows] of [['需求文档',DATA.documents||[]],['知识资料',DATA.report?.materials||[]]]){
    const items=rows.map(doc=>({doc,match:doc.name?matchingSections(doc,state.q)[0]:null})).filter(
      ({doc,match})=>match||searchableText(state.q,[doc.document,doc.name,doc.origin,...(doc.sections||[]).map(s=>s.title)]));
    if(!items.length)continue;
    f.appendChild(el('h3',{},title));
    for(const {doc,match} of items){
      count++;
      const key=doc.document?'documents/'+doc.document:'materials/'+doc.name;
      f.appendChild(el('button',{class:'resource-link',type:'button','aria-current':key===state.resource?'page':'false',
        onclick:()=>doc.document?renderDocuments(doc.document):showMaterial(doc.name,doc.version,match?.id)},
        el('strong',{},doc.document||doc.origin||doc.name),el('small',{},doc.version+' · '+(match?match.path:(doc.sections||[]).length+' 个章节'))));
    }
  }
  if(!count)f.appendChild(el('p',{class:'hint'},'没有匹配的文档或资料。'));
}
function renderDocuments(selected){
  if(!(DATA.documents||[]).length && DATA.report?.materials?.length){showMaterial(DATA.report.materials[0].name);return;}
  state.resource='documents/'+(selected||DATA.documents?.[0]?.document||'');
  setScene('documents',false);location.hash='#/documents'+(selected?'/'+encodeURIComponent(selected):'');state.lastHash=location.hash;renderDocumentsList();
  const d=document.getElementById('detail');d.innerHTML='';d.appendChild(intro('需求文档工作台','查看清洗稿与历史变更，跟踪澄清、知识对照和开发分工。'));
  const doc=(DATA.documents||[]).find(x=>x.document===selected)||(DATA.documents||[])[0];
  if(!doc){d.appendChild(el('div',{class:'empty'},'尚未导入需求文档。提供 JoySpace 链接、Markdown 或 PDF 后，请 Agent 读取并整理。'));return;}
  d.appendChild(el('h3',{},doc.document+' · '+doc.version));
  const analysis=doc.analysis||{findings:[],retrieval:[],affectedFindings:[]};
  d.appendChild(section('预分析线索与变化',el('div',{},el('p',{class:'hint'},analysis.affectedFindings.length?'需重新分析：'+analysis.affectedFindings.join('、'):'已保存线索未发现来源变化；仍需人工核对适用性。'),...analysis.findings.map(f=>el('div',{class:'entry'},el('strong',{},f.id+' · '+f.text),el('p',{class:'hint'},(f.stale?'需重新分析':({verified:'已证实',pending:'待验证',excluded:'已排除'}[f.verification]||f.verification))+' · 裁决：'+({accept:'接受',reject:'驳回',defer:'待定'}[f.decision?.verdict]||'尚未裁决')))))));
  d.appendChild(section('检索覆盖与未命中',el('div',{},...analysis.retrieval.map(r=>el('div',{class:'entry'},el('strong',{},r.query),el('p',{},r.stale?'依据或检索范围已变化，需重新核对；历史结论仅供参考':({found:'已找到候选',unknown:'当前范围未发现，无法判断是否实现','not-implemented':'已核查限定范围内未实现'}[r.outcome]||r.outcome)),el('pre',{},JSON.stringify({scope:r.scope,limitations:r.limitations},null,2)))))));
  d.appendChild(section('需求条款锚点',el('div',{},...(doc.anchors||[]).map(a=>el('div',{class:'entry'},el('code',{},a.id),el('p',{},a.text))))));
  const packagePrompt='请为需求文档 '+doc.document+' 导出可追溯的需求分析包，包含当前版本、检索范围、证据与人工裁决。';
  d.appendChild(el('div',{class:'rework-prompt'},el('span',{},'交给 Agent：'+packagePrompt),el('button',{type:'button',onclick:event=>copyPrompt(packagePrompt,event.currentTarget)},'复制提示词')));
  const changes=doc.changes||{};d.appendChild(el('div',{class:'status-strip'},'新增 '+(changes.added||[]).length+' 章 · 修改 '+(changes.modified||[]).length+' 章 · 删除 '+(changes.removed||[]).length+' 章'));
  if(doc.corrections?.length)d.appendChild(section('长期修正',el('ul',{},...doc.corrections.map(r=>el('li',{},'“'+r.old+'” → “'+r.new+'” · '+({applied:'本版已应用','already-correct':'原文已正确','not-matched':'本版未找到原文，规则保留',disabled:'已停用'}[r.status]||r.status)+' · '+r.reason)))));
  d.appendChild(section('待用户处理',el('div',{},...(doc.todos||[]).map(t=>el('div',{class:'entry'},el('a',{onclick:()=>select(t.cardId)},t.question),' · '+label(t.status))),!(doc.todos||[]).length?el('p',{class:'hint'},'没有关联待办。'):null)));
  const disposition={reuse:'复用已有知识',create:'补充基础知识',revise:'修订现有知识',planned:'待开发目标','no-evidence':'缺少现状依据',skip:'本次不涉及'};
  d.appendChild(section('现状知识对照 · '+(doc.mappingCoverage?doc.mappingCoverage.mapped+' / '+doc.mappingCoverage.available+' 节已对照':(doc.mappingCurrent?'本版已记录':'本版待核对')),el('div',{},...((doc.mapping||{}).items||[]).map(r=>el('div',{class:'entry'},el('b',{},disposition[r.disposition]||r.disposition),' · '+((doc.sections||[]).find(s=>s.id===r.section)?.title||r.section),el('p',{},r.note||''),...(r.cards||[]).map(cid=>el('a',{onclick:()=>select(cid)},(DATA.cards.find(c=>c.id===cid)?.title||cid)+' ')))))));
  d.appendChild(section('需求分工与来源变化',el('div',{},...(doc.requirements||[]).map(r=>el('div',{class:'entry'},el('a',{onclick:()=>select(r.cardId)},r.title),' · '+(r.assignee||'未分配')+' · '+label(r.workStatus)+(r.changedSections.length?' · 来源变化，需核对':''))))));
  const text=el('pre',{}),diff=el('pre',{}),historyMap=el('div',{});
  const update=value=>{const v=doc.history.find(x=>x.version===value);text.textContent=v.cleaned;diff.textContent=v.diff||'无原文变化';historyMap.innerHTML='';
    const rows=v.mapping||[];
    for(const row of rows)historyMap.appendChild(el('p',{},row.title+' · '+(disposition[row.disposition]||row.disposition)+' · '+row.note));
    if(!rows.length)historyMap.textContent='本版没有可展示的已保存对照。';};
  const versions=choicePicker(doc.history.map(v=>[v.version,v.version+' · '+v.createdAt]),doc.version,update,'清洗稿历史版本');update(doc.version);
  append(d,section('清洗稿及历史版本',el('div',{},versions,text,fold('所选版本的知识对照',historyMap))),fold('原文差异',diff));
};
function resumeWork(){
  const entries=[], cards=new Map(DATA.cards.map(c=>[c.id,c]));
  function add(group,c,go,action='打开'){
    entries.push({group,c,go,action});
  }
  for(const c of DATA.cards){
    if(c.type==='todo'&&c.status!=='archived'&&c.todoStatus==='open')add('待澄清',c,()=>select(c.id));
    if(c.health?.some(h=>['sourceChanged','materialChanged','sourceUnavailable','cardChanged'].includes(h.reason)))
      add('来源需复核',c,()=>select(c.id));
  }
  for(const session of DATA.reviewSessions||[]){
    for(const item of session.data.items){
      const c=cards.get(item.cardId);
      if(c&&(session.key!=='stale'||c.status==='stale'))
        add(session.title,c,()=>openReviews(session.key,c.id),'去评审');
    }
  }
  for(const file of DATA.pendingExports||[]){
    for(const id of file.cards){
      const c=cards.get(id);
      if(c)add('已导出待应用',c,e=>copyPrompt('请核对并应用知识库中的处理结果 '+file.path,e.currentTarget),'复制应用提示词');
    }
  }
  const list=el('div',{}), filter=el('input',{type:'search',placeholder:'筛选人员、需求或卡片','aria-label':'筛选继续工作'});
  function draw(){
    list.innerHTML='';
    const query=filter.value?.trim().toLowerCase()||'';
    for(const {group,c,go,action} of entries){
      const owners=[c.assignee,c.owner,...(c.reviewers||[])].filter(Boolean);
      const requirements=(c.aggregation?.incoming||[]).filter(r=>r.type==='requirement').map(r=>r.title+' '+r.id);
      if(![...owners,...requirements,c.title,c.id,c.prdRef?.document,group].join(' ').toLowerCase().includes(query))continue;
      list.appendChild(el('div',{class:'resume-row'},el('span',{class:'hint'},group),el('span',{},c.title||c.id),
        el('span',{class:'hint'},c.assignee||c.owner||''),el('button',{class:'chip',type:'button',onclick:go},action)));
    }
    if(!list.children.length)list.appendChild(el('p',{class:'hint'},'当前没有匹配的待处理工作。'));
  }
  filter.addEventListener('input',draw);draw();
  return section('继续工作',el('div',{},filter,list));
}
renderMaintenance=function(){
  setScene('maintenance',false);document.getElementById('filters').innerHTML='';oldMaintenance();
};
function workbenchRoute(){
  const parts=location.hash.replace(/^#\//,'').split('/');
  if(parts[0]==='card'&&parts[1]){select(decodeURIComponent(parts.slice(1).join('/')));return;}
  if(parts[0]==='review'){openReviews(parts[1],parts[2]?decodeURIComponent(parts.slice(2).join('/')):null);return;}
  if(parts[0]==='documents'){renderDocuments(parts[1]?decodeURIComponent(parts[1]):null);return;}
  if(parts[0]==='materials'){showMaterial(...parts.slice(1,4).map(decodeURIComponent));return;}
  setScene(['browse','todos','maintenance'].includes(parts[0])?parts[0]:'browse');
}
function bootWorkbench(){
  renderStats();
  document.getElementById('filters-toggle').addEventListener('click',()=>{state.filtersOpen=!state.filtersOpen;document.getElementById('filters-toggle').setAttribute('aria-expanded',state.filtersOpen?'true':'false');layout(!['browse','todos'].includes(state.scene));});
  for(const name of ['browse','review','todos','documents','maintenance'])document.getElementById('nav-'+name).addEventListener('click',()=>setScene(name));
  document.getElementById('q').addEventListener('input',e=>{state.q=e.target.value;if(state.scene==='documents')renderDocumentsList();});
  window.addEventListener('message',receiveReviewDraft);
  window.addEventListener('hashchange',()=>{if(location.hash!==state.lastHash){state.lastHash=location.hash;workbenchRoute();}});
  if(location.hash)workbenchRoute();else setScene(DATA.meta.initialScene||'browse');
}
'''
