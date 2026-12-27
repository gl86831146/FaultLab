;(()=>{
 const folds=FOUR_DATA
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
