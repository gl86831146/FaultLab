
const $=id=>document.getElementById(id),put=(id,t)=>$(id).textContent=t,fmt=n=>Number(n.toPrecision(5)).toString()
let data,signal,spectrum=false,ticket=0
async function request(path,body){
 let r;try{r=await fetch(path,body?{method:'POST',headers:{'X-Local':'1'},body}:{})}catch(e){lost();throw Error("本地服务连接中断，请运行 Start.cmd 后重试。")}const v=await r.json()
 if(!r.ok)throw Error(v.detail instanceof Array?'请检查输入参数':v.detail)
 return v
}
function reset(){ticket++;$('report').hidden=true;put('error','')}
async function detect(demo){
 reset();const k=$('kind').value,f=$('file').files[0],id=ticket
 $('csv').href='/sample/'+k
 if(!demo&&!f)return put('error','请先选择数据文件，或点击加载示例')
 const body=new FormData()
 body.append('kind',k);body.append('fs',demo?1024:$('fs').value)
 if(!demo)body.append('file',f)
 try{
 const result=await request('/detect',body)
 if(id!==ticket)return
 data=result;data.kind=k
 $('channel').replaceChildren(...data.channels.map((s,i)=>new Option(s.name+' · '+s.count+' 个异常窗',i)))
 put('source', (k==='bearing'?'轴承振动':'柴油机监测')+' / '+(demo?'模拟数据':f.name))
 put('meta',data.rows+' 个采样点 · '+data.fs+' Hz · '+data.channels.length+' 个有效通道 · 跳过 '+data.ignored+' 列 · '+(data.rows%32)+' 个尾部采样点未参与分窗')
 $('report').hidden=false;spectrum=false;show()
 }catch(e){if(id===ticket)put('error',e.message)}
}
function show(){
 signal=data.channels[$('channel').selectedIndex]
 put("context","（"+$("source").textContent+" · "+signal.name+"）");const s=signal
 put('state',s.count?'检测到偏离基线':'未检测到偏离基线')
 $('stats').innerHTML=['均方根 RMS','绝对峰值','主频 / Hz','异常窗口数'].map((t,i)=>'<div><small>'+t+'</small><b>'+[fmt(s.rms),fmt(s.peak),s.hz?fmt(s.hz):'—',s.count+' / 24'][i]+'</b></div>').join('')
 put('interval',(s.events.map(([a,b])=>fmt(a)+'–'+fmt(b)+' s').join('、')||'无异常窗口')+'\n')
 put('explain','将数据分成 32 窗，前 8 窗建立基线。'+(data.kind==='bearing'?'振动标准差':'通道均值')+'超出 '+fmt(s.start)+' ± '+fmt(s.limit)+' 时标记异常。阈值取基线 3 倍标准差、基线绝对均值的 1% 和 10⁻¹² 中的最大值。仅用于初筛，无法据此确定故障类型。')
 draw()
}
function draw(){
 if(!signal||$('report').hidden)return
 const a=spectrum?signal.spec:signal.wave,c=$('chart'),w=c.clientWidth,h=245,g=c.getContext('2d')
 c.width=w*2;c.height=h*2;g.scale(2,2);g.font='11px Arial'
 const lo=Math.min(...a),hi=Math.max(...a),span=hi-lo||1,x=i=>62+(w-78)*i,y=v=>12+197*(hi-v)/span,total=spectrum?data.fs/2:data.rows/data.fs
 put('title',spectrum?'幅值谱 · Hann 窗':'时域波形 · 橙色为异常窗口');put('switch',spectrum?'查看波形':'查看频谱')
 g.fillStyle='#fff0db'
 if(!spectrum)for(const [l,r] of signal.events)g.fillRect(x(l/total),12,x(r/total)-x(l/total),197)
 g.fillStyle='#587586';g.strokeStyle='#e2e9ed'
 for(let i=0;i<=4;i++){const v=hi-span*i/4;g.fillText(fmt(v),0,y(v)+4,58);g.beginPath();g.moveTo(62,y(v));g.lineTo(w-16,y(v));g.stroke();g.textAlign=i===4?'right':'left';g.fillText(fmt(total*i/4)+(spectrum?' Hz':' s'),x(i/4),230);g.textAlign='left'}
 g.strokeStyle='#078a83';g.lineWidth=1.1;g.beginPath();a.forEach((v,i)=>g.lineTo(x(i/(a.length-1)),y(v)));g.stroke()
}
$('channel').onchange=show;$('switch').onclick=()=>{spectrum=!spectrum;draw()}
$('demo').onclick=$('kind').onchange=()=>{$('file').value='';$('fs').value=1024;detect(true)}
$('file').onchange=$('fs').oninput=reset;$('run').onclick=()=>detect(false)
function displayLib(v){
 put('summary',v.files.length+' 篇 · '+v.files.reduce((a,x)=>a+x.pages,0)+' 页 · '+v.chunks+' 个文本块')
 put('model',v.offline?'离线预览':v.ready?'DeepSeek · 已配置密钥':'未配置密钥')
 if(v.offline){$('alert').hidden=false;put('alert','当前为离线预览。如需 DeepSeek 问答，请双击 Start.cmd 打开 8766 正式服务。');$('send').disabled=true}
 put('total',v.files.length);window.offline=v.offline;put('health','● 本地服务运行中')
 $('library').replaceChildren()
 for(const x of v.files){
 let p=document.createElement('p');p.textContent=x.kind+' / '+x.title+' · '+x.pages+' 页 · '+x.name;$('library').append(p)
 }
}
request('/library').then(displayLib).catch(e=>put('answer',e.message))
function renderHits(hits){

 $('results').replaceChildren()
 hits.forEach((h,i)=>{
 let block=document.createElement('details'),heading=document.createElement('summary'),p=document.createElement('p'),tag=document.createElement('small')
 block.open=i===0
 heading.textContent='['+(i+1)+'] '+h.title+' · PDF 第 '+h.page+' 页'
 tag.textContent=h.name+'　'+h.terms.join(' · ')
 p.textContent=h.text;if(h.ranks){tag.textContent+=' · V1.3 召回排名 '+Object.entries(h.ranks).map(([k,v])=>k.toUpperCase()+' #'+v).join(' / ')+' · 重排分 '+h.rank_score+'（非概率）'}block.append(heading,tag,p,button('带着问题去对话',()=>{newChat();$('chat-fusion').checked=$('kb-fusion').checked;$('prompt').value=$('q').value;$('scope').value=$('filter').value}));$('results').append(block)
 })
}
async function busy(fn){
 for(const id of ['upload','ask'])$(id).disabled=true
 try{await fn()}catch(e){put(location.hash==='#papers'?'notice':'answer',e.message)}
 finally{for(const id of ['upload','ask'])$(id).disabled=id==='generate'&&window.offline}
}
$('upload').onclick=()=>busy(async()=>{
 const f=$('doc').files[0];if(!f)return put('notice','请先选择文档')
 const b=new FormData();b.append('file',f);b.append('kind',$('category').value)
 put('notice','正在解析并更新索引…');displayLib(await request('/document',b));put('notice','已保存至本地文献库')
})
function query(ai){return busy(async()=>{
 const q=$('q').value.trim(),kind=$('filter').value
 if(!q)return put('answer','请先输入问题')
 renderHits([]);put('answer','检索中…')
 const hits=await request('/search?'+new URLSearchParams({q,kind,strategy:$('kb-fusion').checked?'fusion':'active'}))
 renderHits(hits)
 if(!hits.length)return put('answer','没有匹配证据，请更换关键词或分类。')
 put('answer','找到 '+hits.length+' 条原文 · 按相关性排序')
})}
$('ask').onclick=()=>query(false)
$('q').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)$('ask').click()}
for(const q of ['轴承内圈与外圈故障的包络谱','柴油机微弱故障','柴油机失火 XGBoost','轴承剩余寿命预测']){
 const b=document.createElement('button');b.textContent=q;b.onclick=()=>{$('filter').value='全部';$('q').value=q;$('ask').click()};$('examples').append(b)
}

/* chat scripts */
function lost(){$('alert').hidden=false;put('alert','本地服务连接中断。请重新运行 Start.cmd 并打开新页面。');put('health','服务离线');put('model','连接中断')}
$('test').onclick=async()=>{put('status','正在连接…');try{let r=await request('/connection',new FormData());put('status',r.message);put('model',r.message)}catch(e){put('status',e.message)}}
async function graph(){
 const term=$('term').value||'轴承'
 try{
 const g=await request('/relations?term='+encodeURIComponent(term))
 if(!$('term').options.length)$('term').replaceChildren(...g.options.map(t=>new Option(t,t)))
 if($('term').value!==term)return
 put('concept',term);put('branches',g.nodes.length?'':'暂无匹配文献');put('pages','')
 for(const n of g.nodes){
 const b=document.createElement('button'),count=document.createElement('small')
 b.textContent=n.title;count.textContent=n.pages.length+' 页';b.append(count)
 b.onclick=()=>put('pages',n.title+' · PDF 页码 '+n.pages.join('、'))
 $('branches').append(b)
 }
 }catch(e){put('pages',e.message)}
}
$('term').onchange=graph
function navigate(){
 const links=[...document.querySelectorAll('nav a')]
 const current=links.find(a=>a.hash===location.hash)||links[0]
 links.forEach(a=>{a.classList.toggle('active',a===current);$(a.hash.slice(1)).hidden=a!==current})
 document.body.classList.toggle('chatting',current.hash==='#chat');put('heading',current.textContent);if(current.hash==='#chat')paint()
 if(current.hash==='#detect')requestAnimationFrame(draw)
 if(current.hash==='#graphview')graph()
 if(current.hash==='#history')historyView()
 window.scrollTo(0,0)
}
window.onhashchange=navigate;navigate()
window.onresize=draw;detect(true)
