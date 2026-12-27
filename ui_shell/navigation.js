/* Navigation is independent of all existing module state and requests. */
const flSidebar=$('appSidebar'),flNav=$('flNav'),flToggle=$('flNavToggle'),flBackdrop=$('flNavBackdrop'),flMedia=matchMedia('(max-width:820px)');
let flOpen=false;
function flMeasure(){document.body.style.setProperty('--fl-mobile-top',Math.ceil(flSidebar.getBoundingClientRect().height)+'px')}
function flSetMenu(open,focus=false){
 flOpen=!!open&&flMedia.matches;
 document.body.classList.toggle('fl-nav-open',flOpen);
 flToggle.setAttribute('aria-expanded',String(flOpen));
 flBackdrop.hidden=!flOpen;
 if(focus)flToggle.focus();
}
function flCurrentPage(a){
 const group=a.closest('.fl-navgroup');
 if(group){for(const g of flNav.querySelectorAll('.fl-navgroup'))g.open=g===group;$('flCrumb').textContent=group.dataset.group;}
 for(const link of flNav.querySelectorAll('a')){if(link===a)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current')}
 if(!flMedia.matches){flNav.scrollTop=0;const top=flNav.getBoundingClientRect(),r=a.getBoundingClientRect();if(r.top<top.top)flNav.scrollTop-=top.top-r.top+8;else if(r.bottom>top.bottom)flNav.scrollTop+=r.bottom-top.bottom+8}
}
flToggle.onclick=()=>{flSetMenu(!flOpen);if(flOpen){let a=flNav.querySelector('a[aria-current="page"]');if(a){a.closest('details').open=true;a.focus({preventScroll:true});a.scrollIntoView({block:'nearest'})}}};
flBackdrop.onclick=()=>flSetMenu(false,true);
flNav.addEventListener('click',e=>{if(e.target.closest('a'))flSetMenu(false)});
$('new').addEventListener('click',()=>flSetMenu(false));
window.addEventListener('hashchange',()=>flSetMenu(false));
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&flOpen){e.preventDefault();flSetMenu(false,true)}});
flMedia.addEventListener('change',()=>{flSetMenu(false);flMeasure()});
new ResizeObserver(flMeasure).observe(flSidebar);
const flRecent=$('flRecent'),flRecentList=$('recent');
function flWatchRecent(){flRecent.hidden=!flRecentList.querySelector('button')}
new MutationObserver(flWatchRecent).observe(flRecentList,{childList:true});flWatchRecent();
flMeasure();


