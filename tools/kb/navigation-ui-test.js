// Run the shipped page script and exercise its actual left navigation.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const [file,parent,child,leaf]=process.argv.slice(2),html=fs.readFileSync(file,'utf8');
const data=JSON.parse(html.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
const nodes={};class Element{
 constructor(tag='div'){this.tag=tag;this.children=[];this.style={};this.events={};this.value='';this.className='';this.textContent='';this.contentWindow={};}
 set innerHTML(x){this.children=[];this.html=x;}get innerHTML(){return this.html||'';}
 appendChild(x){this.children.push(x);return x;}prepend(x){this.children.unshift(x);}
 setAttribute(k,v){this[k]=v;if(k==='id')nodes[v]=this;}
 addEventListener(k,f){this.events[k]=f;}focus(){}click(){}
 contains(x){return this===x||this.children.some(c=>c?.contains?.(x));}
 getBoundingClientRect(){return {top:100,bottom:140,left:20,width:200};}
 get childNodes(){return this.children;}
}
nodes['kb-data']={textContent:JSON.stringify(data)};
const context=vm.createContext({document:{createElement:t=>new Element(t),createTextNode:t=>t,getElementById:id=>nodes[id]||(nodes[id]=new Element()),addEventListener(){},querySelectorAll:()=>[]},
 window:{innerHeight:900,addEventListener(){}},location:{hash:''},localStorage:{getItem:()=>null,setItem(){},removeItem(){},length:0},console,alert(){},setTimeout(){},clearTimeout(){},indexedDB:undefined});
vm.runInContext(html.match(/<script>\s*([\s\S]*?)<\/script>/)[1],context);
const all=n=>[n,...(n.children||[]).filter(c=>typeof c==='object').flatMap(all)];
const text=n=>typeof n==='string'?n:[n.textContent||'',...(n.children||[]).map(text)].join(' ');
const run=code=>vm.runInContext(code,context);
run(`select(${JSON.stringify(parent)})`);
let forest=nodes.list.children.find(n=>n.className==='nav-tree');assert(forest,'the real page uses shared card navigation');
const branch=all(forest).find(n=>n.className?.includes('nav-parent')&&text(n.children[0]).includes(parent));assert(branch,'parent is a branch');
assert(text(branch.children[1]).includes(child));assert(text(branch.children[1]).includes(leaf));
const toggle=branch.children[0].children[0];toggle.events.click();assert(branch.children[1].hidden);
run(`select(${JSON.stringify(parent)})`);
forest=nodes.list.children.find(n=>n.className==='nav-tree');
assert(all(forest).find(n=>n.className?.includes('nav-parent')&&text(n.children[0]).includes(parent)).children[1].hidden,'selection preserves collapsed state');
run(`select(${JSON.stringify(leaf)})`);assert(text(nodes.detail).includes('navigation leaf'),'leaf opens its own detail');
if(data.items){
 run(`state.query=${JSON.stringify(leaf)};renderList()`);
 assert(text(nodes.list).includes(leaf));assert(!text(nodes.list).includes(parent),'filtered-out ancestors are not silently reintroduced');
 assert(data.items.every(i=>i.reviewPhase===data.items[0].reviewPhase),'stage-specific review data stays isolated');
}
console.log('Actual page navigation: PASS');
