function table(headers,rows){
 const t=el('table','gridtable')
 for(const [i,row] of [headers,...rows].entries()){
 const tr=el('tr')
 for(const value of row)tr.append(el(i?'td':'th','',String(value)))
 t.append(tr)}
 return t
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
 return {title:$('source').textContent,kind:label,overview,channels,selected:signal.name,rule:$('explain').textContent,active:data.channels.filter(c=>c.count).map(c=>c.name),demo:data.demo}
}
const channelHead=['通道','RMS','绝对峰值','主频 Hz','偏离窗','偏离区间']
function brief(s){return (s.demo?'模拟数据':'导入数据')+'。'+s.overview+'所有偏离通道：'+(s.active.join('、')||'无')+'。前八窗为假定正常基线，不能确诊。'}
function info(s){
 const div=el('div','snapshot')
 div.append(el('b','',s.title),el('p','',s.overview))
 const scroll=el('div','tablebox');scroll.append(table(channelHead,s.channels));div.append(scroll,el('p','',s.rule))
 return div
}
function compareRun(){
 const s=snapshot()
 if(!s)return
 $('compare').replaceChildren(table(channelHead,s.channels))
 put('interval',ranges(signal))
}
$('inspect').onclick=async()=>{
 const s=snapshot()
 if(!s)return window.alert('请先运行检测。')
 if(pending)return window.alert('请等待本轮问答结束。')
 const q=s.kind==='轴承'?'轴承 振动 包络谱 冲击 诊断':'柴油机 多元统计 微弱故障'
 newChat()
 const chat={turns:[]};active=chat
 $('scope').value=s.kind
 let hits=[],issue=''
 try{hits=await request('/search?'+new URLSearchParams({q,kind:s.kind}))}catch{issue='文献检索未完成。'}
 const answer=['**'+(s.demo?'模拟数据 · ':'')+'检测摘要**',s.overview,'**通道对比**',s.active.length?'出现偏离的通道有 '+s.active.join('、')+'。':'没有通道超过本次设定的阈值。',
 '**判读限制**','前 8 窗假定为同工况正常数据。若基线已异常或发生负载变化，结果可能失真。'+(s.kind==='轴承'?'主频不能单独定位内外圈故障，还需转速、轴承几何参数与包络谱。':'建议对照负载、转速与各传感器同步变化，单通道越界不能确定故障部件。'),issue].join('\n')
 chat.turns.unshift({q:'分析这次'+s.kind+'检测 · '+s.selected,kind:s.kind,answer,hits,snapshot:s,local:true})
 sessions=[chat,...sessions.filter(c=>c!==chat)].slice(0,25);remember()
 if(active===chat){$('include').checked=true;$('prompt').value='结合文献，如何验证这次'+s.kind+'检测结果？';paint()}
}
function records(){return JSON.parse(localStorage.getItem('labReports')||'[]')}
function saveReport(r){
 if(!answerReportable(r))return window.alert('本次回答未通过完整性或引用核验，不能保存为科研报告。')
 try{localStorage.setItem('labReports',JSON.stringify([{...r,date:new Date().toLocaleString('zh-CN'),id:crypto.randomUUID()},...records()].slice(0,40)))}
 catch{return window.alert('浏览器空间不足或未启用本地存储，未保存。')}
 location.hash='reports';showReports()
}
function reportBody(r){
 if(r.diagnosis)return caseReport(r)
 const body=el('div','reportBody')
 body.append(el('small','','FaultLab · '+r.date),el('h2','',r.title))
 if(r.snapshot)body.append(info(r.snapshot))
 if(r.result)body.append(resultBlock(r.result))
 if(r.answer)body.append(el('h3','',r.local?'本地分析':'AI 回答 · 需复核'),el('div','answerText',r.answer))
 if(r.hits?.length){
 body.append(el('h3','','检索片段'))
 r.hits.forEach((h,i)=>body.append(el('b','','['+(i+1)+'] '+h.name+' · PDF 第 '+h.page+' 页'),el('p','',h.text)))
 }
 return body
}
function showReports(){
 const rows=records()
 put('saved',rows.length?'':'暂无报告。可在故障检测、实验或单条回答下保存。')
 for(const r of rows){
 const card=el('details','savedCard'),bar=el('div','row')
 bar.append(button('打印 / 保存 PDF',()=>{$('printout').replaceChildren(reportBody(r));document.body.classList.add('printing');window.print();document.body.classList.remove('printing')}),
 button('删除',()=>{if(confirm('删除这份本地报告？')){localStorage.setItem('labReports',JSON.stringify(records().filter(x=>x.id!==r.id)));showReports()}}))
 if(r.diagnosis)bar.append(button('导出 HTML',()=>exportCase(r)),button('基于报告新建问答',()=>{
 if(pending)return window.alert('请等当前问答完成。')
 const copy=structuredClone(r.diagnosis);copy.caseId=crypto.randomUUID();openCase(copy)
 }))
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
 el('p','',r.labels.length===4?'正常驱动端按 48 kHz 降至 12 kHz，故障驱动端 12 kHz。随机森林 120 棵树，种子 42，窗长 2048 点，无重叠。每类每负载仅一份记录，不能外推到现场。':'CWRU 12 kHz 驱动端编号映射 · 随机森林 120 棵树 · 种子 42 · 窗长 2048 点，无重叠。标签来自通道编号，不校验文件来源。仅三类故障，无健康类。'))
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
 }catch(e){put('progress',e.message)}
 finally{$('train').disabled=false}
}

function viewBenchmark(b){
 const panel=$('folds')
 panel.replaceChildren()
 const foldRows=b.results.map(r=>[r.hold+' HP',r.train.length,r.test.length,r.counts[1].reduce((a,x)=>a+x,0),pct(r.accuracy),r.macro.toFixed(3)])
 panel.append(table(['测试负载','训练文件','测试文件','测试窗口','准确率','宏 F1'],foldRows),el('p','','12 kHz 驱动端 · 0.007 英寸 · 仅三类已知故障，未包含健康样本。每个负载每类只有一份记录，不能将同一记录中的窗口视作独立设备。'))
 const bar=el('div','row')
 for(const r of b.results)bar.append(button('查看 '+r.hold+' HP',()=>{
 $('scores').replaceChildren(resultBlock(r),button('保存实验报告',()=>saveReport({title:'CWRU · 留出 '+r.hold+' HP',result:r})))
 }))
 panel.append(bar)
 bar.firstChild.click()
}
$('builtin').onclick=async()=>{
 $('builtin').disabled=true
 put('benchState','正在本机训练四轮随机森林…')
 try{
 const b=await request('/experiment/builtin',new FormData())
 viewBenchmark(b)
 put('benchState','已在本机完成 · 四轮平均准确率 '+pct(b.mean))
 }catch(e){put('benchState','未完成 · '+e.message)}
 finally{$('builtin').disabled=false}
}

// CWRU4 BEGIN
;(()=>{
 const folds=[{"labels": ["\u6b63\u5e38", "\u5185\u5708", "\u6eda\u52a8\u4f53", "\u5916\u5708\uff086 \u70b9\uff09"], "hold": 0, "train": [98, 99, 100, 106, 107, 108, 119, 120, 121, 131, 132, 133], "test": [97, 105, 118, 130], "counts": [[177, 178, 177, 177], [29, 59, 59, 59]], "matrix": [[29, 0, 0, 0], [0, 59, 0, 0], [0, 0, 59, 0], [0, 0, 0, 59]], "accuracy": 1.0, "macro": 1.0, "per_class": [{"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 29.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}]}, {"labels": ["\u6b63\u5e38", "\u5185\u5708", "\u6eda\u52a8\u4f53", "\u5916\u5708\uff086 \u70b9\uff09"], "hold": 1, "train": [97, 99, 100, 105, 107, 108, 118, 120, 121, 130, 132, 133], "test": [98, 106, 119, 131], "counts": [[147, 178, 177, 177], [59, 59, 59, 59]], "matrix": [[59, 0, 0, 0], [0, 59, 0, 0], [0, 0, 59, 0], [0, 0, 0, 59]], "accuracy": 1.0, "macro": 1.0, "per_class": [{"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}]}, {"labels": ["\u6b63\u5e38", "\u5185\u5708", "\u6eda\u52a8\u4f53", "\u5916\u5708\uff086 \u70b9\uff09"], "hold": 2, "train": [97, 98, 100, 105, 106, 108, 118, 119, 121, 130, 131, 133], "test": [99, 107, 120, 132], "counts": [[147, 178, 177, 177], [59, 59, 59, 59]], "matrix": [[59, 0, 0, 0], [0, 59, 0, 0], [0, 0, 59, 0], [0, 0, 0, 59]], "accuracy": 1.0, "macro": 1.0, "per_class": [{"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}]}, {"labels": ["\u6b63\u5e38", "\u5185\u5708", "\u6eda\u52a8\u4f53", "\u5916\u5708\uff086 \u70b9\uff09"], "hold": 3, "train": [97, 98, 99, 105, 106, 107, 118, 119, 120, 130, 131, 132], "test": [100, 108, 121, 133], "counts": [[147, 177, 177, 177], [59, 60, 59, 59]], "matrix": [[59, 0, 0, 0], [0, 60, 0, 0], [0, 0, 59, 0], [0, 0, 0, 59]], "accuracy": 1.0, "macro": 1.0, "per_class": [{"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 60.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}, {"precision": 1.0, "recall": 1.0, "f1-score": 1.0, "support": 59.0}]}]
 const box=el('div','resultBlock'), tools=el('div','row'), detail=el('div')
 const total=folds.reduce((n,f)=>n+f.counts[1].reduce((a,b)=>a+b),0)
 box.append(el('h2','','正常与故障四分类'),el('p','','本机训练结果 · 16 份记录 · '+total+' 个测试窗 · 每轮留出一个完整负载'),
 table(['测试负载','准确率','宏 F1','正常误报 / 正常窗','故障漏报 / 故障窗'],folds.map(f=>{
 const m=f.matrix,n=f.counts[1]
 return [f.hold+' HP',pct(f.accuracy),f.macro.toFixed(3),(n[0]-m[0][0])+' / '+n[0],m.slice(1).reduce((a,r)=>a+r[0],0)+' / '+n.slice(1).reduce((a,b)=>a+b)]
 })),el('p','','同一台架，每类每负载只有一份记录。正常信号经降采样，模型可能利用采集差异。窗口表现不能代表其他设备或现场误报率。'),tools,detail)
 for(const f of folds)tools.append(button('查看 '+f.hold+' HP',()=>{
  detail.replaceChildren(resultBlock(f),button('保存四分类报告',()=>saveReport({title:'轴承四分类 · 留出 '+f.hold+' HP',result:f})))
 }))
 $('experiment').prepend(box,el('h2','','原实验 · 三类已知故障'))
 tools.firstChild.click()
})()

// CWRU4 END
function initBenchmark(){
 const saved=/*BENCHMARK*/null
 if(saved){
  viewBenchmark(saved)
  put('benchState','本地验证记录 · 四轮平均准确率 '+pct(saved.mean)+' · 宏 F1 '+saved.macro.toFixed(3))
 }
 fetch('/openapi.json',{cache:'no-store'}).then(r=>r.json()).then(schema=>{
  if(schema.paths && !schema.paths['/experiment/builtin']){
   $('builtin').disabled=true
   $('train').disabled=true
   put('benchState','当前服务仍是旧版。请关闭原服务窗口，再双击 Start.cmd 启用训练。')
  }
 }).catch(()=>{})
}
initBenchmark()
