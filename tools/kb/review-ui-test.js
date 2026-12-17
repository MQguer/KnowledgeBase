// Exercise the real page script with a small DOM adapter; no browser dependency.
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const source = fs.readFileSync(process.argv[2], 'utf8').match(/<script>\s*([\s\S]*?)<\/script>/)[1];
class Element {
  constructor() { this.children=[]; this.checked=false; this.disabled=false; this.value='owner'; this.style={}; this.textContent=''; this.className=''; }
  set innerHTML(value) { this.children=[];this.html=value; }
  get innerHTML() { return this.html||''; }
  setAttribute(k,v) { if(k==='checked'||k==='disabled') this[k]=true; else this[k]=v; }
  appendChild(x) { this.children.push(x); }
  contains(x) { return this===x||this.children.some(c=>c&&typeof c.contains==='function'&&c.contains(x)); }
  getBoundingClientRect() { return this.rect||{top:100,bottom:140,left:20,width:200}; }
  addEventListener(name,fn) { this.events=this.events||{};this.events[name]=fn; }
  focus() {}
  click() {}
}
const nodes = {};
const store = {};
const windowEvents={},headerMenus=[];
const context = vm.createContext({
  document:{createElement:()=>new Element(),createTextNode:x=>x,querySelectorAll:()=>headerMenus.filter(menu=>menu.open),
    getElementById:id=>nodes[id]||(nodes[id]=new Element())},
  window:{innerHeight:900,addEventListener:(name,fn)=>{const previous=windowEvents[name];windowEvents[name]=(...args)=>{if(previous)previous(...args);fn(...args);};}},
  localStorage:{getItem:k=>Object.prototype.hasOwnProperty.call(store,k)?store[k]:null,
    setItem:(k,v)=>{store[k]=String(v);},removeItem:k=>{delete store[k];},
    get length(){return Object.keys(store).length;},key:i=>Object.keys(store)[i]??null},
  navigator:{clipboard:{writeText:async()=>{}}},
  URL:{createObjectURL:()=>'blob:x',revokeObjectURL:()=>{}},
  Blob:function(){},
  indexedDB:undefined,
  console, setTimeout:(fn)=>{try{fn();}catch(e){}}, clearTimeout:()=>{}, alert:()=>{}
});
const data={meta:{sessionId:'test',cards:2,lint:{errors:0,warnings:0},generatedAt:'2026-01-01T00:00:00'},items:[{cardId:'one',checks:{evidence:true,sections:true,refs:true,scope:true,forbiddenPatterns:true},issues:[]},{cardId:'two',checks:{},issues:[]}]};
nodes['kb-data']=new Element();nodes['kb-data'].textContent=JSON.stringify(data);
for (const it of data.items) Object.assign(it,{diff:{text:'无差异'},type:'concept',status:'draft',title:it.cardId});
nodes['kb-data'].textContent=JSON.stringify(data);
vm.runInContext(source,context);
assert.equal(vm.runInContext('state.sel',context),'one','first item is readable without an extra click');
assert.equal(vm.runInContext('collect().items.length',context),0,'opening a card does not decide a review');
vm.runInContext("state.query='two';renderList(true)",context);
assert.equal(vm.runInContext('state.sel',context),'two','filters select the first remaining match');
vm.runInContext("state.query='';renderList(true)",context);
vm.runInContext("Object.assign(DATA.items[0],{title:'示例',path:'cards/one.md',type:'rule',status:'draft',revision:1,domain:'perf',module:'assess',owner:'owner',summary:'简要说明',bodyHtml:'<p>正文</p>',diff:{text:'无差异'},sourceState:{unresolved:[{ref:'Unknown#test'}]},aggregation:{tree:[{id:'contained',title:'包含需求',type:'requirement',status:'draft',workStatus:'open',requirementStage:'proposal',children:[]}],members:[{id:'linked',title:'关联模块',type:'module',status:'active',relation:'involves'}]}});state.sel='one';renderDetail()",context);
assert.match(vm.runInContext("reviewSection('空', el('ul',{}))",context).children[1].className,/empty/,'empty review sections hide the record body');
assert.match(vm.runInContext("reviewFold('空', el('pre',{},''))",context).children[1].className,/empty/,'empty review folds hide the record body');
assert.doesNotMatch(vm.runInContext("reviewSection('有', el('ul',{},'x'))",context).children[1].className,/empty/,'review sections with content keep the body');
const detail=nodes.detail;
// Both views share the same native details tree, with independently expandable branches.
const relationTree=vm.runInContext("containmentTree([{id:'p',title:'父模块',type:'module',status:'active',children:[{id:'c',title:'子模块',children:[{id:'leaf',title:'规则',children:[]}]}]}])",context);
const branch=relationTree.children[1].children[0].children[0];
assert.equal(branch.open,true,'first level starts expanded');
const nested=branch.children[1].children[0].children[0];
assert.equal(nested.open,false,'deeper levels start collapsed');
relationTree.children[0].children[0].events.click();assert.equal(nested.open,true);
relationTree.children[0].children[1].events.click();assert.equal(branch.open,false);assert.equal(nested.open,false);

// Navigation preserves parent edges and expansion state across selection renders.
const navItems=[{id:'p',title:'父',relations:[{type:'contains',targetId:'c'}]},{id:'c',title:'子',relations:[]}];
context.navItems=navItems;
const nav=vm.runInContext("cardNavigation(navItems,'id',c=>el('button',{},c.title))",context);
assert.equal(nav.children.length,1,'children are nested, not repeated as roots');
const navRoot=nav.children[0],navToggle=navRoot.children[0].children[0];
assert.equal(navRoot.children[1].children.length,1);
assert.equal(navRoot.children[1].hidden,false);
navToggle.events.click();assert.equal(navRoot.children[1].hidden,true);
const rerendered=vm.runInContext("cardNavigation(navItems,'id',c=>el('button',{},c.title))",context);
assert.equal(rerendered.children[0].children[1].hidden,true,'collapse survives rerender');
context.navItems=[navItems[1]];
assert.equal(vm.runInContext("cardNavigation(navItems,'id',c=>el('button',{},c.title))",context).children.length,1,'filtered children remain reachable');
context.navItems=[{id:'a',relations:[{type:'contains',targetId:'b'}]},{id:'b',relations:[{type:'contains',targetId:'a'}]}];
assert.equal(vm.runInContext("cardNavigation(navItems,'id',c=>el('button',{},c.id))",context).children.length,1,'cycles remain reachable without infinite recursion');
context.navItems=[{id:'a',relations:[{type:'contains',targetId:'c'}]},{id:'b',relations:[{type:'contains',targetId:'c'}]},navItems[1]];
const shared=vm.runInContext("cardNavigation(navItems,'id',c=>el('button',{},c.title||c.id))",context);
assert.equal(shared.children.length,2,'shared children appear under both parents');
assert.equal(shared.children[0].children[1].children.length,1);
assert.equal(shared.children[1].children[1].children.length,1);

const menu=new Element();menu.open=true;headerMenus.push(menu);
windowEvents.pointerdown({target:menu});assert.equal(menu.open,true,'clicking inside a header menu keeps it open');
windowEvents.pointerdown({target:new Element()});assert.equal(menu.open,false,'clicking outside closes header menus');
menu.open=true;windowEvents.keydown({key:'Escape'});assert.equal(menu.open,false,'Escape closes header menus');

const relationLabel=vm.runInContext("relatedCards([{id:'linked',title:'关联规则',type:'rule',status:'active'},{id:'pre',title:'关联需求',type:'requirement',status:'draft',workStatus:'open',requirementStage:'proposal'}])",context);
const renderedText=n=>typeof n==='string'?n:[n.textContent||'',...(n.children||[]).map(renderedText)].join(' ');
assert(renderedText(relationLabel).includes('规则 · 正式'),'related members translate both type and status');
assert(renderedText(relationLabel).includes('需求 · 草稿 · 待预评审'),'related requirements show their actual lifecycle stage');
const containedLabel=vm.runInContext("containmentTree([{id:'pre',title:'包含需求',type:'requirement',status:'draft',workStatus:'open',requirementStage:'proposal',children:[]}])",context);
assert.equal(relationLabel.className,containedLabel.className,'related and contained cards share the same presentation');
assert(renderedText(containedLabel).includes('需求 · 草稿 · 待预评审'));

const meta=detail.children.find(x=>x.className==='review-card-meta');
assert.equal(meta.children.length,3,'review metadata keeps its fields plus the full-width summary row');
const summary=meta.children.at(-1);
assert.equal(summary.className,'review-meta-item review-meta-summary','the summary row spans both metadata columns');
assert.equal(summary.children[0].children[0],'摘要','summary keeps its field label');
assert.equal(summary.children[1].children[0],'简要说明','summary stays with the metadata table');
const unresolved=detail.children.find(x=>x.className==='review-section review-fold'&&x.children[0].children[0]==='尚未定位的来源 · 1');
assert(unresolved,'unresolved sources use the shared section style');
assert.equal(unresolved.open,undefined,'unresolved sources stay collapsed');
const evidence=detail.children.find(x=>x.className==='review-section review-fold'&&x.children[0].children[0]==='查看适用范围、引用与证据');
assert(evidence,'scope, refs and evidence use the shared section style');
const diffSection=detail.children.findIndex(x=>x.className==='review-section'&&x.children[0].children[0]==='变更对比');
const unresolvedIndex=detail.children.indexOf(unresolved),evidenceIndex=detail.children.indexOf(evidence);
assert(diffSection<unresolvedIndex,'auxiliary disclosures follow the readable sections');
assert.equal(unresolvedIndex,detail.children.length-3,'unresolved sources sit before scope and the conclusion');
assert.equal(evidenceIndex,detail.children.length-2,'scope and evidence sit right before the conclusion');
assert.equal(detail.children.at(-1).className,'reviewbox','the review conclusion stays last');
const bodySection=detail.children.find(x=>x.className==='review-section'&&x.children[0].children[0]==='正文');
assert.equal(bodySection.open,'open','review card fields start expanded and can be collapsed');
assert.equal(bodySection.children[1].className,'review-section-body plain','long-form body keeps a flat layout without the record rule');
const containedSection=detail.children.find(x=>x.children?.[0]?.children?.[0]==='包含关系');
const relatedSection=detail.children.find(x=>x.children?.[0]?.children?.[0]==='关联成员');
assert.equal(containedSection.children[1].className,relatedSection.children[1].className,'contained and related fields have identical body styles');
assert.equal(containedSection.children[1].children[0].className,relatedSection.children[1].children[0].className,'both fields render shared card rows');
assert(renderedText(relatedSection).includes('模块 · 正式'));
const lintSection=detail.children.find(x=>x.className==='review-section'&&x.children[0].children[0]==='知识质量检查');
assert(lintSection,'quality checks use the user-facing field name');
assert.equal(lintSection.children[1].className,'review-section-body','quality checks use the standard field body even with no issues');
assert.equal(detail.children.find(x=>x.className==='reviewbox').children.filter(x=>x.className==='review-form-section').length,3,'review form keeps its three aligned sections');
vm.runInContext("DATA.items[0].issues=[{severity:'error',rule:'KB-TEST',message:'补充来源'}];renderDetail()",context);
const qualityWithIssues=detail.children.find(x=>x.children?.[0]?.children?.[0]==='知识质量检查');
assert.equal(qualityWithIssues.children[1].className,lintSection.children[1].className,'quality checks keep the same field style with and without issues');
assert(renderedText(qualityWithIssues).includes('错误'));assert(renderedText(qualityWithIssues).includes('补充来源'));
vm.runInContext("DATA.items[0].issues=[];renderDetail()",context);
let chosen='';context.onChoice=value=>{chosen=value;};
const picker=vm.runInContext("choicePicker([['all','全部'],['filled','已填写']],'all',onChoice,'填写进度')",context);
picker.children[0].events.click();
assert.equal(picker.children[1].hidden,false,'options are integrated below the trigger');
assert.equal(picker.children[1].style.top,'139px','menu is anchored in viewport coordinates');
assert.equal(picker.children[1].style.width,'200px','menu matches the trigger width');
assert.equal(picker.className,'choice-select open','opening the menu does not change the control height');
picker.children[1].children[1].events.click();
assert.equal(chosen,'filled');assert.equal(picker.children[1].hidden,true);
picker.rect={top:790,bottom:830};picker.children[0].events.click();
assert.equal(picker.className,'choice-select open up','menu opens upward when there is no space below');
const second=vm.runInContext("choicePicker([['a','A']],'a',onChoice,'另一项')",context);
second.children[0].events.click();
assert.equal(picker.children[1].hidden,true,'only one menu may be open');
windowEvents.pointerdown({target:new Element()});assert(second.children[1].hidden,'outside click dismisses the menu');
second.children[0].events.click();windowEvents.scroll({target:second.children[1]});
assert.equal(second.children[1].hidden,false,'scrolling options keeps the menu open');
windowEvents.scroll({target:new Element()});assert(second.children[1].hidden,'scrolling the surrounding page closes its menu');
second.children[0].events.click();windowEvents.resize();assert(second.children[1].hidden,'resize closes the menu');
assert.equal(vm.runInContext('collect().items.length',context),0,'unreviewed cards must not be exported');
assert.equal(vm.runInContext("el('input',{checked:false}).checked",context),false);
assert.equal(vm.runInContext("el('button',{disabled:false}).disabled",context),false);
vm.runInContext("state.form.one.action='approve'",context);
assert.equal(vm.runInContext('collect().items.length',context),1);
console.log('review UI: PASS');

vm.runInContext("Object.assign(DATA.items[0],{type:'requirement',reviewPhase:'pre',analysis:{hash:'basis',findings:[{id:'scope',text:'Confirm boundary',blocking:true,verification:'pending',evidence:[],history:[],stale:false}]}});initForm();state.sel='one';renderDetail()",context);
const tree=n=>[n,...(n.children||[]).filter(x=>typeof x==='object').flatMap(tree)];
const findingControls=tree(nodes.detail).find(n=>n.className==='finding-controls');
assert(findingControls,'pre-review findings use the shared review page');
const reasonInput=findingControls.children[1];reasonInput.value='User confirmed boundary';reasonInput.events.input();
const findingPicker=findingControls.children[0];findingPicker.children[0].events.click();findingPicker.children[1].children.find(n=>n.value==='accept').events.click();
assert.equal(vm.runInContext("state.form.one.findings.scope.reason",context),'User confirmed boundary','choosing a verdict preserves the reason entered first');
assert.equal(vm.runInContext("findingsReady(DATA.items[0],state.form.one)",context),true);
context.preDraft=vm.runInContext('reviewDraft()',context);vm.runInContext('initForm();restoreReviewDraft(preDraft)',context);
assert.equal(vm.runInContext('state.form.one.findings.scope.verdict',context),'accept','finding verdicts survive draft resume');
vm.runInContext("DATA.items[0].type='rule';delete DATA.items[0].analysis;delete DATA.items[0].reviewPhase;initForm()",context);

vm.runInContext("DATA.items.push({cardId:'request',type:'requirement',checks:{acceptance:false,membership:false}});initForm()",context);
assert.equal(vm.runInContext("checksFor(DATA.items[2]).includes('acceptance') && checksFor(DATA.items[2]).includes('membership')",context),true);
assert.equal(vm.runInContext("state.form.request.checks.membership",context),false);
assert.equal(vm.runInContext("state.form.request.action",context),null);

// Human draft resume never selects untouched cards and rejects changed evidence.
vm.runInContext("DATA.meta={sessionId:'test',cards:3,lint:{errors:0,warnings:0},generatedAt:'2026-01-01T00:00:00'};DATA.items[2].issues=[];state.form.one.action='needsChange';state.form.one.comment='Clarify scope'",context);
const draft=vm.runInContext('reviewDraft()',context);context.savedDraft=draft;
vm.runInContext('initForm();restoreReviewDraft(savedDraft)',context);
assert.equal(vm.runInContext('collect().items.length',context),1);
assert.equal(vm.runInContext('state.form.one.comment',context),'Clarify scope');
vm.runInContext("initForm();DATA.items[0].sourceHash='changed';restoreReviewDraft(savedDraft)",context);
assert.equal(vm.runInContext('collect().items.length',context),0);
console.log('review draft resume and changed-source rejection: PASS');

vm.runInContext("initForm();state.form.one.action='reject';state.form.one.disposition='retain';state.form.one.comment='请补充实际依据'",context);
assert.equal(vm.runInContext('collect().dispositionRequired',context),true);
assert.equal(vm.runInContext('collect().items[0].disposition',context),'retain');
context.savedDisposition=vm.runInContext('reviewDraft()',context);
vm.runInContext('initForm();restoreReviewDraft(savedDisposition)',context);
assert.equal(vm.runInContext('state.form.one.disposition',context),'retain');
console.log('review retain/delete disposition export and resume: PASS');

// Export state chip, autosave to localStorage and automatic restore on reload.
vm.runInContext("DATA.items[0].sourceHash='';initForm();state.form.one.action='approve';markChanged()",context);
assert.equal(vm.runInContext('state.dirty',context),true,'filling must mark dirty');
assert.match(vm.runInContext("document.getElementById('export-state').textContent",context),/未导出/,'unexported state must warn');
assert.ok(store[vm.runInContext('AUTOSAVE_KEY',context)],'autosave payload must reach localStorage');
vm.runInContext('initForm()',context);
assert.equal(vm.runInContext('collect().items.length',context),0,'form reset before restore');
vm.runInContext('restoreAutosave()',context);
assert.equal(vm.runInContext("state.form.one.action",context),'approve','autosave restore must recover the decision');
assert.equal(vm.runInContext('state.dirty',context),true,'restored draft still counts as unsaved');
vm.runInContext("DATA.meta.sessionId='rebuilt-session';initForm();restoreAutosave()",context);
assert.equal(vm.runInContext('state.form.one.action',context),'approve','autosave must survive a rebuilt review page');
// Legacy drafts keyed by the old session id must also be picked up after a rebuild.
const legacyKey='kb-review-autosave:test';
store[legacyKey]=JSON.stringify({kind:'review-autosave',sessionId:'test',items:[{cardId:'one',fingerprint:vm.runInContext("itemFingerprint(DATA.items.find(x=>x.cardId==='one'))",context),action:'reject',disposition:'delete',checks:{},comment:'legacy'}]});
delete store[vm.runInContext('AUTOSAVE_KEY',context)];
vm.runInContext("initForm();restoreAutosave()",context);
assert.equal(vm.runInContext('state.form.one.comment',context),'legacy','legacy session-keyed draft must be recoverable');
vm.runInContext("initForm();state.form.one.action='approve';",context);
console.log('review autosave and export state: PASS');

// Clicking the already-selected conclusion clears it back to unfilled.
vm.runInContext("initForm();state.form.one.action='approve'",context);
assert.equal(vm.runInContext("setAction(state.form.one,'approve')",context),null,'re-click clears the conclusion');
assert.equal(vm.runInContext('state.form.one.action',context),null);
assert.equal(vm.runInContext("setAction(state.form.one,'reject')",context),'reject');
assert.equal(vm.runInContext("setAction(state.form.one,'needsChange')",context),'needsChange');
console.log('review conclusion toggle: PASS');

(async () => {
  // Supported browser: write straight into the remembered directory, same name overwritten.
  const handle = {
    name: 'exports', written: null, names: [],
    queryPermission: async () => 'granted',
    requestPermission: async () => 'granted',
    getFileHandle: async (name) => {
      handle.names.push(name);
      return { createWritable: async () => ({ write: async (data) => { handle.written = data; }, close: async () => {} }) };
    }
  };
  context.window.showDirectoryPicker = async () => handle;
  context.navigator.clipboard.writeText=async value=>{context.copiedPrompt=value;};
  vm.runInContext("state.form.one.action='approve';state.dirty=true",context);
  await vm.runInContext('submitExport()',context);
  assert.deepEqual(handle.names,['review-'+vm.runInContext('DATA.meta.sessionId',context)+'.json'],'export file name must carry the session id');
  assert.ok(handle.written,'review payload must be written');
  assert.equal(JSON.parse(handle.written).items.length,1);
  assert.equal(vm.runInContext('state.dirty',context),false,'successful export clears dirty flag');
  assert.match(vm.runInContext("document.getElementById('export-state').textContent",context),/已导出/);
  assert.ok(!nodes['export-state'].textContent.includes('review-'),'export status stays concise');
  const result=nodes['export-result'];
  assert.equal(result.hidden,false,'successful export shows the result');
  const dismiss=result.children.find(x=>x.className==='export-result-actions').children.find(x=>x.className==='dismiss');
  dismiss.events.click();
  assert.equal(result.hidden,true,'result banner can be dismissed');
  vm.runInContext("DATA.meta.purpose='requirements'",context);
  await vm.runInContext('submitExport()',context);
  assert.match(context.copiedPrompt,/^请应用需求提测评审结果：.*review-rebuilt-session\.json$/,'requirement review copies a clear apply prompt');
  vm.runInContext("DATA.meta.purpose=null",context);
  console.log('review export writes into selected directory: PASS');
  vm.runInContext("state.form.one.comment='new comment after export';markChanged()",context);
  assert.equal(vm.runInContext('state.dirty',context),true);
  assert.match(nodes['export-state'].textContent,/未导出/,'editing after export must not claim the current form is exported');
  await vm.runInContext('submitExport()',context);
  assert.equal(result.hidden,false,'next export can show the result again');
  nodes.reviewer.value='changed-reviewer';nodes.reviewer.events.input();
  assert.equal(vm.runInContext('state.dirty',context),true,'reviewer edits must be tracked');
  assert.match(nodes['export-state'].textContent,/未导出/);
  assert.equal(JSON.parse(store[vm.runInContext('AUTOSAVE_KEY',context)]).reviewer,'changed-reviewer');


  // Edits while the filesystem is writing remain dirty; the export is a snapshot.
  let unblockWrite,notifyWrite;
  const blocked=new Promise(resolve=>unblockWrite=resolve);
  const started=new Promise(resolve=>notifyWrite=resolve);
  handle.getFileHandle=async()=>({createWritable:async()=>({write:async text=>{handle.written=text;notifyWrite();await blocked;},close:async()=>{}})});
  vm.runInContext("state.form.one.comment='snapshot comment';markChanged()",context);
  const writing=vm.runInContext('submitExport()',context);await started;
  vm.runInContext("state.form.one.comment='new pending comment';state.form.one.checks.evidence=false;markChanged()",context);
  unblockWrite();await writing;
  assert.equal(JSON.parse(handle.written).items[0].comment,'snapshot comment');
  assert.equal(JSON.parse(handle.written).items[0].checks.evidence,true);
  assert.equal(vm.runInContext('state.dirty',context),true,'writing an older snapshot must not clear newer edits');
  assert.match(nodes['export-state'].textContent,/未导出/);
  vm.runInContext("state.form.one.checks.evidence=true;markChanged()",context);

  // Unsupported browser: fall back to a download instead of failing silently.
  delete context.window.showDirectoryPicker;
  vm.runInContext("state.dirty=true;state.exportedAt=''",context);
  await vm.runInContext('submitExport()',context);
  assert.equal(vm.runInContext('state.fsaUnsupported',context),true,'missing picker must be recorded');
  assert.match(context.copiedPrompt,/请应用评审结果：刚下载的/,'download fallback also copies an apply prompt');
  assert.equal(vm.runInContext('state.dirty',context),true,'download fallback must not clear dirty flag');
  console.log('review export graceful download fallback: PASS');
})().catch((error) => { console.error(error); process.exit(1); });


vm.runInContext("DATA.items[0].aggregation={tree:[{id:'nested',title:'包含子卡',type:'module',status:'active',children:[]}],members:[]};renderDetail()",context);
assert(nodes.detail.children.some(x=>x.children?.[0]?.children?.[0]==='包含关系'),'review renders containment for ordinary card types too');
