'use strict';
(function () {
  const tabs=[...document.querySelectorAll('[data-explore-tab]')],panels=[...document.querySelectorAll('[data-explore-panel]')];
  if(!tabs.length||!panels.length)return;
  const names=new Set(panels.map(p=>p.dataset.explorePanel));
  const media=matchMedia('(max-width:900px)');
  function revealAncestors(target){for(let node=target?.parentElement;node;node=node.parentElement)if(node.tagName==='DETAILS')node.open=true;}
  function activate(name,{writeHash=false,focus=false}={}){
    if(!names.has(name))name='overview';
    for(const panel of panels)panel.hidden=panel.dataset.explorePanel!==name;
    for(const tab of tabs){const active=tab.dataset.exploreTab===name;tab.setAttribute('aria-selected',String(active));tab.tabIndex=active?0:-1;if(active&&focus)tab.focus();}
    if(writeHash&&location.hash!=='#explore-'+name)history.pushState(null,'','#explore-'+name);
    document.documentElement.classList.add('explore-ready');
    if(typeof CustomEvent==='function')document.dispatchEvent(new CustomEvent('observatorysectionchange',{detail:{name}}));
  }
  function fromHash(){
    let hash;try{hash=decodeURIComponent(location.hash.slice(1));}catch{hash='';}
    const target=document.getElementById(hash),pane=target?.closest('[data-explore-panel]');
    activate(pane?.dataset.explorePanel||'overview');
    if(target&&pane&&target!==pane){revealAncestors(target);requestAnimationFrame(()=>target.scrollIntoView({block:'start',behavior:'auto'}));}
  }
  for(const tab of tabs){
    tab.addEventListener('click',()=>activate(tab.dataset.exploreTab,{writeHash:true}));
    tab.addEventListener('keydown',event=>{
      const previous=media.matches?'ArrowLeft':'ArrowUp',following=media.matches?'ArrowRight':'ArrowDown';
      if(![previous,following,'Home','End'].includes(event.key)||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey)return;
      event.preventDefault();const index=tabs.indexOf(tab),next=event.key==='Home'?0:event.key==='End'?tabs.length-1:(index+(event.key===following?1:-1)+tabs.length)%tabs.length;
      activate(tabs[next].dataset.exploreTab,{writeHash:true,focus:true});
    });
  }
  for(const button of document.querySelectorAll('[data-open-section]'))button.addEventListener('click',()=>{activate(button.dataset.openSection,{writeHash:true});document.getElementById('explore-'+button.dataset.openSection).focus({preventScroll:true});});
  // A skip link is focus navigation, not a change of the selected topic or URL.
  const skip=document.querySelector('a.skip-link[href="#main"]'),main=document.getElementById('main');
  if(skip&&main){
    if(!main.hasAttribute('tabindex'))main.setAttribute('tabindex','-1');
    skip.addEventListener('click',event=>{
      if(event.defaultPrevented||event.button!==0||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey)return;
      event.preventDefault();main.focus({preventScroll:true});main.scrollIntoView({block:'start',behavior:'auto'});
    });
  }
  const orientation=()=>document.getElementById('explore-tabs').setAttribute('aria-orientation',media.matches?'horizontal':'vertical');
  media.addEventListener('change',orientation);orientation();
  window.addEventListener('hashchange',fromHash);window.addEventListener('popstate',fromHash);fromHash();
})();
