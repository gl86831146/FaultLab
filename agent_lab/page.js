;(()=>{
 const units=['rpm','MPa','MPa','MPa','kgf/cm²','m³/h',...Array(13).fill('°C'),'V','V','V','V','m³/h','m³/h']
 $('agunits').append(table(['输入列名','单位'],AG_COLUMNS.map((c,i)=>[c,units[i]])))
 const inputs=['agfile','agfs','agcol','agkind'], controls=[...inputs,'agstart','agbear','agdiesel','dsPublic','dsUpload','dsHp','dsFault','dsTrial']
 let current=null
 function notice(t,bad=false){put('agstatus',t);$('agstatus').classList.toggle('bad',bad)}
 function clear(){current=null;$('agout').hidden=true;notice('输入已更新，点击运行本地诊断。')}
 for(const key of inputs)$(key).oninput=clear
 const trials=DS_TRIALS
 trials.forEach((t,i)=>$('dsTrial').append(new Option(t.name,String(i))))
 $('dsTrial').value='4'
 const code=()=>Number($('dsFault').value)+Number($('dsHp').value)
 function selection(){
  put('dsBearingInfo',code()+'.mat · 用其他三个负载训练，比较随机森林和 CNN 在这份记录上各判对多少窗口。')
  put('dsMarineInfo',trials[Number($('dsTrial').value)].n.toLocaleString('zh-CN')+' 个采样点 · 用其余 14 份试验训练，对照实际异常标签查看误报和漏报。')
 }
 selection()
 for(const key of ['dsHp','dsFault','dsTrial'])$(key).onchange=()=>{clear();selection();notice('条件已更新，请运行对应实验。')}
 function mode(own){
  if($('dsLibrary').hidden===own)return
  clear()
  $('dsLibrary').hidden=own;$('dsOwn').hidden=!own
  $('dsPublic').setAttribute('aria-pressed',String(!own));$('dsUpload').setAttribute('aria-pressed',String(own))
  notice(own?'选择测量文件后运行本地诊断。':'选择一份公开记录，点击运行实验。')
 }
 $('dsPublic').onclick=()=>mode(false)
 $('dsUpload').onclick=()=>mode(true)
 function display(r){
  const c=r.comparison
  $('dsTruth').hidden=!c
  $('dsTruth').replaceChildren()
  if(c)$('dsTruth').append(el('h3','','数据集标注 · '+c.label),el('p','',c.text),table(c.heads,c.rows),el('small','',c.tip))
  put('agmethod',r.source+'　/　'+r.method)
  put('agtitle',r.title)
  put('agsplit',r.split);put('agdetail',r.detail);put('agnote',r.note)
  $('agstats').replaceChildren(...r.stats.map(([name,v])=>{const d=el('div');d.append(el('small','',name),el('b','',v));return d}))
  $('agtable').replaceChildren(table(r.heads,r.rows))
  $('agrefs').replaceChildren()
  for(const [i,h] of r.hits.entries()){
   const d=el('details')
   d.append(el('summary','','['+(i+1)+'] '+(h.title||h.name)+' · PDF 第 '+h.page+' 页'),el('p','',h.text))
   $('agrefs').append(d)
  }
  if(!r.hits.length)put('agrefs','未取得文献片段，请检查本地索引。')
  r.summary=r.summary.replace(/。{2,}/g,"。");caseStart(r);current=r;$('agout').hidden=false
  notice('本机诊断已完成 · 检索到 '+r.hits.length+' 个相关片段。文献用于复核，不能证明预测正确。')
 }
 async function run(demo){
  clear()
  const body=new FormData()
  if(demo)body.append('demo',demo)
  else{
   const file=$('agfile').files[0]
   if(!file)return notice('请先选择文件，或切换到公开数据集。',true)
   body.append('file',file);body.append('kind',$('agkind').value)
   body.append('channel',$('agcol').value);body.append('fs',$('agfs').value||'0')
  }
  controls.forEach(k=>$(k).disabled=true)
  notice('正在本机检查数据、运行模型并检索文献…')
  try{display(await request('/agent/run',body));$('agstatus').scrollIntoView({block:'start'})}
  catch(e){notice(e.message==='Not Found'?'服务仍为旧版，请重新运行 Start.cmd。':e.message,true)}
  finally{controls.forEach(k=>$(k).disabled=false)}
 }
 $('agstart').onclick=()=>run('')
 $('agbear').onclick=()=>run('cwru-'+code())
 $('agdiesel').onclick=()=>run('marine-'+$('dsTrial').value)
 $('agsave').onclick=()=>{if(current)saveCase(current)}
 $('agchat').onclick=()=>{if(current)openCase(current)}
})()
