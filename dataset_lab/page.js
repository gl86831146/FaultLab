;(()=>{
 const $=id=>document.getElementById('dc-'+id),el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n};
 const fmt=v=>v==null?'—':typeof v==='number'?Number(v.toPrecision(6)).toLocaleString('en-US',{maximumFractionDigits:8}):String(v);
 const size=n=>n==null?'—':n>=1048576?(n/1048576).toFixed(2)+' MB':(n/1024).toFixed(1)+' KB';
 let records=[],active=null,detail=null,page=0,serial=0,loaded=false,loading=false,files=[],queue=[],current=-1,inspection=null,importBusy=false;
 const pageSize=8;
 function msg(v){$('status').textContent=v}
 async function api(path,body){
  const r=await fetch('/dataset-lab/'+path,{headers:{'X-Local':'1'},cache:'no-store',...(body?{method:'POST',body}:{})});
  const j=await r.json();if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:'请求失败：'+r.status);return j;
 }
 function filtered(){
  const f=$('filter').value,s=$('search').value.trim().toLowerCase();
  return records.filter(r=>{if(f==='archived')return r.archived;return !r.archived&&(f==='all'||f==='local'&&!r.public||r.public&&f===r.kind)})
   .filter(r=>[r.title,r.collection,r.fault_label,r.group,r.filename,r.provenance].filter(Boolean).join(' ').toLowerCase().includes(s));
 }
 function stats(){
  $('bearing').textContent=records.filter(r=>r.public&&r.kind==='bearing').length;
  $('diesel').textContent=records.filter(r=>r.public&&r.kind==='diesel').length;
  const local=records.filter(r=>!r.public);
  $('local').textContent=local.filter(r=>!r.archived).length;
  $('space').textContent=size(local.reduce((n,r)=>n+r.bytes,0))+' · '+local.filter(r=>r.archived).length+' 条已归档';
 }
 function list(){
  const a=filtered(),last=Math.max(0,Math.ceil(a.length/pageSize)-1);page=Math.min(page,last);$('records').replaceChildren();
  for(const r of a.slice(page*pageSize,(page+1)*pageSize)){
   const b=el('button','dc-record'+(r.id===active?' active':'')),info=el('span'),tag=el('span','dc-tag',r.public?r.kind==='bearing'?'CWRU':'柴油机':r.archived?'已归档':'本地');
   b.type='button';info.append(el('b','',r.title),el('small','',r.channels.length+' 通道 · '+(r.mode==='uniform'?fmt(r.fs)+' Hz':'时间戳')+(r.fault_label&&!r.public?' · '+r.fault_label:'')));b.append(info,tag);b.onclick=()=>select(r.id);$('records').append(b);
  }
  if(!a.length)$('records').append(el('p','dc-help','没有符合条件的记录。'));
  $('count').textContent=a.length+' 条记录'+(a.length?' · '+(page+1)+'/'+(last+1)+' 页':'');$('prev').disabled=page===0;$('next').disabled=page>=last;
 }
 async function refresh(prefer=null){
  if(loading)return;loading=true;msg('正在载入数据目录…');
  try{
   const j=await api('catalog');records=j.records;stats();list();loaded=true;msg(j.warning||'数据目录已更新。');
   const a=filtered();const id=prefer||active;
   if(a.some(r=>r.id===id))await select(id,detail?.record.id===id?$('channel').value:'');
   else if(a.length)await select(a[0].id);
   else{active=null;detail=null;$('detail').hidden=true;$('placeholder').hidden=false}
  }catch(e){msg('数据目录读取失败：'+e.message)}
  finally{loading=false}
 }
 function cells(parent,items){
  parent.replaceChildren(...items.map(([name,value])=>{const d=el('div');d.append(el('small','',name),el('b','',fmt(value)));return d}));
 }
 function metadata(r){
  const dl=el('dl','dc-detail-meta');
  function field(name,val,cls=''){if(val!==null&&val!==undefined&&val!==''){dl.append(el('dt','',name),el('dd',cls,val))}}
  field('数据文件',r.filename);field('工况或独立试验组',r.group);
  field(r.public?'公开试验标签':'用户标注（未经模型验证）',r.fault_label||'未标注');
  field('来源与工况',r.provenance||'未填写');field('原始文件 SHA-256',r.sha256,'dc-hash');
  if(r.origin){const a=el('a','','数据来源页面');a.href=r.origin;a.target='_blank';a.rel='noopener noreferrer';dl.append(a)}
  return dl;
 }
 function draw(){
  const p=detail?.preview,c=$('wave');if(!p||c.clientWidth<10)return;
  const w=c.clientWidth,h=c.clientHeight,dpr=Math.min(devicePixelRatio||1,2);c.width=w*dpr;c.height=h*dpr;const ctx=c.getContext('2d');ctx.scale(dpr,dpr);
  const a={x:58,y:14,w:Math.max(20,w-76),h:h-48};const ys=p.y.filter(v=>v!==null&&Number.isFinite(v));
  ctx.font='11px system-ui';ctx.fillStyle='#65818c';if(!ys.length){ctx.fillText('该预览片段无有效数值',14,h/2);return}
  const xmin=p.x[0],xmax=p.x.at(-1),min=Math.min(...ys),max=Math.max(...ys),pad=(max-min||Math.max(1,Math.abs(max)))*.06,lo=min-pad,hi=max+pad;
  const X=v=>a.x+(v-xmin)/(xmax-xmin||1)*a.w,Y=v=>a.y+(hi-v)/(hi-lo)*a.h;
  ctx.strokeStyle='#e0e9ed';ctx.lineWidth=1;
  for(let i=0;i<=4;i++){const f=i/4,x=a.x+f*a.w,y=a.y+f*a.h;ctx.beginPath();ctx.moveTo(a.x,y);ctx.lineTo(a.x+a.w,y);ctx.moveTo(x,a.y);ctx.lineTo(x,a.y+a.h);ctx.stroke();ctx.textAlign='right';ctx.fillText(Number((hi-f*(hi-lo)).toPrecision(4)),a.x-6,y+3);ctx.textAlign='center';ctx.fillText(Number((xmin+f*(xmax-xmin)).toPrecision(4)),x,a.y+a.h+14)}
  ctx.fillText('时间 (s) · '+(p.meta.unit||'原始单位'),a.x+a.w/2,h-5);
  ctx.strokeStyle='#087e7b';ctx.lineWidth=1.15;ctx.beginPath();let open=false;
  for(let i=0;i<p.x.length;i++){const value=p.y[i];if(value===null){open=false;continue}if(!open){ctx.moveTo(X(p.x[i]),Y(value));open=true}else ctx.lineTo(X(p.x[i]),Y(value))}
  ctx.stroke();
 }
 function show(d,ch){
  detail=d;const r=d.record,p=d.preview;$('placeholder').hidden=true;$('detail').hidden=false;
  $('collection').textContent=r.collection;$('name').textContent=r.title;$('origin').textContent=r.provenance||'本地用户文件';
  $('record-type').textContent=r.archived?'已归档':r.public?'公开实测':'本地数据';
  cells($('detail-facts'),[['样本点数',p.rows],['通道数',r.channels.length],['文件大小',size(r.bytes)],['采样方式',r.mode==='uniform'?'等间隔':'秒时间戳'],['分析采样率',p.fs==null?'不指定':fmt(p.fs)+' Hz'],['记录编号',r.public?r.id:r.id.slice(0,16)+'…']]);
  $('channel').replaceChildren(...r.channels.map(c=>new Option(c.label+(c.unit?' / '+c.unit:''),c.id)));if(ch&&r.channels.some(c=>c.id===ch))$('channel').value=ch;
  cells($('quality'),[['非有效样本 / 全通道',p.invalid+'/'+p.rows],['有效最小值',p.min],['有效最大值',p.max]]);
  $('note').textContent='前 '+p.x.length+' 点预览 · '+p.meta.note+(p.interval?' 相邻时间间隔 '+p.interval.map(fmt).join('–')+' s。':'')+(p.invalid?' 缺失或异常值不自动填补。':'');
  $('details-meta').replaceChildren(metadata(r));$('signal').disabled=r.archived;$('agent').hidden=!r.public;$('workbench').hidden=!r.public;$('workbench').disabled=!r.public||r.archived;$('train').hidden=!r.public;$('archive').hidden=r.public;
  $('archive').textContent=r.archived?'恢复记录':'归档记录';
  $('action-note').textContent=r.archived?'已归档；恢复后可重新选入信号工作台。':r.public?'科研 Agent 仅对已有公开数据执行对应的模型和分析。':'本地数据可进行信号处理；未接入预训练模型或自动诊断，故障标签不等于模型结论。';
  requestAnimationFrame(draw);
 }
 async function select(id,ch=''){
  const request=++serial;active=id;list();msg('正在读取记录与信号预览…');$('signal').disabled=true;$('agent').disabled=true;$('workbench').disabled=true;
  try{const d=await api('detail/'+encodeURIComponent(id)+(ch?'?channel='+encodeURIComponent(ch):''));if(request!==serial)return;show(d,ch);$('agent').disabled=false;msg('记录加载完成。')}
  catch(e){if(request!==serial)return;msg('预览失败：'+e.message);if(detail?.record.id!==id){detail=null;$('detail').hidden=true;$('placeholder').hidden=false}else{$('note').textContent='当前通道暂不可读取：'+e.message;$('wave').getContext('2d').clearRect(0,0,$('wave').width,$('wave').height);$('signal').disabled=true}}
 }
 function filter(){page=0;list();const a=filtered();if(!a.some(r=>r.id===active)){if(a.length)select(a[0].id);else{serial++;detail=null;active=null;$('detail').hidden=true;$('placeholder').hidden=false}}}
 $('search').oninput=filter;$('filter').onchange=filter;$('prev').onclick=()=>{page--;list()};$('next').onclick=()=>{page++;list()};$('refresh').onclick=()=>refresh();
 $('channel').onchange=()=>{if(active)select(active,$('channel').value)};
 $('signal').onclick=()=>{if(!detail||detail.record.id!==active||detail.record.archived)return;location.hash='#signalview';window.dispatchEvent(new CustomEvent('faultlab:signal-source',{detail:{id:active,channel:$('channel').value}}))};
 $('agent').onclick=()=>{if(!detail||detail.record.id!==active||!detail.record.public)return;location.hash='#workflow';window.dispatchEvent(new CustomEvent('faultlab:workflow-source',{detail:{id:active,channel:$('channel').value}}))};
 $('workbench').onclick=()=>{if(!detail||detail.record.id!==active||!detail.record.public||detail.record.archived)return;window.dispatchEvent(new CustomEvent('faultlab:workbench-source',{detail:{id:active,channel:$('channel').value}}))};
 $('train').onclick=()=>{if(!detail||detail.record.id!==active||!detail.record.public)return;location.hash='#training';window.dispatchEvent(new CustomEvent('faultlab:training-source',{detail:{id:active,kind:detail.record.kind}}))};
 $('archive').onclick=async()=>{if(!detail||detail.record.public)return;const r=detail.record,b=new FormData();b.append('archived',String(!r.archived));$('archive').disabled=true;try{await api('archive/'+encodeURIComponent(r.id),b);$('filter').value=r.archived?'local':'archived';$('search').value='';page=0;await refresh(r.id)}catch(e){msg('更新失败：'+e.message)}finally{$('archive').disabled=false}};
 window.addEventListener('resize',()=>requestAnimationFrame(draw));
 window.addEventListener('faultlab:open-data',async e=>{const p=typeof e.detail==='string'?{id:e.detail}:e.detail;$('filter').value='all';$('search').value='';page=0;if(!loaded){await refresh(p.id);if(p.channel&&active===p.id)await select(p.id,p.channel)}else{list();await select(p.id,p.channel||'')}});
window.addEventListener('hashchange',()=>{if(location.hash==='#datasets'){if(!loaded)refresh();else requestAnimationFrame(draw)}});
 // Import queue. Each file is inspected, then explicitly configured and saved.
 function importState(b){importBusy=b;for(const id of ['files','import-close','skip','save'])$(id).disabled=b;for(const n of $('queue').querySelectorAll('button'))n.disabled=b}
 function renderQueue(){
  $('queue').replaceChildren(...files.map((f,i)=>{const b=el('button',i===current?'active':'',(queue[i]==='saved'?'✓ ':queue[i]==='failed'?'! ':'')+f.name);b.title=f.name;b.disabled=importBusy||queue[i]==='saved';b.onclick=()=>inspectFile(i);return b}));
 }
 function timing(){
  const timed=$('mode').value==='timestamp';$('uniform').hidden=timed;$('timestamp').hidden=!timed;
  const timecol=timed?$('timecol').value:'';
  for(const row of $('columns').querySelectorAll('.dc-col-row')){
   const check=row.querySelector('input[type=checkbox]'),unit=row.querySelector('input[type=text]');
   check.disabled=row.dataset.valid!=='true'||row.dataset.id===timecol;if(check.disabled)check.checked=false;unit.disabled=!check.checked;
  }
 }
 function previewTable(info){
  const t=el('table'),head=el('thead'),tr=el('tr');for(const c of info.columns)tr.append(el('th','',c.name));head.append(tr);const tbody=el('tbody');
  for(const row of info.preview){const tr=el('tr');for(const v of row)tr.append(el('td','',v==null?'—':v));tbody.append(tr)}
  t.append(head,tbody);$('raw-preview').replaceChildren(t);
 }
 function showInspection(j){
  inspection=j;$('inspect').hidden=false;$('filetitle').textContent=j.filename;$('filemeta').textContent=j.rows.toLocaleString()+' 行 · '+j.columns.length+' 列 · '+size(j.bytes);
  $('title').value=j.filename.replace(/\.[^.]+$/,'').slice(0,100);$('kind').value='bearing';$('label').value='';$('group').value='';$('provenance').value='';$('mode').value='uniform';$('fs').value='';$('confirm').checked=false;
  $('timecol').replaceChildren(new Option('选择秒时间戳列',''),...j.columns.filter(c=>c.time_ready).map(c=>new Option(c.name,c.id)));
  $('columns').replaceChildren(...j.columns.map(c=>{
   const row=el('div','dc-col-row'),check=el('input'),span=el('span'),unit=el('input');row.dataset.id=c.id;row.dataset.valid=String(c.signal_ready);
   check.type='checkbox';check.setAttribute('aria-label','选择通道 '+c.name);unit.type='text';unit.placeholder='单位';unit.maxLength=40;unit.disabled=true;unit.setAttribute('aria-label',c.name+' 的单位');
   span.append(el('b','',c.name),el('small','',c.signal_ready?'完整数值列 · '+fmt(c.min)+' ~ '+fmt(c.max):'缺失 '+c.missing+' / 非数值 '+c.invalid+' / 超范围 '+c.out_of_range));
   check.onchange=()=>{unit.disabled=!check.checked};row.append(check,span,unit);return row
  }));
  timing();previewTable(j);$('import-status').textContent='请设置真实采样参数和通道，确认后入库。';
 }
 async function inspectFile(i){
  if(importBusy||i<0||i>=files.length)return;current=i;inspection=null;$('inspect').hidden=true;importState(true);renderQueue();$('file-status').textContent='正在检查 '+files[i].name+'…';
  try{const f=new FormData();f.append('file',files[i]);const j=await api('inspect',f);queue[i]='ready';showInspection(j);$('file-status').textContent='检查完成。'}
  catch(e){queue[i]='failed';$('file-status').textContent='文件检查失败：'+e.message+'。可选择其他文件。'}
  finally{importState(false);renderQueue()}
 }
 function next(){
  const i=files.findIndex((f,i)=>i>current&&queue[i]!=='saved');
  if(i>=0)inspectFile(i);else{$('file-status').textContent='队列已处理至最后一个文件。可点击队列中的其他文件继续检查。';if(current>=0&&queue[current]==='saved'){$('inspect').hidden=true;inspection=null}}
 }
 $('import-open').onclick=()=>{$('import').hidden=false;$('import').scrollIntoView({block:'nearest'})};
 $('import-close').onclick=()=>{if(!importBusy)$('import').hidden=true};
 $('files').onchange=()=>{files=[...$('files').files];queue=files.map(()=> 'pending');current=-1;inspection=null;$('inspect').hidden=true;renderQueue();if(files.length)inspectFile(0)};
 $('skip').onclick=next;$('mode').onchange=timing;$('timecol').onchange=timing;
 $('save').onclick=async()=>{
  if(importBusy||!inspection)return;
  const channels=[...$('columns').querySelectorAll('.dc-col-row')].filter(r=>r.querySelector('input[type=checkbox]').checked).map(r=>({id:r.dataset.id,unit:r.querySelector('input[type=text]').value.trim()}));
  const config={title:$('title').value,kind:$('kind').value,fault_label:$('label').value,group:$('group').value,provenance:$('provenance').value,mode:$('mode').value,fs:$('fs').value,confirmed:$('confirm').checked,time_column:$('timecol').value,channels};
  if(!channels.length||channels.some(c=>!c.unit)){ $('import-status').textContent='请至少选择一个完整数值通道，并填写单位。';return}
  importState(true);$('import-status').textContent='正在保存原始文件、配置与校验信息…';
  try{const f=new FormData();f.append('file',files[current]);f.append('config',JSON.stringify(config));const r=await api('import',f);queue[current]='saved';inspection=null;$('inspect').hidden=true;$('file-status').textContent='已入库：'+r.title+'。原始文件及 SHA-256 已保存。';$('filter').value='local';$('search').value='';page=0;await refresh(r.id)}
  catch(e){$('import-status').textContent='保存失败：'+e.message}
  finally{importState(false);renderQueue()}
  if(queue[current]==='saved'&&files.some((f,i)=>i>current&&queue[i]!=='saved'))next();
 };
 if(location.hash==='#datasets')refresh();
})();

