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
async function receiveAnswer(m,body){
 const streaming=$('fl-stream').checked, suffix=$('chat-fusion').checked?'?strategy=fusion':'';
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