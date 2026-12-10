"""Shared, offline containment tree rendering for browse and review."""
CSS = r'''
:root{--card-nav-width:280px;--card-nav-title-size:16px;--card-nav-meta-size:12px}
.card-tree{padding:0;min-width:0}
.card-tree ul{list-style:none;margin:0;padding:0;border:0}
.card-tree ul ul{margin:2px 0 4px 9px;padding-left:17px;border-left:1px solid var(--line)}
.card-tree li{margin:2px 0;min-width:0;overflow-wrap:anywhere}
.card-tree details{border:0;border-radius:0;padding:0;margin:0;background:transparent}
.card-tree summary,.card-tree .tree-leaf{position:relative;display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;padding:6px 8px 6px 22px;line-height:1.5;border-radius:6px;list-style:none;color:var(--text);background:transparent}
.card-tree summary{cursor:pointer}
.card-tree summary::-webkit-details-marker{display:none}
.card-tree summary::before{content:'›';position:absolute;left:7px;top:5px;color:var(--muted);font-size:17px;transform:rotate(0deg)}
.card-tree details[open]>summary::before{transform:rotate(90deg)}
.card-tree summary:hover{background:color-mix(in srgb,var(--brand) 6%,transparent)}
.card-tree .tree-leaf::before{content:'';position:absolute;left:10px;top:15px;width:4px;height:4px;border-radius:50%;background:var(--muted);opacity:.5}
.card-tree .tree-meta{font-size:var(--card-nav-meta-size);font-weight:400;color:var(--muted);margin:0}
.card-tree .tree-actions{display:flex;justify-content:flex-end;gap:4px;margin:0 0 4px}
.card-tree .tree-actions button{min-height:26px;padding:2px 7px;border:0;background:transparent;font-size:11px;color:var(--muted)}
.card-tree .tree-actions button:hover{background:var(--chip);color:var(--brand)}
.card-tree .tree-link{min-height:0;border:0;background:none;color:var(--text);padding:0;font:inherit;text-align:left;cursor:pointer}
.card-tree .tree-link:hover{color:var(--brand)}
.card-tree .tree-count{font-size:10px;min-width:18px;text-align:center;padding:0 5px;border-radius:4px;background:var(--chip);color:var(--muted)}
main .review-section-body .card-tree ul{padding-left:0}
main .review-section-body .card-tree ul ul{padding-left:17px}
'''
JS = r'''
function searchableText(query,fields){
  const q=query.trim().toLowerCase(), text=fields.filter(Boolean).join(' ').toLowerCase();
  if(!q||text.includes(q))return true;
  if(!/\s/.test(q)&&/[\/#]/.test(q))return false;
  const terms=new Set(q.match(/[a-z0-9]+/g)||[]);
  for(const phrase of q.match(/[\u4e00-\u9fff]+/g)||[]){
    if(phrase.length===1)terms.add(phrase);
    for(let i=0;i<phrase.length-1;i++)terms.add(phrase.slice(i,i+2));
  }
  const hits=[...terms].filter(t=>text.includes(t));
  return hits.length>0 && (terms.size<5 || hits.length>1 || fields.slice(0,4).some(f=>String(f||'').toLowerCase().includes(hits[0])));
}
function cardValueLabel(value){return ({module:'模块',requirement:'需求',concept:'概念',rule:'规则',interface:'接口',flow:'流程',pitfall:'问题经验',decision:'决策',todo:'待办',draft:'草稿',active:'正式',stale:'待复核',deprecated:'已弃用',archived:'已归档',open:'进行中',closed:'已完成'}[value]||value);}
function relationValueLabel(value){return ({contains:'包含',involves:'涉及',related:'相关',dependsOn:'依赖',refines:'细化',contradicts:'冲突',supersedes:'替代'}[value]||value);}
function cardProgressLabel(card){
  if(!card.workStatus)return '';
  if(card.workStatus==='closed')return '已完成';
  if(card.type==='requirement'){
    if(card.requirementStage==='proposal'||card.reviewPhase==='pre')return '待预评审';
    if(card.requirementStage==='development'||card.reviewPhase==='completion')return '开发中';
  }
  return cardValueLabel(card.workStatus);
}
function cardMetadata(card){return [cardValueLabel(card.type),cardValueLabel(card.status),cardProgressLabel(card),card.annotation,card.cycle?'循环引用，已停止展开':''].filter(Boolean).join(' · ');}
function relatedCards(rows,navigate){return containmentTree(rows.map(row=>({...row,children:[]})),navigate);}
function containmentTree(nodes, navigate){
  const branches=[], box=el('div',{class:'card-tree'});
  function label(node){
    const title=node.title||node.id;
    return [navigate?el('button',{type:'button',class:'tree-link',onclick:e=>{e.stopPropagation();navigate(node.id)}},title):el('span',{},title),
      el('span',{class:'tree-meta'},cardMetadata(node))];
  }
  function list(rows,depth){return el('ul',{},...rows.map(node=>{
    const li=el('li',{}), children=node.children||[];
    if(children.length){
      const branch=el('details',{});branch.open=depth===0;branches.push(branch);
      branch.appendChild(el('summary',{},...label(node),el('span',{class:'tree-count'},String(children.length))));
      branch.appendChild(list(children,depth+1));li.appendChild(branch);
    }else li.appendChild(el('div',{class:'tree-leaf'},...label(node)));
    return li;
  }));}
  const tree=list(nodes,0);
  if(branches.length>1)box.appendChild(el('div',{class:'tree-actions'},
    el('button',{type:'button',onclick:()=>branches.forEach(b=>b.open=true)},'全部展开'),
    el('button',{type:'button',onclick:()=>branches.forEach(b=>b.open=false)},'全部收起')));
  box.appendChild(tree);return box;
}
'''

CSS += r'''
#list .nav-tree{--tree-line:color-mix(in srgb,var(--muted) 48%,var(--panel));padding:5px}
#list .nav-branch,#list .nav-children{position:relative;margin:0;padding:0;border:0;border-radius:0}
#list .nav-tree>.nav-branch{margin:0 0 2px;border-bottom:1px solid var(--line);padding-bottom:2px}
#list .nav-tree>.nav-parent{margin:5px 0;padding:2px;border:1px solid var(--line);border-radius:9px;background:color-mix(in srgb,var(--brand) 3%,var(--panel))}
#list .nav-row{position:relative;display:flex;align-items:flex-start;gap:2px;margin:1px 0;border:0;border-radius:6px;padding-left:4px;transition:background .15s}
#list .nav-row:hover{background:color-mix(in srgb,var(--brand) 7%,transparent)}
#list .nav-row.nav-selected{background:var(--chip);box-shadow:inset 3px 0 var(--brand)}
#list .nav-row>.card{flex:1;min-width:0;padding:8px 6px 8px 0;border:0;border-radius:0;background:transparent;box-shadow:none}
#list .nav-row .card:hover,#list .nav-row .card.sel{background:transparent;box-shadow:none}
#list .nav-row .t{font-size:var(--card-nav-title-size);font-weight:600;line-height:1.5;overflow-wrap:anywhere}
#list .nav-row .id{font-size:var(--card-nav-meta-size);line-height:1.45;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;word-break:normal;color:var(--muted);opacity:1}
#list .nav-row .meta{display:flex;gap:5px;flex-wrap:wrap;align-items:center;margin-top:5px}
#list .nav-row .badge{font-size:var(--card-nav-meta-size);line-height:1.5;padding:0 5px;margin:0;border:1px solid var(--line);border-radius:5px}
#list .nav-row .badge.type{border-color:color-mix(in srgb,currentColor 45%,var(--line))}
#list .nav-row .badge.status{color:var(--muted)}
#list .nav-row .badge.err{background:color-mix(in srgb,var(--bad) 10%,transparent);color:var(--bad);border-color:color-mix(in srgb,var(--bad) 45%,var(--line))}
#list .nav-row .fill-dot{width:7px;height:7px;border-width:1px;opacity:.85;margin-left:3px}
#list .nav-toggle{position:relative;z-index:1;flex:0 0 24px;width:24px;min-height:30px;height:30px;margin-top:5px;padding:0;border:0;border-radius:5px;background:transparent;color:var(--muted);cursor:pointer;font-size:16px}
#list .nav-toggle:hover{background:var(--chip);color:var(--brand)}
#list .nav-toggle:focus-visible{outline:2px solid var(--brand);outline-offset:-2px}
#list .nav-spacer{position:relative;flex:0 0 24px;height:30px;margin-top:5px}
#list .nav-children{margin-left:16px;padding:0 0 4px}
#list .nav-children>.nav-branch::before{content:'';position:absolute;left:0;top:0;bottom:0;border-left:1px solid var(--tree-line)}
#list .nav-children>.nav-branch:last-child::before{bottom:auto;height:20px}
#list .nav-children>.nav-branch>.nav-row{padding-left:14px}
#list .nav-children>.nav-branch>.nav-row::before{content:'';position:absolute;left:0;top:20px;width:14px;border-top:1px solid var(--tree-line)}
#list .nav-children .nav-children{margin-left:26px}
#list .nav-children .nav-spacer::after{content:'';position:absolute;left:10px;top:13px;width:4px;height:4px;border-radius:50%;background:var(--muted)}
#list .nav-children[hidden]{display:none}
@media(min-width:1001px){.layout:not([class*="scene-"]){grid-template-columns:var(--card-nav-width) minmax(0,1fr)}.layout.scene-browse{grid-template-columns:var(--card-nav-width) minmax(0,1fr)}}
'''
JS += r'''
const navigationExpanded=new Map();
function cardNavigation(items,idKey,makeCard){
  const byId=new Map(items.map(i=>[i[idKey],i])),edges=new Map(),incoming=new Set();
  for(const item of items){
    const children=[...new Set((item.relations||[]).filter(r=>r.type==='contains'&&byId.has(r.targetId)).map(r=>r.targetId))];
    edges.set(item[idKey],children);children.forEach(id=>incoming.add(id));
  }
  const forest=el('div',{class:'nav-tree'}),reached=new Set();
  function branch(id,path){
    reached.add(id);
    const cycle=path.includes(id),key=JSON.stringify([...path,id]);
    const children=cycle?[]:edges.get(id)||[],box=el('div',{class:'nav-branch'+(children.length?' nav-parent':'')}),row=el('div',{class:'nav-row'+(state.sel===id?' nav-selected':''),'data-depth':String(path.length)});
    function card(){const node=makeCard(byId.get(id));node.setAttribute('title',id);return node;}
    if(children.length){
      const open=navigationExpanded.has(key)?navigationExpanded.get(key):path.length===0;
      const nested=el('div',{class:'nav-children'});nested.hidden=!open;
      const toggle=el('button',{type:'button',class:'nav-toggle','aria-label':'展开或收起 '+(byId.get(id).title||id),'aria-expanded':String(open)},open?'▾':'▸');
      toggle.addEventListener('click',()=>{nested.hidden=!nested.hidden;navigationExpanded.set(key,!nested.hidden);toggle.textContent=nested.hidden?'▸':'▾';toggle.setAttribute('aria-expanded',String(!nested.hidden));});
      row.appendChild(toggle);row.appendChild(card());box.appendChild(row);
      children.forEach(child=>nested.appendChild(branch(child,[...path,id])));box.appendChild(nested);
    }else{
      row.appendChild(el('span',{class:'nav-spacer'}));row.appendChild(card());
      if(cycle)row.appendChild(el('span',{class:'tree-meta'},'循环引用'));
      box.appendChild(row);
    }
    return box;
  }
  items.filter(i=>!incoming.has(i[idKey])).forEach(i=>forest.appendChild(branch(i[idKey],[])));
  // A malformed cycle has no root; keep it accessible and stop at its repeated edge.
  items.filter(i=>!reached.has(i[idKey])).forEach(i=>{if(!reached.has(i[idKey]))forest.appendChild(branch(i[idKey],[]));});
  return forest;
}
'''
