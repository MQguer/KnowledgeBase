const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync(process.argv[2],'utf8'),cid=process.argv[3];
const data=JSON.parse(html.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
const nodes={},documentEvents={};class Element{
 constructor(tag){this.tag=tag;this.children=[];this.style={};this.value='';this.events={};this.contentWindow={};}
 set innerHTML(x){this.children=[];this.html=x;}get innerHTML(){return this.html||'';}
 appendChild(x){this.children.push(x);return x;}prepend(x){this.children.unshift(x);}
 setAttribute(k,v){this[k]=v;if(k==='id')nodes[v]=this;}
 getBoundingClientRect(){return this.rect||{top:100,bottom:140};}
 focus(){this.focused=true;}addEventListener(k,f){this.events[k]=f;}get childNodes(){return this.children;}
}
nodes['kb-data']={textContent:JSON.stringify(data)};
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]||(nodes[id]=new Element('div')),createElement:t=>new Element(t),createTextNode:t=>t,addEventListener:(k,f)=>documentEvents[k]=f,activeElement:null},location:{hash:''},window:{innerHeight:900,addEventListener(){}},console,alert(){},setTimeout(){}});
vm.runInContext(html.match(/<script>\s*([\s\S]*?)<\/script>/)[1],ctx);
const text=n=>typeof n==='string'?n:[n.textContent||'',n.innerHTML||'',...(n.children||[]).map(text)].join(' ');
vm.runInContext("setScene('todos')",ctx);
assert.equal(nodes.layout.className,'layout scene-todos','todo scene uses its own compact layout');
assert.equal(nodes.q.style.display,'none','todo search is integrated with its toolbar');
const statusPicker=nodes.filters.children.find(x=>x.className==='todo-control todo-status').children.find(x=>x.className==='choice-select');
assert(statusPicker,'todo status uses the integrated choice control');
const todoSearch=nodes.filters.children.find(x=>x.className==='todo-control todo-search').children.find(x=>x.tag==='input');
assert(todoSearch,'todo search is available beside the status filter');
todoSearch.value='no matching item';todoSearch.events.input();
assert(!text(nodes.list).includes('Which wording?'),'todo search filters the list');
todoSearch.value='';todoSearch.events.input();
assert.equal(nodes.filters.children.at(-1).className,'todo-actions','todo actions share the toolbar');
statusPicker.children[0].events.click();
assert.equal(statusPicker.children[1].hidden,false,'options expand inside the control');
statusPicker.children[1].children.find(x=>x.value==='all').events.click();
assert.equal(vm.runInContext('state.todoFilter',ctx),'all');
assert.equal(statusPicker.children[1].hidden,true);
assert(text(nodes.list).includes('Which wording?'));
assert(!text(nodes.list).includes('Synthetic decision'));
assert.equal(vm.runInContext('collectTodos().items.length',ctx),0);
vm.runInContext(`select(${JSON.stringify(cid)})`,ctx);
assert(text(nodes.detail).includes('待澄清问题'));
assert(text(nodes.detail).includes('用户确认'));
assert(nodes.detail.children.some(x=>x.className==='todo-detail-meta'),'todo source and status stay beside the title');
assert(!nodes.detail.children.some(x=>x.tag==='button'),'todo detail has no isolated default-style document button');
let prevented=false;documentEvents.keydown({key:'/',target:{tagName:'TEXTAREA'},preventDefault:()=>prevented=true});assert.equal(prevented,false,'typing a slash in an answer must not focus search');
nodes['todo-actor'].value='tester';
vm.runInContext(`state.todoForm[${JSON.stringify(cid)}]={action:'resolve',answer:'Use concise wording'};`,ctx);
let out=vm.runInContext('collectTodos()',ctx);assert.equal(out.items.length,1);assert(out.items[0].sourceHash);assert.equal(out.actor,'tester');
const draft=vm.runInContext('todoDraft()',ctx);ctx.saved=draft;
vm.runInContext(`state.todoForm[${JSON.stringify(cid)}]={action:null,answer:''};restoreTodoDraft(saved)`,ctx);
assert.equal(vm.runInContext('collectTodos().items[0].answer',ctx),'Use concise wording');
vm.runInContext("setScene('browse');setScene('todos')",ctx);assert.equal(vm.runInContext('collectTodos().items.length',ctx),1);
vm.runInContext("openReviews('draft')",ctx);
assert.equal(nodes.layout.className,'layout scene-review','review uses its full-width scene layout');
assert(nodes.filters.children.some(x=>x.className==='scene-tab on'),'review scenarios remain visible as compact tabs');
assert(nodes['review-frame'].srcdoc.includes('sessionId'));
assert(!nodes['review-frame'].srcdoc.includes('__DATA__'));
assert(!text(nodes.detail).includes('评审说明'),'review frame starts without a redundant help row');
const frameData=JSON.parse(nodes['review-frame'].srcdoc.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
assert.equal(frameData.items.length,data.reviewSessions[0].data.items.length);
assert.deepEqual(frameData.items.map(x=>x.bodyHtml),data.reviewSessions[0].data.items.map(x=>x.bodyHtml));
ctx.frame=nodes['review-frame'].contentWindow;ctx.reviewDraft={kind:'review-draft',sessionId:frameData.meta.sessionId,items:[],reviewer:'tester'};
vm.runInContext("receiveReviewDraft({source:frame,data:{kind:'kb-review-draft',draft:reviewDraft}});setScene('browse');openReviews('draft')",ctx);
const restoredFrameData=JSON.parse(nodes['review-frame'].srcdoc.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
assert.equal(restoredFrameData.initialDraft.reviewer,'tester');
const active=data.cards.find(c=>c.status==='active'&&c.type!=='requirement');
if(active){vm.runInContext(`reviewCard(${JSON.stringify(active.id)})`,ctx);const direct=JSON.parse(nodes['review-frame'].srcdoc.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);assert.equal(direct.initialCard,active.id);}
const reviewable=data.reviewSessions[0].data.items[0].cardId;
vm.runInContext(`{const card=DATA.cards.find(x=>x.id===${JSON.stringify(reviewable)});card.scope={...card.scope,products:['performance']};card.aliases=['legacy-id'];}`,ctx);
vm.runInContext(`select(${JSON.stringify(reviewable)})`,ctx);
assert.equal(nodes['detail-head'].children[1].className,'detail-review-action','review action belongs beside the card title');
const detailRows=nodes.detail.children[0].children;
const bodyRow=detailRows.findIndex(x=>x.className==='card-field'&&text(x.children[0]).includes('正文'));
assert(bodyRow>0,'card fields keep their own heading treatment');
assert.equal(detailRows[bodyRow].open,'open','card fields start expanded and can be collapsed');
assert(detailRows.findIndex(x=>x.className==='card-summary')<bodyRow,'summary precedes the card body');
const metaRow=detailRows.findIndex(x=>x.className==='card-meta');
assert(metaRow<bodyRow&&detailRows[metaRow].children.length===12,'metadata adds product and aliases before the body');
assert(/产品\s+performance/.test(text(detailRows[metaRow]))&&/别名\s+legacy-id/.test(text(detailRows[metaRow])));
for(const removed of ['适用范围','身份与生命周期','证据验证程度'])assert(!detailRows.some(x=>x.className==='card-field'&&text(x.children[0]).includes(removed)),removed+' is hidden from card detail');
vm.runInContext("setScene('documents')",ctx);assert(text(nodes.detail).includes('需求文档工作台'));
assert.equal(nodes.layout.className,'layout scene-documents');
vm.runInContext(`DATA.reworkQueue=[{cardId:${JSON.stringify(reviewable)},title:'示例保留卡片',status:'pending',feedback:[{by:'tester',comment:'补充影响说明'}]}];openReviews('rework')`,ctx);
const rework=nodes.detail.children.find(x=>x.className==='rework-card');
assert(rework&&text(rework).includes(reviewable),'feedback stays grouped with its card');
assert(rework.children[0].children.some(x=>x.className==='rework-open'),'open-card action shares the card heading');
assert.equal(rework.children[1].open,'open','feedback starts expanded');
const prompt=nodes.detail.children.find(x=>x.className==='rework-prompt');
assert(prompt&&prompt.children[1].events.click,'rework prompt has a copy action');
ctx.navigator={clipboard:{writeText:async value=>{ctx.copiedPrompt=value;}}};
prompt.children[1].events.click({currentTarget:prompt.children[1]}).then(()=>{
  assert.match(ctx.copiedPrompt,/批量复核并重建/);
  assert.equal(prompt.children[1].textContent,'已复制');
}).catch(error=>{console.error(error);process.exitCode=1;});
console.log('Offline workbench scenes, real review frame, todo export/resume: PASS');
