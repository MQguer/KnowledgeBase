"""A serverless workbench around existing cards, review sessions and human answers."""
from . import review, ui_tokens


def review_sessions(root,cards,project=None,legacy_patches=False,include_restricted=False):
    sessions=[]
    specs=[('draft','知识草稿','draft','knowledge'),('revisions','修订评审','revisions',None),
           ('stale','知识复核','all','knowledge-review'),('requirements','需求完成','all','requirements')]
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
                   and (purpose!='requirements' or c.type=='requirement' and c.fm.get('workStatus')!='closed' and c.status in ('draft','active','stale')) for c in available):continue
        _,directory,data=review.build(root,scope,project=project,legacy_patches=legacy_patches,include_restricted=include_restricted,purpose=purpose)
        visible={c.id for c in cards if include_restricted or c.fm.get('acl')!='restricted'}
        data['lintAll']=[x for x in data['lintAll'] if x['card'] in visible]
        sessions.append({'key':key,'title':title,'directory':directory,'data':data})
    return sessions


CSS=r'''

:root{--brand:#246a68;--chip:#edf5f3;--radius:12px}
body{font-size:14px}header{padding:14px 22px;gap:12px;box-shadow:0 1px 6px #00000005}
header h1{font-size:18px;letter-spacing:.02em}header .stats{margin-left:auto}
nav{width:100%;display:flex;gap:7px;align-items:center;flex-wrap:wrap}
nav button{border-radius:8px;border:1px solid transparent;padding:8px 14px;color:var(--muted)}
nav button[aria-current=page]{background:var(--chip);color:var(--brand);border-color:var(--brand);font-weight:600}
#q{width:100%;max-width:540px;margin:0} .layout{height:calc(100vh - 154px);grid-template-columns:220px 310px minmax(0,1fr)}
main{padding:24px;min-width:0}aside{padding:16px}.card{padding:14px;transition:background .15s}.card:hover{background:var(--chip)}
.card .t{line-height:1.55}.group-title{padding:10px 14px;font-size:12px;background:var(--bg)}
button,input,select,textarea{font:inherit}button{color:var(--text)}button:hover{border-color:var(--brand)}
button.primary{background:var(--brand);color:white;border-color:var(--brand)}
button:disabled{opacity:.5;cursor:default}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:2px solid var(--brand);outline-offset:3px}
.scene-intro{margin-bottom:20px}.scene-intro p{color:var(--muted);max-width:75ch}.toolbar{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0;align-items:center}
.callout{background:var(--chip);border-left:3px solid var(--brand);padding:12px 16px;margin:14px 0;border-radius:0 8px 8px 0}
.empty{padding:28px;color:var(--muted)}.muted{color:var(--muted)}.stack{display:grid;gap:12px}.field{display:grid;gap:7px;margin:14px 0}
.field textarea{width:100%;min-height:120px;resize:vertical}.field input{width:100%}section{margin:20px 0}section h3{font-size:15px;margin:0 0 10px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%;font-size:12px}details{border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin:12px 0}
summary{cursor:pointer;color:var(--muted)}.entry{border-bottom:1px solid var(--line);padding:12px 0}.entry:last-child{border:0}
#review-frame{width:100%;height:calc(100vh - 285px);min-height:540px;border:1px solid var(--line);border-radius:12px;background:var(--panel)}
#notice{color:var(--brand);min-height:24px} .status-strip{display:flex;gap:10px;flex-wrap:wrap;margin:8px 0;font-size:12px;color:var(--muted)}
@media(max-width:1000px){.layout{grid-template-columns:190px minmax(0,1fr);height:auto;min-height:calc(100vh - 154px)}.layout>.list{grid-column:2;max-height:35vh}.layout>main{grid-column:2}aside{grid-row:span 2}main{padding:16px}#review-frame{height:75vh}}
@media(max-width:650px){header{padding:12px}.layout{display:block!important}aside{border-bottom:1px solid var(--line);max-height:none}header .stats{display:none}.layout>.list{max-height:32vh}nav{gap:4px}nav button{padding:7px 9px}#review-frame{min-height:650px}main{padding:16px}}
@media(prefers-color-scheme:dark){:root{--brand:#7ac8bf;--chip:#1d3332}button.primary{color:#102321}}

''' + ui_tokens.BADGE_CSS

JS=r'''
function append(parent,...nodes){for(const node of nodes)if(node!=null)parent.appendChild(node);}
const labels={rule:'规则',interface:'接口',flow:'流程',concept:'概念',pitfall:'问题经验',decision:'决策',module:'模块',requirement:'需求',todo:'待办',draft:'草稿',active:'正式',stale:'待复核',deprecated:'已废弃',archived:'已归档',open:'待处理',closed:'已完成',resolved:'已解决',cancelled:'已取消',high:'高',medium:'中',low:'低'};
const label=x=>labels[x]||x;
const plainBadge=badge;badge=(text,cls)=>plainBadge(label(text),cls);
const plainChip=chip;chip=(text,on,n,click)=>plainChip(label(text),on,n,click);
const browseList=renderList,browseFilters=renderFilters,browseDetail=renderDetail,oldSelect=select,oldMaintenance=renderMaintenance;
Object.assign(state,{scene:'browse',queries:{},todoFilter:'open',todoForm:{},actor:'',reviewKey:null,reviewDrafts:{}});
for(const c of DATA.cards.filter(c=>c.type==='todo'))state.todoForm[c.id]={action:null,answer:''};
function layout(wide){document.getElementById('layout').style.gridTemplateColumns=wide?'220px minmax(0,1fr)':'';document.getElementById('list').style.display=wide?'none':'';}
function announce(text){document.getElementById('notice').textContent=text;}
function intro(title,text){return el('div',{class:'scene-intro'},el('h2',{},title),el('p',{},text));}
function setScene(scene,render=true){
  if(state.scene==='todos')state.actor=document.getElementById('todo-actor').value||state.actor;
  state.queries[state.scene]=state.q;state.scene=scene;state.q=state.queries[scene]||'';document.getElementById('q').value=state.q;
  for(const name of ['browse','review','todos','documents','maintenance'])document.getElementById('nav-'+name).setAttribute('aria-current',scene===name?'page':'false');
  layout(!['browse','todos'].includes(scene));document.getElementById('q').style.display=['review','maintenance'].includes(scene)?'none':'';document.getElementById('q').setAttribute('placeholder',scene==='todos'?'搜索待办问题':scene==='documents'?'搜索需求文档':'搜索知识标题、摘要或正文');announce('');
  if(!render)return;
  location.hash='#/'+scene;
  if(scene==='review')openReviews(state.reviewKey);
  else if(scene==='todos')renderTodos();
  else if(scene==='documents')renderDocuments();
  else if(scene==='maintenance')renderMaintenance();
  else{browseFilters();renderList();const c=DATA.cards.find(x=>x.id===state.sel&&x.type!=='todo');if(c)renderDetail();else document.getElementById('detail').innerHTML='<div class="empty">选择一张卡片阅读正文、关联知识与来源。需要处理问题时切换“待办处理”。</div>';}
}
const browseMatch=match;
match=function(c){return (state.scene!=='browse'||c.type!=='todo')&&(!c.deletedAt||state.statuses.has('archived'))&&browseMatch(c);};
renderList=function(){if(state.scene==='todos')renderTodoList();else if(state.scene==='documents')renderDocumentsList();else if(state.scene==='browse')browseList();};
renderDetail=function(){const c=DATA.cards.find(x=>x.id===state.sel);if(c?.type==='todo')renderTodoDetail(c);else{browseDetail();if(c&&(DATA.reviewSessions||[]).some(s=>s.data.items.some(i=>i.cardId===c.id)))document.getElementById('detail').prepend(el('div',{class:'toolbar'},el('button',{onclick:()=>reviewCard(c.id)},c.type==='requirement'?'进入需求完成评审':'评审此卡')));}};
select=function(id){const c=DATA.cards.find(x=>x.id===id);if(!c)return;const scene=c.type==='todo'?'todos':'browse';if(state.scene!==scene)setScene(scene,false);if(scene==='todos')renderTodoTools();else browseFilters();oldSelect(id);};
function downloadObject(data,name){const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function importObject(accept){const input=el('input',{type:'file',accept:'.json,application/json'});input.addEventListener('change',async()=>{try{const file=input.files[0];if(file)accept(JSON.parse(await file.text()));}catch(e){alert('无法读取填写文件：'+e.message);}});input.click();}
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
  state.actor=typeof data.actor==='string'?data.actor:'';renderTodoTools();renderTodoList();if(state.sel)renderDetail();announce('已恢复 '+restored+' 条填写'+(stale?'；'+stale+' 条来源已变化，请重新填写':'')+'。');
}
function renderTodoTools(){
  const f=document.getElementById('filters');f.innerHTML='';
  const actor=el('input',{id:'todo-actor',placeholder:'填写你的姓名或账号',value:state.actor});actor.value=state.actor;actor.addEventListener('input',()=>state.actor=actor.value);
  const status=el('select',{'aria-label':'待办状态'});for(const [v,t] of [['open','待处理'],['resolved','已解决'],['cancelled','已取消'],['all','全部待办']])status.appendChild(el('option',{value:v},t));status.value=state.todoFilter;status.addEventListener('change',()=>{state.todoFilter=status.value;renderTodoList();});
  append(f,el('h3',{},'待办处理'),el('label',{class:'field'},'处理人',actor),el('label',{class:'field'},'处理状态',status),el('p',{class:'hint'},'在页面填写用户确认的答复，再导出交给 Agent 保存。仅查看不会改变待办。'));
  f.appendChild(el('div',{class:'stack'},el('button',{class:'primary',onclick:()=>{const data=collectTodos();if(!data.actor||!data.items.length||data.items.some(i=>!i.answer))return alert('请填写处理人，明确选择结论并补充答复或取消原因。');downloadObject(data,'todo-decisions.json');announce('已导出。将文件交给 Agent，要求应用待办处理结果；刷新页面后可查看保存状态。');}},'导出处理结果'),el('button',{onclick:()=>downloadObject(todoDraft(),'todo-draft.json')},'保存填写'),el('button',{onclick:()=>importObject(restoreTodoDraft)},'继续填写')));
}
function renderTodoList(){
  const list=document.getElementById('list');list.innerHTML='';const todos=DATA.cards.filter(c=>c.type==='todo'&&(state.todoFilter==='all'||c.todoStatus===state.todoFilter)&&(!state.q||(c.question+' '+c.title+' '+c.summary).toLowerCase().includes(state.q.toLowerCase())));
  list.appendChild(el('div',{class:'group-title'},'待办 '+todos.length+' 项'));
  for(const c of todos)list.appendChild(el('button',{class:'card'+(state.sel===c.id?' sel':''),style:'display:block;width:100%;text-align:left',onclick:()=>select(c.id)},el('div',{class:'t'},c.question||c.title),el('div',{},badge(c.todoStatus),state.todoForm[c.id]?.action?badge('已填写，待导出'):null),el('div',{class:'hint'},c.prdRef?.document||'')));
  if(!todos.length)list.appendChild(el('div',{class:'empty'},state.todoFilter==='open'?'当前没有待处理事项。可切换状态查看处理记录。':'没有匹配的待办。'));
}
function renderTodos(){renderTodoTools();renderTodoList();const c=DATA.cards.find(c=>c.id===state.sel&&c.type==='todo');if(c)renderTodoDetail(c);else{const d=document.getElementById('detail');d.innerHTML='';append(d,intro('待办处理','逐项阅读问题及来源，记录用户确认的答复。解决待办表示问题已澄清，不等于知识评审通过。'),el('p',{},'从左侧选择一项。可以保存填写文件，稍后继续；导出处理结果后交给 Agent 应用。'));}}
function renderTodoDetail(c){
  const d=document.getElementById('detail');d.innerHTML='';const form=state.todoForm[c.id];
  append(d,intro(c.question||c.title,'待办状态：'+label(c.todoStatus)+' · 来源需求：'+(c.prdRef?.document||'—')),section('待澄清问题',el('div',{html:c.bodyHtml})));
  const context=c.todoContext||[];
  if(context.length)d.appendChild(section('关联原文与影响范围',el('div',{},...context.map(s=>el('details',{},el('summary',{},s.title),el('pre',{},s.text))))));
  if(c.prdRef)d.appendChild(el('button',{onclick:()=>renderDocuments(c.prdRef.document)},'查看完整需求文档'));
  if(c.answerHistory?.length)d.appendChild(section('历史处理记录',el('ul',{},...c.answerHistory.map(a=>el('li',{},a.by+' · '+label(a.status)+' · '+a.answer)))));
  if(c.todoStatus!=='open'){d.appendChild(el('div',{class:'callout'},'此项已处理。页面为快照；若来源更新或需重新确认，请让 Agent 更新后重新生成。'));return;}
  if(!c.todoBaseline){d.appendChild(el('p',{},'此待办无法确定来源，请让 Agent 核对后再处理。'));return;}
  const action=el('select',{'aria-label':'待办处理结论'});for(const [value,text] of [['','请选择处理方式'],['resolve','已澄清：记录用户确认的答复'],['cancel','取消此项：记录原因']])action.appendChild(el('option',{value},text));action.value=form.action||'';
  action.addEventListener('change',()=>{form.action=action.value||null;renderTodoList();});
  const answer=el('textarea',{rows:'5',placeholder:'填写用户确认的答复；取消时说明原因。', 'aria-label':'用户确认的答复或取消原因'});answer.value=form.answer;answer.addEventListener('input',()=>{form.answer=answer.value;renderTodoList();});
  d.appendChild(section('记录用户确认',el('div',{},el('label',{class:'field'},'处理方式',action),el('label',{class:'field'},'答复或取消原因',answer),el('div',{class:'toolbar'},el('button',{onclick:()=>{state.todoForm[c.id]={action:null,answer:''};renderTodoList();renderTodoDetail(c);}},'清除本项填写')),el('p',{class:'hint'},'填写保留在当前页面；关闭前可保存填写。只有导出后由 Agent 应用，知识目录中的状态才会改变。'))));
}
function reviewCard(cid){const sessions=DATA.reviewSessions||[];const session=sessions.find(s=>s.key==='revisions'&&s.data.items.some(i=>i.cardId===cid))||sessions.find(s=>s.data.items.some(i=>i.cardId===cid));if(session)openReviews(session.key,cid);}
function openReviews(key,cardId=null){
  setScene('review',false);state.reviewKey=key||state.reviewKey||(DATA.reviewSessions||[])[0]?.key;location.hash='#/review/'+(state.reviewKey||'draft');
  const f=document.getElementById('filters'),d=document.getElementById('detail');f.innerHTML='';d.innerHTML='';f.appendChild(el('h3',{},'评审场景'));
  for(const [k,t] of [['draft','知识草稿'],['revisions','修订评审'],['stale','知识复核'],['requirements','需求完成']]){const s=(DATA.reviewSessions||[]).find(x=>x.key===k);f.appendChild(el('button',{class:'chip'+(state.reviewKey===k?' on':''),style:'display:block;margin:8px 0',onclick:()=>openReviews(k)},t+' · '+(s?.data.items.length||0)));}
  f.appendChild(el('button',{class:'chip',onclick:()=>openReviews('rework')},'保留待重建 · '+(DATA.reworkQueue||[]).filter(x=>x.status==='pending').length));
  if(state.reviewKey==='rework'){renderRework(d);return;}
  const session=(DATA.reviewSessions||[]).find(x=>x.key===state.reviewKey);
  const title={draft:'知识草稿',revisions:'修订评审',stale:'知识复核',requirements:'需求完成'}[state.reviewKey]||'知识评审';
  d.appendChild(intro(title,'阅读资料、填写结论后导出评审结果，交给 Agent 应用。系统检查供参考，不代替人工判断。'));
  if(state.reviewKey==='requirements')d.appendChild(el('div',{class:'callout'},'注意：这里评审的是「需求完成」——点“通过”会把需求置为正式并关闭（workStatus=closed），请在该需求开发与验收完成后再评审；开发中的需求请留在草稿。'));
  if(!session){d.appendChild(el('div',{class:'empty'},'此场景目前没有待评审内容。内容更新后请让 Agent 刷新工作台。'));return;}
  d.appendChild(el('p',{class:'hint'},state.reviewKey==='stale'?'正式或待复核知识按需复审；无需逐张填写。':'评审表单使用本次生成的正式会话。工作台重新生成后，请在新会话中评审。'));
  const frame=el('iframe',{id:'review-frame',title:title+'评审表单',sandbox:'allow-scripts allow-same-origin allow-downloads'});
  frame.srcdoc=DATA.reviewTemplate.replace('__'+'DATA__',()=>JSON.stringify({...session.data,initialDraft:state.reviewDrafts[session.data.meta.sessionId],initialCard:cardId}).replace(/</g,String.fromCharCode(92)+'u003c'));d.appendChild(frame);
}
function renderRework(d){
  d.appendChild(intro('保留卡片的修订与复审','查看用户意见及处理进度。让 Agent 结合实际依据批量复核、修订或重建，再生成新一轮人工评审。'));
  const rows=DATA.reworkQueue||[];
  if(!rows.length)d.appendChild(el('p',{class:'empty'},'没有保留待处理的评审问题。'));
  for(const row of rows)d.appendChild(section(row.title,el('div',{},el('a',{onclick:()=>select(row.cardId)},'查看卡片'),el('p',{},row.status==='pending'?'待按意见重建':'已重建，等待再次审核'),el('ul',{},...row.feedback.map(f=>el('li',{},f.by+' · '+(f.comment||'通过')))),row.response?el('p',{},'处理说明：'+row.response):null)));
  d.appendChild(el('div',{class:'callout'},'可以直接对 Agent 说：“按用户意见批量复核并重建保留的卡片，准备再次审核，保留历史意见。”'));
}
function receiveReviewDraft(event){
  const frame=document.getElementById('review-frame');const data=event.data;
  if(state.scene!=='review'||!frame||event.source!==frame.contentWindow||data?.kind!=='kb-review-draft')return;
  const session=(DATA.reviewSessions||[]).find(x=>x.key===state.reviewKey);
  if(session&&data.draft?.sessionId===session.data.meta.sessionId)state.reviewDrafts[data.draft.sessionId]=data.draft;
}
function renderDocumentsList(){
  const f=document.getElementById('filters');f.innerHTML='';f.appendChild(el('h3',{},'需求文档'));
  const docs=(DATA.documents||[]).filter(x=>!state.q||x.document.toLowerCase().includes(state.q.toLowerCase()));
  for(const doc of docs)f.appendChild(el('button',{class:'card',style:'display:block;width:100%;text-align:left',onclick:()=>renderDocuments(doc.document)},doc.document+' · '+doc.version));
  if(!docs.length)f.appendChild(el('p',{class:'hint'},'没有匹配的文档。'));
}
renderDocuments=function(selected){
  setScene('documents',false);location.hash='#/documents'+(selected?'/'+encodeURIComponent(selected):'');renderDocumentsList();
  const d=document.getElementById('detail');d.innerHTML='';d.appendChild(intro('需求文档工作台','查看清洗稿与历史变更，跟踪澄清、知识对照和开发分工。'));
  const doc=(DATA.documents||[]).find(x=>x.document===selected)||(DATA.documents||[])[0];
  if(!doc){d.appendChild(el('div',{class:'empty'},'尚未导入需求文档。提供 JoySpace 链接、Markdown 或 PDF 后，请 Agent 读取并整理。'));return;}
  d.appendChild(el('h3',{},doc.document+' · '+doc.version));
  const changes=doc.changes||{};d.appendChild(el('div',{class:'status-strip'},'新增 '+(changes.added||[]).length+' 章 · 修改 '+(changes.modified||[]).length+' 章 · 删除 '+(changes.removed||[]).length+' 章'));
  if(doc.corrections?.length)d.appendChild(section('长期修正',el('ul',{},...doc.corrections.map(r=>el('li',{},'“'+r.old+'” → “'+r.new+'” · '+({applied:'本版已应用','already-correct':'原文已正确','not-matched':'本版未找到原文，规则保留',disabled:'已停用'}[r.status]||r.status)+' · '+r.reason)))));
  d.appendChild(section('待用户处理',el('div',{},...(doc.todos||[]).map(t=>el('div',{class:'entry'},el('a',{onclick:()=>select(t.cardId)},t.question),' · '+label(t.status))),!(doc.todos||[]).length?el('p',{class:'hint'},'没有关联待办。'):null)));
  const disposition={reuse:'复用已有知识',create:'补充基础知识',revise:'修订现有知识',planned:'待开发目标','no-evidence':'缺少现状依据',skip:'本次不涉及'};
  d.appendChild(section('现状知识对照 · '+(doc.mappingCurrent?'本版已记录':'本版待核对'),el('div',{},...((doc.mapping||{}).items||[]).map(r=>el('div',{class:'entry'},el('b',{},disposition[r.disposition]||r.disposition),' · '+((doc.sections||[]).find(s=>s.id===r.section)?.title||r.section),el('p',{},r.note||''),...(r.cards||[]).map(cid=>el('a',{onclick:()=>select(cid)},(DATA.cards.find(c=>c.id===cid)?.title||cid)+' ')))))));
  d.appendChild(section('需求分工与来源变化',el('div',{},...(doc.requirements||[]).map(r=>el('div',{class:'entry'},el('a',{onclick:()=>select(r.cardId)},r.title),' · '+(r.assignee||'未分配')+' · '+label(r.workStatus)+(r.changedSections.length?' · 来源变化，需核对':''))))));
  const versions=el('select',{'aria-label':'清洗稿历史版本'}),text=el('pre',{}),diff=el('pre',{});
  for(const v of doc.history)versions.appendChild(el('option',{value:v.version},v.version+' · '+v.createdAt));versions.value=doc.version;
  const update=()=>{const v=doc.history.find(x=>x.version===versions.value);text.textContent=v.cleaned;diff.textContent=v.diff||'无原文变化';};versions.addEventListener('change',update);update();
  append(d,section('清洗稿及历史版本',el('div',{},versions,text)),el('details',{},el('summary',{},'原文差异'),diff));
};
renderMaintenance=function(){setScene('maintenance',false);document.getElementById('filters').innerHTML='';oldMaintenance();};
function workbenchRoute(){
  const parts=location.hash.replace(/^#\//,'').split('/');
  if(parts[0]==='card'&&parts[1]){select(decodeURIComponent(parts.slice(1).join('/')));return;}
  if(parts[0]==='review'){openReviews(parts[1]);return;}
  if(parts[0]==='documents'){renderDocuments(parts[1]?decodeURIComponent(parts[1]):null);return;}
  if(['browse','todos','maintenance'].includes(parts[0]))setScene(parts[0]);
}
function bootWorkbench(){
  renderStats();
  for(const name of ['browse','review','todos','documents','maintenance'])document.getElementById('nav-'+name).addEventListener('click',()=>setScene(name));
  document.getElementById('q').addEventListener('input',e=>{state.q=e.target.value;if(state.scene==='documents')renderDocumentsList();});
  window.addEventListener('message',receiveReviewDraft);
  window.addEventListener('hashchange',()=>{if(location.hash!==state.lastHash){state.lastHash=location.hash;workbenchRoute();}});
  if(location.hash)workbenchRoute();else setScene(DATA.meta.initialScene||'browse');
}
'''
