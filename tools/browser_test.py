#!/usr/bin/env python3
"""Optional real-browser checks. Uses installed Chrome/Chromium, local files and temporary data only."""
import html
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/kb'))
from fixtures import populate_fixture
from kbcli import prd, review, loader

PROBE = r'''
window.addEventListener('load',async()=>{
  const checks=[];
  function check(ok,name){if(!ok)throw Error(name);checks.push(name);}
  function dropdowns(){
    const toggle=document.querySelector('.review-filter-toggle');
    if(toggle&&toggle.getBoundingClientRect().width&&toggle.getAttribute('aria-expanded')==='false')toggle.click();
    const buttons=[...document.querySelectorAll('.choice-trigger')];
    check(buttons.length>0,'Dropdown controls are present');
    for(const button of buttons){
      button.scrollIntoView({block:'center'});
      const filters=document.getElementById('filters'),detail=document.getElementById('detail');
      const before=[filters.getBoundingClientRect().top,filters.getBoundingClientRect().height,detail.getBoundingClientRect().top];
      button.click();
      const after=[filters.getBoundingClientRect().top,filters.getBoundingClientRect().height,detail.getBoundingClientRect().top];
      check(after.every((v,i)=>Math.abs(v-before[i])<1),'Opening a dropdown does not move the filters or work area');
      const menu=button.parentElement.querySelector('.choice-options'),rect=menu.getBoundingClientRect();
      check(!menu.hidden&&rect.width>0&&rect.left>=-1&&rect.right<=innerWidth+1,'Dropdown stays within the viewport');
      button.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
      check(menu.hidden,'Escape closes the dropdown');
    }
    check(document.documentElement.scrollWidth<=innerWidth+1,'Page has no horizontal overflow');
  }
  try{
    const navigationRoot='kb/engineering/workflow/navigation-parent';
    if((typeof DATA.cards!=='undefined'?DATA.cards:DATA.items).some(c=>(c.id||c.cardId)===navigationRoot)){
      select(navigationRoot);
      const parent=document.querySelector('#list .card[title="'+navigationRoot+'"]');
      check(Boolean(parent),'Containment parent is present in real navigation');
      check(getComputedStyle(parent.querySelector('.t')).fontSize==='16px','Navigation titles use the shared 16px size');
      if(innerWidth>1000)check(Math.abs(document.getElementById('list').getBoundingClientRect().width-280)<2,'Navigation uses the shared 280px desktop width');
      if(DATA.items){
        const sections=[...document.querySelectorAll('#detail > details.review-section')];
        const field=title=>sections.find(s=>s.querySelector(':scope > summary')?.textContent===title);
        const contained=field('包含关系'),related=field('关联成员'),quality=field('知识质量检查'),diff=field('变更对比');
        check(Boolean(contained&&related&&quality&&diff),'Review fields use shared user-facing titles');
        const meta1=contained.querySelector('.tree-meta'),meta2=related.querySelector('.tree-meta');
        check(getComputedStyle(meta1).fontSize===getComputedStyle(meta2).fontSize&&getComputedStyle(meta1).color===getComputedStyle(meta2).color,'Contained and related metadata use identical visual styles');
        check(related.textContent.includes('决策 · 草稿'),'Related card metadata is localized');
        check(contained.textContent.includes(DATA.items[0].reviewPhase==='pre'?'待预评审':'开发中'),'Contained requirements show the correct lifecycle stage');
        const body=quality.querySelector(':scope > .review-section-body'),comparison=diff.querySelector(':scope > .review-section-body');
        check(getComputedStyle(body).borderLeftWidth===getComputedStyle(comparison).borderLeftWidth&&getComputedStyle(body).paddingLeft===getComputedStyle(comparison).paddingLeft,'Quality checks use the same field body and guide line as other records');
      }
      const branch=parent.closest('.nav-branch'),children=branch.querySelector(':scope > .nav-children');
      const toggle=branch.querySelector(':scope > .nav-row > .nav-toggle');
      check(children&&!children.hidden,'The first level starts expanded');
      check(getComputedStyle(children.firstElementChild,'::before').borderLeftStyle==='solid','Parent-child guide is rendered');
      toggle.click();check(children.hidden,'Disclosure collapses child navigation');
      toggle.click();check(!children.hidden,'Disclosure expands child navigation');
      check(document.documentElement.scrollWidth<=innerWidth+1,'Navigation does not create page overflow');
    }
    window.alert=message=>{throw Error('Unexpected browser alert: '+message);};
    HTMLAnchorElement.prototype.click=function(){check(Boolean(this.download),'Export provides a download filename');};
    if(document.getElementById('nav-todos')){
      setScene('maintenance');
      const filter=document.querySelector('input[aria-label="筛选继续工作"]');
      check(Boolean(filter),'Maintenance offers a handover filter');
      filter.value='nothing-matches-this-name';filter.dispatchEvent(new Event('input'));
      check(!document.querySelector('.resume-row'),'Handover filter excludes unrelated work');
      filter.value='待澄清';filter.dispatchEvent(new Event('input'));
      document.querySelector('.resume-row button').click();
      check(state.scene==='todos'&&Boolean(state.sel),'Handover opens the selected todo');
      setScene('todos');const todo=DATA.cards.find(c=>c.type==='todo');select(todo.id);
      dropdowns();
      document.getElementById('todo-actor').value='tester';state.actor='tester';Object.assign(state.todoForm[todo.id],{action:'resolve',answer:'User confirmed the wording'});todoChanged();
      const saved=todoDraft();restoreTodoDraft(saved);
      check(state.todoForm[todo.id].answer==='User confirmed the wording','Saved todo answers can be restored');
      todoChooseDirectory=async()=>{throw Error('Directory access unavailable');};copyPrompt=async()=>false;
      await todoSubmitExport();
      const result=document.getElementById('todo-export-result');
      check(!result.hidden&&result.textContent.includes('复制提示词'),'Todo fallback shows a copy prompt');
      [...result.querySelectorAll('button')].at(-1).click();check(result.hidden,'Todo export hint can be dismissed');
    }else{
      const item=DATA.items[0];select(item.cardId);
      Object.assign(state.form[item.cardId],{action:'needsChange',disposition:'retain',comment:'Clarify the affected caller'});renderDetail();
      dropdowns();document.getElementById('reviewer').value='tester';
      ensureDirectory=async()=>{throw Error('Directory access unavailable');};copyText=async()=>false;
      await submitExport();const result=document.getElementById('export-result');
      check(!result.hidden&&result.textContent.includes('复制提示语'),'Review fallback shows a copy prompt');
      result.querySelector('.dismiss').click();check(result.hidden,'Review export hint can be dismissed');
    }
    const result=document.createElement('pre');result.id='browser-test-result';result.textContent=JSON.stringify({ok:true,width:innerWidth,checks});document.body.appendChild(result);
  }catch(error){const result=document.createElement('pre');result.id='browser-test-result';result.textContent=JSON.stringify({ok:false,error:String(error.stack||error),checks});document.body.appendChild(result);}
});
'''


def main():
    browser = (os.environ.get('KB_TEST_BROWSER') or shutil.which('google-chrome') or
               shutil.which('chromium') or shutil.which('chromium-browser'))
    mac_browser = Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    browser = browser or (str(mac_browser) if mac_browser.exists() else None)
    if not browser:
        print('Browser checks need installed Chrome/Chromium; set KB_TEST_BROWSER to its executable.', file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory(prefix='kb-browser-') as temp:
        base = Path(temp);root = Path(populate_fixture(base / 'knowledge'))
        parent='kb/engineering/workflow/navigation-parent';child='kb/engineering/workflow/navigation-child'
        for cid,relations in [(parent,[{'type':'contains','targetId':child},{'type':'involves','targetId':'kb/engineering/workflow/commit-actions'}]),(child,[])]:
            fm=loader.with_defaults(dict(id=cid,type='requirement',title=cid.rsplit('/',1)[-1],owner='tester',summary='Synthetic browser navigation.',requirementStage='proposal',workStatus='open',refs={'codeRefs':[]},evidence={'items':[{'kind':'doc','ref':'fixture','status':'valid'}]},relations=relations))
            Path(root,'packs/demo/cards/engineering/workflow',cid.rsplit('/',1)[-1]+'.md').write_text(loader.dump_card(fm,'## 需求说明\nSynthetic.\n## 验收与完成总结\nPending.\n'))
        source = base / 'prd.md';source.write_text('# PRD\n\n## Wording\nConfirm the displayed wording.\n')
        prd.ingest(root,'demo',file=source,card_prefix='kb/engineering/workflow',owner='tester')
        sid = prd.show(root,'demo')['sections'][-1]['id']
        prd.todo_add(root,'demo',sid,'Which wording should be displayed?')
        spec = importlib.util.spec_from_file_location('browser_view', ROOT / 'tools/card-viewer/build.py')
        viewer = importlib.util.module_from_spec(spec);spec.loader.exec_module(viewer)
        workbench,_ = viewer.build(str(root),str(base / 'viewer'))
        _,review_dir,_ = review.build(str(root),'draft',purpose='knowledge')
        _,pre_dir,_ = review.build(str(root),'all',purpose='requirements-pre')
        for cid in (parent,child):
            card=next(c for c in loader.load_cards(root)[0] if c.id==cid)
            card.fm.update(status='active',requirementStage='development')
            Path(card.path).write_text(loader.dump_card(card.fm,card.body))
        _,completion_dir,_ = review.build(str(root),'all',purpose='requirements')
        for name,page in [('workbench',Path(workbench)),('review',Path(review_dir) / 'index.html'),('pre-review',Path(pre_dir)/'index.html'),('completion-review',Path(completion_dir)/'index.html')]:
            page.write_text(page.read_text().replace('</body>','<script>'+PROBE+'</script></body>'))
            for width in (1440,390):
                result = subprocess.run([browser,'--headless=new','--disable-gpu',
                    '--disable-background-networking','--no-default-browser-check','--no-first-run',
                    '--user-data-dir='+str(base / (name+'-'+str(width))),
                    '--window-size='+str(width)+',1000',
                    '--dump-dom',page.as_uri()],capture_output=True,text=True,timeout=45)
                match = re.search(r'<pre id="browser-test-result">([^<]*)</pre>',result.stdout)
                data = json.loads(html.unescape(match[1])) if match else {'ok':False,'error':result.stderr[-1500:] or 'Browser probe did not finish'}
                if data['ok'] and not (data['width']<700 if width==390 else data['width']>=1000):
                    data={'ok':False,'error':'Browser did not use the requested viewport size'}
                if not data['ok']:
                    print(name+' '+str(width)+': '+json.dumps(data,ensure_ascii=False),file=sys.stderr);return 1
                print(name+' '+str(data['width'])+'px: '+str(len(data['checks']))+' browser checks passed',flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
