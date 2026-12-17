// Run the actual offline viewer script against a minimal local DOM.
const fs=require('fs'), vm=require('vm'), assert=require('assert');
const html=fs.readFileSync(process.argv[2],'utf8');
const source=html.match(/<script>\s*([\s\S]*?)<\/script>/)[1];
const data=JSON.parse(html.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
class Element {
  constructor(tag='div'){this.tag=tag;this.children=[];this.style={};this.value='';}
  set innerHTML(v){this.children=[];this.html=v;}
  get innerHTML(){return this.html||'';}
  setAttribute(k,v){this[k]=v;}
  appendChild(x){this.children.push(x);return x;}
  prepend(x){this.children.unshift(x);}
  get childNodes(){return this.children;}
  addEventListener(){}
}
const nodes={};nodes['kb-data']=new Element();nodes['kb-data'].textContent=JSON.stringify(data);
const context=vm.createContext({document:{createElement:t=>new Element(t),createTextNode:x=>x,
  getElementById:id=>nodes[id]||(nodes[id]=new Element()),addEventListener(){}},
  location:{hash:''},window:{addEventListener(){}},console});
vm.runInContext(source,context);
const [parent,leaf,req]=process.argv.slice(3);
const text=n=>typeof n==='string'?n:[n.textContent||'',n.innerHTML||'',...(n.children||[]).map(text)].join(' ');
vm.runInContext(`select(${JSON.stringify(parent)})`,context);
assert(text(nodes.detail).includes('模块成员'));
assert(text(nodes.detail).includes('需求关联与子需求')===false);
assert(text(nodes.detail).includes('所属模块 / 涉及需求'));
vm.runInContext(`select(${JSON.stringify(leaf)})`,context);
assert(text(nodes.detail).includes('所属模块 / 涉及需求'));
vm.runInContext(`select(${JSON.stringify(req)})`,context);
assert(text(nodes.detail).includes('需求关联与子需求'));
vm.runInContext("state.workStatuses.add('closed');renderList()",context);
assert(text(nodes.list).includes('没有匹配'));
vm.runInContext("state.workStatuses.clear();state.workStatuses.add('open');renderList()",context);
assert(text(nodes.list).includes('req'));
console.log('aggregate viewer UI: PASS');

vm.runInContext('renderMaintenance()',context);
assert(text(nodes.detail).includes('维护与复测'));
assert(text(nodes.detail).includes('问题复测'));
assert(text(nodes.detail).includes('反馈与知识缺口'));
vm.runInContext(`DATA.cards.find(c=>c.id===${JSON.stringify(parent)}).pendingRevision={path:'revisions/example/card.md',bodyHtml:'<p>Revised scope</p>',revision:2};select(${JSON.stringify(parent)})`,context);
assert(text(nodes.detail).includes('待审修订稿'));
assert(!text(nodes.detail).includes('证据验证程度'));
