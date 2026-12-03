'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {runInNewContext}=require('node:vm');
const script=readFileSync(require('node:path').join(__dirname,'../web/explore.js'),'utf8');
function setup(horizontal){
  const names=['overview','observations','forecast','notices','history','sources'];
  let active=null;
  const element=(id,dataset={})=>({id,dataset,attributes:{},listeners:{},hidden:false,
    setAttribute(k,v){this.attributes[k]=String(v);},hasAttribute(k){return k in this.attributes;},
    addEventListener(k,fn){this.listeners[k]=fn;},focus(){active=this.id;},scrollIntoView(){this.scrolled=true;}});
  const tabs=names.map(n=>element('tab-'+n,{exploreTab:n}));
  const panels=names.map(n=>element('explore-'+n,{explorePanel:n}));
  panels.forEach(panel=>{panel.closest=()=>panel;});
  const main=element('main'),skip=element('skip'),tablist=element('explore-tabs');
  const details={tagName:'DETAILS',open:false};
  const anchor={id:'anchor',parentElement:details,closest:()=>panels[2],scrollIntoView(){this.scrolled=true;}};
  const elements=[...tabs,...panels,main,skip,tablist,anchor];
  const location={hash:'#anchor'},entries=['#anchor'];let pointer=0;
  const window=element('window'),media=element('media');media.matches=horizontal;
  const history={pushState(_,__,hash){entries.splice(pointer+1);entries.push(hash);pointer++;location.hash=hash;}};
  const events=[];
  const document={querySelectorAll:s=>s==='[data-explore-tab]'?tabs:s==='[data-explore-panel]'?panels:[],querySelector:()=>skip,getElementById:id=>elements.find(e=>e.id===id),documentElement:{classList:{add(){}}},dispatchEvent(e){events.push(e);}};
  class CustomEvent{constructor(type,options){this.type=type;this.detail=options.detail;}}
  runInNewContext(script,{document,location,history,window,CustomEvent,matchMedia:()=>media,requestAnimationFrame:fn=>fn()});
  function event(el,type,properties={}){const e={button:0,defaultPrevented:false,preventDefault(){this.defaultPrevented=true;},...properties};el.listeners[type](e);return e;}
  return {tabs,panels,main,skip,media,tablist,details,anchor,location,active:()=>active,event,entries,events,
    back(){pointer--;location.hash=entries[pointer];window.listeners.popstate();},forward(){pointer++;location.hash=entries[pointer];window.listeners.popstate();}};
}
for(const horizontal of [false,true]){
  const s=setup(horizontal),{tabs,panels,main,skip,media,tablist,event}=s;
  const selected=i=>{assert.equal(tabs.filter(t=>t.attributes['aria-selected']==='true').length,1);assert.equal(tabs[i].attributes['aria-selected'],'true');assert.equal(tabs[i].tabIndex,0);assert.equal(panels.filter(p=>!p.hidden).length,1);assert.equal(panels[i].hidden,false);assert.equal(s.events.at(-1).type,'observatorysectionchange');assert.equal(s.events.at(-1).detail.name,tabs[i].dataset.exploreTab);};
  const next=horizontal?'ArrowRight':'ArrowDown',previous=horizontal?'ArrowLeft':'ArrowUp';
  selected(2);assert.equal(s.details.open,true);assert.equal(s.anchor.scrolled,true);
  assert.equal(tablist.attributes['aria-orientation'],horizontal?'horizontal':'vertical');
  assert.equal(event(tabs[2],'keydown',{key:horizontal?'ArrowDown':'ArrowRight'}).defaultPrevented,false);selected(2);
  assert.equal(event(tabs[2],'keydown',{key:next,ctrlKey:true}).defaultPrevented,false);selected(2);
  assert.equal(event(tabs[2],'keydown',{key:next}).defaultPrevented,true);selected(3);assert.equal(s.active(),'tab-notices');
  event(tabs[3],'keydown',{key:'End'});selected(5);
  event(tabs[5],'keydown',{key:'Home'});selected(0);
  event(tabs[0],'keydown',{key:previous});selected(5);
  event(tabs[2],'click');selected(2);
  const hash=s.location.hash,historyLength=s.entries.length;
  assert.equal(event(skip,'click',{ctrlKey:true}).defaultPrevented,false);
  assert.equal(event(skip,'click').defaultPrevented,true);selected(2);
  assert.equal(s.location.hash,hash);assert.equal(s.entries.length,historyLength);assert.equal(s.active(),'main');assert.equal(main.scrolled,true);assert.equal(main.attributes.tabindex,'-1');
  s.back();selected(5);s.forward();selected(2);
  media.matches=!horizontal;media.listeners.change();assert.equal(tablist.attributes['aria-orientation'],horizontal?'vertical':'horizontal');
  assert.equal(event(tabs[2],'keydown',{key:next}).defaultPrevented,false);selected(2);
  event(tabs[2],'keydown',{key:horizontal?'ArrowDown':'ArrowRight'});selected(3);
}
console.log('Explore navigation: vertical and horizontal axes, modifier keys, wrap, focus, skip link, deep link, history and responsive orientation passed.');
