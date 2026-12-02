"""Offline review usability; the existing review manifest remains authoritative."""
from . import ui_tokens

CSS=r'''

:root{--brand:#246a68;--chip:#edf5f3}header{gap:8px}header .stats{flex-basis:100%}.layout{height:calc(100vh - 115px);grid-template-columns:180px 260px minmax(0,1fr)}
main{min-width:0}button{color:var(--text)}input,select,textarea{max-width:100%}aside input,aside select{width:100%;margin:6px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}
details{border:1px solid var(--line);border-radius:8px;padding:10px;margin:12px 0}summary{cursor:pointer;color:var(--muted)}.reviewbox{border-left:3px solid var(--brand)}
button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:2px solid var(--brand);outline-offset:2px}
.export-state{font-size:12px;border:1px solid var(--line);border-radius:999px;padding:3px 10px;color:var(--muted);white-space:nowrap}
.export-state.warn{color:#92400e;border-color:#f59e0b;background:#fef3c7}
.export-state.ok{color:#065f46;border-color:#10b981;background:#ecfdf5}
.export-state.bad{color:#991b1b;border-color:#ef4444;background:#fee2e2}
.purpose-notice{position:sticky;top:0;z-index:11;padding:10px 18px;font-size:13px;line-height:1.65;color:#92400e;background:#fef3c7;border-bottom:1px solid #f59e0b}
.purpose-notice strong{font-weight:700}
.export-result{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:9px 18px;font-size:12px;color:#065f46;background:#ecfdf5;border-bottom:1px solid #10b981}
.export-result code{font-size:12px;word-break:break-all}
.export-result button{margin-left:auto}
body.notice-on .layout{height:calc(100vh - 56px - 44px)}
body.result-on .layout{height:calc(100vh - 56px - 40px)}
.meta{display:flex;flex-wrap:wrap;gap:4px;align-items:center;margin-top:6px}
.fill-dot{width:8px;height:8px;border-radius:50%;border:1.5px solid #cbd5e1;display:inline-block;margin-left:2px}
.fill-dot.on.approve{background:#10b981;border-color:#10b981}
.fill-dot.on.needsChange{background:#f59e0b;border-color:#f59e0b}
.fill-dot.on.reject{background:#ef4444;border-color:#ef4444}
.purpose-notice[hidden],.export-result[hidden]{display:none!important}
.segmented{display:inline-flex;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--bg)}
.segmented .seg{display:inline-flex;align-items:center;gap:6px;border:0;border-right:1px solid var(--line);background:transparent;color:var(--text);padding:9px 18px;font-size:14px;cursor:pointer;transition:background .12s ease,color .12s ease}
.segmented .seg:last-child{border-right:0}
.segmented .seg:hover{background:color-mix(in srgb,var(--brand) 8%,transparent)}
.segmented .seg-icon{font-size:13px;opacity:.7}
.segmented .seg.on{font-weight:650}
.segmented .seg.ok.on{background:#ecfdf5;color:#047857}
.segmented .seg.warn.on{background:#fffbeb;color:#b45309}
.segmented .seg.bad.on{background:#fef2f2;color:#b91c1c}
.segmented .seg.ok.on .seg-icon,.segmented .seg.warn.on .seg-icon,.segmented .seg.bad.on .seg-icon{opacity:1}
.requirement-hint{background:#fffbeb;border-left:3px solid #f59e0b;padding:8px 10px;border-radius:0 6px 6px 0}
.field-row{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:10px 0 2px}
.field-row .field-label{display:block;margin:0;white-space:nowrap;flex:0 0 auto;font-size:13px;color:var(--muted)}
.field-row select{flex:1 1 220px;min-width:0;max-width:340px}
.actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:12px}
.actions .action-hint{margin-right:auto;font-size:12px}
.actions .action-hint.ok{color:#047857}
.actions .action-hint.muted{color:var(--muted)}
.actions button.ghost{background:transparent;border-color:var(--line);color:var(--muted)}
.actions button.ghost:hover{border-color:var(--brand);color:var(--text)}
@media(max-width:560px){.field-row select{flex:1 1 100%;max-width:none}.actions .action-hint{flex:1 1 100%;order:2;margin-right:0}}
@media(max-width:900px){.layout{grid-template-columns:210px minmax(0,1fr);height:auto}aside{grid-column:1/-1;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:10px;flex-wrap:wrap}aside>div{max-width:280px}aside input,aside select{width:auto}.list{max-height:70vh}main{padding:12px}.stats{font-size:11px}}
@media(max-width:560px){.layout{display:block}.list{max-height:28vh}.reviewbox{padding:10px}.checks{display:grid;gap:6px}.stats{display:none}header h1{font-size:14px}header{position:static}main{overflow:visible}.layout{height:auto}}
@media(prefers-color-scheme:dark){:root{--brand:#7ac8bf;--chip:#1d3332}button.primary{color:#102321}.export-state.warn{background:#4a2c06;color:#fcd34d;border-color:#b45309}.export-state.ok{background:#052e22;color:#6ee7b7;border-color:#047857}
.purpose-notice{background:#4a2c06;color:#fcd34d;border-color:#b45309}.export-result{background:#052e22;color:#6ee7b7;border-color:#047857}
.segmented{border-color:var(--line)}.segmented .seg.ok.on{background:#052e22;color:#6ee7b7}.segmented .seg.warn.on{background:#451a03;color:#fcd34d}.segmented .seg.bad.on{background:#450a0a;color:#fca5a5}
.requirement-hint{background:#451a03;border-left-color:#b45309}}

''' + ui_tokens.BADGE_CSS
JS=r'''
function humanLabel(value){return ({rule:'规则',interface:'接口',flow:'流程',concept:'概念',pitfall:'问题经验',decision:'决策',module:'模块',requirement:'需求',draft:'草稿',active:'正式',stale:'待复核',open:'进行中',closed:'已完成'})[value]||value;}

function reviewAlert(message){const region=document.getElementById('review-notice');region.textContent=message;toast(message);}

function itemFingerprint(it){return JSON.stringify([it.baseRevision,it.baseContentHash,it.sourceHash,it.memberHashes,it.deliveryHash,it.sourceState]);}
function reviewDraft(){return {kind:'review-draft',schemaVersion:'1.0.0',sessionId:DATA.meta.sessionId,reviewer:document.getElementById('reviewer').value,items:DATA.items.map(it=>({cardId:it.cardId,fingerprint:itemFingerprint(it),...state.form[it.cardId]}))};}
function restoreReviewDraft(data){
  if(data.kind!=='review-draft'||data.schemaVersion!=='1.0.0'||!Array.isArray(data.items))throw Error('请选择“保存填写”导出的评审文件');
  let restored=0,stale=0;
  for(const row of data.items){const it=DATA.items.find(x=>x.cardId===row.cardId);if(!it||row.fingerprint!==itemFingerprint(it)){if(row.action)stale++;continue;}
    if(row.action!==null&&!['approve','needsChange','reject'].includes(row.action))throw Error('不支持的评审结论');
    state.form[row.cardId]={action:row.action,disposition:['retain','delete'].includes(row.disposition)?row.disposition:null,checks:Object.fromEntries(checksFor(it).map(k=>[k,row.checks?.[k]===true])),comment:typeof row.comment==='string'?row.comment:''};restored++;
  }
  document.getElementById('reviewer').value=typeof data.reviewer==='string'?data.reviewer:'';
  markChanged();if(state.sel)renderDetail();toast('已恢复 '+restored+' 项填写'+(stale?'；'+stale+' 项来源已变化，请重新评审':''));
  return restored;
}
function sendDraft(){if(window.parent&&window.parent!==window)window.parent.postMessage({kind:'kb-review-draft',draft:reviewDraft()},'*');}

/* ---- 导出状态、防丢草稿与目录直写 ---- */
/* 草稿按“卡片集合”而不是会话号存储：重新生成评审页后仍能恢复未导出的填写 */
const AUTOSAVE_KEY=('kb-review-autosave:'+(DATA.meta.scope||'')+':'+DATA.items.map(it=>it.cardId).join(',')).slice(0,900);
Object.assign(state,{dirty:false,changeVersion:0,exportedAt:'',exportedName:'',exportedDir:'',fsaUnsupported:!('showDirectoryPicker' in window),autosaveTimer:null});

function filledItems(){return Object.values(state.form).filter(f=>f&&f.action);}
function setExportState(kind,text){const node=document.getElementById('export-state');if(!node)return;node.className='export-state'+(kind?' '+kind:'');node.textContent=text;}

function updateExportState(){
  const filled=filledItems().length;
  if(state.dirty){
    setExportState('warn','有未导出的修改'+(filled?' · 已填写 '+filled+' 项':''));
  }else if(state.exportedAt){
    setExportState('ok','已导出 '+state.exportedAt+(state.exportedName?' · '+state.exportedName:'')+'（再次导出会覆盖）');
  }else if(filled){
    setExportState('warn','已填写 '+filled+' 项 · 未导出（关闭页面会丢失）');
  }else{
    setExportState('','尚未填写结论');
  }
  if(state.exportedDir){document.getElementById('export-state').title='写入目录：'+state.exportedDir;}
  else if(DATA.meta.exportHint){document.getElementById('export-state').title='建议导出目录：'+DATA.meta.exportHint;}
}

function autosavePayload(){
  return {kind:'review-autosave',schemaVersion:'1.0.0',sessionId:DATA.meta.sessionId,
    savedAt:new Date().toISOString(),reviewer:document.getElementById('reviewer').value,
    items:DATA.items.map(it=>({cardId:it.cardId,fingerprint:itemFingerprint(it),...state.form[it.cardId]}))};
}
function writeAutosave(){try{localStorage.setItem(AUTOSAVE_KEY,JSON.stringify(autosavePayload()));}catch(e){}}
function queueAutosave(){
  state.changeVersion++;state.dirty=true;updateExportState();
  clearTimeout(state.autosaveTimer);
  state.autosaveTimer=setTimeout(writeAutosave,400);
}
function readAutosave(){
  try{
    const exact=localStorage.getItem(AUTOSAVE_KEY);
    if(exact)return JSON.parse(exact);
  }catch(e){}
  /* 兼容旧版本（按会话号存）与重新生成评审页后的草稿：取任意一份卡片集合能对上的 */
  try{
    for(let index=0;index<(localStorage.length||0);index++){
      const key=localStorage.key(index);
      if(!key||key.indexOf('kb-review-autosave:')!==0)continue;
      try{const data=JSON.parse(localStorage.getItem(key));if(data&&Array.isArray(data.items))return data;}catch(e){}
    }
  }catch(e){}
  return null;
}

function restoreAutosave(){
  const data=readAutosave();
  if(!data||!Array.isArray(data.items))return;
  let restored=0,stale=0;
  for(const row of data.items){
    const it=DATA.items.find(x=>x.cardId===row.cardId);
    if(!it||row.fingerprint!==itemFingerprint(it)){if(row.action)stale++;continue;}
    if(row.action!==null&&!['approve','needsChange','reject'].includes(row.action))continue;
    state.form[row.cardId]={action:row.action,disposition:['retain','delete'].includes(row.disposition)?row.disposition:null,
      checks:Object.fromEntries(checksFor(it).map(k=>[k,row.checks?.[k]===true])),comment:typeof row.comment==='string'?row.comment:''};
    restored++;
  }
  if(typeof data.reviewer==='string'&&data.reviewer)document.getElementById('reviewer').value=data.reviewer;
  if(restored){
    state.dirty=true;
    if(state.sel)renderDetail();
    toast('已恢复自动草稿 '+restored+' 项'+(stale?'；'+stale+' 项来源已变化，请重新确认':''));
  }else if(stale){
    toast(stale+' 项来源已变化，自动草稿未恢复');
  }
}

function markChanged(){renderStats();renderList();sendDraft();if(typeof queueAutosave==='function')queueAutosave();}

if(window&&window.addEventListener){
  window.addEventListener('beforeunload',function(event){
    if(!state.dirty)return;
    event.preventDefault();event.returnValue='';return '';
  });
}

/* 目录句柄缓存：IndexedDB 可用则持久化，不可用则当前页面内复用 */
let memoryDirHandle=null;
function idbOpen(){return new Promise(function(resolve,reject){
  const request=indexedDB.open('kb-review-dir',1);
  request.onupgradeneeded=function(){request.result.createObjectStore('handles');};
  request.onsuccess=function(){resolve(request.result);};
  request.onerror=function(){reject(request.error);};
});}
async function idbGet(key){
  if(typeof indexedDB==='undefined')return memoryDirHandle;
  const db=await idbOpen();
  return new Promise(function(resolve,reject){
    const req=db.transaction('handles','readonly').objectStore('handles').get(key);
    req.onsuccess=function(){resolve(req.result);};req.onerror=function(){reject(req.error);};
  });
}
async function idbSet(key,value){
  if(typeof indexedDB==='undefined'){memoryDirHandle=value;return;}
  const db=await idbOpen();
  return new Promise(function(resolve,reject){
    const req=db.transaction('handles','readwrite').objectStore('handles').put(value,key);
    req.onsuccess=function(){resolve();};req.onerror=function(){reject(req.error);};
  });
}
async function ensureDirectory(){
  let handle=null;
  try{handle=await idbGet('dir');}catch(e){handle=null;}
  if(handle&&handle.queryPermission){
    let state_name=await handle.queryPermission({mode:'readwrite'});
    if(state_name!=='granted'&&handle.requestPermission){state_name=await handle.requestPermission({mode:'readwrite'});}
    if(state_name!=='granted')handle=null;
  }
  if(!handle){
    handle=await window.showDirectoryPicker({id:'kb-review-exports',mode:'readwrite'});
    try{await idbSet('dir',handle);}catch(e){}
  }
  return handle;
}

/* 结论选择：点击已选中的选项可取消，回到未填写 */
function setAction(form,value){
  if(form.action===value){form.action=null;form.disposition=null;}
  else{form.action=value;if(value==='approve')form.disposition=null;}
  return form.action;
}

/* 剪贴板：file:// 下 navigator.clipboard 常不可用，回退到 execCommand */
async function copyText(text){
  try{if(navigator&&navigator.clipboard&&navigator.clipboard.writeText){await navigator.clipboard.writeText(text);return true;}}catch(e){}
  try{
    if(!document.body)return false;
    const area=document.createElement('textarea');area.value=text;area.setAttribute('readonly','');
    area.style.position='fixed';area.style.top='-1000px';area.style.opacity='0';
    document.body.appendChild(area);area.select();if(area.setSelectionRange)area.setSelectionRange(0,text.length);
    const ok=document.execCommand('copy');document.body.removeChild(area);return !!ok;
  }catch(e){return false;}
}
function showExportResult(path,copied){
  const node=document.getElementById('export-result');
  if(!node)return;
  try{node.innerHTML='';}catch(e){}
  node.hidden=false;
  if(document.body&&document.body.classList)document.body.classList.add('result-on');
  node.appendChild(el('span',{},copied?'已写入知识库目录，提示语已复制：':'已写入，但提示语未能自动复制：'));
  node.appendChild(el('code',{},path));
  node.appendChild(el('button',{type:'button',onclick:async()=>{const ok=await copyText(path);toast(ok?'已复制提示语':'复制失败，请手动选中路径');}},'复制提示语'));
}
function showPurposeNotice(){
  const node=document.getElementById('purpose-notice');
  if(!node)return;
  const meta=DATA.meta||{};
  const hasRequirement=(DATA.items||[]).some(it=>it.type==='requirement');
  let text='';
  if(meta.purpose==='requirements'){text='本页只包含需求卡：点“通过”= 完成评审，需求会转为正式并关闭（workStatus=closed）。请在该需求开发与验收完成后再评审。';}
  else if(hasRequirement){text='本页包含需求卡：需求卡点“通过”会关闭该需求。建议用 review build --scope draft --purpose requirements 单独评审需求卡。';}
  if(!text){node.hidden=true;if(document.body&&document.body.classList)document.body.classList.remove('notice-on');return;}
  node.textContent=text;node.hidden=false;
  if(document.body&&document.body.classList)document.body.classList.add('notice-on');
}

function reviewExportObject(){  const erp=document.getElementById('reviewer').value.trim();
  if(!erp){reviewAlert('请先填写评审人');return null;}
  const obj=collect();
  if(!obj.items.length){reviewAlert('请先明确填写至少一张卡的评审结论');return null;}
  const invalid=obj.items.some(i=>i.action==='approve'
    ? !checksFor(DATA.items.find(it=>it.cardId===i.cardId)).every(k=>i.checks[k])
    : !String(i.comment||'').trim()||!['retain','delete'].includes(i.disposition));
  if(invalid){reviewAlert('请补齐检查项、修改意见，以及保留/删除选项');return null;}
  return obj;
}

async function submitExport(){
  const obj=reviewExportObject();
  if(!obj)return;
  const serialized=JSON.stringify(obj,null,1),exportVersion=state.changeVersion;
  if(!('showDirectoryPicker' in window)){
    state.fsaUnsupported=true;updateExportState();
    reviewAlert('当前浏览器不支持直接写入目录（Safari/Firefox），已改为下载；用 Chrome/Edge 打开可一键写入知识库');
    download();return;
  }
  let dir=null;
  try{dir=await ensureDirectory();}
  catch(e){
    if(e&&e.name==='AbortError'){reviewAlert('已取消导出，未写入文件');return;}
    state.fsaUnsupported=true;updateExportState();
    reviewAlert('目录授权失败，已改为下载：'+((e&&e.message)||e));
    download();return;
  }
  const name='review-'+DATA.meta.sessionId+'.json';
  try{
    const fileHandle=await dir.getFileHandle(name,{create:true});
    const writable=await fileHandle.createWritable();
    await writable.write(serialized);
    await writable.close();
    state.dirty=state.changeVersion!==exportVersion;state.exportedName=name;state.exportedDir=(dir.name||'');
    state.exportedAt=new Date().toLocaleTimeString();
    const hint='请应用评审结果：'+((DATA.meta.exportHint&&dir.name&&DATA.meta.exportHint.split('/').pop()===dir.name)?DATA.meta.exportHint+'/':(dir.name?dir.name+'/':''))+name;
    const copied=await copyText(hint);
    showExportResult(hint,copied);
    toast(copied?'已写入 '+name+'，提示语已复制':'已写入 '+name+'（提示语未自动复制，可点上方“复制提示语”）');
    updateExportState();writeAutosave();
  }catch(e){
    reviewAlert('写入失败：'+((e&&e.message)||e)+'，已改为下载');download();
  }
}

function saveReviewDraft(){const url=URL.createObjectURL(new Blob([JSON.stringify(reviewDraft(),null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='review-draft.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
document.getElementById('reviewer').addEventListener('input',()=>{sendDraft();queueAutosave();});
document.getElementById('save-draft').addEventListener('click',saveReviewDraft);
document.getElementById('load-draft').addEventListener('click',()=>{const input=el('input',{type:'file',accept:'.json,application/json'});input.addEventListener('change',async()=>{try{if(input.files[0])restoreReviewDraft(JSON.parse(await input.files[0].text()));}catch(e){alert('无法恢复填写：'+e.message);}});input.click();});
'''
