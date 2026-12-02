// Exercise the shipped offline workbench without adding browser dependencies.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync(process.argv[2],'utf8');
const data=JSON.parse(html.match(/<script id="kb-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
class Element{
  constructor(tag){this.tag=tag;this.children=[];this.style={};this.value='';}
  set innerHTML(x){this.children=[];this.html=x;}get innerHTML(){return this.html||'';}
  appendChild(x){this.children.push(x);return x;}setAttribute(k,v){this[k]=v;}
  addEventListener(){}prepend(x){this.children.unshift(x);}
}
const nodes={'kb-data':{textContent:JSON.stringify(data)}};
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]||(nodes[id]=new Element('div')),createElement:t=>new Element(t),createTextNode:t=>t,addEventListener(){}},location:{hash:''},window:{addEventListener(){}},console});
vm.runInContext(html.match(/<script>\s*([\s\S]*?)<\/script>/)[1],ctx);
vm.runInContext('renderDocuments()',ctx);
const text=n=>typeof n==='string'?n:[n.textContent||'',n.innerHTML||'',...(n.children||[]).map(text)].join(' ');
assert(text(nodes.detail).includes('demo'));
assert(text(nodes.detail).includes('待用户处理'));
assert(text(nodes.detail).includes('需求清洗稿'));
assert(text(nodes.detail).includes('历史版本'));
console.log('PRD workbench UI: PASS');
