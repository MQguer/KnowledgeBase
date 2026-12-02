"""Offline review usability; the existing review manifest remains authoritative."""
CSS=r'''

:root{--brand:#246a68;--chip:#edf5f3}header{gap:8px}header .stats{flex-basis:100%}.layout{height:calc(100vh - 115px);grid-template-columns:180px 260px minmax(0,1fr)}
main{min-width:0}button{color:var(--text)}input,select,textarea{max-width:100%}aside input,aside select{width:100%;margin:6px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}
details{border:1px solid var(--line);border-radius:8px;padding:10px;margin:12px 0}summary{cursor:pointer;color:var(--muted)}.reviewbox{border-left:3px solid var(--brand)}
button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:2px solid var(--brand);outline-offset:2px}
@media(max-width:900px){.layout{grid-template-columns:210px minmax(0,1fr);height:auto}aside{grid-column:1/-1;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:10px;flex-wrap:wrap}aside>div{max-width:280px}aside input,aside select{width:auto}.list{max-height:70vh}main{padding:12px}.stats{font-size:11px}}
@media(max-width:560px){.layout{display:block}.list{max-height:28vh}.reviewbox{padding:10px}.checks{display:grid;gap:6px}.stats{display:none}header h1{font-size:14px}header{position:static}main{overflow:visible}.layout{height:auto}}
@media(prefers-color-scheme:dark){:root{--brand:#7ac8bf;--chip:#1d3332}button.primary{color:#102321}}

'''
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
}
function sendDraft(){if(window.parent&&window.parent!==window)window.parent.postMessage({kind:'kb-review-draft',draft:reviewDraft()},'*');}
function markChanged(){renderStats();renderList();sendDraft();}
function saveReviewDraft(){const url=URL.createObjectURL(new Blob([JSON.stringify(reviewDraft(),null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='review-draft.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
document.getElementById('reviewer').addEventListener('input',sendDraft);
document.getElementById('save-draft').addEventListener('click',saveReviewDraft);
document.getElementById('load-draft').addEventListener('click',()=>{const input=el('input',{type:'file',accept:'.json,application/json'});input.addEventListener('change',async()=>{try{if(input.files[0])restoreReviewDraft(JSON.parse(await input.files[0].text()));}catch(e){alert('无法恢复填写：'+e.message);}});input.click();});
'''
