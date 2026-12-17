"""Shared read-only views of materials, question replay and explicitly exported feedback."""
CSS = r'''
body{color-scheme:light dark}
button{color:inherit;cursor:pointer}
#filters-toggle{color:var(--muted)}
#filters-toggle:hover{color:var(--brand)}
#app-header h1{display:inline-flex;align-items:center;gap:9px;letter-spacing:-.025em}
#app-header h1::before{content:'';width:16px;height:17px;border:2px solid var(--brand);border-radius:4px;box-shadow:-4px 4px 0 -2px var(--panel),-4px 4px var(--brand);margin:-3px 3px 0 4px;background:linear-gradient(var(--brand),var(--brand)) 50% 42%/58% 2px no-repeat,linear-gradient(var(--brand),var(--brand)) 40% 68%/40% 2px no-repeat}
#app-header{padding-block:9px}
#app-header #q{background:var(--bg);border-radius:9px;padding:7px 12px;min-height:36px}
#app-header #q::placeholder,input::placeholder,textarea::placeholder{color:var(--muted);opacity:.9}
.layout.scene-browse{grid-template-rows:minmax(0,1fr)}
.layout.scene-browse.filters-open{grid-template-rows:max-content minmax(0,1fr)}
.scene-browse>main,.scene-documents>main,.scene-maintenance>main{padding:clamp(16px,2vw,30px) clamp(16px,3.2vw,56px)}
.detail{max-width:1030px}
#detail .detail-head{align-items:center}
.detail-head .detail-review-action{color:var(--brand);background:var(--chip);border-color:transparent}
.detail-head .detail-review-action:hover{border-color:var(--brand)}
.detail-head .copy-ref{padding:5px 10px;min-height:34px;border-radius:8px;border:1px solid var(--line);background:var(--panel);font-size:13px;color:var(--muted)}
.detail-head .copy-ref:hover{color:var(--brand);border-color:var(--brand)}
.detail .detail-head{column-gap:9px}
.material-lead{padding:9px 0;border-bottom:1px solid var(--line)}
.material-lead p{margin:4px 0;font-size:14px;overflow-wrap:anywhere}
.detail .sub{margin-bottom:8px;color:var(--muted);font-size:12px}
.detail .card-summary{margin:16px 0 12px;grid-template-columns:50px minmax(0,1fr)}
.detail .card-meta{display:flex;flex-flow:row wrap;gap:4px 20px;padding:10px 0;margin-bottom:20px;border-block:1px solid var(--line)}
.detail .card-meta-item{display:flex;flex-wrap:wrap;gap:3px 8px;align-items:baseline;min-width:0;max-width:100%;padding:0;border:0}
.detail .card-meta dd{font-size:12px;margin:0}
.detail .card-meta:after{display:none}
main .card-field-body{min-width:0}
main details.card-field>summary{padding:8px 13px;font-size:15px;letter-spacing:0;background:color-mix(in srgb,var(--brand) 8%,var(--bg));border-radius:0 7px 7px 0;border-left-width:3px}
main details.card-field>summary:hover{background:color-mix(in srgb,var(--brand) 12%,var(--bg))}
main .card-field-body>p{margin:9px 0}
.dashboard{width:min(100%,1170px);margin:0 auto}
.heading-line,.action-line,.evidence-line,.prompt-row,.demo-links{display:flex;align-items:center;flex-wrap:wrap;gap:8px 12px}
.heading-line{justify-content:space-between;margin:0 0 18px}
.heading-line h2,.scene-documents h2{margin:0;font-size:22px}
.heading-line p,.evidence-line p,.prompt-row p{margin:0}
.action-line{margin:10px 0}
.action-line button,.demo-links button,.prompt-row button,.action-button,.row-link,.resource-link{border-radius:8px;padding:6px 12px;font:inherit;font-size:13px;min-height:32px;border:1px solid var(--line);background:var(--panel);color:var(--brand)}
.action-line button.primary{background:var(--brand);color:var(--panel);border-color:var(--brand)}
.row-link{padding:2px 0;background:transparent;border:0;color:var(--brand);font-size:inherit;min-height:24px;text-align:left;overflow-wrap:anywhere}
.row-link:hover{text-decoration:underline}
.muted,.hint,.evidence-line small,.resource-link small,.overview-stat span,.context-note{color:var(--muted);font-size:12px}
.dashboard h3{margin:3px 0;font-size:15px}
.overview-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));background:var(--panel);border-block:1px solid var(--line);padding:16px 0;margin:16px 0 18px;gap:12px 0}
.overview-stat{padding:0 clamp(12px,2vw,32px);border-right:1px solid var(--line);display:grid;grid-template-rows:auto auto 1fr;gap:1px;min-width:0}
.overview-stat:last-child{border-right:0}
.overview-stat b{font-size:25px;letter-spacing:-.04em;font-variant-numeric:tabular-nums;line-height:1.4}
.overview-stat small{display:flex;flex-wrap:wrap;gap:0 10px;align-content:start;color:var(--muted);font-size:12px}
.overview-stat small span{display:inline-block;max-width:100%;overflow-wrap:anywhere}
.dashboard input[type=search],.reply-form input,.reply-form textarea{min-width:0;width:100%;padding:8px 11px}
.dashboard input[type=search]{max-width:390px;margin:4px 0}
.reply-form{display:grid;gap:10px;padding:4px 0 0}
.reply-form label{display:grid;gap:4px;font-size:13px;color:var(--muted)}
.reply-form textarea{min-height:66px}
.reply-form input,.reply-form textarea{font-size:14px;color:var(--text)}
.reply-form .action-line{margin:0}
.reply-form .choice-select{max-width:330px}
.reply-form .choice-trigger{min-height:34px}
.qa-row,.evidence-row,.insight-row{border-bottom:1px solid var(--line);padding:11px 0}
.qa-row:last-child,.evidence-row:last-child,.insight-row:last-child{border-bottom:0}
.qa-row{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr) auto;align-items:center;gap:8px 20px}
.qa-row:has(details[open]){align-items:start}
.qa-row:has(details[open])>div:first-child{grid-column:1/-1}
.qa-row:has(details[open])>div:nth-child(2){grid-column:1/-2}
.qa-row:has(details[open])>.action-button{grid-row:2;grid-column:-2/-1}
.qa-row .reply-form{max-width:740px;margin-top:10px;border-top:1px solid var(--line);padding-top:12px}
.qa-row .reply-form input,.qa-row .reply-form textarea{background:var(--bg);width:100%}
.qa-row .reply-form label{min-width:0}
.qa-row p,.evidence-row p,.insight-row p{margin:3px 0}
.qa-row>*,.evidence-line>*{min-width:0;overflow-wrap:anywhere}
.qa-row .action-button{justify-self:end}
.qa-row details.card-field,.qa-row details{border:0;margin:2px 0;padding:0}
.card-field-body .qa-row details.card-field{margin:1px 0 0}
.card-field-body .qa-row details.card-field>summary{font-size:12px;color:var(--brand);border-bottom:0;padding:3px 0 3px 17px}
.source-compare{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));gap:10px}
.source-text{padding:10px 15px;min-width:0;background:var(--panel);border:1px solid var(--line);border-radius:9px}
.source-text:last-child{border-left:2px solid var(--brand)}
.source-text pre{font:inherit;font-size:14px;line-height:1.75;white-space:pre-wrap;overflow-wrap:anywhere;margin:4px 0}
.source-text small{font-size:12px;color:var(--muted)}
.source-reading .action-line{margin-top:8px;gap:4px 14px}
.evidence-line{gap:6px 12px}
.evidence-line>strong{font-size:14px}
.evidence-line .row-link{margin-left:auto}
.qa-signal{display:inline-flex;align-items:center;gap:5px;font-size:12px;white-space:normal}
.qa-signal.good{color:var(--ok)}
.qa-signal.bad{color:var(--bad)}
.qa-signal::before{content:'';width:6px;height:6px;display:inline-block;border-radius:50%;background:currentColor}
.qa-signal+.qa-signal{margin-left:9px}
.prompt-row{background:var(--panel);border:1px solid var(--line);border-radius:9px;padding:10px 14px;justify-content:space-between}
.prompt-row p{flex:1 1 24em}
.demo-links{border-block:1px solid var(--line);padding:10px 0;gap:6px 10px}
.demo-links span{flex:1 1 230px;font-size:13px;color:var(--muted)}
.demo-links strong{color:var(--text);margin-right:8px}
.scene-documents>aside{padding:14px 10px}
.scene-documents>aside h3{font-size:12px;color:var(--muted);padding:0 9px;margin:7px 0}
.scene-documents>aside .resource-link{display:grid;width:100%;text-align:left;gap:3px;color:var(--text);padding:10px;border-color:transparent;background:transparent;overflow-wrap:anywhere}
.resource-link strong{font-size:14px}
.scene-documents>aside .resource-link:hover,.scene-documents>aside .resource-link[aria-current=page]{background:var(--chip);color:var(--brand)}
.scene-documents>aside .resource-link+h3{margin-top:24px}
.scene-documents main .choice-select{width:max-content;max-width:100%}
#detail>h3{margin:6px 0 12px}
.scene-todos .scene-intro h2{font-size:20px;line-height:1.55;margin:0}
.scene-todos .scene-intro{margin:0 0 6px}
.scene-todos .todo-detail-meta{margin:0 0 12px}
.scene-todos label.field{font-size:14px}
.scene-review>main:has(>#review-frame){padding:0}
@media(min-width:1280px){#app-header #q{flex:1 1 210px;max-width:360px}#app-header .stats-panel:not([open]){margin-left:auto}#app-header{gap:8px 14px}}
@media(max-width:900px){.qa-row{grid-template-columns:minmax(0,1fr) auto}.qa-row>div:nth-child(2){grid-column:1/-1;grid-row:2}.qa-row .action-button{grid-column:2;grid-row:1}}
@media(max-width:700px){
  #app-header{gap:7px 6px}#app-header h1{font-size:15px}#app-header h1::before{display:none}
  #app-header nav{gap:2px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));width:100%;padding:2px}
  #app-header nav button{font-size:12px;padding:4px 0;white-space:normal;line-height:1.35}
  #app-header .stats-panel summary,#filters-toggle{font-size:12px;padding:4px 6px}
  .layout.scene-documents,.layout.scene-browse,.layout.scene-todos{display:flex;flex-direction:column}
  .layout.scene-browse>* , .layout.scene-documents>* , .layout.scene-todos>*{width:100%;min-width:0}
  .layout.scene-browse>.list,.layout.scene-documents>aside,.layout.scene-todos>.list{max-height:min(30dvh,255px);overflow-y:auto;border-right:0;border-bottom:1px solid var(--line)}
  .scene-todos>aside .todo-actions{display:grid;width:100%;grid-template-columns:1.25fr repeat(3,1fr);gap:4px}
  .scene-todos>aside .todo-actions button{padding:5px 2px;font-size:12px;white-space:normal}
  .scene-todos .todo-actions .todo-export-state,.scene-todos .todo-actions .todo-export-result{grid-column:1/-1}
  .scene-todos .todo-actions .todo-export-state:not(.pending):not(.done){display:none}
  .scene-todos .todo-control.todo-search .todo-control-label{display:none}
  .scene-todos .todo-control.todo-actor,.scene-todos .todo-control.todo-status{flex-basis:120px}
  .scene-todos .scene-intro h2{font-size:18px}
  .layout.scene-review>aside{gap:1px 6px;padding:4px 10px}
  .scene-review>aside .scene-tab{min-height:33px;font-size:12px;padding:6px 4px}
  .layout.scene-review>aside h3{display:none}
  .overview-stats{grid-template-columns:repeat(2,minmax(0,1fr))}
  .overview-stat:nth-child(2){border-right:0}
  .overview-stat b{font-size:22px}
  .dashboard .heading-line{margin:0;gap:0 10px}
  .detail .card-meta{gap:4px 14px}
  .detail .card-summary{grid-template-columns:34px minmax(0,1fr)}
  .detail .detail-head h2{font-size:20px;flex-basis:185px}
  .scene-documents>aside{display:flex;gap:4px;flex-wrap:wrap;align-items:center}
  .scene-documents>aside .resource-link{width:auto;max-width:100%;padding:6px 10px}
  .scene-documents>aside h3,.scene-documents>aside .resource-link+h3{margin:4px 0;width:100%}
}
@media(max-width:380px){#app-header nav{grid-template-columns:repeat(3,minmax(0,1fr))}.qa-row{display:flex;flex-wrap:wrap}.qa-row>*{max-width:100%}}
'''

JS = r'''
function jump(id, title){
  const card=DATA.cards.find(x=>x.id===id);
  return card?el('button',{class:'row-link',type:'button',onclick:()=>select(id)},title||card.title||id):el('span',{class:'hint'},title||id);
}
function promptAction(prompt, title='复制提示词'){
  return el('button',{type:'button',class:'action-button',onclick:event=>copyPrompt(prompt,event.currentTarget)},title);
}
function demoSteps(){
  return el('div',{class:'demo-links'},el('span',{},el('strong',{},'体验库'),'示例数据 · 评审人 demo'),
    el('button',{onclick:()=>showMaterial('handbook')},'查看手册变化'),
    el('button',{onclick:()=>setScene('maintenance')},'对比复测结果'),
    el('button',{onclick:()=>openReviews('revisions')},'体验修订评审'));
}
function matchingSections(doc, query){
  const data=DATA.materialReader?.[doc.name];
  if(!query.trim()||!data||data.history[data.history.length-1]?.error)return [];
  return doc.sections.filter(s=>searchableText(query,[s.path,'','','',data.texts[s.hash]]));
}
function showSourceLeads(query){
  const leads=[];
  for(const doc of DATA.report?.materials||[]){
    for(const part of matchingSections(doc,query)){
      const text=DATA.materialReader[doc.name].texts[part.hash]||'';
      const at=text.toLowerCase().indexOf(query.toLowerCase());
      leads.push({doc,part,text,at});
    }
  }
  if(!leads.length)return null;
  const rows=el('div',{},el('p',{class:'hint'},'以下内容来自普通资料最新版，需核对适用范围，尚未计为正式卡片命中。'));
  for(const {doc,part,text,at} of leads.sort((a,b)=>Number(b.at>=0)-Number(a.at>=0)).slice(0,5)){
    const start=Math.max(0,at-48), stop=start+148;
    rows.appendChild(el('div',{class:'material-lead'},
      el('button',{type:'button',class:'row-link',onclick:()=>showMaterial(doc.name,doc.version,part.id)},part.path+' ↗'),
      el('p',{},(start?'…':'')+text.slice(start,stop).trim().replace(/^#+[^\n]*\n/,'')+(text.length>stop?'…':'')),
      el('span',{class:'hint'},doc.origin+' · '+doc.version+' · 第 '+part.firstLine+'–'+part.lastLine+' 行')));
  }
  return section('原文线索 · 待核对',rows);
}
function copyCardReference(card,button){
  const head=[card.title||card.id,cardValueLabel(card.status),'修订 '+card.revision].join(' · ');
  const items=[...(card.evidence?.items||[]),...(card.refs?.codeRefs||[])].map(
    x=>[x.repo,x.ref||x.path,x.scope].filter(Boolean).join(' · ')).filter(Boolean);
  const ref=[head,card.id,card.summary,...items.map(x=>'依据 · '+x)].filter(Boolean).join('\n');
  return copyPrompt(ref,button);
}
function showStart(){
  const d=document.getElementById('detail');d.innerHTML='';
  const query=state.q.trim(), tip=DATA.cards.length?'没有匹配的知识':'从第一份资料开始';
  const msg=query?'请检查“'+query+'”是否已有其他叫法，核对适用范围和原始资料，给出知识缺口和可供评审的补充草稿。':
    '请使用 knowledge-base，把我提供的文档整理成有来源的知识草稿。先查重，分清已有事实与待确认的问题，再打开工作台。';
  append(d,el('div',{class:'heading-line'},el('h2',{},tip)),el('div',{class:'prompt-row'},el('p',{},msg),promptAction(msg)));
  if(query)append(d,showSourceLeads(query),feedbackPanel(null));
}
function healthRows(rows){
  const text={sourceChanged:'依据已经变化',sourceUnavailable:'来源暂时不可用',sourceUntracked:'尚未建立来源基线',
    sourceUnresolved:'有来源待定位',pendingRevision:'修订稿待评审',stale:'待复核',expired:'已过期',
    materialChanged:'所引章节已有变化',cardChanged:'卡片已更新',reportedError:'收到错误反馈',reviewDue:'到达复核时间'};
  return el('div',{},...rows.map(r=>{
    const material=r.reason==='materialChanged'?r.detail:null;
    return el('div',{class:'insight-row'},el('div',{class:'evidence-line'},el('strong',{},text[r.reason]||r.reason),
      material?el('button',{class:'row-link',onclick:()=>showMaterial(material.name)},material.name+' · '+material.version+' → '+material.latest):null),
      typeof r.detail==='string'?el('p',{class:'hint'},r.detail):null,
      Array.isArray(r.detail)?el('ul',{},...r.detail.map(x=>el('li',{},[x.repo,x.path||x.ref,x.reason].filter(Boolean).join(' · ')))):null,
      el('p',{class:'hint'},r.next||''));}));
}
function evidenceRows(items){
  const names={doc:'文档',code:'代码',test:'测试',run:'运行',query:'查询',review:'评审'};
  return el('div',{},...items.map(x=>{
    const source=(DATA.report?.materials||[]).find(m=>x.ref.startsWith('materials/'+m.name+'/versions/'));
    return el('div',{class:'evidence-row'},el('div',{class:'evidence-line'},
      el('strong',{},names[x.kind]||x.kind),el('span',{},x.ref),el('small',{},({valid:'有效',stale:'待核对'}[x.status]||x.status)+(x.verifiedAt?' · '+x.verifiedAt:'')),
      source?el('button',{type:'button',class:'row-link',onclick:()=>showMaterial(source.name,x.ref.split('/')[3],x.scope?.split(' · ')[0])},'查看原文'):null),
      x.scope?el('p',{class:'hint'},x.scope):null);
  }));
}
function showMaterial(name,version='',anchor=''){
  const doc=DATA.report?.materials?.find(m=>m.name===name);
  if(!doc){renderDocuments();return;}
  const {history,texts}=DATA.materialReader[name];
  const current=history.find(x=>x.version===version)||history[history.length-1];
  const previous=history[history.indexOf(current)-1];
  const selected=current.version;
  state.resource='materials/'+name;setScene('documents',false);
  location.hash='#/materials/'+[name,selected,anchor].filter(Boolean).map(encodeURIComponent).join('/');
  state.lastHash=location.hash;
  renderDocumentsList();
  const d=document.getElementById('detail');d.innerHTML='';d.scrollTop=0;
  const change=current.changes, delta=doc.references.filter(r=>r.changed);
  const message='请对照资料 '+doc.name+' 的 '+selected+' 版，只复核变化章节和受影响卡片，保留原始依据，先提交修订稿。';
  const versions=choicePicker(history.slice().reverse().map(v=>[v.version,v.version+(v.version===doc.version?' · 最新版':'')]),selected,v=>showMaterial(name,v),'资料版本');
  const text=(edition,part)=>el('div',{class:'source-text'},el('small',{},edition.version+' · 第 '+part.firstLine+'–'+part.lastLine+' 行'),
    el('pre',{},edition.error||texts[part.hash]));
  const rows=el('div',{});let focus;
  for(const s of current.sections){
    const old=previous?.sections.find(p=>p.id===s.id);
    const changed=old&&old.hash!==s.hash;
    const content=el('div',{class:'source-reading'},
      el('div',{class:'source-compare'},changed?text(previous,old):null,text(current,s)),
      el('div',{class:'action-line'},...doc.references.filter(r=>r.section===s.id).map(r=>jump(r.cardId)),
        promptAction('请打开资料 '+doc.name+' 的 '+selected+' 版章节 '+s.id+'，核对原文与关联卡片，保留版本和行号。','复制核对提示词')));
    const field=fold(s.path+(changed?'　·　已修改':previous&&!old?'　·　新增':''),content);
    if(s.id===anchor||(!anchor&&(changed||current.sections.length===1)))field.open=true;
    if(s.id===anchor)focus=field;
    rows.appendChild(field);
  }
  for(const s of previous?.sections||[]){
    if(change.removed.includes(s.id))rows.appendChild(fold(s.path+'　·　已移除',text(previous,s)));
  }
  append(d,el('div',{class:'heading-line'},el('div',{},el('h2',{},current.origin),el('p',{class:'hint'},doc.name+' · 共 '+doc.versions+' 版')),
        el('div',{class:'action-line'},versions,promptAction(message,'复制复核提示词'))),
    el('div',{class:'status-strip'},previous?'相较 '+previous.version+'　新增 '+change.added.length+' 节 · 修改 '+change.modified.length+' 节 · 删除 '+change.removed.length+' 节':'初始版本 · '+current.sections.length+' 个章节'),
    current.error?el('p',{class:'qa-signal bad'},current.error):null,
    section('原文与变化',rows),
    section('卡片引用 · 与最新版对照有 '+delta.length+' 处待核对',el('div',{},...doc.references.map(r=>
      el('div',{class:'evidence-row evidence-line'},el('span',{class:'qa-signal '+(r.changed?'bad':'good')},r.changed?'需核对':'无变化'),
        el('button',{type:'button',class:'row-link',onclick:()=>showMaterial(name,r.version,r.section)},
          (history.find(v=>v.version===r.version)?.sections.find(s=>s.id===r.section)?.path||'原章节不可用')+' · '+r.version),jump(r.cardId))),
      doc.references.length?null:el('p',{class:'hint'},'当前没有卡片引用这份资料。'))),
    fold('来源指纹',el('div',{},el('p',{},current.path),el('code',{},current.sha256),el('p',{class:'hint'},'导入于 '+current.importedAt))));
  if(focus&&focus.getBoundingClientRect?.().top>window.innerHeight*.65)focus.scrollIntoView({block:'center'});
}
function updateFeedbackQuery(){
  const field=document.getElementById('feedback-query');
  const current=state.replies?.[state.sel||'miss'];
  if(field&&current&&!current.edited)field.value=current.data.query=state.q;
}
function replyField(key,title,form,multiline=false,changed=null){
  const input=el(multiline?'textarea':'input',{'aria-label':title});
  input.value=form[key]||'';
  if(key==='query')input.id='feedback-query';
  input.addEventListener('input',()=>{form[key]=input.value;changed?.();});
  return el('label',{},title,input);
}
function feedbackPanel(card){
  const key=card?.id||'miss';
  state.replies??={};
  const reply=state.replies[key]??={data:{kind:card?'error':'miss',query:state.q,note:'',answer:'',correction:'',cause:'unknown'}};
  const f=reply.data;
  if(!reply.edited)f.query=state.q;
  const field=(key,title,multiline)=>replyField(key,title,f,multiline,()=>reply.edited=true);
  const cause=choicePicker([['unknown','原因待确认'],['source','原始依据有误'],['missing','知识缺失'],
    ['retrieval','检索没有找到'],['scope','适用条件有误'],['reasoning','推理或回答有误']],f.cause,x=>f.cause=x,'问题原因');
  const kind=card?choicePicker([['error','内容或回答有误'],['useful','帮助解决了问题']],f.kind,x=>f.kind=x,'反馈类型'):null;
  const status=el('span',{class:'hint',role:'status'});
  const data=()=>({kind:'knowledge-feedback',version:1,exportedAt:new Date().toISOString(),feedback:{...f,cardId:card?.id||null,
    citation:card?.citation||null,project:DATA.meta.project||null}});
  const send=async event=>{
    if(!f.note.trim()||(!card&&!f.query.trim())){status.textContent='请填写说明，缺少知识时请保留原问题。';return;}
    const name='feedback-'+Date.now()+'.json';
    downloadObject(data(),name);
    const prompt='请用 knowledge-base 导入我刚导出的反馈文件 '+name+'，核对原问题和实际依据，给出复测与处理建议。';
    const ok=await copyPrompt(prompt,event.currentTarget);
    status.textContent=ok?'已下载并复制提示词，交给 Agent 后生效。':'文件已下载，可直接交给 Agent 导入。';
  };
  return fold(card?'反馈这张卡片':'记录未命中问题',el('div',{class:'reply-form'},
    el('div',{class:'action-line'},kind,cause),field('query','原问题'),field('note','反馈说明',true),
    fold('记录原回答与修正意见',el('div',{class:'reply-form'},field('answer','原回答',true),field('correction','建议的修正',true))),
    el('div',{class:'action-line'},el('button',{type:'button',class:'primary',onclick:send},'下载反馈并复制提示词'),status)));
}
function judgmentPanel(item){
  state.judgments??={};
  const form=state.judgments[item.id]??={answer:'',by:state.judgeName||'',verdict:'',note:''};
  const status=el('span',{class:'hint',role:'status'});
  const update=()=>{status.textContent='尚未导出';state.judgeName=form.by;};
  const choice=choicePicker([['','选择核对结论'],['pass','回答通过'],['fail','回答未通过']],form.verdict,
    x=>{form.verdict=x;update();},'核对结论');
  const send=async event=>{
    if(!form.by.trim()||!form.answer.trim()||!form.verdict){status.textContent='请填写核对人、实际回答并选择结论。';return;}
    const name=item.id+'-'+Date.now()+'.json';
    downloadObject({kind:'knowledge-judgment',version:1,exportedAt:new Date().toISOString(),
      project:DATA.meta.project||null,caseId:item.id,fingerprint:item.live.fingerprint,...form},name);
    const ok=await copyPrompt('请用 knowledge-base 导入答案核对文件 '+name+'，刷新工作台并说明仍需处理的问题。',event.currentTarget);
    status.textContent=ok?'已下载并复制提示词，交给 Agent 后生效。':'文件已下载，可交给 Agent 导入。';
  };
  return el('div',{class:'reply-form'},el('strong',{},'核对正式知识给出的回答'),
    el('p',{class:'hint'},'仅记录本次回答。不会修改卡片或批准修订。'),
    replyField('answer','实际回答',form,true,update),replyField('note','补充说明（可选）',form,false,update),
    el('div',{class:'action-line'},replyField('by','核对人',form,false,update),choice),
    el('div',{class:'action-line'},el('button',{class:'primary',type:'button',onclick:send},'下载核对记录并复制提示词'),status));
}
function renderOverview(d){
  const r=DATA.report||{},f=r.feedback||{},cases=r.cases||{},n=cases.summary||{};
  const box=el('div',{class:'dashboard'});d.appendChild(box);
  const rows=cases.items||[];
  const stat=(title,value,comment)=>el('div',{class:'overview-stat'},el('span',{},title),el('b',{},String(value)),el('small',{},...comment.split(' · ').map(part=>el('span',{},part))));
  append(box,el('div',{class:'heading-line'},el('h2',{},'维护与复测'),el('p',{class:'hint'},'离线快照 · '+DATA.meta.generatedAt.slice(0,16).replace('T',' '))),
    el('div',{class:'overview-stats'},
      stat('待处理反馈',f.open||0,'错误 '+(f.error||0)+' · 未命中 '+(f.miss||0)+' · 有用 '+(f.useful||0)),
      stat('当前检索通过',n.total?n.passed+' / '+n.total:'—','正式与待复核知识'),
      stat('候选预演通过',n.total?n.previewPassed+' / '+n.total:'—','改善 '+(n.improved||0)+' · 退步 '+(n.regressed||0)),
      stat('答案核对通过',n.total?n.answerPassed+' / '+n.total:'—','待核对 '+rows.filter(item=>item.answerStatus==='unchecked').length+' · 未通过 '+(n.answerFailed||0)+' · 待重看 '+(n.answerOutdated||0))));
  const qa=el('div',{class:'qa-items'});
  if(!rows.length){
    const message='请从近期反馈中提取一个真实问题，确认应该命中和应该排除的卡片，建立问题集并比较候选稿。';
    qa.appendChild(el('div',{class:'prompt-row'},el('p',{},'还没有复测问题。先从一次真实提问开始。'),promptAction(message)));
  }
  const testBadge=(name,test)=>el('span',{class:'qa-signal '+(test.passed?'good':'bad')},name+(test.passed?'通过':'未通过'));
  for(const item of [...rows].sort((a,b)=>Number(a.live.passed)-Number(b.live.passed)||a.query.localeCompare(b.query,'zh'))){
    const status={pass:'答案已核对',fail:'答案未通过',unchecked:'答案未核对',outdated:'依据已变，答案待重看'};
    const msg='请复测问题 '+item.id+' “'+item.query+'”，对照正式知识与修订稿，给出引用、实际回答和仍需澄清的条件，等我核对答案。';
    const names=(ids)=>ids.map(id=>DATA.cards.find(c=>c.id===id)?.title||id).join('、')||'无';
    const found=run=>names((run.matches||[]).map(m=>m.cardId));
    const why=el('div',{},
      el('p',{},'当前命中 · '+found(item.live)),el('p',{},'候选预演 · '+found(item.preview)),
      item.expectedAnswer?el('p',{},'参考回答 · '+item.expectedAnswer):null,
      item.lastJudgment?el('p',{},'上次核对 · '+item.lastJudgment.by+' · '+item.lastJudgment.answer):null,
      ...item.expect.map(id=>jump(id)),
      ...item.expect.filter(id=>cases.candidates.includes(id)).map(id=>el('button',{type:'button',class:'action-button',onclick:()=>reviewCard(id)},'评审候选 · '+names([id]))));
    why.appendChild(judgmentPanel(item));
    qa.appendChild(el('div',{class:'qa-row'},
      el('div',{},el('strong',{},item.query),el('p',{class:'hint'},[item.goal,status[item.answerStatus]].filter(Boolean).join(' · ')),fold('查看依据与核对答案',why)),
      el('div',{},testBadge('当前',item.live),testBadge('预演',item.preview)),
      promptAction(msg,'复制复测提示词')));
  }
  if(cases.skipped?.length)qa.appendChild(el('p',{class:'qa-signal bad'},'有 '+cases.skipped.length+' 项因引用变化或版本不可用而跳过。'));
  if(rows.length)qa.appendChild(el('p',{class:'hint'},'预演同时代入可见草稿和修订稿。检索按命中和排除条件判断，回答需另行核对。'));
  append(box,section('问题复测 · '+rows.length,qa),resumeWork());
  const labels={source:'来源问题',missing:'知识缺失',retrieval:'检索问题',reasoning:'回答问题',scope:'适用范围',unknown:'待定位'};
  const pending=(r.unresolvedFeedback||[]).map(x=>el('div',{class:'insight-row'},
    el('div',{class:'evidence-line'},el('strong',{},x.query||x.note),el('small',{},labels[x.cause]||'待定位'),...x.cards.map(id=>jump(id))),
    x.query?el('p',{},x.note):null,
    x.citationChanged?el('p',{class:'hint'},'导入时卡片已有变化，请核对反馈中保留的原引用版本。'):null,x.answer?el('p',{},'原回答 · '+x.answer):null,
    x.correction?el('p',{},'建议 · '+x.correction):null,
    el('div',{class:'evidence-line'},el('small',{},[x.by,x.task,x.id].filter(Boolean).join(' · ')),
      promptAction('请核对反馈 '+x.id+' 的依据和原问题。先查明原因，保留正式版，按需准备修订与复测。','复制处理提示词'))));
  box.appendChild(section('反馈与知识缺口 · '+pending.length,el('div',{},...pending,pending.length?null:el('p',{class:'hint'},'暂无待处理反馈。'))));
  for(const [name,ids] of [['待审修订',r.pendingRevisions||[]],['孤立知识候选',r.orphans||[]]]){
    if(ids.length)box.appendChild(section(name+' · '+ids.length,el('div',{},...ids.map(id=>el('div',{class:'evidence-line'},jump(id))))));
  }
  const usage=(r.knowledgeUse||[]).filter(x=>x.useful||x.errors);
  if(usage.length)box.appendChild(section('实际使用',el('div',{},...usage.map(x=>el('div',{class:'evidence-line'},
    jump(x.cardId),el('small',{},'有用 '+x.useful+' · 错误反馈 '+x.errors))))));
}
'''
