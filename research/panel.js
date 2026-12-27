;(()=>{
 const records=COMPARE_RESULTS.results, names=['RF','1D-CNN','LSTM','1D-CNN-RMS','LSTM-RMS']
 const box=el('div','resultBlock'),select=el('select'),area=el('div','tablebox')
 const label=g=>g===1?'原始测试信号':'模拟幅值 × '+g
 const mean=(arr,k)=>arr.reduce((s,x)=>s+x[k],0)/arr.length
 const rows=g=>names.map(n=>{
   const subset=records.filter(x=>x.gain===g&&x.model===n)
   return [n,pct(mean(subset,'accuracy')),mean(subset,'macro').toFixed(3),...Array.from({length:4},(_,i)=>pct(mean(subset.filter(x=>x.hold===i),'accuracy')))]
 })
 const heads=['模型','平均准确率','宏 F1','0 HP','1 HP','2 HP','3 HP']
 function show(){area.replaceChildren(table(heads,rows(Number(select.value))))}
 ;[1,0.5,2].forEach(g=>select.append(new Option(label(g),String(g))))
 select.onchange=show
 const note='RMS 组先按窗口去均值并除以均方根。每轮留出一个完整负载，三个种子重复评估。平均值按四轮与三个种子等权计算。仅测试信号改变幅值，模拟变化不能代表新设备。正常和故障记录的原始采样率不同，结果可能受采集差异影响。'
 const summary=()=>['轴承四分类 · CWRU 16 份记录，915 个窗口',note,...[1,.5,2].map(g=>[label(g),heads.join(' / '),...rows(g).map(r=>r.join(' / '))].join('\n'))].join('\n\n')
 const tools=el('div','row')
 tools.append(select,button('保存对比报告',()=>saveReport({local:true,title:'轴承四分类 · 模型对比',answer:summary()})),button('带结果去问 AI',()=>{
   newChat()
   $('scope').value='轴承'
   $('prompt').value='轴承故障诊断中，测试信号为'+label(Number(select.value))+'，各方案平均准确率为'+rows(Number(select.value)).map(r=>r[0]+' '+r[1]).join('、')+'。结合文献，如何用独立设备验证泛化能力？'
   $('prompt').dispatchEvent(new Event('input'))
 }))
 box.append(el('h2','','轴承四分类 · 模型对比'),el('small','','预计算实验 · 随机森林使用时频特征，CNN 与 LSTM 使用分帧频带序列。比较的是五套处理方案。'),tools,area,el('p','',note))
 show()
 $('experiment').prepend(box)
})()
