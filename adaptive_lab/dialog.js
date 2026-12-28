let thread=null, shownId='', sending=false;
const chat=$a('dialog'), input=$a('follow'), messages=$a('turns'), status=$a('notice');
function chatControls(){
 const locked=sending||busy||!thread||thread.run_id!==current?.id;
 for(const b of chat.querySelectorAll('button,textarea,input'))b.disabled=locked;
 $a('send').disabled=locked||!input.value.trim();
 $a('notes').disabled=locked||!thread?.turns.length;
 $a('online').disabled=locked||!remoteReady||!current?.adaptive.allowed.includes('refs');
}
function drawChat(){
 messages.replaceChildren();
 if(!thread.turns.length)messages.append(e('p','可以先问“模型预测了什么？”，再问“为什么？”。','ad-muted'));
 thread.turns.forEach((t,i)=>{
  const row=e('article',null,'ad-turn');
  row.append(e('div',t.question,'ad-user'),e('small','第 '+(i+1)+' 轮 · '+t.mode+' · '+t.time.slice(0,16).replace('T',' ')),e('div',t.answer,'ad-reply'));
  t.refs.forEach((h,j)=>{const d=e('details');d.append(e('summary','['+(j+1)+'] '+h.title+' · 第 '+h.page+' 页'),e('p',h.text));row.append(d)});
  messages.append(row);
 });
 messages.scrollTop=messages.scrollHeight;
 status.textContent='已保存 '+thread.turns.length+' 轮 · 仅关联当前任务';
 chatControls();
}
async function openChat(){
 const id=current.id;
 chat.hidden=!['complete','needs_review'].includes(current.adaptive.status);
 if(chat.hidden){shownId='';thread=null;return}
 if(shownId===id)return;
 shownId=id;thread=null;input.value='';$a('online').checked=false;
 messages.replaceChildren();chatControls();
 $a('binding').textContent=current.source.id+' · '+current.channel.label+' · '+id.slice(0,8)+' ｜ '+current.question;
 status.textContent='读取本地对话…';
 try{const data=await api('/adaptive/dialog/'+id);if(shownId===id){thread=data;drawChat()}}
 catch(err){if(shownId===id){status.textContent=err.message;shownId=''}}
}
for(const b of chat.querySelectorAll('[data-question]'))b.onclick=()=>{input.value=b.dataset.question;input.focus();chatControls()};
input.oninput=chatControls;
input.onkeydown=ev=>{if(ev.key==='Enter'&&(ev.ctrlKey||ev.metaKey)&&!ev.isComposing){ev.preventDefault();$a('send').click()}};
$a('send').onclick=async()=>{
 if(sending||!thread||!input.value.trim()||current.id!==thread.run_id)return;
 const id=thread.run_id, online=$a('online').checked;
 sending=true;busy=true;controls();chatControls();status.textContent=online?'正在检索并请求 DeepSeek…':'正在核对任务证据…';
 try{
  thread=await api('/adaptive/dialog',{run_id:id,revision:thread.turns.length,question:input.value.trim(),consent:online?'1':''});
  input.value='';drawChat();
 }catch(err){status.textContent=err.message;shownId=''}
 finally{sending=false;busy=false;$a('online').checked=false;controls();chatControls();input.focus()}
};
$a('notes').onclick=()=>{
 const lines=['FaultLab 科研对话',current.id,$a('binding').textContent];
 for(const [i,t] of thread.turns.entries())lines.push('','第 '+(i+1)+' 轮 · '+t.time+' · '+t.mode,t.question,t.answer,...t.refs.map((h,j)=>'['+(j+1)+'] '+h.title+' p.'+h.page+' '+h.text));
 const a=e('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+lines.join('\n')],{type:'text/plain;charset=utf-8'}));a.download='FaultLab-'+thread.run_id+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};