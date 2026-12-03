'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const script=fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8').replace('\nboot({followAnchor:true});\n','\n');
const names=['overview','observations','forecast','notices','history','sources'];
let active='overview',version='2026-12-03T14:00:00Z';
const nextVersion='2026-12-03T14:30:00Z';
class Clock extends Date{static now(){return Date.parse('2026-12-03T14:31:00Z');}}
class Node{
  constructor(){this.children=[];this.dataset={};this.attrs={};this.status=null;}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(){this.children=[];}
  setAttribute(key,value){this.attrs[key]=value;}
  addEventListener(){}
  querySelector(){return this.status;}
}
const nodes=new Map(),panels=names.map(name=>{const p=new Node();p.dataset.explorePanel=name;p.status=new Node();Object.defineProperty(p,'hidden',{get:()=>active!==name});nodes.set('explore-'+name,p);return p;});
const document={getElementById:id=>{if(!nodes.has(id))nodes.set(id,new Node());return nodes.get(id);},createElement:()=>new Node(),
  querySelectorAll:q=>q==='[data-explore-panel]'?panels:[],addEventListener(){},hidden:false};
const requests=[],renders=[];let failed=new Set(),mixed=new Set(),delay=null;
const ctx=vm.createContext({document,Date:Clock,Intl,console:{...console,error(){}},AbortController,setTimeout:()=>1,clearTimeout(){},setInterval(){},window:{addEventListener(){}}});
vm.runInContext(script,ctx);
const run=code=>vm.runInContext(code,ctx);
const contracts=JSON.parse(run('JSON.stringify(sourceContracts)'));
const groups=JSON.parse(run('JSON.stringify(topicFields)'));
const fieldFor=Object.fromEntries(Object.entries(contracts).map(([k,v])=>[v[0],k]));
const manifest=stamp=>({schema_version:1,generated_at:stamp,publication_at:stamp,available_locations:1,total_locations:1,
  locations:[{id:'araquari',name:'Araquari',state:'SC',status:'available',collected_at:stamp}]});
const response=value=>({ok:true,json:async()=>value});
ctx.fetch=async url=>{
  const stamp=version;
  requests.push(url);
  if(failed.has(url))throw Error('offline');
  if(url==='./data/latest.json')return response(manifest(stamp));
  if(url==='./data/places/araquari.json')return response({publication_at:stamp,collected_at:stamp,location:{id:'araquari'},source:{id:'open-meteo'},current:{time:stamp},daily:[],hourly:[]});
  const field=fieldFor[url];assert.ok(field,url);
  const payload={schema_version:1,kind:contracts[field][1],publication_at:mixed.has(url)?'2026-12-03T12:00:00Z':stamp,generated_at:stamp,
    primary_location_id:'araquari',institutional_decisions_automated:false};
  if(delay&&delay.url===url)return await new Promise(resolve=>{delay.release=()=>resolve(response(payload));});
  return response(payload);
};
ctx.recordRender=(topic)=>renders.push(topic);
run('renderTopic=topic=>recordRender(topic);renderDetail=()=>{};clearDetails=()=>{};');
function fields(topic){return groups[topic].map(k=>contracts[k][0]).sort();}
const delta=async fn=>{const start=requests.length;await fn();return requests.slice(start).sort();};
const turn=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
  assert.deepEqual(await delta(()=>run('boot()')),['./data/latest.json',...fields('overview')].sort());
  assert.equal(run('state.incompletePublication'),false);assert.equal(run('state.cemaden'),null);
  assert.equal(run('state.detail'),null);
  active='observations';
  assert.deepEqual(await delta(()=>run('boot({reuseManifest:true})')),fields('observations'));
  const observed=run('state.cemaden');
  active='overview';
  assert.deepEqual(await delta(()=>run('boot({reuseManifest:true})')),[]);
  active='observations';
  assert.deepEqual(await delta(()=>run('boot({reuseManifest:true})')),[]);
  assert.equal(run('state.cemaden'),observed);
  const cemaden=contracts.cemaden[0];failed.add(cemaden);
  assert.deepEqual(await delta(()=>run('boot({force:true})')),['./data/latest.json',...fields('observations')].sort());
  assert.equal(run('state.cemaden'),observed);assert.equal(run('state.incompletePublication'),true);
  failed.clear();mixed.add(cemaden);
  assert.deepEqual(await delta(()=>run('boot({reuseManifest:true})')),[cemaden]);
  assert.equal(run('state.cemaden'),observed);assert.equal(run('state.incompletePublication'),true);
  mixed.clear();
  assert.deepEqual(await delta(()=>run('boot({reuseManifest:true})')),[cemaden]);
  assert.equal(run('state.incompletePublication'),false);
  active='forecast';
  assert.deepEqual(await delta(()=>run('boot({reuseManifest:true})')),[...fields('forecast'),'./data/places/araquari.json'].sort());
  active='overview';await run('boot({reuseManifest:true})');
  active='forecast';
  assert.deepEqual(await delta(()=>run('boot({reuseManifest:true})')),[]);
  active='notices';delay={url:contracts.alerts[0],release:null};
  const old=run('boot({reuseManifest:true})');await turn();assert.ok(delay.release);
  // A new tab and generation supersede an in-flight older topic.
  version=nextVersion;active='overview';
  assert.deepEqual(await delta(()=>run('boot()')),['./data/latest.json',...fields('overview')].sort());
  delay.release();assert.equal(await old,false);delay=null;
  assert.equal(run('state.overview.generated_at'),nextVersion);
  assert.equal(run('state.cemaden'),null);assert.equal(run('state.alerts'),null);assert.equal(run('state.detail'),null);
  assert.equal(renders.at(-1),'overview');assert.equal(run('state.topicLoading'),false);
  assert.equal(nodes.get('explore-overview').attrs['aria-busy'],'false');
  // Two concurrent reads of an identical field/manifest share one transfer.
  delay={url:cemaden,release:null};const n=requests.length;
  const read1=run("readTopicSource('cemaden',state.overview)"),read2=run("readTopicSource('cemaden',state.overview)");
  assert.equal(read1,read2);await turn();delay.release();await Promise.all([read1,read2]);
  assert.equal(requests.length-n,1);assert.equal(run('state.sourceReads.size'),0);
  assert.equal(new Set(Object.values(groups).flat()).size,19);
  console.log('Detail topics: exact dependencies, per-generation cache, failure retry, no municipality preload, mixed-artifact rejection, stale request guard and in-flight deduplication passed.');
})().catch(e=>{console.error(e);process.exitCode=1;});
