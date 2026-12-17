"""Offline review usability; the existing review manifest remains authoritative."""
from . import ui_tokens

CSS=r'''
.review-question{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 18px;border-bottom:1px solid var(--line);padding:9px 0;overflow-wrap:anywhere}
.review-question p{width:100%;margin:0}.review-question span{font-size:12px}
.review-question .regressed{color:var(--bad);font-weight:600}
pre.source-reading{font:inherit;line-height:1.75;margin:8px 0 0;padding:12px 15px;border-radius:7px;background:var(--panel)}
.review-evidence+.muted{font-size:12px;margin:7px 0}


main{min-width:0}button{color:var(--text)}input,select,textarea{max-width:100%}aside input,aside select{width:100%;margin:6px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}
.finding-row{padding:12px 0;border-bottom:1px solid var(--line)}.finding-row:last-child{border-bottom:0}.finding-row p{margin:5px 0}.finding-controls{display:grid;grid-template-columns:minmax(160px,230px) minmax(0,1fr);align-items:start;gap:10px;margin-top:10px}.finding-controls textarea{width:100%;min-height:70px;padding:8px 10px;font-size:13px}.finding-row .hint{font-size:12px;color:var(--muted)}
@media(max-width:700px){.finding-controls{grid-template-columns:minmax(0,1fr)}}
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
@media(prefers-color-scheme:dark){:root{--brand:#7ac8bf;--chip:#1d3332}button.primary{color:#102321}.export-state.warn{background:#4a2c06;color:#fcd34d;border-color:#b45309}.export-state.ok{background:#052e22;color:#6ee7b7;border-color:#047857}
.purpose-notice{background:#4a2c06;color:#fcd34d;border-color:#b45309}.export-result{background:#052e22;color:#6ee7b7;border-color:#047857}
.segmented{border-color:var(--line)}.segmented .seg.ok.on{background:#052e22;color:#6ee7b7}.segmented .seg.warn.on{background:#451a03;color:#fcd34d}.segmented .seg.bad.on{background:#450a0a;color:#fca5a5}
.requirement-hint{background:#451a03;border-left-color:#b45309}}

body.embedded{min-height:0}
body.embedded header{padding:6px 18px;position:static;box-shadow:none}
body.embedded .review-heading h1{display:none}
body.embedded .review-heading .stats{font-size:11px}
body.embedded .layout{height:auto;min-height:0}
body.embedded main{overflow:visible}
body.embedded .list{overflow:visible;max-height:none}
body.embedded aside{overflow:visible;padding:8px 18px}
''' + ui_tokens.SURFACE_CSS + r'''
header{display:flex;align-items:center;gap:6px 16px;flex-wrap:wrap;padding:8px 16px}
.review-heading{display:flex;align-items:center;justify-content:flex-start;gap:6px 12px;flex-wrap:wrap;flex:1 1 auto;margin:0}
.review-heading h1{font-size:17px;margin:0}
.review-heading .export-state{width:auto;max-width:100%;padding:0;border:0;border-radius:0;background:transparent;white-space:normal;overflow-wrap:anywhere;font-size:12px}
.review-heading .export-state::before{content:' ';display:inline-block;width:6px;height:6px;margin:0 7px 1px 0;border-radius:50%;background:currentColor;opacity:.7}
.review-heading .stats{justify-content:flex-start;margin-left:0}
.review-toolbar{display:flex;align-items:center;gap:4px;flex-wrap:wrap;flex:0 1 auto;margin-left:auto}
.review-toolbar .muted{white-space:nowrap;margin-right:0;font-size:13px}
.review-toolbar input{width:150px;padding:5px 8px}
.review-toolbar button{min-height:32px;padding:5px 9px;white-space:nowrap}
.review-toolbar button:not(.primary){border-color:transparent;background:transparent;color:var(--muted)}
.review-toolbar button:not(.primary):hover{background:var(--chip);color:var(--text)}
#review-notice:empty{display:none}
#review-notice:not(:empty){padding:8px 0 0;font-size:12px}
.layout{grid-template-columns:210px 280px minmax(0,1fr)}
body.notice-on .layout,body.result-on .layout{height:auto;min-height:0}
aside{padding:16px}
aside .facet{margin-bottom:18px}
aside .facet h3{margin:0 0 7px;font-size:12px;color:var(--muted)}
aside input,aside select{width:100%;margin:6px 0;padding:9px 10px}
.list{border-right:1px solid var(--line)}
.card{padding:13px 15px}
.card:hover{background:var(--chip)}
.card .meta{gap:5px;margin-top:8px}
.fill-dot{flex:none}
main{padding:24px clamp(18px,2.8vw,40px)}
main h2{font-size:22px;margin-bottom:5px}
main h3{font-size:15px;margin:24px 0 9px}
main>div[style*="display:grid"]{grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr))!important}
.reviewbox{max-width:100%;padding:20px;border-radius:12px;box-shadow:var(--shadow);border-left:3px solid var(--brand)}
.reviewbox>div{max-width:100%}
.reviewbox textarea{width:100%;padding:10px 12px}
.checks{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:7px 14px;margin:10px 0 16px}
.checks label{display:flex;align-items:flex-start;gap:7px;margin:0;line-height:1.45}
.checks input{flex:none;margin:3px 0 0;accent-color:var(--brand)}
.segmented{max-width:100%;flex-wrap:wrap}
.segmented .seg{flex:1 1 auto;justify-content:center;min-height:40px;padding:8px 15px}
.actions{margin-top:16px}
.actions button{padding:8px 12px}
details{background:var(--panel)}
.purpose-notice{position:static;flex:none;padding:10px 20px}
.export-result{flex:none;gap:6px 10px;padding:7px 16px;overflow-wrap:anywhere;color:var(--text);background:var(--panel);border-bottom:1px solid var(--line)}
.export-result>span:first-child{color:var(--ok);font-weight:600}
.export-result code{color:var(--muted);font-size:11px}
.export-result-actions{display:flex;align-items:center;gap:4px;margin-left:auto}
.export-result-actions button{min-height:30px;margin-left:0;padding:4px 8px;border-color:transparent;background:transparent;color:var(--brand);font-size:12px}
.export-result-actions button:hover{background:var(--chip)}
.export-result-actions .dismiss{width:30px;padding:0;color:var(--muted);font-size:20px;line-height:1}
#toast{z-index:20;max-width:min(420px,calc(100vw - 24px));right:12px;bottom:12px;box-shadow:var(--shadow)}
@media(max-width:1000px){.layout{grid-template-columns:200px minmax(0,1fr)}aside{grid-column:1/-1;display:flex;align-items:center;gap:9px;flex-wrap:wrap;border-bottom:1px solid var(--line)}aside .facet{margin:0}aside input,aside select{width:auto;min-width:150px}.list{max-height:none}main{padding:20px}}
@media(max-width:700px){header{position:static;padding:12px 14px}.review-heading{display:block}.review-heading .stats{display:flex;justify-content:flex-start;margin-top:6px}.review-heading .export-state{display:inline-block;margin-top:6px}.review-toolbar input{flex:1 1 160px;width:auto}.review-toolbar button{flex:1 1 auto}.layout{display:block}aside{display:block;border-right:0;padding:14px}aside input,aside select{width:100%}.list{max-height:min(34dvh,300px);overflow:auto;border-right:0;border-bottom:1px solid var(--line)}main{padding:20px 14px}.reviewbox{padding:15px}.purpose-notice,.export-result{padding:10px 14px}}
/* Keep every filter aligned on one baseline while giving the card and body the width. */
.layout{grid-template-columns:var(--card-nav-width) minmax(0,1fr);grid-template-rows:max-content minmax(0,1fr)}
.layout>aside{grid-column:1/-1;display:flex;align-items:flex-end;gap:8px 16px;flex-wrap:wrap;overflow:visible;padding:10px 18px;border-right:0;border-bottom:1px solid var(--line)}
.layout>.list{grid-column:1;max-height:none}
.layout>main{grid-column:2}
aside .facet{display:flex;flex-direction:column;justify-content:flex-end;min-width:90px;margin:0!important}
aside .facet h3{font-size:11px!important;font-weight:600;color:var(--muted);letter-spacing:.03em;line-height:14px;margin:0 0 4px!important;padding:0 12px}
aside .chips{min-height:34px;align-items:center}
aside .chip{display:inline-flex;align-items:center;justify-content:center;padding:0 11px;min-height:34px;background:transparent;border-color:transparent;border-radius:7px;font-size:13px}
aside .chip:hover{background:var(--bg)}
aside .chip.on{background:var(--chip);border-color:transparent;color:var(--brand)}
aside .select-facet{width:160px}
aside .search-facet{flex:1 1 220px;max-width:360px}
aside .search-facet input{height:34px;width:100%;margin:0;padding:6px 11px}
aside .choice-select{width:100%}
aside .select-facet .choice-select{height:34px}
aside .select-facet .choice-trigger{min-height:0;height:100%;padding:0 11px}
.field-row .choice-select{flex:1 1 260px;max-width:440px}
.review-heading .stats{font-size:11px}
main{padding:20px clamp(18px,3vw,44px)}
main details.review-section{margin:18px 0;padding:0;border:0;background:transparent}
main details.review-section>summary{display:flex;align-items:center;justify-content:space-between;gap:10px;list-style:none;padding:9px 12px;border-left:3px solid var(--brand);border-radius:6px;background:var(--chip);font-size:16px;line-height:1.4;font-weight:650;color:var(--text)}
main details.review-section>summary::-webkit-details-marker{display:none}
main details.review-section>summary::after{content:'';flex:none;width:7px;height:7px;border-right:1.5px solid var(--muted);border-bottom:1.5px solid var(--muted);transform:rotate(45deg)}
main details.review-section[open]>summary::after{transform:rotate(225deg)}
.review-section-body{margin:4px 0 8px 12px;padding:6px 0 2px 12px;border-left:2px solid var(--line);min-width:0}
.review-section-body:not(.plain) ul{padding-left:24px}
.review-section-body.plain{margin:0;padding:9px 12px 2px;border-left:0}
.review-section-body.empty{display:none}
/* 子块用更轻的次级标题，避免和父级章节标题长得一样 */
.review-section-body details.review-section{margin:4px 0 10px;padding:0;border:0;background:transparent}
.review-section-body details.review-section>summary{position:relative;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:5px 2px 5px 17px;border:0;border-bottom:1px solid var(--line);border-radius:0;background:transparent;font-size:14px;line-height:1.5;font-weight:600;color:var(--text)}
.review-section-body details.review-section>summary::after{display:none}
.review-section-body details.review-section>summary:hover{background:var(--bg);border-radius:6px}
.review-section-body details.review-section>summary::before{content:'';position:absolute;left:3px;top:50%;width:0;height:0;border-top:4px solid transparent;border-bottom:4px solid transparent;border-left:5px solid var(--muted);transform:translateY(-50%)}
.review-section-body details.review-section[open]>summary::before{transform:translateY(-50%) rotate(90deg)}
.review-section-body details.review-section>.review-section-body{margin:6px 0 0 3px;padding:4px 0 2px 12px;border-left:1px solid var(--line)}
.review-card-meta{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 24px;margin:16px 0 0;border-top:1px solid var(--line)}
.review-meta-item{display:grid;grid-template-columns:88px minmax(0,1fr);gap:10px;padding:9px 0;border-bottom:1px solid var(--line);min-width:0}
.review-meta-item dt{font-size:12px;color:var(--muted)}
.review-meta-item dd{margin:0;font-size:13px;overflow-wrap:anywhere}
.review-meta-item.review-meta-summary{grid-column:1/-1;border-top:1px solid var(--line);padding-top:12px}
.review-meta-summary dd{font-size:14px;line-height:1.65}
.reviewbox{padding:0;border:1px solid var(--line);border-left:3px solid var(--brand);background:var(--panel);overflow:visible}
.review-form-section{padding:18px 20px;border-bottom:1px solid var(--line)}
.reviewbox .review-form-title{display:flex;align-items:baseline;gap:12px;margin:0 0 12px;font-size:14px;font-weight:650;color:var(--text)}
.review-form-title span{font-size:12px;font-weight:400;color:var(--muted)}
.reviewbox .segmented{display:flex;width:max-content;max-width:100%}
.reviewbox .checks{margin:0;gap:8px 12px}
.reviewbox .checks label{min-height:38px;align-items:center;padding:7px 10px;border:1px solid var(--line);border-radius:7px;background:var(--bg);font-size:13px;cursor:pointer}
.reviewbox .checks input{margin:0}
.reviewbox textarea{display:block;min-height:96px;margin-top:12px;resize:vertical;background:var(--bg);font-size:13px;line-height:1.6}
.reviewbox .field-row,.reviewbox>.muted{margin-left:20px;margin-right:20px}
.reviewbox .actions{margin:0;padding:16px 20px;gap:8px 12px}
.reviewbox .actions .action-hint{flex:1 1 160px}
.reviewbox .actions button{min-height:38px}
@media(max-width:900px){.layout{grid-template-columns:220px minmax(0,1fr)}.layout>aside{grid-column:1/-1}.layout>.list{grid-column:1}.layout>main{grid-column:2}}
@media(max-width:700px){.layout{display:block}.layout>aside{display:flex;padding:12px 14px}.layout>.list{max-height:min(34dvh,300px);overflow:auto}.layout>main{padding:18px 14px}aside .search-facet{max-width:none}.review-card-meta{grid-template-columns:minmax(0,1fr)}.review-form-section,.reviewbox .actions{padding:15px}.reviewbox .field-row,.reviewbox>.muted{margin-left:15px;margin-right:15px}.reviewbox .segmented{width:100%}.review-toolbar button:not(.primary){flex:0 0 auto}}
@media(prefers-color-scheme:dark){.export-state.bad{background:#491e1e;color:#f5b5b5;border-color:#b54545}.segmented .seg:hover{background:var(--chip)}}
''' + ui_tokens.BADGE_CSS
CSS += r'''
header{display:flex;align-items:center;justify-content:space-between;gap:10px 20px;padding:12px 18px}
.review-heading{flex:1 1 330px;gap:6px 12px;min-width:0}
.review-heading h1{font-size:16px;white-space:nowrap}
.review-heading .export-state{font-size:11px;line-height:1.5}
.review-toolbar{flex:0 1 auto;margin-left:0;gap:8px}
.review-toolbar input{width:125px;height:32px;padding:5px 9px;font-size:12px}
.review-toolbar button{min-height:32px;padding:5px 10px;font-size:12px}
.review-toolbar .muted{font-size:12px}
.review-overview,.review-more{position:relative;margin:0;padding:0;border:0;background:transparent}
.review-overview>summary,.review-more>summary{display:flex;align-items:center;gap:7px;list-style:none;min-height:30px;padding:4px 8px;border-radius:6px;color:var(--muted);font-size:12px;cursor:pointer;white-space:nowrap}
.review-overview>summary::-webkit-details-marker,.review-more>summary::-webkit-details-marker{display:none}
.review-overview>summary::after,.review-more>summary::after{content:'⌄';font-size:12px}
.review-overview>summary:hover,.review-more>summary:hover{color:var(--text);background:var(--chip)}
.review-heading .review-overview .stats,.review-more-menu{position:absolute;top:calc(100% + 6px);z-index:35;display:flex;flex-direction:column;gap:6px;margin:0;padding:12px;min-width:180px;max-width:calc(100vw - 36px);border:1px solid var(--line);border-radius:9px;background:var(--panel);box-shadow:var(--shadow);font-size:12px}
.review-heading .review-overview .stats{left:0}
.review-more-menu{right:0;min-width:145px;padding:5px;gap:2px}
.review-toolbar .review-more-menu button{width:100%;text-align:left;color:var(--text);padding:7px 10px}
body.embedded header{padding:8px 16px}
.review-filter-toggle{display:none}
@media(max-width:700px){
  body .layout>aside#filters{gap:8px;padding:9px 12px}
  .review-filter-toggle{display:inline-flex;align-items:center;justify-content:center;order:-1;min-height:34px;background:var(--chip);color:var(--brand);font-size:12px;padding:5px 10px}
  #filters:not(.expanded) .facet:not(.search-facet),#filters .search-facet h3{display:none}
  #filters .search-facet{order:-2;flex:1 1 calc(100% - 110px);max-width:none}
  #filters .select-facet{width:138px}
  #filters .facet:not(.search-facet){min-width:min-content}
  #filters .chips{max-width:calc(100vw - 32px)}
  body.embedded .layout .list{overflow-y:auto;max-height:min(29dvh,220px);border-right:0}
  body.embedded header{padding:7px 12px}
  header .review-toolbar .review-more>summary{padding-inline:5px}
  header .review-toolbar button{padding-inline:7px}
  header .review-toolbar input{min-width:55px;flex-basis:60px}
}
@media(max-width:700px){header{align-items:flex-start;padding:10px 12px;gap:8px}.review-heading{display:flex;flex:1 1 100%;flex-wrap:wrap;align-items:center;margin:0}.review-heading .export-state{margin:0}.review-toolbar{width:100%;flex-wrap:wrap;gap:6px}.review-toolbar input{flex:1 1 90px;width:90px;min-width:70px}.review-toolbar button{flex:0 0 auto}.review-toolbar .review-more{margin-left:auto}.review-heading .review-overview .stats{left:auto;right:0}.review-overview{margin-left:auto}}
'''

JS=ui_tokens.SELECT_JS + r'''
function findingsReady(it,form){return (it.analysis?.findings||[]).every(f=>{const decision=form.findings?.[f.id]||f.decision;return !f.stale&&decision&&['accept','reject','defer'].includes(decision.verdict)&&!!decision.reason?.trim()&&!(f.blocking&&decision.verdict==='defer');});}
function renderFindings(parent,it,form){
  const rows=it.analysis?.findings||[];
  const contents=el('div',{});
  if(!rows.length)contents.appendChild(el('p',{class:'muted'},'暂无预分析线索。请结合需求正文确认目标、范围与验收标准；不要求为凑齐清单创建线索。'));
  for(const f of rows){
    const row=el('article',{class:'finding-row'},el('strong',{},f.id+' · '+f.text),el('p',{class:'hint'},(f.stale?'依据已变化，需重新分析':({verified:'已证实',pending:'待验证',excluded:'已排除'}[f.verification]||f.verification))+' · '+(f.blocking?'阻塞事项':'非阻塞事项')+(f.reason?' · '+f.reason:'')));
    const previous=form.findings?.[f.id]||f.decision||{verdict:'',reason:''};
    const choose=choicePicker([['','请选择裁决'],['accept','接受：纳入本需求'],['reject','驳回：说明排除原因'],['defer','待定：保留后续处理']],previous.verdict,value=>{form.findings??={};form.findings[f.id]={...(form.findings[f.id]||previous),verdict:value};markChanged();renderDetail();},'线索裁决 '+f.id);
    const reason=el('textarea',{rows:'2','aria-label':'裁决理由 '+f.id,placeholder:'说明接受、驳回或待定的理由'});reason.value=previous.reason||'';
    reason.addEventListener('input',()=>{form.findings??={};form.findings[f.id]={...(form.findings[f.id]||previous),reason:reason.value};markChanged();});
    row.appendChild(el('div',{class:'finding-controls'},choose,reason));
    const evidence=el('div',{},...(f.evidence||[]).map(e=>el('div',{class:'entry'},el('strong',{},e.kind==='code'?e.repo+' · '+e.path+':'+e.start+'–'+e.end:e.kind==='card'?'知识卡 · '+e.cardId:'需求原文 · '+(e.anchor||e.section)),el('pre',{class:'code'},e.text||''))));
    const history=el('ul',{},...(f.history||[]).map(h=>el('li',{},(h.cardId===it.cardId?'本需求':h.cardId)+' · '+h.by+' · '+({accept:'接受',reject:'驳回',defer:'待定'}[h.verdict]||h.verdict)+' · '+h.reason)));
    row.appendChild(reviewFold('来源与历次裁决',evidence,history));contents.appendChild(row);
  }
  parent.appendChild(reviewSection('需求预分析与人工裁决',contents));
}
function humanLabel(value){return cardValueLabel(value);}

const EMBEDDED=!!(typeof DATA!=='undefined'&&DATA.embedded);
if(EMBEDDED&&document.body)document.body.classList.add('embedded');
function notifyParent(message){if(!EMBEDDED||!window.parent||window.parent===window)return;try{window.parent.postMessage(message,'*')}catch(e){}}
function reportReviewHeight(){if(!EMBEDDED||!document.body)return;notifyParent({kind:'kb-review-height',height:Math.ceil(document.body.scrollHeight||0)})}
const baseSelect=select;
select=function(id){baseSelect(id);notifyParent({kind:'kb-review-select',cardId:id});reportReviewHeight();};
if(EMBEDDED){
  setTimeout(reportReviewHeight,0);
  window.addEventListener('load',reportReviewHeight);
  if(typeof ResizeObserver!=='undefined'&&document.body)new ResizeObserver(reportReviewHeight).observe(document.body);
}
function reviewAlert(message){const region=document.getElementById('review-notice');region.textContent=message;toast(message);}

function itemFingerprint(it){return JSON.stringify([it.baseRevision,it.baseContentHash,it.sourceHash,it.memberHashes,it.deliveryHash,it.sourceState,it.analysis?.hash,it.reviewPhase]);}
function reviewDraft(){return {kind:'review-draft',schemaVersion:'1.0.0',sessionId:DATA.meta.sessionId,reviewer:document.getElementById('reviewer').value,items:DATA.items.map(it=>({cardId:it.cardId,fingerprint:itemFingerprint(it),...state.form[it.cardId]}))};}
function restoreReviewDraft(data){
  if(data.kind!=='review-draft'||data.schemaVersion!=='1.0.0'||!Array.isArray(data.items))throw Error('请选择“保存填写”导出的评审文件');
  let restored=0,stale=0;
  for(const row of data.items){const it=DATA.items.find(x=>x.cardId===row.cardId);if(!it||row.fingerprint!==itemFingerprint(it)){if(row.action||Object.keys(row.findings||{}).length)stale++;continue;}
    if(row.action!==null&&!['approve','needsChange','reject'].includes(row.action))throw Error('不支持的评审结论');
    state.form[row.cardId]={action:row.action,disposition:['retain','delete'].includes(row.disposition)?row.disposition:null,checks:Object.fromEntries(checksFor(it).map(k=>[k,row.checks?.[k]===true])),comment:typeof row.comment==='string'?row.comment:'',findings:row.findings||{}};restored++;
  }
  document.getElementById('reviewer').value=typeof data.reviewer==='string'?data.reviewer:'';
  markChanged();if(state.sel)renderDetail();toast('已恢复 '+restored+' 项填写'+(stale?'；'+stale+' 项来源已变化，请重新评审':''));
  return restored;
}
function sendDraft(){if(window.parent&&window.parent!==window)window.parent.postMessage({kind:'kb-review-draft',draft:reviewDraft()},'*');}

/* ---- 导出状态、防丢草稿与目录直写 ---- */
/* 草稿按“卡片集合”而不是会话号存储：重新生成评审页后仍能恢复未导出的填写 */
const AUTOSAVE_GROUP=[DATA.meta.scope,DATA.meta.project,DATA.meta.purpose].join(':');
const AUTOSAVE_KEY='kb-review-autosave:'+AUTOSAVE_GROUP+':'+DATA.items.map(it=>it.cardId).sort().join(',');
Object.assign(state,{dirty:false,changeVersion:0,exportedAt:'',exportedName:'',exportedDir:'',fsaUnsupported:!('showDirectoryPicker' in window),autosaveTimer:null});

function filledItems(){return Object.values(state.form).filter(f=>f&&f.action);}
function setExportState(kind,text){const node=document.getElementById('export-state');if(!node)return;node.className='export-state'+(kind?' '+kind:'');node.textContent=text;}

function updateExportState(){
  const filled=filledItems().length;
  if(state.dirty){
    setExportState('warn','评审状态：有未导出的修改'+(filled?' · 已填写 '+filled+' 项':''));
  }else if(state.exportedAt){
    setExportState('ok','评审状态：已导出 '+state.exportedAt);
  }else if(filled){
    setExportState('warn','评审状态：已填写 '+filled+' 项 · 未导出（关闭页面会丢失）');
  }else{
    setExportState('','评审状态：尚未填写结论');
  }
  const stateNode=document.getElementById('export-state');
  if(state.exportedName)stateNode.title='已导出 '+state.exportedName+(state.exportedDir?' · 目录：'+state.exportedDir:'')+'；再次导出会覆盖同名文件';
  else if(DATA.meta.exportHint)stateNode.title='建议导出目录：'+DATA.meta.exportHint;
}

function autosavePayload(){
  return {kind:'review-autosave',schemaVersion:'1.0.0',sessionId:DATA.meta.sessionId,group:AUTOSAVE_GROUP,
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
  // 兼容旧会话键。只取与当前卡片版本匹配的最新填写。
  let latest=null;
  const fingerprints=new Map(DATA.items.map(it=>[it.cardId,itemFingerprint(it)]));
  try{
    for(let index=0;index<(localStorage.length||0);index++){
      const key=localStorage.key(index);
      if(!key||key.indexOf('kb-review-autosave:')!==0)continue;
      try{
        const data=JSON.parse(localStorage.getItem(key));
        if(data?.group&&data.group!==AUTOSAVE_GROUP)continue;
        if(!data?.items?.some(it=>fingerprints.has(it.cardId)&&fingerprints.get(it.cardId)===it.fingerprint))continue;
        if(!latest||(data.savedAt||'')>(latest.savedAt||''))latest=data;
      }catch(e){}
    }
  }catch(e){}
  return latest;
}

function restoreAutosave(){
  const data=readAutosave();
  if(!data||!Array.isArray(data.items))return;
  let restored=0,stale=0;
  for(const row of data.items){
    const it=DATA.items.find(x=>x.cardId===row.cardId);
    if(!it||row.fingerprint!==itemFingerprint(it)){if(row.action||Object.keys(row.findings||{}).length)stale++;continue;}
    if(row.action!==null&&!['approve','needsChange','reject'].includes(row.action))continue;
    state.form[row.cardId]={action:row.action,disposition:['retain','delete'].includes(row.disposition)?row.disposition:null,
      checks:Object.fromEntries(checksFor(it).map(k=>[k,row.checks?.[k]===true])),comment:typeof row.comment==='string'?row.comment:'',findings:row.findings||{}};
    restored++;
  }
  if(restored){
    if(typeof data.reviewer==='string'&&data.reviewer)document.getElementById('reviewer').value=data.reviewer;
    state.dirty=true;renderStats();renderList();
    if(state.sel)renderDetail();
    toast('已恢复自动草稿 '+restored+' 项'+(stale?'；'+stale+' 项来源已变化，请重新确认':''));
  }else if(stale){
    toast(stale+' 项来源已变化，自动草稿未恢复');
  }
}

function markChanged(){renderStats();renderList();sendDraft();refreshReviewReadiness();if(typeof queueAutosave==='function')queueAutosave();}
function refreshReviewReadiness(){
  const it=DATA.items.find(x=>x.cardId===state.sel),button=document.getElementById('complete-review-item'),hint=document.getElementById('review-action-hint');if(!it||!button)return;
  const form=state.form[it.cardId];
  const can=form.action==='approve'?checksFor(it).every(k=>form.checks[k])&&findingsReady(it,form):!!form.action&&!!form.comment?.trim()&&['retain','delete'].includes(form.disposition);
  button.disabled=!can;if(hint){hint.className='action-hint '+(can?'ok':'muted');hint.textContent=can?'本项已就绪':'请补齐结论、检查项、线索裁决或评审意见';}
}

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
function hideExportResult(){
  const node=document.getElementById('export-result');
  if(node)node.hidden=true;
  if(document.body&&document.body.classList)document.body.classList.remove('result-on');
}
function showExportResult(path,copied,downloaded=false){
  const node=document.getElementById('export-result');
  if(!node)return;
  try{node.innerHTML='';}catch(e){}
  node.hidden=false;
  if(document.body&&document.body.classList)document.body.classList.add('result-on');
  node.appendChild(el('span',{},(downloaded?'结果已下载':'已写入知识库目录')+(copied?'，提示语已复制：':'，请复制提示语：')));
  node.appendChild(el('code',{},path));
  node.appendChild(el('div',{class:'export-result-actions'},
    el('button',{type:'button',onclick:async()=>{const ok=await copyText(path);toast(ok?'已复制提示语':'复制失败，请手动选中路径');}},'复制提示语'),
    el('button',{type:'button',class:'dismiss','aria-label':'关闭导出提示',title:'关闭导出提示',onclick:hideExportResult},'×')));
}
function showPurposeNotice(){
  const node=document.getElementById('purpose-notice');
  if(!node)return;
  const meta=DATA.meta||{};
  const hasRequirement=(DATA.items||[]).some(it=>it.type==='requirement');
  let text='';
  if(meta.purpose==='requirements-pre'){text='需求预评审：确认目标、范围、验收与预分析线索；通过后进入开发，不关闭需求。';}
  else if(meta.purpose==='requirements'){text='本页只包含需求卡：点“通过”= 完成评审，需求会关闭。请在该需求开发与验收完成后再评审。';}
  else if(hasRequirement){text='本页包含需求卡：预评审通过后进入开发，提测通过后关闭。请按卡片提示确认当前阶段。';}
  if(!text){node.hidden=true;if(document.body&&document.body.classList)document.body.classList.remove('notice-on');return;}
  node.textContent=text;node.hidden=false;
  if(document.body&&document.body.classList)document.body.classList.add('notice-on');
}

function reviewExportObject(){  const erp=document.getElementById('reviewer').value.trim();
  if(!erp){reviewAlert('请先填写评审人');return null;}
  const obj=collect();
  if(!obj.items.length){reviewAlert('请先明确填写至少一张卡的评审结论');return null;}
  const invalid=obj.items.some(i=>i.action==='approve'
    ? !checksFor(DATA.items.find(it=>it.cardId===i.cardId)).every(k=>i.checks[k])||!findingsReady(DATA.items.find(it=>it.cardId===i.cardId),state.form[i.cardId])
    : !String(i.comment||'').trim()||!['retain','delete'].includes(i.disposition));
  if(invalid){reviewAlert('请补齐检查项、修改意见，以及保留/删除选项');return null;}
  return obj;
}
function reviewApplyPrompt(path){return (DATA.meta.purpose==='requirements-pre'?'请应用需求预评审结果：':DATA.meta.purpose==='requirements'?'请应用需求提测评审结果：':'请应用评审结果：')+path;}
async function download(){
  const obj=reviewExportObject();if(!obj)return;
  const name='review-'+DATA.meta.sessionId+'.json',url=URL.createObjectURL(new Blob([JSON.stringify(obj,null,1)],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  const prompt=reviewApplyPrompt('刚下载的 '+name),copied=await copyText(prompt);
  showExportResult(prompt,copied,true);toast(copied?'结果已下载，提示语已复制':'结果已下载，可点击“复制提示语”');
}

async function submitExport(){
  const obj=reviewExportObject();
  if(!obj)return;
  const serialized=JSON.stringify(obj,null,1),exportVersion=state.changeVersion;
  if(!('showDirectoryPicker' in window)){
    state.fsaUnsupported=true;updateExportState();
    reviewAlert('当前浏览器不支持直接写入目录（Safari/Firefox），已改为下载；用 Chrome/Edge 打开可一键写入知识库');
    await download();return;
  }
  let dir=null;
  try{dir=await ensureDirectory();}
  catch(e){
    if(e&&e.name==='AbortError'){reviewAlert('已取消导出，未写入文件');return;}
    state.fsaUnsupported=true;updateExportState();
    reviewAlert('目录授权失败，已改为下载：'+((e&&e.message)||e));
    await download();return;
  }
  const name='review-'+DATA.meta.sessionId+'.json';
  try{
    const fileHandle=await dir.getFileHandle(name,{create:true});
    const writable=await fileHandle.createWritable();
    await writable.write(serialized);
    await writable.close();
    state.dirty=state.changeVersion!==exportVersion;state.exportedName=name;state.exportedDir=(dir.name||'');
    state.exportedAt=new Date().toLocaleTimeString();
    const hint=reviewApplyPrompt(((DATA.meta.exportHint&&dir.name&&DATA.meta.exportHint.split('/').pop()===dir.name)?DATA.meta.exportHint+'/':(dir.name?dir.name+'/':''))+name);
    const copied=await copyText(hint);
    showExportResult(hint,copied);
    toast(copied?'已写入 '+name+'，提示语已复制':'已写入 '+name+'（提示语未自动复制，可点上方“复制提示语”）');
    updateExportState();writeAutosave();
  }catch(e){
    reviewAlert('写入失败：'+((e&&e.message)||e)+'，已改为下载');await download();
  }
}

function saveReviewDraft(){const url=URL.createObjectURL(new Blob([JSON.stringify(reviewDraft(),null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='review-draft.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
document.getElementById('reviewer').addEventListener('input',()=>{sendDraft();queueAutosave();});
document.getElementById('save-draft').addEventListener('click',saveReviewDraft);
document.getElementById('load-draft').addEventListener('click',()=>{const input=el('input',{type:'file',accept:'.json,application/json'});input.addEventListener('change',async()=>{try{if(input.files[0])restoreReviewDraft(JSON.parse(await input.files[0].text()));}catch(e){alert('无法恢复填写：'+e.message);}});input.click();});
'''

JS += r'''
window.addEventListener('pointerdown',event=>{
  for(const menu of document.querySelectorAll('header .review-more[open],header .review-overview[open]'))if(!menu.contains(event.target))menu.open=false;
});
window.addEventListener('keydown',event=>{
  if(event.key==='Escape')for(const menu of document.querySelectorAll('header .review-more[open],header .review-overview[open]'))menu.open=false;
});
'''
