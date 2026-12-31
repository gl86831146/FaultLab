/* Each case belongs to one diagnosis, independent of the live signal viewer. */
function caseTopics(r){
 const list=r.device==='轴承'?[
  ['内圈','核对内圈特征频率与转频边带',/内圈|BPFI|inner[ -]race|inner ring/i],
  ['外圈','核对外圈特征频率及倍频',/外圈|BPFO|outer[ -]race|outer ring/i],
  ['滚动体','对照滚动体自转频率与调制',/滚动体|BSF|ball fault|rolling element fault/i],
  ['包络谱','对比原始频谱与包络谱',/包络|envelop/i],
  ['转速与负载','对照同转速、同负载下的基线',/转速|负载|speed|load|rpm/i]
 ]:[
  ['负载变化','排查负载切换与异常段重合的情况',/负载|负荷|load|operating condition/i],
  ['多元统计','核对多个通道是否同步偏移',/多元|多变量|multivariate|principal component|\bPCA\b/i],
  ['微弱故障','核对小幅偏移是否持续',/微弱|弱故障|weak|incipient|subtle/i],
  ['排气温度','核对各缸排温差与工况',/排气温度|排温|exhaust.{0,18}temp/i],
  ['传感器','检查测量漂移与单位换算',/传感器|sensor|drift/i]
 ]
 return list.map(([term,action,pattern])=>({term,action,indices:r.hits.map((h,i)=>pattern.test(h.text)?i:-1).filter(i=>i>=0)}))
  .sort((a,b)=>Number(r.title.includes(b.term))-Number(r.title.includes(a.term))||b.indices.length-a.indices.length)
}
function caseStart(r){
 r.caseId=crypto.randomUUID()
 r.when=new Date().toLocaleString('zh-CN',{hour12:false})
 r.review=(r.device==='轴承'?['确认采样率、单位和传感器位置','核对轴承型号、转速与负载','对照包络谱和同工况健康样本']:['核对 25 项通道的名称、单位与量程','比对负载切换与异常发生时段','排查传感器漂移并核对维护记录']).map(text=>({text,done:false}))
 r.notes=''
 const checks=$('caseChecks')
 checks.replaceChildren()
 $('caseNotes').value=''
 $('caseNotes').oninput=e=>{r.notes=e.target.value}
 for(const step of r.review){
  const input=el('input');input.type='checkbox'
  input.onchange=()=>{step.done=input.checked}
  const label=el('label');label.append(input,step.text);checks.append(label)
 }
 const topics=caseTopics(r),links=$('caseLinks'),target=$('caseEvidence')
 links.replaceChildren()
 put('caseSource',r.device+' · '+r.title)
 for(const t of topics){
  const item=button(t.term+'  '+t.indices.length,()=>{
   for(const peer of links.children)peer.setAttribute('aria-pressed',String(peer===item))
   target.replaceChildren(el('b','',t.action))
   if(!t.indices.length)target.append(el('small','','本次检索的片段没有直接提到这个术语。'))
   for(const idx of t.indices){
    const h=r.hits[idx]
    target.append(button('['+(idx+1)+'] '+(h.title||h.name)+' · 第 '+h.page+' 页',()=>cite(r.hits,idx)))
   }
   const ask=button('围绕“'+t.term+'”追问',()=>openCase(r,'请结合'+r.device+'文献，围绕“'+t.term+'”解释如何'+t.action+'。请说明哪些判断仍缺数据。'))
   ask.className='termAsk';target.append(ask)
  })
  links.append(item)
 }
 links.firstElementChild.click()
}
function caseText(r){
 const counts=r.rows.map(x=>x.join('/')).join('，')
 return (r.summary+(r.comparison?'\n公开试验标签（非模型结论）：'+r.comparison.label+'。'+r.comparison.text:'')+'\n'+r.heads.join('/')+'：'+counts).slice(0,415)
}
function openCase(r,question){
 if(pending)return window.alert('请等当前回答结束，或先停止等待。')
 const prior=sessions.find(c=>c.diagnosis?.caseId===r.caseId)
 newChat()
 active=prior||{turns:[]}
 active.diagnosis=structuredClone(r)
 $('scope').value=r.device
 $('prompt').value=question||'请结合'+r.device+'故障检测文献，解释本次判断的依据和局限，并列出复核步骤。请区分模型结果与文献结论。'
 paint();$('prompt').dispatchEvent(new Event('input'));$('prompt').focus()
}
function caseDock(){
 const r=active?.diagnosis
 $('caseDock').hidden=!r
 $('scope').disabled=!!r
 $('include').closest('label').hidden=!!r
 if(!r)return
 $('include').checked=false
 $('attached').hidden=true
 $('scope').value=r.device
 $('suggestions').hidden=true
 $('welcome').hidden=true
 put('caseLabel',r.device+' · '+r.title+' · '+r.when)
 $('caseSee').onclick=()=>modal('每轮附带的诊断摘要').append(el('div','answerText',caseText(r)),el('p','','发送时还会包含问题、近期对话和检索片段。原始文件与本地复核备注不会自动发送。'))
 $('caseSave').onclick=()=>saveCase(r,active)
 $('caseExit').onclick=()=>{const draft=$('prompt').value;newChat();$('prompt').value=draft;$('prompt').dispatchEvent(new Event('input'))}
}
function saveCase(r,chat){
 const thread=chat||sessions.find(c=>c.diagnosis?.caseId===r.caseId)
 const all=thread?.turns||[],usable=all.filter(answerReportable);
 if(usable.length!==all.length&&!confirm('将跳过 '+(all.length-usable.length)+' 条未完成或未通过核验的问答，只保存本地诊断与可用问答。是否继续？'))return;
 const turns=usable.map(m=>({q:m.q,answer:m.answer,hits:m.hits||[]}))
 saveReport({title:r.device+'诊断报告 · '+r.title,diagnosis:structuredClone(r),turns})
}
function caseReport(record){
 const r=record.diagnosis,body=el('article','reportBody caseReport')
 const heading=text=>body.append(el('h3','',text))
 body.append(el('small','','FaultLab　/　研究用诊断记录　·　'+r.caseId.slice(0,8)),el('h2','',record.title),el('p','','检测时间 '+r.when+'　·　保存时间 '+record.date),el('p','',r.source+'　/　'+r.method),table(['指标','本次测量'],r.stats))
 heading('模型输出与适用范围')
 body.append(table(r.heads,r.rows),el('p','',r.detail),el('p','',r.split),el('p','warningNote',r.note))
 if(r.comparison){
  const c=r.comparison
  heading('公开数据集标签对照')
  body.append(el('p','',c.source+' · '+c.label),table(c.heads,c.rows),el('p','',c.text),el('p','',c.tip))
 }
 heading('复核记录')
 body.append(table(['事项','状态'],r.review.map(s=>[s.text,s.done?'已勾选':'待核实'])),el('p','answerText',r.notes?'本地备注　'+r.notes:'暂无本地备注'))
 heading('文献线索')
 body.append(el('p','','编号仅表示本次检索片段提及相关术语，不能证实设备故障。'),table(['线索','建议核对','原文'],caseTopics(r).map(t=>[t.term,t.action,t.indices.map(i=>'['+(i+1)+']').join(' ')||'未命中'])))
 function refs(hits){
  if(!hits.length)body.append(el('p','','未取得文献片段。'))
  hits.forEach((h,i)=>body.append(el('b','','['+(i+1)+'] '+(h.title||h.name)+' · PDF 第 '+h.page+' 页'),el('p','',h.text)))
 }
 refs(r.hits)
 for(const [i,m] of record.turns.entries()){
  heading('问答 '+(i+1)+' · AI 内容需复核')
  body.append(el('b','',m.q),el('p','answerText',m.answer),el('small','','本轮检索原文 · 引用编号仅在本轮有效'))
  refs(m.hits)
 }
 return body
}
function exportCase(record){
 const doc=document.implementation.createHTMLDocument(record.title)
 doc.documentElement.lang='zh-CN'
 const encoding=doc.createElement('meta');encoding.setAttribute('charset','utf-8');doc.head.prepend(encoding)
 const css=doc.createElement('style')
 css.textContent='body{font:15px/1.75 "Microsoft YaHei",sans-serif;max-width:860px;margin:40px auto;padding:0 5%;color:#193944;overflow-wrap:anywhere}h2{border-top:5px solid #117e77;padding-top:16px}h3{color:#11756e;margin-top:28px}small{color:#516971}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #c8dadd;text-align:left;padding:8px}th{background:#ecf5f5}.answerText{white-space:pre-wrap}.warningNote{border-left:4px solid #c3954f;padding-left:12px}tr{break-inside:avoid}h3,b{break-after:avoid}'
 doc.head.append(css);doc.body.append(caseReport(record))
 const link=el('a')
 link.download='FaultLab-'+record.diagnosis.device+'-'+record.diagnosis.caseId.slice(0,8)+'.html'
 link.href=URL.createObjectURL(new Blob(['<!doctype html>',doc.documentElement.outerHTML],{type:'text/html;charset=utf-8'}))
 link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000)
}

