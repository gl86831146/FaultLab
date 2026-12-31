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
// Only create text nodes and known DOM elements. No HTML from model output.
function formula(src){
 const sym={pi:'π',theta:'θ',omega:'ω',Delta:'Δ',alpha:'α',beta:'β',sigma:'σ',mu:'μ',sum:'∑',times:'×',cdot:'·',pm:'±',le:'≤',ge:'≥',approx:'≈',infty:'∞',cos:'cos',sin:'sin',log:'log',ln:'ln'};
 const math=(name,...kids)=>{const n=document.createElementNS('http://www.w3.org/1998/Math/MathML',name);n.append(...kids);return n};
 const tok=src.match(/\\[A-Za-z]+|\\.|\d+(?:\.\d+)?|[^\s]/gu)||[];let i=0;
 function atom(depth){
  if(depth>24||i>=tok.length)throw Error();
  const t=tok[i++];
  if(t==='{'){const v=row(depth+1);if(tok[i++]!=='}')throw Error();return v}
  if(t==='\\frac')return math('mfrac',atom(depth+1),atom(depth+1));
  if(t==='\\sqrt')return math('msqrt',atom(depth+1));
  if(/^\\(mathrm|text|mathbf|operatorname)$/.test(t))return atom(depth+1);
  if(/^\\(left|right)$/.test(t))return atom(depth+1);
  if(t.startsWith('\\')&&!Object.hasOwn(sym,t.slice(1)))throw Error();
  const v=t.startsWith('\\')?sym[t.slice(1)]:t;
  return math(/^\d/.test(v)?'mn':/^\p{L}/u.test(v)?'mi':'mo',v)
 }
 function row(depth){
  const n=math('mrow');
  while(i<tok.length&&tok[i]!=='}'){
   let base=atom(depth),sub,sup;
   while(tok[i]==='_'||tok[i]==='^'){if(tok[i++]==='_')sub=atom(depth);else sup=atom(depth)}
   n.append(sub&&sup?math('msubsup',base,sub,sup):sub?math('msub',base,sub):sup?math('msup',base,sup):base)
  }return n
 }
 try{const n=math('math',row(0));if(i!==tok.length)throw Error();n.setAttribute('aria-label',src);return n}catch{return el('code','',src)}
}
function inline(parent,t,hits){
 const tokens=t.split(/(\x60[^\x60]+\x60|\*\*[^*]+\*\*|\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]|\$\$[\s\S]+?\$\$|\$[^$\n]+\$|\[\d+\]|[a-zA-Z]_(?:\{[^}]+\}|[a-zA-Z0-9]+))/g);
 for(const s of tokens){
  if(s.startsWith('**')&&s.endsWith('**')){const b=el('strong');inline(b,s.slice(2,-2),hits);parent.append(b)}
  else if(s.startsWith('\x60'))parent.append(el('code','',s.slice(1,-1)))
  else if(/^\[\d+\]$/.test(s)&&hits[+s.slice(1,-1)-1]){const i=+s.slice(1,-1)-1,b=button(String(i+1),()=>cite(hits,i));b.className='cite';b.title=hits[i].title+' · 第 '+hits[i].page+' 页';b.setAttribute('aria-label','查阅引用 '+(i+1)+' '+b.title);parent.append(b)}
  else if(/^(\\[\[(]|\$\$)/.test(s))parent.append(formula(s.slice(2,-2)))
  else if(s.startsWith('$'))parent.append(formula(s.slice(1,-1)))
  else if(/^[a-zA-Z]_/.test(s))parent.append(s[0],el('sub','',s.slice(2).replace(/[{}]/g,'')))
  else parent.append(s)
 }
}
function codeSection(box,lang,raw){
 const section=el('div','fl-code'),bar=el('div','fl-code-bar'),pre=el('pre'),code=el('code');
 const copy=button('复制代码',async()=>{try{await navigator.clipboard.writeText(raw);copy.textContent='已复制'}catch{copy.textContent='请手动复制'}});
 bar.append(el('span','',lang||'代码'),copy);
 const regex=/("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|#[^\n]*|\/\/[^\n]*|\b(?:import|from|as|def|return|for|in|while|if|elif|else|class|function|const|let|var|true|false|None|True|False|print|async|await|try|except)\b|\b\d+(?:\.\d+)?\b)/g;
 raw.split(regex).forEach((v,i)=>{if(i%2)code.append(el('span',/^[#\/]/.test(v)?'comment':/^['"]/.test(v)?'str':/^\d/.test(v)?'num':'keyword',v));else code.append(v)});
 pre.append(code);section.append(bar,pre);box.append(section)
}
function reading(box,m){
 const lines=m.answer.replace(/\r\n?/g,'\n').split('\n'),cells=x=>x.trim().replace(/^\||\|$/g,'').split('|').map(v=>v.trim());
 let list=null;
 for(let i=0;i<lines.length;i++){
  let line=lines[i].trim();if(!line){list=null;continue}
  if(line.startsWith('\x60\x60\x60')){
   let code=[];while(++i<lines.length&&!lines[i].trim().startsWith('\x60\x60\x60'))code.push(lines[i]);
   codeSection(box,line.slice(3),code.join('\n'));list=null;continue
  }
  if(line.includes('|')&&lines[i+1]?.includes('|')&&cells(lines[i+1]).every(x=>/^:?-{3,}:?$/.test(x))){
   const wrap=el('div','fl-table'),table=el('table');
   const add=(line,tag)=>{const row=el('tr');for(const v of cells(line)){const cell=el(tag);inline(cell,v,m.hits);row.append(cell)}table.append(row)};
   add(line,'th');i++;while(lines[i+1]?.includes('|'))add(lines[++i],'td');wrap.append(table);box.append(wrap);list=null;continue
  }
  const close=line.startsWith('\\[')?'\\]':line.startsWith('$$')?'$$':null;
  if(close){while((line.length===2||!line.endsWith(close))&&i+1<lines.length)line+=' '+lines[++i].trim()}
  const tag=/^[-*+] /.test(line)?'ul':/^\d+[.、] /.test(line)?'ol':'';
  if(tag){if(list?.localName!==tag){list=el(tag);box.append(list)}const li=el('li');inline(li,line.replace(/^([-*+]|\d+[.、]) /,''),m.hits);list.append(li)}
  else{list=null;const p=el(/^#+ /.test(line)?'h3':/^> /.test(line)?'blockquote':'p',close?'fl-formula':'');inline(p,line.replace(/^(#+|>) /,''),m.hits);box.append(p)}
 }
}
function draft(m){
 const box=el('div','reply'),state=el('div','fl-progress'),text=el('div','fl-draft');
 box.append(state,text);m.update=()=>{
  const stream=$('stream'),near=stream.scrollHeight-stream.scrollTop-stream.clientHeight<95;
  state.textContent=m.phase||'正在检索本地文献…';text.textContent=m.partial||'';
  if(near&&m.chat===active)stream.scrollTop=stream.scrollHeight
 };m.update();return box
}
function chatStrategy(){return $('chat-fusion').checked?'fusion':'active'}
function answerReportable(m){return !m.audit||['numbering_valid','model_abstention'].includes(m.audit.state)}
function answerRetryable(m){return ['incomplete','empty','invalid_refs','missing_refs'].includes(m.audit?.state)&&m.audit.finish_reason!=='content_filter'}
async function receiveAnswer(m,body){
 const streaming=m.streaming??$('fl-stream').checked, suffix='?strategy='+encodeURIComponent(m.strategy||chatStrategy());
 const opts={method:'POST',headers:{'X-Local':'1'},body,signal:m.controller.signal};
 let resp=await fetch((streaming?'/ask/stream':'/ask')+suffix,opts);
 if(streaming&&resp.status===404){
  m.phase='当前服务尚未重启，正在使用原版整段回答…';m.update();
  resp=await fetch('/ask'+suffix,opts)
 }
 if(!resp.ok){const err=await resp.json();throw Error(typeof err.detail==='string'?err.detail:'请求失败 '+resp.status)}
 if(!resp.headers.get('content-type')?.includes('ndjson'))return resp.json();
 const reader=resp.body.getReader(),decoder=new TextDecoder();let buf='';
 try{
  while(true){
   const part=await reader.read();if(part.done)break;
   buf+=decoder.decode(part.value,{stream:true});let end;
   while((end=buf.indexOf('\n'))>=0){
    const line=buf.slice(0,end);buf=buf.slice(end+1);if(!line.trim())continue;
    const ev=JSON.parse(line);
    if(ev.type==='error')throw Error(ev.message);
    if(ev.type==='final')return ev.result;
    if(ev.type==='sources')m.phase='已找到 '+ev.hits.length+' 个文献片段 · 等待 DeepSeek…';
    if(ev.type==='delta'){m.partial=(m.partial||'')+ev.text;m.phase='正在生成草稿 · 引用待核验'}
    m.update()
   }
  }
  throw Error('回答中途断开，草稿未保存。')
 }finally{reader.cancel().catch(()=>{})}
}
function reply(m){
 const box=el('div','reply');reading(box,m)
 if(m.audit){
  const a=m.audit,labels={numbering_valid:'引用编号已核验 · 结论仍需核对原文',model_abstention:'模型提示证据不足 · 需核对',no_hits:'未检索到文献 · 未调用模型',missing_refs:'回答无有效引用',invalid_refs:'存在无效引用编号',incomplete:'生成未完成',empty:'模型未返回正文'};
  const audit=el('div','answer-audit'+(a.state==='numbering_valid'?'':' warn'),labels[a.state]||'引用状态待核验');
  if(a.cited_ids?.length&&answerReportable(m))audit.append(el('span','','有效编号：'+a.cited_ids.join('、')));
  if(a.state==='incomplete'){
   const reasons={length:'输出达到上限',content_filter:'模型服务内容审核',tool_calls:'意外工具调用',stop:'正常结束'};
   audit.append(el('span','','原因：'+(reasons[a.finish_reason]||(a.finish_reason?'异常结束':'缺少结束标记'))));
  }
  if(Number.isInteger(m.usage?.completion_tokens))audit.append(el('span','','输出 '+m.usage.completion_tokens+(m.max_tokens?' / '+m.max_tokens:'')+' Tokens'));
  box.append(audit)
 }
 const actions=el('div','actions')
 if(answerRetryable(m)){const retry=button('重新生成',()=>retryAnswer(m));retry.title='再次发送请求，可能产生 API 费用';retry.disabled=!!pending;actions.append(retry)}
 if(m.hits.length)actions.append(button('参考片段 · '+m.hits.length,()=>cite(m.hits,0),'book'))
 const cp=button('复制回答',async()=>{try{await navigator.clipboard.writeText(m.answer);cp.textContent='已复制'}catch{cp.textContent='请手动复制'}},'copy')
 actions.append(cp);box.append(actions);return box
}
function paint(){
 const turns=active?.turns||[],waiting=pending&&pending.chat===active,empty=!turns.length&&!waiting
 $('chat').classList.toggle('empty',empty);$('welcome').hidden=$('suggestions').hidden=!empty
 $('messages').replaceChildren();$('attached').hidden=!$('include').checked;caseDock()
 for(const m of [...turns.filter(t=>!(waiting&&pending.retryTarget===t)),...(waiting?[pending]:[])]){
 const block=el('div','turn'),meta=el('div','meta','FaultLab');meta.prepend(icon('pulse'))
 block.append(el('div','bubble',m.q),meta)
 if(m===pending)block.append(draft(m))
 else block.append(reply(m))
 $('messages').append(block)
 }
 $('send').replaceChildren(icon(pending?'stop':'up'));$('send').title=pending?'停止生成':'发送问题';$('send').setAttribute('aria-label',$('send').title)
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
 pending={chat,q,controller,phase:$('fl-stream').checked?'正在检索本地文献…':'正在检索并生成整段回答…'};$('prompt').value='';$('prompt').style.height='';paint()
 const b=new FormData(),usable=chat.turns.filter(answerReportable),last=usable.slice(-2)
 const short=last.length&&(q.length<12||/^(那|它|这|继续|上面|上述|具体|为什么|如何理解)/.test(q))
 const diagnostic=chat.diagnosis
 const topic=diagnostic?(diagnostic.device==='轴承'?'轴承 振动 包络谱 故障诊断':'柴油机 多元统计 微弱故障'):''
 b.append('q',diagnostic?q.slice(0,460)+'\n检索主题：'+topic:short?q+'\n上文主题：'+usable[0].q.slice(0,60)+' '+last.at(-1).q.slice(0,60):q);b.append('kind',kind)
 let summary=''
 if($('include').checked&&!$('report').hidden)summary=[$('source').textContent,signal.name,$('meta').textContent,$('stats').textContent,$('interval').textContent].join(' ').slice(0,200)
 if(diagnostic&&last.length){
 const prev=last.at(-1)
 const answer=prev.answer.replace(/\[\d+\]/g,'')
 summary+='\n上次问答仅用于理解追问，文献编号以本轮为准。'+prev.q.slice(0,52)+' / '+answer.slice(0,100)
 }
 else if(last.length)summary+='\n以下为历史对话，仅用于理解追问，引用编号以本轮为准：'+last.map(x=>x.q.slice(0,60)+' / '+x.answer.slice(0,110)).join('\n')
 if(summary)b.append('summary',summary)
 const context={q:String(b.get('q')),kind,summary,strategy:chatStrategy()}
 pending.strategy=context.strategy;pending.streaming=$('fl-stream').checked;
 await completeAnswer(pending,b,context,null)
}
async function completeAnswer(task,b,context,snap,retryTarget=null){
 const {chat,q,controller}=task;
 try{
  const a=await receiveAnswer(task,b)
  if(controller.signal.aborted)throw new DOMException('stopped','AbortError')
  const turn={q,kind:context.kind,...a,snapshot:snap,strategy:context.strategy};
  if(answerRetryable(turn))turn.retry_request=context;
  const index=chat.turns.indexOf(retryTarget);
  if(index>=0&&index===chat.turns.length-1)chat.turns[index]=turn;
  else chat.turns.push(turn);
  sessions=[chat,...sessions.filter(x=>x!==chat)].slice(0,25);remember()
  if(a.generated===true||(a.generated===undefined&&a.hits.length))
    put('model',answerReportable(a)?'DeepSeek · 已响应':'DeepSeek · 未完成有效回答')
 }catch(e){
  const msg=e.name==='AbortError'?'已停止生成，草稿未保存。已发送的请求可能产生费用。':e instanceof TypeError?'本地服务连接中断，请运行 Start.cmd 后重试。':e.message
  if(!retryTarget&&active===chat&&!$('prompt').value)$('prompt').value=q
  $('alert').hidden=false;put('alert',msg)
 }finally{pending=null;paint()}
}
async function retryAnswer(m){
 if(pending||!active?.turns.includes(m)||!answerRetryable(m)||window.offline)return;
 const chat=active;
 let context=m.retry_request;
 if(!context){
  const d=chat.diagnosis,topic=d?(d.device==='轴承'?'轴承 振动 包络谱 故障诊断':'柴油机 多元统计 微弱故障'):'';
  context={q:d?m.q.slice(0,460)+'\n检索主题：'+topic:m.q,kind:m.kind||'全部',
   summary:d?caseText(d):m.snapshot?brief(m.snapshot).slice(0,260):'',
   strategy:m.strategy||(m.hits?.some(h=>h.graph_origin)?'graph':m.hits?.some(h=>h.ranks)?'fusion':chatStrategy())};
 }
 if(!confirm((m.retry_request?'按原问题、检索范围和上下文重新执行。':'此旧记录未保存完整请求上下文，将按原问题和可恢复的检索条件重新执行。')+' 本次会再次调用 DeepSeek，可能产生 API 费用。是否继续？'))return;
 const b=new FormData();b.append('q',context.q);b.append('kind',context.kind);if(context.summary)b.append('summary',context.summary);
 $('alert').hidden=true;
 const controller=new AbortController(),replace=chat.turns.at(-1)===m;
 pending={chat,q:m.q,controller,strategy:context.strategy,streaming:$('fl-stream').checked,
  retryTarget:replace?m:null,phase:'正在重新检索并生成回答…'};
 paint();await completeAnswer(pending,b,context,m.snapshot||null,m)
}
$('send').onclick=send
$('prompt').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();if(!pending)send()}}
$('prompt').oninput=()=>{$('prompt').style.height='auto';$('prompt').style.height=$('prompt').scrollHeight+'px'}
historyView();paint()

;(async()=>{
 try{
  const schema=await (await fetch('/openapi.json')).json()
  if(!schema.paths['/ask/stream']){
   $('fl-stream').checked=false;$('fl-stream').disabled=true
   $('fl-status').textContent='重启 Start.cmd 后启用流式输出'
  }
 }catch{}
})();
