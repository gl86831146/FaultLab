/* Navigation is independent of all existing module state and requests. */
const flSidebar=$('appSidebar'),flNav=$('flNav'),flToggle=$('flNavToggle'),flBackdrop=$('flNavBackdrop'),flMedia=matchMedia('(max-width:820px)');
const flSubnav=$('flSubnav');
let flOpen=false,flRouteGroup='';
function flMeasure(){document.body.style.setProperty('--fl-mobile-top',Math.ceil(flSidebar.getBoundingClientRect().height)+'px')}
function flSetMenu(open,focus=false){
 flOpen=!!open&&flMedia.matches;
 document.body.classList.toggle('fl-nav-open',flOpen);
 flToggle.setAttribute('aria-expanded',String(flOpen));
 flBackdrop.hidden=!flOpen;
 if(focus)flToggle.focus();
}
function flCurrentPage(a){
 const group=a.dataset.flGroup;
 flRouteGroup=group;
 const primary=[...flNav.querySelectorAll('[data-fl-primary]')].find(link=>link.dataset.flGroup===group);
 const crumb=$('flCrumb');
 crumb.textContent=primary?primary.textContent.trim():'';
 crumb.hidden=!primary||crumb.textContent===a.dataset.flTitle;
 for(const link of flNav.querySelectorAll('a')){
  link.classList.toggle('fl-primary-active',link===primary);
  if(link===primary)link.setAttribute('aria-current',link===a?'page':'location');
  else link.removeAttribute('aria-current');
 }
 let shown=false;
 for(const panel of flSubnav.querySelectorAll('.fl-subgroup')){
  panel.hidden=panel.dataset.flGroup!==group||a.hash==='#workbench';
  if(!panel.hidden)shown=true;
  for(const link of panel.querySelectorAll('a')){
   if(link.hash===a.hash)link.setAttribute('aria-current','page');
   else link.removeAttribute('aria-current');
  }
 }
 flSubnav.hidden=!shown;
 flWatchRecent();
 if(primary&&!flMedia.matches){
  const top=flNav.getBoundingClientRect(),r=primary.getBoundingClientRect();
  if(r.top<top.top)flNav.scrollTop-=top.top-r.top+8;
  else if(r.bottom>top.bottom)flNav.scrollTop+=r.bottom-top.bottom+8;
 }
}
flToggle.onclick=()=>{flSetMenu(!flOpen);if(flOpen){const a=flNav.querySelector('.fl-primary-active');if(a){a.focus({preventScroll:true});a.scrollIntoView({block:'nearest'})}}};
flBackdrop.onclick=()=>flSetMenu(false,true);
flNav.addEventListener('click',e=>{
 const link=e.target.closest('a');
 if(!link)return;
 if(link.hash==='#workbench')window.dispatchEvent(new Event('faultlab:workbench-primary'));
 flSetMenu(false);
});
$('new').addEventListener('click',()=>flSetMenu(false));
window.addEventListener('hashchange',()=>flSetMenu(false));
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&flOpen){e.preventDefault();flSetMenu(false,true)}});
flMedia.addEventListener('change',()=>{flSetMenu(false);flMeasure()});
new ResizeObserver(flMeasure).observe(flSidebar);
const flRecent=$('flRecent'),flRecentList=$('recent');
function flWatchRecent(){flRecent.hidden=flRouteGroup!=='chat'||!flRecentList.querySelector('button')}
new MutationObserver(flWatchRecent).observe(flRecentList,{childList:true});flWatchRecent();
flMeasure();


