"""Offline pages share one badge palette so cards look identical everywhere."""

SURFACE_CSS = r'''

/* Shared, self-contained visual foundation for the workbench and review page. */
:root{--bg:#f6f7fa;--panel:#fff;--line:#e1e5ec;--text:#222938;--muted:#677185;--brand:#4f5fc4;--chip:#eef0fb;--ok:#087c65;--warn:#a86a10;--bad:#b54545;--shadow:0 10px 30px #20284012}
body{min-width:0;min-height:100vh;min-height:100dvh;display:flex;flex-direction:column;font-size:14px;line-height:1.65}
header{flex:none;box-shadow:0 1px 8px #2028400a}
.layout{flex:1 1 auto;min-height:0;height:auto;min-width:0}
.layout>*{min-width:0}
main,aside,.list{min-width:0;scrollbar-color:#b8bfcc transparent}
main{overflow-wrap:anywhere}
main>*,.detail>*{max-width:100%}
h1,h2,h3{line-height:1.3;letter-spacing:-.02em}
button,input,select,textarea{font:inherit}
button{min-height:36px;transition:background .15s ease,border-color .15s ease,color .15s ease}
button:not(:disabled):hover{border-color:var(--brand)}
button.primary{background:var(--brand);border-color:var(--brand);color:#fff}
button.primary:not(:disabled):hover{background:#3f4faf}
button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid var(--brand);outline-offset:2px}
input,select,textarea{min-width:0;max-width:100%;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:9px}
input:focus,select:focus,textarea:focus{border-color:var(--brand)}
textarea{resize:vertical;line-height:1.6}
.stats{min-width:0;line-height:1.4}.stats span{white-space:normal}
.card{overflow-wrap:anywhere}.card.sel{box-shadow:inset 3px 0 var(--brand)}
.card .t{line-height:1.45}.card .id,.sub{overflow-wrap:anywhere}
.chip{min-height:30px;background:var(--panel);border-radius:8px}
.chip.on{background:var(--chip);color:var(--brand);border-color:var(--brand);font-weight:600}
.badge{line-height:1.55;vertical-align:middle}
pre{max-width:100%;white-space:pre-wrap;overflow-wrap:anywhere}
table{table-layout:fixed;overflow-wrap:anywhere}
th,td{overflow-wrap:anywhere}
main img,main svg{max-width:100%;height:auto}
main code{overflow-wrap:anywhere}
.choice-select{position:relative;min-width:160px;max-width:100%;border:1px solid var(--line);border-radius:10px;background:var(--panel)}
.choice-select.open{z-index:30;border-color:var(--brand);border-radius:10px 10px 0 0;box-shadow:0 0 0 2px color-mix(in srgb,var(--brand) 15%,transparent)}
.choice-trigger{width:100%;min-height:40px;display:flex;align-items:center;justify-content:space-between;gap:12px;text-align:left;border:0!important;border-radius:0;background:transparent;color:var(--text);padding:8px 12px}
.choice-trigger:hover{background:var(--chip)}
.choice-trigger::after{content:'';flex:none;width:7px;height:7px;border-right:1.5px solid var(--muted);border-bottom:1.5px solid var(--muted);transform:rotate(45deg);margin:0 4px 4px 0}
.choice-select.open .choice-trigger::after{transform:rotate(225deg);margin:4px 4px 0 0}
.choice-options{position:fixed;z-index:100;max-height:260px;overflow:auto;overscroll-behavior:contain;padding:4px;border:1px solid var(--brand);border-top-color:var(--line);border-radius:0 0 10px 10px;background:var(--panel);box-shadow:var(--shadow)}
.choice-select.open.up{border-radius:0 0 10px 10px}
.choice-select.open.up .choice-options{border-radius:10px 10px 0 0;border-top-color:var(--brand);border-bottom-color:var(--line)}
.choice-options[hidden]{display:none}
.choice-option{display:block;width:100%;min-height:36px;text-align:left;border:0!important;border-radius:7px;background:transparent;color:var(--text);padding:7px 9px}
.choice-option:hover,.choice-option[aria-selected=true]{background:var(--chip);color:var(--brand)}
.choice-option[aria-selected=true]{font-weight:600}
@media(max-width:700px){body{height:auto}.layout{flex:none;min-height:0}main,aside,.list{overflow:visible}}
@media(prefers-reduced-motion:reduce){button,.card{transition:none}}
@media(prefers-color-scheme:dark){:root{--bg:#141820;--panel:#1c222d;--line:#343d4c;--text:#edf0f6;--muted:#acb5c5;--brand:#a5b3ff;--chip:#292f44;--ok:#76d8bb;--warn:#f0c47d;--bad:#f5a3a3;--shadow:0 10px 30px #0004}button.primary{color:#171c2d}button.primary:not(:disabled):hover{background:#bdc7ff}}

'''

SELECT_JS = r'''
let activeChoice=null;
window.addEventListener('pointerdown',event=>{if(activeChoice&&!activeChoice.box.contains(event.target))activeChoice.close();});
window.addEventListener('resize',()=>{if(activeChoice)activeChoice.close();});
window.addEventListener('scroll',event=>{if(activeChoice&&!activeChoice.menu.contains(event.target))activeChoice.close();},true);
function choicePicker(options, selected, onChange, label){
  const box=el('div',{class:'choice-select'});
  const trigger=el('button',{type:'button',class:'choice-trigger','aria-label':label,'aria-expanded':'false'});
  const menu=el('div',{class:'choice-options',role:'listbox','aria-label':label});menu.hidden=true;
  function close(){menu.hidden=true;box.className='choice-select';trigger.setAttribute('aria-expanded','false');if(activeChoice?.box===box)activeChoice=null;}
  function open(){
    if(activeChoice&&activeChoice.box!==box)activeChoice.close();
    const rect=box.getBoundingClientRect(),below=Math.max(0,window.innerHeight-rect.bottom-8),above=Math.max(0,rect.top-8);
    const wanted=Math.min(260,options.length*42+8),up=below<wanted&&above>below;
    menu.hidden=false;box.className='choice-select open'+(up?' up':'');
    const height=Math.min(wanted,up?above:below);
    menu.style.maxHeight=height+'px';menu.style.width=rect.width+'px';menu.style.left=rect.left+'px';
    menu.style.top=(up?Math.max(8,rect.top-(menu.offsetHeight||height)+1):rect.bottom-1)+'px';
    trigger.setAttribute('aria-expanded','true');activeChoice={box,menu,close};
  }
  function update(value){selected=value;trigger.textContent=(options.find(row=>row[0]===value)||options[0]||['',''])[1];
    for(const option of menu.children)option.setAttribute('aria-selected',option.value===value?'true':'false');}
  for(const [value,text] of options){
    const option=el('button',{type:'button',class:'choice-option',role:'option',value,
      onclick:()=>{update(value);close();onChange(value);trigger.focus();}},text);
    menu.appendChild(option);
  }
  trigger.addEventListener('click',()=>menu.hidden?open():close());
  trigger.addEventListener('keydown',event=>{
    if(event.key==='Escape'){close();return;}
    if(event.key==='ArrowDown'||event.key==='ArrowUp'){
      if(!options.length)return;
      event.preventDefault();open();
      const index=options.findIndex(row=>row[0]===selected);
      const next=(index+(event.key==='ArrowDown'?1:-1)+options.length)%options.length;
      menu.children[next].focus();
    }
  });
  menu.addEventListener('keydown',event=>{
    if(event.key==='Escape'){close();trigger.focus();return;}
    if(event.key==='ArrowDown'||event.key==='ArrowUp'){
      if(!menu.children.length)return;
      event.preventDefault();
      const index=Array.prototype.indexOf.call(menu.children,document.activeElement);
      menu.children[(index+(event.key==='ArrowDown'?1:-1)+menu.children.length)%menu.children.length].focus();
    }
  });
  box.addEventListener('focusout',event=>{if(!box.contains(event.relatedTarget))close();});
  box.appendChild(trigger);box.appendChild(menu);update(selected);
  return box;
}
'''

BADGE_CSS = r'''

/* 类型 / 状态 / 需求进度：评审页与离线工作台共用 */
.badge.type{border-color:currentColor}
.ty-module{color:#1d4ed8;border-color:#bfdbfe;background:#eff6ff}
.ty-rule{color:#0f766e;border-color:#99f6e4;background:#f0fdfa}
.ty-concept{color:#6d28d9;border-color:#ddd6fe;background:#f5f3ff}
.ty-requirement{color:#b45309;border-color:#fde68a;background:#fffbeb}
.ty-pitfall{color:#b91c1c;border-color:#fecaca;background:#fef2f2}
.ty-decision{color:#4338ca;border-color:#c7d2fe;background:#eef2ff}
.ty-interface,.ty-flow{color:#0369a1;border-color:#bae6fd;background:#f0f9ff}
.st-draft{color:#475569;border-color:#e2e8f0;background:#f8fafc}
.st-active{color:#047857;border-color:#a7f3d0;background:#ecfdf5}
.st-stale{color:#c2410c;border-color:#fed7aa;background:#fff7ed}
.st-deprecated,.st-archived{color:#52525b;border-color:#e4e4e7;background:#f4f4f5}
.w-work{color:#3730a3;border-color:#c7d2fe;background:#eef2ff}
@media(prefers-color-scheme:dark){
.ty-module{background:#172554;color:#93c5fd;border-color:#1e3a8a}.ty-rule{background:#042f2e;color:#5eead4;border-color:#115e59}.ty-concept{background:#2e1065;color:#c4b5fd;border-color:#4c1d95}.ty-requirement{background:#451a03;color:#fcd34d;border-color:#78350f}.ty-pitfall{background:#450a0a;color:#fca5a5;border-color:#7f1d1d}.ty-decision{background:#1e1b4b;color:#a5b4fc;border-color:#3730a3}.ty-interface,.ty-flow{background:#082f49;color:#7dd3fc;border-color:#0c4a6e}
.st-draft{background:#1e293b;color:#cbd5e1;border-color:#334155}.st-active{background:#052e22;color:#6ee7b7;border-color:#047857}.st-stale{background:#431407;color:#fdba74;border-color:#9a3412}.st-deprecated,.st-archived{background:#27272a;color:#a1a1aa;border-color:#3f3f46}.w-work{background:#1e1b4b;color:#a5b4fc;border-color:#3730a3}
}
'''
