#!/usr/bin/env node
// Optional acceptance test. Only opens local pages in a temporary, offline profile.
const { chromium } = require('playwright-core');
const { pathToFileURL } = require('node:url');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const [file, output, mode='workbench'] = process.argv.slice(2);
if (!file) throw new Error('Usage: node layout.cjs <index.html> [artifacts] [workbench|guide|manual|report]');
const url = pathToFileURL(path.resolve(file)).href;
const sizes = [320, 390, 768, 1024, 1280, 1440];
const failures = [];
let rendered = 0;
async function inspect(page, label, size, theme) {
  await page.evaluate(() => document.fonts.ready);
  for (const frame of page.frames()) {
    const problems = await frame.evaluate(() => {
      const tooWide=[];
      if(document.documentElement.scrollWidth>innerWidth+1)tooWide.push('page '+document.documentElement.scrollWidth);
      const visible = el => el.checkVisibility({visibilityProperty:true}) && !el.closest('details:not([open]) > :not(summary)');
      for(const el of document.querySelectorAll('h1,h2,h3,main,aside,nav,button,.qa-row,#list,#detail,summary,.card,.source-text,.card-meta-item,.layout,.filters,.header,.prompt-row,.review-form-section,section,article')){
        if(!visible(el))continue;
        if(el.scrollWidth>el.clientWidth+2&&el.clientWidth)tooWide.push([el.tagName,el.id,el.className,el.clientWidth,el.scrollWidth,el.textContent.slice(0,18)]);
      }
      const controls=[...document.querySelectorAll('button,input:not([type=hidden]),textarea,summary,nav a')].filter(visible);
      for(let i=0;i<controls.length;i++){
        const a=controls[i].getBoundingClientRect();
        if(a.right>innerWidth+2||a.left< -2)tooWide.push(['edge',controls[i].textContent.slice(0,20)]);
        for(const other of controls.slice(i+1)){
          if(other.contains(controls[i])||controls[i].contains(other))continue;
          const b=other.getBoundingClientRect();
          if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>3&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>3)
            tooWide.push(['overlap',controls[i].textContent.slice(0,18),other.textContent.slice(0,18)]);
        }
      }
      return tooWide.slice(0,8);
    });
    if (problems.length) failures.push({label,size,theme,problems});
  }
  if(output && ([390,1280].includes(size)||failures.at(-1)?.size===size)){
    fs.mkdirSync(output,{recursive:true});
    await page.screenshot({path:path.join(output,label+'-'+size+'-'+theme+'.png'), fullPage:mode!=='workbench'});
  }
  rendered++;
}
async function workbench(page,w,t){
  await page.locator('#detail-head').waitFor();
  await inspect(page,'browse',w,t);
  for(const [scene, hash, ready] of [
    ['materials','materials/handbook','.source-text'],
    ['documents','documents/mobile-expenses','#detail .entry'],
    ['todos','todos','.todo-detail-meta'],
    ['maintenance','maintenance','.qa-row'],
    ['revisions','review/revisions','#review-frame'],
    ['proposal','review/requirements-pre','#review-frame'],
    ['empty','review/requirements','#detail .empty']
  ]){
    await page.goto(url+'#/'+hash);
    await page.locator(ready).first().waitFor();
    if(ready==='#review-frame')await page.waitForFunction(x=>document.querySelector('#review-frame')?.title.includes(x), scene==='revisions'?'修订':'预评审');
    if(ready==='#review-frame'){
      const inner=page.frameLocator('#review-frame');
      await inner.locator('#detail > h2').waitFor();
      const title=await inner.locator('#detail > h2').innerText();
      assert.ok(title.includes(scene==='revisions'?'电子发票':'移动端提交'),title);
    }
    if(scene==='materials')assert.equal(await page.locator('.source-text:visible').count(),2);
    if(scene==='todos'){
      const trigger=page.locator('.todo-status .choice-trigger');
      const before=await page.locator('#filters').boundingBox();
      await trigger.click();
      assert.deepEqual(await page.locator('#filters').boundingBox(), before);
      await trigger.press('Escape');
    }
    await inspect(page,scene,w,t);
  }
}
async function journey(page){
  await page.goto(url+'#/browse');
  await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>window.copied=text},configurable:true}));
  await page.getByText('复制引用',{exact:true}).click();
  assert.ok((await page.evaluate(()=>window.copied)).includes('demo/office/travel/overview'));
  await page.locator('#q').fill('数电票');
  const lead=page.locator('.material-lead');
  await lead.getByText(/电子发票/).first().waitFor();
  assert.equal(await page.locator('.material-lead').count(),1);
  await lead.locator('button').click();
  await page.waitForURL(/handbook\/v0002\/s-/);
  assert.ok((await page.locator('.source-text:visible').allTextContents()).some(text=>text.includes('数电票')));
  await page.locator('#q').fill('数电票');
  await page.locator('.resource-link').filter({hasText:'差旅手册/电子发票'}).waitFor();
  await page.locator('#q').fill('');
  await page.locator('#nav-browse').click();
  await page.locator('#q').fill('没有任');
  await page.locator('#q').fill('没有任何命中的陌生检索');
  await page.getByText('记录未命中问题',{exact:true}).click();
  await page.getByLabel('反馈说明').fill('需要补充未覆盖问题');
  const download=page.waitForEvent('download');
  await page.getByText('下载反馈并复制提示词',{exact:true}).click();
  const feedback=JSON.parse(fs.readFileSync(await (await download).path(),'utf8'));
  assert.equal(feedback.feedback.query,'没有任何命中的陌生检索');
  await page.locator('#nav-maintenance').click();
  assert.match(await page.locator('.qa-row').filter({hasText:'宠物寄养补贴'}).innerText(),/应无命中/);
  const first=page.locator('.qa-row').first();
  assert.match(await first.innerText(),/前 1 条应包含 电子发票/);
  await first.locator('summary').click();
  await first.getByLabel('实际回答').fill('需要原件');
  await first.getByLabel('核对人').fill('demo');
  await first.getByRole('button',{name:'核对结论'}).click();
  await first.getByRole('option',{name:'回答通过'}).click();
  const exported=page.waitForEvent('download');
  await first.getByText('下载核对记录并复制提示词').click();
  const record=JSON.parse(fs.readFileSync(await (await exported).path(),'utf8'));
  assert.equal(record.verdict,'pass');assert.equal(record.by,'demo');
  assert.equal(record.answer,'需要原件');assert.equal(record.fingerprint.length,64);
  await first.getByText('电子发票',{exact:true}).click();
  await page.locator('#detail-head').getByText('电子发票',{exact:true}).waitFor();
  await page.locator('.detail-review-action').click();
  const inner=page.frameLocator('#review-frame');
  await inner.locator('.review-question').first().waitFor();
  assert.ok((await inner.locator('.source-reading').allTextContents()).some(text=>text.includes('数电票')));
  await inner.locator('#review-comment').fill('保留意见');
  await inner.getByLabel('搜索评审卡片').fill('肯定没有这个卡片');
  await inner.getByText('当前没有匹配的评审项').waitFor();
  await inner.getByLabel('搜索评审卡片').fill('');
  assert.equal(await inner.locator('#review-comment').inputValue(),'保留意见');
  if (output && await page.evaluate(()=>JSON.parse(document.querySelector('#kb-data').textContent).meta.demo)) {
    // Only the synthetic example, in this test's temporary browser context.
    await inner.locator('#reviewer').fill('demo');
    await inner.locator('.seg.ok').click();
    await inner.locator('#review-comment').fill('模拟核验两版虚构手册');
    const checks=inner.locator('.checks input');
    assert.equal(await checks.count(),5);
    for (let i=0;i<5;i++)await checks.nth(i).check();
    const receiving=page.waitForEvent('download');
    await inner.locator('#download').click();
    const file=await receiving;
    const form=JSON.parse(fs.readFileSync(await file.path(),'utf8'));
    assert.equal(form.items.length,1);
    assert.equal(form.items[0].cardId,'demo/office/travel/invoice');
    assert.equal(form.items[0].action,'approve');
    await file.saveAs(path.join(output,'demo-decision.json'));
  }
  await page.locator('#nav-documents').click();
  await page.getByText('虚构示例 · 差旅手册',{exact:true}).click();
  await page.locator('#detail .choice-trigger').first().click();
  await page.locator('.choice-options').getByText('v0001',{exact:true}).click();
  await page.waitForURL(/handbook\/v0001$/);
  await page.locator('summary').filter({hasText:'差旅手册/电子发票'}).first().click();
  assert.ok(!(await page.locator('.source-text:visible').innerText()).includes('数电票'));
}
async function guide(page, width) {
  assert.ok(await page.locator('#zip').isVisible(),'离线说明默认展示本地准备方式');
  const firstLine=await page.locator('h1 span').evaluate(el=>el.offsetHeight/parseFloat(getComputedStyle(el).lineHeight));
  assert.ok(firstLine<1.1,'首页标题断行 '+width);
  await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>window.copied=text}}));
  for (const tab of await page.locator('[data-switcher] [aria-controls]').all()) {
    await tab.click();
    const id=await tab.getAttribute('aria-controls');
    const panel=page.locator('#'+id);
    assert.ok(await panel.isVisible());
    assert.equal(await tab.getAttribute('aria-pressed'),'true');
    assert.ok(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1),'内容溢出 '+id);
    if(id==='live'){
      await panel.locator('[data-show]').click();
      assert.ok(await page.locator('#preview').isVisible());
    }
    if(width>=768 && await panel.locator('.console').count()){
      const rows=await panel.locator('.console code').evaluate(el=>{
        const range=document.createRange();
        range.selectNodeContents(el);
        return new Set(Array.from(range.getClientRects(),rect=>Math.round(rect.top))).size;
      });
      assert.equal(rows,1,'安装命令换行 '+width+' '+id);
    }
    const copy=panel.locator('[data-copy]');
    if (await copy.count()){
      const target=await copy.getAttribute('data-copy');
      await copy.click();
      assert.equal(await page.evaluate(()=>window.copied),(await page.locator('#'+target).textContent()).trim());
    }
  }
}
(async()=>{
  const browser = await chromium.launch(process.env.KB_CHROME?{executablePath:process.env.KB_CHROME}:{channel:'chrome'});
  try{
    for(const theme of ['light','dark']){
      const page=await browser.newPage({offline:true,colorScheme:theme});
      page.on('pageerror',e=>failures.push({error:e.message}));
      page.setDefaultTimeout(4500);
      for(const width of sizes){
        await page.setViewportSize({width,height:width<600?844:900});
        await page.goto(url);
        if(mode==='workbench')await workbench(page,width,theme);
        else {
          await inspect(page,mode,width,theme);
          if(mode==='guide')await guide(page,width);
          if(mode==='manual'){
            const n=await page.locator('.sample').count();
            assert.ok(n>10);
            if(width<900)await page.locator('.mobile-toc summary').click();
            await page.getByRole('link',{name:/持续维护正式知识/}).first().click();
            assert.ok(decodeURI(page.url()).endsWith('#9-持续维护正式知识'));
          }
        }
      }
      if(mode==='workbench')await journey(page);
      await page.close();
    }
  } finally {
    await browser.close();
    console.log(JSON.stringify({mode,rendered,issueCount:failures.length,failures:failures.slice(0,12)},null,2));
  }
  if(failures.length)process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1;});
