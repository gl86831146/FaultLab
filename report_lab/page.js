;(()=>{
 const $=id=>document.getElementById('rp-'+id),frame=$('preview');
 let runs=[],selected=new Set(),mode='single',busy=false,result=null,pendingId=null;
 const msg=t=>$('status').textContent=t;
 function update(){
  const r=runs.find(x=>x.id===$('record').value);
  $('meta').textContent=r?r.source.label+' · '+r.states.filter(x=>x==='done').length+'/'+r.states.length+' 步完成 · '+r.question:'无可用档案';
  $('count').textContent='已选 '+selected.size+' 条（最多 6 条）';
  $('generate').disabled=busy||(mode==='single'?!r:selected.size<2||selected.size>6);
  for(const id of ['refresh','single','multi','record'])$(id).disabled=busy;
  for(const input of $('list').querySelectorAll('input'))input.disabled=busy||(!input.checked&&selected.size>=6);
  for(const key of ['html','pdf','zip'])$(key).disabled=busy||!result;
 }
 function clear(){result=null;frame.hidden=true;frame.removeAttribute('srcdoc');$('empty').hidden=false;$('info').textContent='尚未生成';update()}
 function setMode(x){if(busy)return;mode=x;$('single').classList.toggle('active',x==='single');$('multi').classList.toggle('active',x==='multi');$('single-fields').hidden=x!=='single';$('multi-fields').hidden=x!=='multi';clear();msg('请选择实验。')}
 async function api(path,blob=false){
  const r=await fetch(path,{headers:{'X-Local':'1'},cache:'no-store'});
  if(!r.ok){let m='HTTP '+r.status;try{const d=await r.json();m=d.detail||m}catch{}throw Error(m)}
  return blob?r.blob():r.json()
 }
 async function refresh(){
  if(busy)return;
  busy=true;update();msg('正在读取实验档案…');
  try{
   const requested=pendingId,old=requested||$('record').value,v=await api('/workflow/history');runs=v.runs;let missing=false;if(requested&&!runs.some(r=>r.id===requested)){try{const r=await api('/workflow/history/'+encodeURIComponent(requested));runs=[{id:r.id,source:r.source,created:r.created,question:r.question,states:r.steps.map(s=>s.state)},...runs]}catch(e){missing=true}}selected=new Set([...selected].filter(id=>runs.some(r=>r.id===id)));
   $('record').replaceChildren(...(runs.length?runs.map(r=>new Option(r.source.id+' · '+r.created.replace('T',' ').slice(0,19)+' · '+r.question.slice(0,25),r.id)):[new Option('暂无实验记录','')]));
   if(runs.some(r=>r.id===old))$('record').value=old;else if(missing)$('record').value='';
   pendingId=null;$('list').replaceChildren();
   for(const r of runs){
    const label=document.createElement('label');label.className='rp-choice';const check=document.createElement('input');check.type='checkbox';check.checked=selected.has(r.id);
    check.onchange=()=>{if(check.checked)selected.add(r.id);else selected.delete(r.id);clear();update()};
    const span=document.createElement('span'),small=document.createElement('small');span.textContent=r.source.id+' · '+r.source.label;small.textContent=r.created.replace('T',' ').slice(0,19)+' · '+r.question;span.append(small);label.append(check,span);$('list').append(label);
   }
   msg(missing?'指定的原始实验不可读取，未自动选择其他实验。':runs.length?'已读取 '+runs.length+' 条实验。':'请先在科研 Agent 执行一次实验。');
  }catch(e){msg('读取档案失败：'+e.message)}
  finally{busy=false;update()}
 }
 async function generate(){
  if(busy)return;
  const base=mode==='single'?'/report-lab/run/'+encodeURIComponent($('record').value):'/report-lab/compare?ids='+encodeURIComponent([...selected].join(','));
  const zip=mode==='single'?base+'/charts':'/report-lab/compare/export?ids='+encodeURIComponent([...selected].join(','));
  const name=mode==='single'?'FaultLab-'+$('record').value:'FaultLab-comparison';
  clear();busy=true;update();msg('正在复核归档结果并生成图表…');
  try{
   const d=await api(base);
   result={html:d.html,zip,name};frame.srcdoc=d.html;frame.hidden=false;$('empty').hidden=true;
   $('info').textContent=d.figures+' 张图表'+(mode==='multi'?' · '+d.groups+' 组可比信号':' · '+(d.replay==='verified'?'信号复算校验一致':'未复算出可验证信号图'));
   msg('报告已生成。可导出 HTML、打印为 PDF 或下载图表数据。');
  }catch(e){msg('生成失败：'+e.message)}
  finally{busy=false;update()}
 }
 function download(data,name){const a=document.createElement('a');const u=URL.createObjectURL(data);a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),10000)}
 $('single').onclick=()=>setMode('single');$('multi').onclick=()=>setMode('multi');$('refresh').onclick=refresh;
 $('record').onchange=()=>{clear();msg('请选择生成报告。')};$('generate').onclick=generate;
 $('html').onclick=()=>{if(result)download(new Blob([result.html],{type:'text/html;charset=utf-8'}),result.name+'.html')};
 $('pdf').onclick=()=>{if(result){try{frame.contentWindow.focus();frame.contentWindow.print()}catch(e){msg('打印功能不可用，请先下载 HTML 并在浏览器中打印。')}}};
 $('zip').onclick=async()=>{if(!result||busy)return;busy=true;update();msg('正在生成 300 dpi PNG、SVG 和绘图数据…');try{download(await api(result.zip,true),result.name+'.zip');msg('图表与数据已导出。')}catch(e){msg('导出失败：'+e.message)}finally{busy=false;update()}};
 window.addEventListener('hashchange',()=>{if(location.hash==='#researchreport')refresh()});
 window.addEventListener('faultlab:report',e=>{pendingId=e.detail;setMode('single');if(location.hash!=='#researchreport')location.hash='#researchreport';else refresh()});
 if(location.hash==='#researchreport')refresh();else update();
})();
