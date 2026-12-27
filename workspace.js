function table(headers,rows){
 const t=el('table','gridtable')
 for(const [i,row] of [headers,...rows].entries()){
 const tr=el('tr')
 for(const value of row){const td=el(i?'td':'th');if(value instanceof Node)td.append(value);else td.textContent=value;tr.append(td)}
 t.append(tr)}
 return t
}
function readStore(key,fallback=[]){try{return JSON.parse(localStorage.getItem(key)||'null')||fallback}catch{return fallback}}
function storeList(key,items){
 try{localStorage.setItem(key,JSON.stringify(items));return true}
 catch{window.alert('浏览器存储不可用或空间不足，请导出已有记录后清理。');return false}
}
function ranges(ch){
 const spans=[]
 for(const [a,b] of ch.events){
 if(spans.length&&spans.at(-1)[1]===a)spans.at(-1)[1]=b
 else spans.push([a,b])
 }
 return spans.map(([a,b])=>fmt(a)+'–'+fmt(b)+' s').join('、')||'无'
}
function snapshot(){
 if(!signal||$('report').hidden)return null
 const channels=data.channels.map(c=>[c.name,fmt(c.rms),fmt(c.peak),c.hz===null?'—':fmt(c.hz),c.count+'/24',ranges(c)])
 const label=data.kind==='bearing'?'轴承':'柴油机'
 const overview=label+' · '+signal.name+'，采样率 '+fmt(data.fs)+' Hz，'+data.rows+' 点。RMS '+fmt(signal.rms)+'，峰值 '+fmt(signal.peak)+'，主频 '+(signal.hz?fmt(signal.hz)+' Hz':'无')+'，偏离基线 '+signal.count+'/24 窗，区间 '+ranges(signal)+'。'
 return {title:$('source').textContent,kind:label,overview,channels,selected:signal.name,rule:$('explain').textContent,
 active:data.channels.filter(c=>c.count).map(c=>c.name),demo:data.demo}
}
const channelHead=['通道','RMS','绝对峰值','主频 Hz','偏离窗','偏离区间']
function runSummary(s){return (s.demo?'模拟数据':'导入数据')+'。'+s.overview+'所有偏离通道：'+(s.active.join('、')||'无')+'。前八窗为假定正常基线，不能确诊。'}
function infoBlock(s){
 const div=el('div','snapshot')
 div.append(el('b','',s.title),el('p','',s.overview))
 const scroll=el('div','tablebox');scroll.append(table(channelHead,s.channels));div.append(scroll,el('p','',s.rule))
 return div
}
function record(chat,m){
 chat.turns.push(m);sessions=[chat,...sessions.filter(c=>c!==chat)].slice(0,25);remember()
}
async function inspectRun(){
 const s=snapshot()
 if(!s)return window.alert('请先运行一次检测。')
 if(pending)return window.alert('请等待本轮问答结束。')
 const q=s.kind==='轴承'?'轴承 振动 包络谱 冲击 诊断':'柴油机 多元统计 微弱故障'
 newChat()
 const chat={turns:[]};active=chat
 $('scope').value=s.kind
 let hits=[],issue=''
 try{hits=await request('/search?'+new URLSearchParams({q,kind:s.kind}))}catch{issue='文献检索未完成。'}
 const message=['**'+(s.demo?'模拟数据 · ':'')+'检测摘要**',s.overview,
 '**通道对比**',s.active.length?'出现偏离的通道有 '+s.active.join('、')+'。':'没有通道超过本次设定的阈值。', 
 '**判读限制**','前 8 窗假定为同工况正常数据。若基线已异常或发生负载变化，结果可能失真。'+(s.kind==='轴承'?'主频不能单独定位内外圈故障，还需转速、轴承几何参数与包络谱。':'建议对照负载、转速与各传感器同步变化，单通道越界不能确定故障部件。'),issue].join('\n')
 record(chat,{q:'分析这次'+s.kind+'检测 · '+s.selected,kind:s.kind,answer:message,hits,snapshot:s,local:true})
 if(active===chat){$('prompt').value='结合文献，如何验证这次'+s.kind+'检测中的异常？';paint()}
}
function saveReport(r){
 const list=readStore('labReports')
 if(!storeList('labReports',[{...r,date:new Date().toLocaleString('zh-CN'),id:crypto.randomUUID()},...list].slice(0,40)))return
 location.hash='reports';showReports()
}
function reportBody(r){
 const body=el('div','reportBody')
 body.append(el('small','','FaultLab · '+r.date),el('h2','',r.title))
 if(r.snapshot)body.append(infoBlock(r.snapshot))
 if(r.result)body.append(resultBlock(r.result))
 if(r.answer)body.append(el('h3','',r.local?'本地分析':'AI 回答 · 需复核'),el('div','answerText',r.answer))
 if(r.hits?.length){
 body.append(el('h3','','检索片段'))
 r.hits.forEach((h,i)=>body.append(el('b','','['+(i+1)+'] '+h.name+' · PDF 第 '+h.page+' 页'),el('p','',h.text)))
 }
 return body
}
function showReports(){
 const rows=readStore('labReports')
 put('saved',rows.length?'':'暂无报告。可在故障检测、实验或单条回答下保存。')
 for(const r of rows){
 const card=el('details','savedCard'),bar=el('div','row')
 bar.append(button('打印 / 保存 PDF',()=>{$('printout').replaceChildren(reportBody(r));document.body.classList.add('printing');window.print();document.body.classList.remove('printing')}),
 button('删除',()=>{if(confirm('删除这份本地报告？')){storeList('labReports',readStore('labReports').filter(x=>x.id!==r.id));showReports()}}))
 card.append(el('summary','',r.title+' · '+r.date),bar,reportBody(r));$('saved').append(card)
 }
}
$('saveRun').onclick=()=>{const s=snapshot();if(s)saveReport({title:s.title+' · 检测报告',snapshot:s});else window.alert('请先运行检测')}
const pct=x=>(100*x).toFixed(1)+'%'
function resultBlock(r){
 const div=el('div','resultBlock')
 div.append(el('h3','','留出 '+r.hold+' HP · 准确率 '+pct(r.accuracy)+' · 宏平均 F1 '+r.macro.toFixed(3)),
 el('p','','训练记录 '+r.train.join(', ')+' ｜ 测试记录 '+r.test.join(', ')),
 el('h3','','混淆矩阵 · 窗口数'),table(['真实 ↓ / 预测 →',...r.labels],r.matrix.map((row,i)=>[r.labels[i],...row])),
 table(['类别','训练窗','测试窗','精确率','召回率','F1'],r.per_class.map((x,i)=>[r.labels[i],r.counts[0][i],x.support,pct(x.precision),pct(x.recall),x['f1-score'].toFixed(3)])),
 el('p','','CWRU 12 kHz 驱动端编号映射 · 随机森林 120 棵树 · 种子 42 · 窗长 2048 点，无重叠。标签来自文件中的通道编号，不校验文件来源。仅三类故障，无健康类。'))
 return div
}
$('fileset').append(table(['负载','内圈','滚动体','外圈 6 点'],[0,1,2,3].map(n=>[n+' HP',...[105,118,130].map(k=>(k+n)+'.mat')])))
$('train').onclick=async()=>{
 const files=Array.from($('mats').files)
 if(files.length<6||files.length>12)return put('progress','请选择 6 至 12 份文件。')
 const b=new FormData()
 b.append('hold',$('hold').value);files.forEach(f=>b.append('files',f))
 $('train').disabled=true;put('scores','');put('progress','正在本机提取特征并训练…')
 try{
 const r=await request('/experiment',b)
 put('progress','本次实验完成，未替换在线检测模型。')
 $('scores').append(resultBlock(r),button('保存实验报告',()=>saveReport({title:'跨负载分类实验 · '+r.hold+' HP',result:r})))
 }catch(e){put('progress',e.message==='Not Found'?'请关闭旧服务窗口，重新双击 Start.cmd 加载实验模块。':e.message)}
 finally{$('train').disabled=false}
}
$('inspectRun').onclick=inspectRun
$('runReport').onclick=$('saveRun').onclick
function updateRun(){
 const s=snapshot()
 if(!s)return
 $('compare').replaceChildren(table(channelHead,s.channels))
 put('interval',ranges(signal))
}

