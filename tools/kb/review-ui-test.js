// Exercise the real page script with a small DOM adapter; no browser dependency.
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const source = fs.readFileSync(process.argv[2], 'utf8').match(/<script>\s*([\s\S]*?)<\/script>/)[1];
class Element {
  constructor() { this.children=[]; this.checked=false; this.disabled=false; this.value='owner'; this.style={}; }
  setAttribute(k,v) { if(k==='checked'||k==='disabled') this[k]=true; else this[k]=v; }
  appendChild(x) { this.children.push(x); }
  addEventListener() {}
}
const nodes = {};
const context = vm.createContext({document:{createElement:()=>new Element(),createTextNode:x=>x,
  getElementById:id=>nodes[id]||(nodes[id]=new Element())}, console, setTimeout:()=>{}, alert:()=>{}});
const data={meta:{sessionId:'test'},items:[{cardId:'one',checks:{evidence:true,sections:true,refs:true,scope:true,forbiddenPatterns:true},issues:[]},{cardId:'two',checks:{},issues:[]}]};
nodes['kb-data']=new Element();nodes['kb-data'].textContent=JSON.stringify(data);
vm.runInContext(source.replace('initForm();renderStats();renderFilters();renderList();',''),context);
vm.runInContext('initForm()',context);
assert.equal(vm.runInContext('collect().items.length',context),0,'unreviewed cards must not be exported');
assert.equal(vm.runInContext("el('input',{checked:false}).checked",context),false);
assert.equal(vm.runInContext("el('button',{disabled:false}).disabled",context),false);
vm.runInContext("state.form.one.action='approve'",context);
assert.equal(vm.runInContext('collect().items.length',context),1);
console.log('review UI: PASS');

vm.runInContext("DATA.items.push({cardId:'request',type:'requirement',checks:{acceptance:false,membership:false}});initForm()",context);
assert.equal(vm.runInContext("checksFor(DATA.items[2]).includes('acceptance') && checksFor(DATA.items[2]).includes('membership')",context),true);
assert.equal(vm.runInContext("state.form.request.checks.membership",context),false);
assert.equal(vm.runInContext("state.form.request.action",context),null);
