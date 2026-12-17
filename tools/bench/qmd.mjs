// A real lexical-only invocation. No model initialization, HTTP or user collections.
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [pkg,work]=process.argv.slice(2);
const {createStore}=await import(pathToFileURL(resolve(pkg,'dist/index.js')).href);
const version=JSON.parse(readFileSync(resolve(pkg,'package.json'),'utf8')).version;
const input=JSON.parse(readFileSync(resolve(work,'input.json'),'utf8'));
const data={version,runtime:process.versions.bun||process.versions.node};
for(const test of input.tests){
  const store=await createStore({dbPath:resolve(work,test.name+'.sqlite'),
    config:{collections:{kb:{path:resolve(work,test.name),pattern:'**/*.md'}}}});
  try{
    const stats=await store.update();
    assert.equal(stats.indexed,input.size,'QMD must index every document');
    data[test.name]=[];
    for(const query of test.queries){
      const hits=await store.searchLex(query,{limit:10});
      data[test.name].push(hits.map(row=>decodeURIComponent(row.filepath.replace(/^qmd:\/\/kb\//,'').replace(/\.md$/,''))));
    }
  }finally{
    await store.close();
  }
}
writeFileSync(resolve(work,'output.json'),JSON.stringify(data));
