;(()=>{
const q=id=>document.getElementById('sl-'+id), root=document.getElementById('signalview');
if(!root)return;
let sources=[],result=null,theory=[],busy=false;
const fmt=v=>v==null?'—':String(Number(Number(v).toPrecision(5)));
const text=(id,value)=>q(id).textContent=value;
const message=(value,error=false)=>{text('status',value);q('status').dataset.error=String(error)};
const isMarine=()=>q('src').value.startsWith('marine-')||sources.find(s=>s.id===q('src').value)?.mode==='timestamp';
function controls(){
 const src=sources.find(s=>s.id===q('src').value),up=q('src').value==='upload';
 q('channel').replaceChildren(...(src?.channels||[]).map(c=>new Option(c.label+(c.unit?' / '+c.unit:''),c.id)));
 q('upload').hidden=!up;q('channel-label').hidden=up;q('freq-params').hidden=isMarine();q('marker-box').hidden=isMarine()||src?.kind==='diesel';
}
q('src').onchange=()=>{controls();q('start').value=0;result=null;theory=[];q('output').hidden=true;text('markers','');message('数据已切换，请运行分析。')};
q('bp').onchange=()=>q('band').hidden=!q('bp').checked;
q('vmd').onchange=()=>q('vmd-params').hidden=!q('vmd').checked;
let origin=location.protocol==='file:'?'http://127.0.0.1:8766':'';
async function api(path,body){
 const response=await fetch(origin+'/signal/'+path,body?{method:'POST',headers:{'X-Local':'1'},body}:undefined);
 const data=await response.json();
 if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail||'请求失败'));
 return data;
}
let catalogReady=false,initPending=false,initSeq=0;
async function init(pick=null){
 if(busy)return;const seq=++initSeq;initPending=true;
 try{
  const data=await api('catalog');let extra=[];
  try{const res=await fetch(origin+'/dataset-lab/signal-sources',{headers:{'X-Local':'1'}});if(res.ok)extra=(await res.json()).sources}catch{}
  if(seq!==initSeq)return;const prev=q('src').value;sources=[...data.sources,...extra];
  const options=[...sources.map(s=>new Option((s.id.startsWith('dataset-')?'本地 / ':s.kind==='bearing'?'CWRU / ':'柴油机 / ')+s.label,s.id)),new Option('上传 CSV / XLSX','upload')];
  q('src').replaceChildren(...options);
  const selected=pick?.id||prev;if(options.some(o=>o.value===selected))q('src').value=selected;else if(sources.some(s=>s.id==='cwru-105'))q('src').value='cwru-105';
  controls();if(pick){if(q('src').value!==pick.id){message('该记录不可用，请检查是否已归档。',true);return}if(pick.channel&&[...q('channel').options].some(o=>o.value===pick.channel))q('channel').value=pick.channel;q('start').value=0;result=null;theory=[];q('output').hidden=true;text('markers','');message('已载入数据中心记录，请运行分析。')}
  text('catalog-note',data.warning);catalogReady=true;
 }catch(err){if(seq!==initSeq)return;message('数据目录连接失败：'+err.message,true);q('src').replaceChildren(new Option('上传 CSV / XLSX','upload'));controls()}finally{if(seq===initSeq)initPending=false}
}
window.addEventListener('faultlab:signal-source',e=>{if(!busy)init(e.detail);else message('当前分析尚未结束。',true)});
window.addEventListener('hashchange',()=>{if(location.hash==='#signalview'&&!busy&&!catalogReady&&!initPending)init()});
const add=(f,k,v)=>f.append(k,String(v));
q('run').onclick=async()=>{
 if(busy)return;
 const src=q('src').value,up=src==='upload',marine=isMarine();
 if(up&&(!q('file').files.length||!q('uniform').checked||!(+q('fs').value>0))){message('请上传文件、填写采样率并确认等间隔采样。',true);return}
 const data=new FormData();
 for(const [k,v] of Object.entries({source:src,channel:up?+q('col').value-1:q('channel').value,fs:q('fs').value,start:q('start').value,count:q('count').value,window:q('window').value,lo:!marine&&q('bp').checked?q('lo').value:0,hi:!marine&&q('bp').checked?q('hi').value:0,vmd:!marine&&q('vmd').checked,k:q('k').value,alpha:q('alpha').value}))add(data,k,v);
 if(up)data.append('file',q('file').files[0]);
 busy=true;q('run').disabled=true;q('src').disabled=true;q('output').hidden=true;result=null;message('正在进行本地数值计算…');
 try{result=await api('analyze',data);theory=[];text('markers','');render();message('分析完成 · '+result.count+' 点 / 共 '+result.total+' 点')}
 catch(err){message('分析失败：'+err.message,true)}
 finally{busy=false;q('run').disabled=false;q('src').disabled=false}
};
function setup(canvas,ymin,ymax,xmin,xmax,xlabel,ylabel){
 if(!canvas||canvas.clientWidth<10)return null;
 const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(devicePixelRatio||1,2);
 canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
 const ctx=canvas.getContext('2d');ctx.scale(dpr,dpr);
 const a={x:59,y:13,w:Math.max(10,w-76),h:h-53};
 const X=v=>a.x+(v-xmin)/(xmax-xmin||1)*a.w,Y=v=>a.y+(ymax-v)/(ymax-ymin||1)*a.h;
 ctx.font='11px system-ui';ctx.fillStyle='#627887';ctx.strokeStyle='#dfe8ec';ctx.lineWidth=1;
 for(let i=0;i<=4;i++){
  let t=i/4,x=a.x+t*a.w,y=a.y+t*a.h;
  ctx.beginPath();ctx.moveTo(x,a.y);ctx.lineTo(x,a.y+a.h);ctx.moveTo(a.x,y);ctx.lineTo(a.x+a.w,y);ctx.stroke();
  ctx.textAlign='center';ctx.fillText(Number((xmin+t*(xmax-xmin)).toPrecision(4)),x,a.y+a.h+15);
  ctx.textAlign='right';ctx.fillText(Number((ymax-t*(ymax-ymin)).toPrecision(3)),a.x-6,y+4);
 }
 ctx.textAlign='center';ctx.fillText(xlabel,a.x+a.w/2,h-5);
 ctx.save();ctx.translate(12,a.y+a.h/2);ctx.rotate(-Math.PI/2);ctx.fillText(ylabel,0,0);ctx.restore();
 ctx.save();ctx.beginPath();ctx.rect(a.x,a.y,a.w,a.h);ctx.clip();
 return {ctx,a,X,Y};
}
function line(canvas,p,{max=null,unit='',frequency=false,mark=false}={}){
 const xs=p.x,ys=p.y,from=xs[0],to=max==null?xs.at(-1):Math.min(max,xs.at(-1));
 let end=xs.findIndex(x=>x>to);if(end<0)end=xs.length;end=Math.max(1,end);
 const sub=ys.slice(0,end),high=Math.max(...sub),low=frequency?0:Math.min(...sub),pad=(high-low||Math.max(Math.abs(high),1))*.06;
 const frame=setup(canvas,frequency?0:low-pad,high+pad,from,to,frequency?'频率 (Hz)':'时间 (s)',unit);
 if(!frame)return;const {ctx,a,X,Y}=frame;
 ctx.strokeStyle='#087e88';ctx.lineWidth=1.2;ctx.beginPath();
 for(let i=0;i<end;i++){const x=X(xs[i]),y=Y(ys[i]);if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y)}
 ctx.stroke();
 if(mark){
  ctx.font='10px system-ui';ctx.fillStyle='#ab6028';ctx.strokeStyle='#b87545';ctx.setLineDash([4,3]);
  theory.filter(m=>m[1]<=to&&m[1]>=from).forEach(([name,hz],i)=>{const x=X(hz);ctx.beginPath();ctx.moveTo(x,a.y);ctx.lineTo(x,a.y+a.h);ctx.stroke();ctx.textAlign=x>a.x+a.w-55?'right':'left';ctx.fillText(name.split(' ')[0],x+3,a.y+12+(i%3)*12)});
  ctx.setLineDash([]);
 }
 ctx.restore();
}
function heat(canvas,st,max){
 const tx=st.t_edges,fy=st.f_edges;
 const frame=setup(canvas,0,max,tx[0],tx.at(-1),'时间 (s)','频率 (Hz)');if(!frame)return;
 const {ctx,X,Y}=frame;
 for(let i=0;i<st.db.length&&fy[i]<max;i++){
  const y=Y(Math.min(max,fy[i+1])),h=Y(fy[i])-y;
  for(let j=0;j<st.db[i].length;j++){const v=(st.db[i][j]+80)/80;const x=X(tx[j]);ctx.fillStyle='hsl('+Math.round(235-190*v)+' 75% '+Math.round(12+50*v)+'%)';ctx.fillRect(x,y,Math.max(1,X(tx[j+1])-x+.5),Math.max(1,h+.5))}
 }
 ctx.restore();
}
function redraw(){
 if(!result||root.hidden||q('output').hidden||root.getClientRects().length===0)return;
 const r=result;line(q('wave'),r.wave,{unit:r.meta.unit});
 if(!r.timed){const max=Math.min(r.fs/2,Math.max(1,Number(q('max').value)||r.fs/2));
  line(q('fft'),r.fft,{max,unit:r.meta.unit,frequency:true});line(q('env'),r.envelope,{max,unit:r.meta.unit,frequency:true,mark:true});heat(q('stft'),r.stft,max);
  if(r.vmd)r.vmd.modes.forEach((m,i)=>line(q('mode-'+i),{x:m.x.map(v=>v+r.start/r.fs),y:m.y},{unit:r.meta.unit}));
 }
}
const peakText=p=>p.length?p.map(([hz,a])=>fmt(hz)+' Hz / '+fmt(a)).join(' · '):'未发现有效谱峰';
function render(){
 const r=result;const m=r.meta;
 text('title',m.source+' · '+m.channel);
 text('description',(r.timed?'原始时间戳 · 相邻间隔 '+fmt(r.interval[0])+'–'+fmt(r.interval[1])+' s':'采样率 '+fmt(r.fs)+' Hz')+' · 第 '+r.start+' 至 '+(r.start+r.count-1)+' 点 · '+m.note);
 q('metrics').replaceChildren(...r.stats.map(([label,value])=>{const d=document.createElement('div'),s=document.createElement('small'),b=document.createElement('b');s.textContent=label;b.textContent=fmt(value);d.append(s,b);return d}));
 q('spectral').hidden=r.timed;
 if(!r.timed){
  q('max').max=r.fs/2;q('max').value=r.fs/2;text('resolution','FFT 分辨率 '+fmt(r.resolution)+' Hz · STFT '+fmt(r.stft.step)+' Hz');
  text('peaks','主要谱峰：'+peakText(r.fft.peaks));text('envpeaks',(r.band?'带通 '+r.band.join('–')+' Hz':'未带通')+' · 主要谱峰：'+peakText(r.envelope.peaks));
  q('modes').hidden=!r.vmd;
  q('mode-plots').replaceChildren();
  if(r.vmd){
   const v=r.vmd;text('vmd-meta','前 '+v.count+' 点 · '+v.iterations+' 次迭代 · '+(v.converged?'已收敛':'未达到收敛阈值')+' · 重构残差 RMS '+fmt(v.residual_rms)+' '+m.unit+' · 去均值、τ=0');
   v.centers.forEach((hz,i)=>{const box=document.createElement('div'),label=document.createElement('p'),canvas=document.createElement('canvas');box.className='sl-mode-item';label.textContent='模态 '+(i+1)+' · 中心频率 '+fmt(hz)+' Hz';canvas.id='sl-mode-'+i;box.append(label,canvas);q('mode-plots').append(box)});
  }
 }
 q('output').hidden=false;requestAnimationFrame(redraw);
}
q('max').onchange=redraw;window.addEventListener('resize',redraw);window.addEventListener('hashchange',()=>requestAnimationFrame(redraw));
q('marker-run').onclick=async()=>{
 try{
  const data=new FormData();for(const [k,id] of [['rpm','rpm'],['n','n'],['d','d'],['diameter','D'],['angle','angle']])add(data,k,q(id).value);
  theory=(await api('frequencies',data)).markers;
  text('markers',theory.map(([n,f])=>n+' '+fmt(f)+' Hz').join(' / '));redraw();
 }catch(err){theory=[];text('markers',err.message);redraw()}
};
function summary(){
 const r=result;if(!r)return '';
 return [r.meta.source+' / '+r.meta.channel+' ('+r.meta.unit+')',r.meta.note,'起点 '+r.start+'；点数 '+r.count+'；'+(r.timed?'实际秒时间戳，间隔 '+r.interval.map(fmt).join('–')+' s':'采样率 '+r.fs+' Hz'),
 r.stats.map(([k,v])=>k+' '+fmt(v)).join('；'),
 ...(!r.timed?['FFT 谱峰：'+peakText(r.fft.peaks),'包络谱峰：'+peakText(r.envelope.peaks)+(r.band?'，带通 '+r.band.join('–')+' Hz':'，未带通'),'FFT 分辨率 '+fmt(r.resolution)+' Hz；STFT 窗长 '+r.stft.window,
 ...(r.vmd?['VMD 中心频率 '+r.vmd.centers.map(fmt).join(' / ')+' Hz；'+(r.vmd.converged?'已收敛':'未收敛')+'；前 '+r.vmd.count+' 点；残差 RMS '+fmt(r.vmd.residual_rms)]:[]),
 ...(theory.length?['用户输入几何参数对应理论频率：'+theory.map(([n,f])=>n+' '+fmt(f)+' Hz').join(' / ')]:[])]:[]),
 '仅为信号计算摘要，非设备故障确诊；未包含图像。'].join('\n');
}
q('save').onclick=()=>{if(result)saveReport({local:true,title:'信号处理 · '+result.meta.source,answer:summary()})};
q('ai').onclick=()=>{if(!result)return;const s=summary();newChat();document.getElementById('scope').value=(result.meta.kind||sources.find(s=>s.id===q('src').value)?.kind)==='diesel'?'柴油机':(result.timed?'柴油机':'轴承');const p=document.getElementById('prompt');p.value=('结合故障文献，分析以下计算结果，区分证据和推测，并给出后续验证方法：\n'+s).slice(0,490);p.dispatchEvent(new Event('input'))};
init();
})()
