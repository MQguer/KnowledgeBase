const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync(process.argv[2],'utf8'),cid=process.argv[3];
const data=JSON.parse(html.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
const nodes={},documentEvents={};class Element{
 constructor(tag){this.tag=tag;this.children=[];this.style={};this.value='';this.events={};this.contentWindow={};}
 set innerHTML(x){this.children=[];this.html=x;}get innerHTML(){return this.html||'';}
 appendChild(x){this.children.push(x);return x;}prepend(x){this.children.unshift(x);}
 setAttribute(k,v){this[k]=v;if(k==='id')nodes[v]=this;}
 focus(){this.focused=true;}addEventListener(k,f){this.events[k]=f;}get childNodes(){return this.children;}
}
nodes['kb-data']={textContent:JSON.stringify(data)};
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]||(nodes[id]=new Element('div')),createElement:t=>new Element(t),createTextNode:t=>t,addEventListener:(k,f)=>documentEvents[k]=f,activeElement:null},location:{hash:''},window:{addEventListener(){}},console,alert(){},setTimeout(){}});
vm.runInContext(html.match(/<script>\s*([\s\S]*?)<\/script>/)[1],ctx);
const text=n=>typeof n==='string'?n:[n.textContent||'',n.innerHTML||'',...(n.children||[]).map(text)].join(' ');
vm.runInContext("setScene('todos')",ctx);
assert(text(nodes.list).includes('Which wording?'));
assert(!text(nodes.list).includes('Synthetic decision'));
assert.equal(vm.runInContext('collectTodos().items.length',ctx),0);
vm.runInContext(`select(${JSON.stringify(cid)})`,ctx);
assert(text(nodes.detail).includes('待澄清问题'));
assert(text(nodes.detail).includes('用户确认'));
let prevented=false;documentEvents.keydown({key:'/',target:{tagName:'TEXTAREA'},preventDefault:()=>prevented=true});assert.equal(prevented,false,'typing a slash in an answer must not focus search');
nodes['todo-actor'].value='tester';
vm.runInContext(`state.todoForm[${JSON.stringify(cid)}]={action:'resolve',answer:'Use concise wording'};`,ctx);
let out=vm.runInContext('collectTodos()',ctx);assert.equal(out.items.length,1);assert(out.items[0].sourceHash);assert.equal(out.actor,'tester');
const draft=vm.runInContext('todoDraft()',ctx);ctx.saved=draft;
vm.runInContext(`state.todoForm[${JSON.stringify(cid)}]={action:null,answer:''};restoreTodoDraft(saved)`,ctx);
assert.equal(vm.runInContext('collectTodos().items[0].answer',ctx),'Use concise wording');
vm.runInContext("setScene('browse');setScene('todos')",ctx);assert.equal(vm.runInContext('collectTodos().items.length',ctx),1);
vm.runInContext("openReviews('draft')",ctx);
assert(nodes['review-frame'].srcdoc.includes('sessionId'));
assert(!nodes['review-frame'].srcdoc.includes('__DATA__'));
assert(text(nodes.detail).includes('知识草稿'));
const frameData=JSON.parse(nodes['review-frame'].srcdoc.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
assert.equal(frameData.items.length,data.reviewSessions[0].data.items.length);
assert.deepEqual(frameData.items.map(x=>x.bodyHtml),data.reviewSessions[0].data.items.map(x=>x.bodyHtml));
ctx.frame=nodes['review-frame'].contentWindow;ctx.reviewDraft={kind:'review-draft',sessionId:frameData.meta.sessionId,items:[],reviewer:'tester'};
vm.runInContext("receiveReviewDraft({source:frame,data:{kind:'kb-review-draft',draft:reviewDraft}});setScene('browse');openReviews('draft')",ctx);
const restoredFrameData=JSON.parse(nodes['review-frame'].srcdoc.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
assert.equal(restoredFrameData.initialDraft.reviewer,'tester');
const active=data.cards.find(c=>c.status==='active'&&c.type!=='requirement');
if(active){vm.runInContext(`reviewCard(${JSON.stringify(active.id)})`,ctx);const direct=JSON.parse(nodes['review-frame'].srcdoc.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);assert.equal(direct.initialCard,active.id);}
vm.runInContext("setScene('documents')",ctx);assert(text(nodes.detail).includes('需求文档工作台'));
console.log('Offline workbench scenes, real review frame, todo export/resume: PASS');
