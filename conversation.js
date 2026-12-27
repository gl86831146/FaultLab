const paths={
 pulse:'M2 12h5l3-9 4 18 3-9h5',up:'M12 20V4m-7 7 7-7 7 7',plus:'M12 4v16M4 12h16',
 chat:'M21 11a9 9 0 0 1-12 9L3 21l1-6a9 9 0 1 1 17-4Z M8 11h8M8 15h4',
 kb:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 papers:'M4 3h12v15H4zM8 21h12V7M7 8h6M7 12h5',
 graphview:'M15 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM8 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0Zm14 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM6 15l5-7m2 0 5 7M8 18h8',
 history:'M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v6l4 2',
 settings:'M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0Zm6 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
 ring:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Zm-6 0a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM12 5v1m0 12v1M5 12h1m12 0h1',
 bars:'M3 10v4M7 5v14M11 8v8M15 3v18M19 7v10M23 11v2',
 copy:'M8 8h12v13H8zM15 4H4v11',stop:'M6 6h12v12H6z'
}
function el(tag,cls='',text=''){const x=document.createElement(tag);x.className=cls;x.textContent=text;return x}
function icon(id){
 const x=el('i');x.dataset.icon=id
 x.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[id]+'"/></svg>'
 return x
}
document.querySelectorAll('i[data-icon]').forEach(x=>x.replaceWith(icon(x.dataset.icon)))
document.querySelectorAll('nav a').forEach(a=>a.prepend(icon(a.hash==='#detect'?'pulse':a.hash.slice(1))))
function button(t,fn,id){const b=el('button','',t);if(id)b.prepend(icon(id));b.onclick=fn;return b}
function wave(){
 const g=$('wave').getContext('2d'),grad=g.createLinearGradient(0,0,1500,0)
 for(const [x,c] of [[0,'#19beaf00'],[.25,'#25cfc37a'],[.5,'#008577ce'],[.75,'#51a4db93'],[1,'#51a4db00']])grad.addColorStop(x,c)
 for(let j=0;j<38;j++){
 g.beginPath();g.strokeStyle=grad;g.lineWidth=1.45
 for(let x=0;x<1500;x+=2){const u=(x-750)/175,a=j/37
 g.lineTo(x,106+Math.exp(-u*u*.33)*(75*Math.sin(u*3.9+a*2.9)*Math.cos(u*.9-a*1.8)+19*Math.cos(u*6.7-a*3))+11*Math.sin(3*u+a*4))}
 g.stroke()}
}
wave()
let sessions=[],active=null,pending=null
try{sessions=JSON.parse(sessionStorage.getItem('faultChats')||'null')||JSON.parse(sessionStorage.getItem('labAnswers')||'[]').map(m=>({turns:[m]}))}catch{}
function remember(){
 try{sessionStorage.setItem('faultChats',JSON.stringify(sessions.slice(0,25)))}catch{put('health','当前对话未保存 · 存储空间不足')}
 historyView()
}
function historyView(){
 put('log',sessions.length?'':'此标签页还没有问答记录。');$('recent').replaceChildren()
 if(sessions.length)$('recent').append(el('small','','最近对话'))
 sessions.forEach((c,i)=>{
 const open=()=>{active=c;$('prompt').value='';$('include').checked=false;$('scope').value=c.turns.at(-1).kind;location.hash='chat';paint()}
 const t=c.diagnosis?c.diagnosis.device+' · '+c.diagnosis.title+' · '+c.diagnosis.when:c.turns[0].q;const b=button(t+' · '+c.turns.length+' 轮',open);$('log').append(b)
 if(i<5)$('recent').append(button(t,open))
 })
}
$('clear').onclick=()=>{if(pending||!confirm('清除本标签页的所有问答记录？'))return;sessions=[];active=null;sessionStorage.removeItem('labAnswers');remember();paint()}
function modal(title){put('caption',title);$('evidenceBody').replaceChildren();$('evidence').showModal();$('evidence').scrollTop=0;return $('evidenceBody')}
function cite(hits,index){
 const body=modal('引用与原文')
 hits.forEach((h,i)=>{const d=el('details');d.open=i===index;d.append(el('summary','','['+(i+1)+'] '+h.title+' · 第 '+h.page+' 页'),el('small','',h.name),el('p','',h.text.replace(/[\x00-\x1f]/g,' ')));body.append(d)})
 body.children[index]?.scrollIntoView({block:'nearest'})
}
$('privacy').onclick=()=>modal('数据与费用说明').append(el('p','','发送问题时，会向 DeepSeek 提交问题、相关文献片段、同一对话近期上下文，以及当前诊断会话的固定摘要或手动勾选的检测摘要。API 可能产生费用。文献检索独立在本机运行。对话仅保存在当前标签页，可在问答记录中清除。'))
function inline(parent,t,hits){
 t=t.replace(/\\[()[\]]|\$/g,'').replace(/\\(?:mathrm|text|mathbf)\{([^{}]*)\}/g,'$1').replace(/\\frac\{([^{}]+)\}\{([^{}]+)\}/g,'($1)/($2)').replace(/\\times/g,'×').replace(/\\cdot/g,'·').replace(/\\pi\b/g,'π').replace(/\\cos/g,'cos').replace(/\\theta/g,'θ')
 for(const s of t.split(/(\*\*[^*]+\*\*|\[\d+\]|[a-zA-Z]_(?:\{[^}]+\}|[a-zA-Z0-9]+)|\x60[^\x60]+\x60)/g)){
 if(s.startsWith('**')&&s.endsWith('**')){const b=el('b');inline(b,s.slice(2,-2),hits);parent.append(b)}
 else if(/^\[\d+\]$/.test(s)&&hits[+s.slice(1,-1)-1]){const i=+s.slice(1,-1)-1,b=button(String(i+1),()=>cite(hits,i));b.className='cite';b.title=hits[i].title;parent.append(b)}
 else if(/^[a-zA-Z]_/.test(s))parent.append(s[0],el('sub','',s.slice(2).replace(/[{}]/g,'')))
 else if(s.startsWith('\x60'))parent.append(el('code','',s.slice(1,-1)))
 else parent.append(s)
 }
}
function reply(m){
 const box=el('div','reply');let list
 for(let line of m.answer.split('\n')){
 line=line.trim();if(!line)continue
 const tag=/^[-*] /.test(line)?'ul':/^\d+[.、] /.test(line)?'ol':''
 if(tag){if(list?.localName!==tag){list=el(tag);box.append(list)}const li=el('li');inline(li,line.replace(/^([-*]|\d+[.、]) /,''),m.hits);list.append(li)}
 else{list=null;const p=el(/^#+ /.test(line)?'h3':'p');inline(p,line.replace(/^#+ /,''),m.hits);box.append(p)}
 }
 if(m.audit){
  const a=m.audit,labels={numbering_valid:'引用编号已核验 · 结论仍需核对原文',model_abstention:'模型提示证据不足 · 需核对',no_hits:'未检索到文献 · 未调用模型',missing_refs:'回答无有效引用',invalid_refs:'存在无效引用编号',incomplete:'生成未完成',empty:'模型未返回正文'};
  const audit=el('div','answer-audit'+(a.state==='numbering_valid'?'':' warn'),labels[a.state]||'引用状态待核验');
  if(a.cited_ids?.length)audit.append(el('span','','有效编号：'+a.cited_ids.join('、')));
  box.append(audit)
 }
 const actions=el('div','actions')
 if(m.hits.length)actions.append(button('参考片段 · '+m.hits.length,()=>cite(m.hits,0),'book'))
 const cp=button('复制回答',async()=>{try{await navigator.clipboard.writeText(m.answer);cp.textContent='已复制'}catch{cp.textContent='请手动复制'}},'copy')
 actions.append(cp);box.append(actions);return box
}
function paint(){
 const turns=active?.turns||[],waiting=pending&&pending.chat===active,empty=!turns.length&&!waiting
 $('chat').classList.toggle('empty',empty);$('welcome').hidden=$('suggestions').hidden=!empty
 $('messages').replaceChildren();$('attached').hidden=!$('include').checked;caseDock()
 for(const m of [...turns,...(waiting?[pending]:[])]){
 const block=el('div','turn'),meta=el('div','meta','FaultLab');meta.prepend(icon('pulse'))
 block.append(el('div','bubble',m.q),meta)
 if(m===pending)block.append(el('div','reply','正在检索文献并生成回答…'))
 else block.append(reply(m))
 $('messages').append(block)
 }
 $('send').replaceChildren(icon(pending?'stop':'up'));$('send').title=pending?'停止等待':'发送问题';$('send').setAttribute('aria-label',$('send').title)
 $('prompt').placeholder=empty?'描述故障现象，或提出你的研究问题…':'继续追问…'
 const stream=$('stream'),tail=$('messages').lastElementChild
 if(tail)stream.scrollTop+=tail.getBoundingClientRect().top-stream.getBoundingClientRect().top-15
}
function newChat(){active=null;$('prompt').value='';$('prompt').style.height='';$('scope').value='全部';$('include').checked=false;location.hash='chat';paint();$('prompt').focus()}
$('new').onclick=newChat
$('include').onchange=()=>{$('attached').hidden=!$('include').checked}
for(const [title,q,id] of [['轴承诊断','如何区分内圈与外圈故障的包络谱？','ring'],['柴油机监测','柴油机微弱故障怎么检测？','bars'],['寿命预测','如何利用振动信号预测轴承剩余寿命？','history']]){
 const b=button('',()=>{$('prompt').value=q;$('prompt').focus()});const label=el('b','',title);label.prepend(icon(id));b.append(label,el('span','',q));$('suggestions').append(b)
}
async function send(){
 if(pending){pending.controller.abort();return}
 const q=$('prompt').value.trim(),kind=$('scope').value
 if(!q){$('prompt').focus();return}
 if(active?.diagnosis&&q.length>460){$('alert').hidden=false;put('alert','诊断追问请控制在 460 字以内，以便附加检索主题。');return}
 if(window.offline){$('alert').hidden=false;return}
 $('alert').hidden=true
 if(!active)active={turns:[]}
 const chat=active,controller=new AbortController()
 pending={chat,q,controller};$('prompt').value='';$('prompt').style.height='';paint()
 const b=new FormData(),last=chat.turns.slice(-2)
 const short=last.length&&(q.length<12||/^(那|它|这|继续|上面|上述|具体|为什么|如何理解)/.test(q))
 const diagnostic=chat.diagnosis
 const topic=diagnostic?(diagnostic.device==='轴承'?'轴承 振动 包络谱 故障诊断':'柴油机 多元统计 微弱故障'):''
 b.append('q',diagnostic?q.slice(0,460)+'\n检索主题：'+topic:short?q+'\n上文主题：'+chat.turns[0].q.slice(0,60)+' '+last.at(-1).q.slice(0,60):q);b.append('kind',kind)
 let summary=''
 if($('include').checked&&!$('report').hidden)summary=[$('source').textContent,signal.name,$('meta').textContent,$('stats').textContent,$('interval').textContent].join(' ').slice(0,200)
 if(diagnostic&&last.length){
 const prev=last.at(-1)
 const answer=prev.answer.replace(/\[\d+\]/g,'')
 summary+='\n上次问答仅用于理解追问，文献编号以本轮为准。'+prev.q.slice(0,52)+' / '+answer.slice(0,100)
 }
 else if(last.length)summary+='\n以下为历史对话，仅用于理解追问，引用编号以本轮为准：'+last.map(x=>x.q.slice(0,60)+' / '+x.answer.slice(0,110)).join('\n')
 if(summary)b.append('summary',summary)
 try{
 const r=await fetch('/ask',{method:'POST',headers:{'X-Local':'1'},body:b,signal:controller.signal})
 const a=await r.json()
 if(!r.ok)throw Error(typeof a.detail==='string'?a.detail:'请求参数错误')
 chat.turns.push({q,kind,...a});sessions=[chat,...sessions.filter(x=>x!==chat)].slice(0,25);remember()
 if(a.generated===true||(a.generated===undefined&&a.hits.length))put('model','DeepSeek · 已响应')
 }catch(e){
 const msg=e.name==='AbortError'?'已停止等待，服务端可能仍在处理。':e instanceof TypeError?'本地服务连接中断，请运行 Start.cmd 后重试。':e.message
 if(active===chat&&!$('prompt').value)$('prompt').value=q
 $('alert').hidden=false;put('alert',msg)
 }finally{pending=null;paint()}
}
$('send').onclick=send
$('prompt').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();if(!pending)send()}}
$('prompt').oninput=()=>{$('prompt').style.height='auto';$('prompt').style.height=$('prompt').scrollHeight+'px'}
historyView();paint()
