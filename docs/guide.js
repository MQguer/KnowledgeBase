'use strict';
for (const group of document.querySelectorAll('[data-switcher]')) {
  const tabs = [...group.querySelectorAll('button[aria-controls]')];
  const activate = id => {
    for (const tab of tabs) {
      const show = tab.getAttribute('aria-controls') === id;
      tab.setAttribute('aria-pressed',String(show));
      document.getElementById(tab.getAttribute('aria-controls')).hidden = !show;
    }
  };
  if (group.id === 'install' && location.protocol === 'file:') activate('zip');
  for (const tab of tabs) tab.addEventListener('click',()=>activate(tab.getAttribute('aria-controls')));
  for (const jump of group.querySelectorAll('[data-show]')) jump.addEventListener('click',()=>{
    activate(jump.dataset.show);
    tabs.find(tab=>tab.getAttribute('aria-controls')===jump.dataset.show)?.focus({preventScroll:true});
  });
}
let timer;
function notify(text) {
  const toast=document.querySelector('.toast');
  if(!toast)return;
  toast.hidden=false; toast.textContent=text;
  clearTimeout(timer);
  timer=setTimeout(()=>{toast.hidden=true;},2600);
}
async function copyValue(text) {
  if(navigator.clipboard?.writeText){
    try { await navigator.clipboard.writeText(text);return true; } catch {}
  }
  const field=document.createElement('textarea');
  field.value=text;
  field.setAttribute('readonly','');
  field.style.cssText='position:fixed;left:-9999px;top:0';
  const focused=document.activeElement;
  try{
    document.body.appendChild(field);
    field.select();
    return document.execCommand('copy');
  }catch{return false;}
  finally{field.remove();focused?.focus({preventScroll:true});}
}
for (const button of document.querySelectorAll('button[data-copy]')){
  button.addEventListener('click',async()=>{
    const field=document.getElementById(button.dataset.copy);
    if (await copyValue(field.textContent.trim())) {
      notify('已复制'+(field.tagName==='CODE'?'命令':'提示词'));
    } else {
      const range=document.createRange();
      range.selectNodeContents(field);
      const selection=window.getSelection();
      selection.removeAllRanges();selection.addRange(range);
      notify('已选中文字，请使用系统复制键');
    }
  });
}
