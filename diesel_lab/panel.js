;(()=>{
const m=MARINE_DATA, pick=$('marinePick')
const percent=(n,d)=>d?(n/d*100).toFixed(1)+'%':'无对应样本'
const scores=r=>[percent(r.tp,r.tp+r.fn),percent(r.fp,r.fp+r.tn),percent(2*r.tp,2*r.tp+r.fp+r.fn)]
const overall=scores(m.total)
for(const [label,v] of [['独立留出试验',m.rows.length],['异常召回率',overall[0]],['正常误报率',overall[1]],['异常 F1',overall[2]]]){
 const node=el('div','resultBlock')
 node.append(el('small','',label),el('h2','',v))
 $('marineCards').append(node)
}
put('marineNote',m.note)
put('marineMethod',m.method)
m.rows.forEach((r,i)=>pick.append(new Option(r.name,i)))
$('marineRows').append(table(['试验','正常点','异常点','异常召回','正常误报','异常 F1'],m.rows.map(r=>[r.name,r.tn+r.fp,r.fn+r.tp,...scores(r)])))
if(m.comparison){
 const [a,b]=m.comparison
 const block=$('marineCompare')
 block.append(el('h3','','对照实验 · 正常基线校准'),el('p','',a.rows.length+' 份试验的前 100 点均有正常标签。两种方法使用相同的训练与测试划分，均排除前 100 点。校准组逐通道减去本次试验前 100 点的中位数。缺少正常起始段的试验不参与本表。'),
 table(['输入','异常召回','正常误报','异常 F1'],[['原始测量',...scores(a.total)],['减去基线',...scores(b.total)]]),
 el('small','','此对照依据初步结果追加，属于探索性实验。部署时需要独立确认正常基线。'))
}
function selected(){return m.rows[Number(pick.value)]}
function summary(){
 const r=selected(),s=scores(r)
 return r.name+' · '+r.file+'\n异常召回 '+s[0]+'，正常误报 '+s[1]+'，异常 F1 '+s[2]+'。\n正常正确 '+r.tn+'，误报 '+r.fp+'，漏报 '+r.fn+'，异常正确 '+r.tp+'。\n'+m.note+'\n'+m.method+'\n数据来源 DOI 10.5281/zenodo.19857425'
}
function trace(r){
 const plot=el('div')
 if(!r.timeline)return plot
 plot.append(el('small','','按采样顺序从左向右 · 每格为一段，颜色越深代表该段异常点占比越高'))
 for(const [i,label] of ['实测','预测'].entries()){
  const line=el('div')
  line.style.cssText='display:flex;align-items:center;gap:1px;margin:8px 0'
  const name=el('small','',label)
  name.style.minWidth='40px'
  line.append(name)
  r.timeline.forEach((v,j)=>{
   const cell=el('span')
   cell.style.cssText='height:19px;flex:1;background:rgba('+(i?'194,91,30':'0,119,114')+','+(.07+.93*v[i])+')'
   cell.title=label+' · 第 '+(j+1)+' 段 · 异常点 '+percent(v[i],1)
   line.append(cell)
  })
  plot.append(line)
 }
 return plot
}
function display(){
 const r=selected()
 $('marineDetail').replaceChildren(el('h3','',r.name),el('small','',r.file),trace(r),table(['实测 / 预测','正常','异常'],[['正常',r.tn,r.fp],['异常',r.fn,r.tp]]),el('p','','本次试验漏报 '+r.fn+' 点、误报 '+r.fp+' 点。相邻采样点相关，不能当作独立故障事件。'))
}
pick.onchange=display
display()
$('marineReport').onclick=()=>saveReport({local:true,title:'柴油机异常检测 · '+selected().name,answer:summary()})
$('marineAsk').onclick=()=>{
 const r=selected()
 newChat()
 $('scope').value='柴油机'
 $('prompt').value='柴油机微弱故障检测中，'+r.name+'试验有 '+r.fp+' 个误报点、'+r.fn+' 个漏报点。结合文献，如何排查负载变化与传感器漂移的影响？'
 $('prompt').dispatchEvent(new Event('input'))
}
})()
