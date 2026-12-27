;(()=>{
const $=id=>document.getElementById('aq-'+id),el=(tag,t,cls)=>{const e=document.createElement(tag);if(t!=null)e.textContent=t;if(cls)e.className=cls;return e};
let run=null,caseId=null,service=null,busy=false;
const stateNames={ready:'待生成',local_no_hits:'本地无片段 · 未调用',running:'请求处理中',generated:'已生成',error:'请求失败',interrupted:'服务中断'};
const auditNames={numbering_valid:'引用编号有效 · 事实待核验',model_abstention:'模型自报证据不足 · 待核对',missing_refs:'缺少引用',invalid_refs:'引用编号无效',empty:'空回答',incomplete:'回答不完整',no_hits:'本地无证据'};
async function api(path,fd){const r=await fetch('/answer-eval/'+path,{headers:{'X-Local':'1'},...(fd===undefined?{}:{method:'POST',body:fd})});const k=await r.json();if(!r.ok)throw Error(typeof k.detail==='string'?k.detail:'请求失败');return k}
function form(data){const f=new FormData();for(const [k,v] of Object.entries(data))f.set(k,v);return f}
function msg(s){$('notice').textContent=s}
function current(){return run?.cases.find(x=>x.id===caseId)}
function controls(){
 $('prepare').disabled=busy;$('history').disabled=busy;$('export').disabled=busy||!run;
 $('generate').disabled=busy||!service?.key_configured||service?.offline||current()?.state!=='ready'||!$('consent').checked;
 $('save-review').disabled=busy||current()?.state!=='generated';
 $('consent').disabled=busy||!service?.key_configured||service?.offline;
}
function renderService(x){service=x;$('service').textContent=x.offline?'离线模式':x.key_configured?'DeepSeek 密钥已配置 · 连通性未验证':'尚未配置 DeepSeek 密钥';controls()}
function render(){
 if(!run){$('rows').replaceChildren();$('detail').hidden=true;controls();return}
 const m=run.metrics;$('provenance').textContent=run.files+' 篇论文 · '+run.chunks+' 个文本块 · '+(run.retriever.startsWith('hybrid')?'混合检索':'原检索')+' · '+run.created.replace('T',' ').slice(0,19)+' · 已固定证据';
 $('total').textContent=m.total;$('pending').textContent=m.prepared+' 题待生成 · '+m.failed+' 题请求失败/中断';
 $('generated').textContent=m.generated+'/'+m.total;$('local').textContent=m.local_no_hits+' 题本地无检索片段';
 $('valid').textContent=m.generated?m.audit.numbering_valid+'/'+m.generated:'—';$('reviewed').textContent=m.generated?m.reviewed+'/'+m.generated:'—';
 $('usage').textContent=m.reported_total_tokens===null?'无已报告 Token 用量':'已报告 '+m.reported_total_tokens+' Tokens（'+m.usage_reported_count+' 题）';
 $('progress-fill').style.width=(100*m.generated/m.total)+'%';
 $('human-note').textContent=m.reviewed?'以下均值来自 '+m.reviewed+' 题本地人工评分（每项 0–2 分），不是自动准确率。':'尚未人工评分，不显示质量分数。';
 $('human').replaceChildren();for(const [key,d] of Object.entries(run.dimensions)){const box=el('div');box.append(el('small',d.label),el('strong',m.human_means[key]===null?'—':m.human_means[key].toFixed(2)+' / 2'));$('human').append(box)}
 $('audit-summary').replaceChildren(el('p','库外对照：真实生成 '+m.negative_generated+' 题，模型自报证据不足 '+m.negative_self_reported_abstention+' 题（待人工确认）。'),el('p','引用了已标注参考页：'+(m.known_cited_page_n?m.known_cited_page_count+'/'+m.known_cited_page_n:'暂无可统计结果')+'（仅有已标注页且包含引用编号的生成题；不衡量结论正确性）。'));
 if(m.generated)$('audit-summary').append(el('p','模型输出结构：'+Object.entries(m.audit).map(([k,n])=>auditNames[k]+' '+n).join('；')));
 if(!current())caseId=run.cases[0].id;renderRows();renderDetail();controls();
}
function renderRows(){
 $('rows').replaceChildren();for(const c of run.cases){const tr=el('tr');if(c.id===caseId)tr.className='selected';const td=el('td'),bt=el('button',c.id+' · '+c.title,'aq-question');bt.type='button';bt.onclick=()=>{if(busy)return;caseId=c.id;renderRows();renderDetail();controls()};td.append(bt);
 const hit=c.split==='negative'?c.hits.length+' 条 · 库外对照':c.known_retrieved_page_match?'命中参考页':c.hits.length?'未命中参考页':'无片段';
 tr.append(td,el('td',hit,c.known_retrieved_page_match?'aq-green':'aq-muted'),el('td',stateNames[c.state]||c.state,c.state==='generated'?'aq-green':c.state==='error'?'aq-amber':'aq-muted'),el('td',c.review?'已评分':'—',c.review?'aq-green':'aq-muted'));$('rows').append(tr)}
}
function evidence(c){
 $('hits').replaceChildren();$('hit-count').textContent='· '+c.hits.length+' 条';
 if(!c.hits.length){$('hits').append(el('p','未检索到片段，本题不会向模型发送请求。'));return}
 const gold=new Set(c.gold.map(g=>g.name+'|'+g.page)),cited=new Set(c.result?.audit?.cited_ids||[]);
 c.hits.forEach((h,i)=>{const d=el('details',null,'aq-hit'+(cited.has(i+1)?' cited':''));d.append(el('summary','['+(i+1)+'] '+h.title+' · PDF 第 '+h.page+' 页'));const known=gold.has(h.name+'|'+h.page);d.append(el('small',(cited.has(i+1)?'模型已引用 · ':'')+(known?'已标注参考页':'未标注相关性')+' · '+h.name),el('p',h.text));$('hits').append(d)})
}
function renderDetail(){
 const c=current();if(!c){$('detail').hidden=true;return}$('detail').hidden=false;
 $('case-id').textContent=c.id+' · '+(c.split==='negative'?'库外对照':c.kind);$('case-title').textContent=c.title;$('question').textContent=c.query;$('case-status').textContent=stateNames[c.state]||c.state;
 $('criteria').textContent=c.criteria;$('review-note').textContent=c.review_note;$('gold').textContent=c.gold.length?'已知参考页：'+c.gold.map(g=>g.title+' p.'+g.page).join('；'):'本题没有已知相关参考页。';
 evidence(c);$('result').replaceChildren();$('generate-box').hidden=c.state!=='ready';$('review-form').hidden=c.state!=='generated';$('consent').checked=false;
 $('send-info').textContent='只发送这一道测试问题和 '+c.hits.length+' 个固定论文片段，不发送对话、实验数据、评分或参考答案。最多 '+run.max_tokens_per_case+' 个输出 token（实际费用以 API 为准）。';
 if(c.state==='ready')$('result').append(el('p','尚未调用模型。先检查左侧证据，再选择生成。'));
 else if(c.state==='local_no_hits')$('result').append(el('p','本地检索无结果，未调用 DeepSeek。'),el('div',c.result.answer,'aq-answer-text'));
 else if(c.state==='error'||c.state==='interrupted')$('result').append(el('p',c.error||'没有可核验的返回结果。','aq-amber'),el('p','请求可能已经计费；不会自动重试。'));
 else if(c.state==='running')$('result').append(el('p','请求处理中，等待真实模型返回。'));
 else if(c.state==='generated'){
  const s=c.result,a=s.audit;$('result').append(el('strong',auditNames[a.state]||a.state,a.state==='numbering_valid'?'aq-green':'aq-amber'));
  $('result').append(el('p','模型：'+s.model+' · '+s.seconds+' 秒 · '+(s.usage?.total_tokens!=null?s.usage.total_tokens+' Tokens':'未返回 Token 用量')),el('p','有效引用编号：'+(a.cited_ids.join('、')||'无')+'；无效结构：'+(a.invalid_tokens.join('、')||'无')));
  $('result').append(el('p','以下为实际模型原始输出，仅供科研复核，不代表已验证的事实。'),el('div',s.raw_answer||'（空回答）','aq-answer-text'));
  if(s.answer!==s.raw_answer)$('result').append(el('p','智能问答展示内容与原始输出可能不同：'+s.answer));
  if(c.gold.length)$('result').append(el('p',c.known_cited_page_match?'模型引用中包含已标注参考页。':'模型引用未命中已标注参考页。'));
  $('scores').replaceChildren();for(const [k,d] of Object.entries(run.dimensions)){const row=el('div',null,'aq-dimension'),text=el('div'),lab=el('label',d.label);lab.htmlFor='aq-score-'+k;text.append(lab,el('small',d.help));const sel=el('select');sel.id='aq-score-'+k;sel.required=true;sel.append(new Option('请选择',''),new Option('0 · 未达到','0'),new Option('1 · 部分达到','1'),new Option('2 · 达到','2'));sel.value=c.review?String(c.review.scores[k]):'';row.append(text,sel);$('scores').append(row)}
  $('review-text').value=c.review?.note||'';
 }
 controls()
}
async function history(prefer){const list=(await api('history')).runs;$('history').replaceChildren();if(!list.length){$('history').append(new Option('暂无评估记录',''));run=null;render();return}
 for(const r of list)$('history').append(new Option(r.created.replace('T',' ').slice(0,19)+' · 生成 '+r.metrics.generated+'/'+r.metrics.total,r.id));
 $('history').value=list.some(x=>x.id===prefer)?prefer:list[0].id;run=await api('run/'+$('history').value);render()
}
async function refresh(){if(busy)return;busy=true;controls();try{renderService(await api('status'));await history(run?.id)}catch(e){msg('读取评估失败：'+e.message)}finally{busy=false;controls()}}
$('history').onchange=async()=>{busy=true;controls();try{caseId=null;run=await api('run/'+$('history').value);render()}catch(e){msg(e.message)}finally{busy=false;controls()}};
$('prepare').onclick=async()=>{busy=true;controls();msg('正在固定本地论文片段…');try{const x=await api('prepare',new FormData());caseId=null;await history(x.id);msg('本地证据已准备并归档，未调用 DeepSeek。')}catch(e){msg('准备失败：'+e.message)}finally{busy=false;controls()}};
$('consent').onchange=controls;
$('generate').onclick=async()=>{if(busy||!$('consent').checked)return;busy=true;controls();msg('正在向 DeepSeek 提交本题，最多等待约 65 秒，请保持页面开启。');try{run=await api('generate',form({run_id:run.id,case_id:caseId,consent:'1'}));await history(run.id);const c=current();msg(c.state==='generated'?'模型已返回，可核对引用并进行人工评分。':c.error||'请求已结束。')}catch(e){msg('请求未完成：'+e.message+'。若已提交，可能产生费用；请刷新评估记录核对状态。')}finally{busy=false;controls()}};
$('review-form').onsubmit=async e=>{e.preventDefault();if(busy)return;const scores={};for(const k of Object.keys(run.dimensions)){const v=$('score-'+k).value;if(v===''){msg('请完成四项评分。');return}scores[k]=Number(v)}const note=$('review-text').value.trim();if(!note){msg('请填写人工核对说明。');return}busy=true;controls();try{run=await api('review',form({run_id:run.id,case_id:caseId,scores_json:JSON.stringify(scores),note}));render();msg('人工评分已保存。')}catch(e){msg('评分保存失败：'+e.message)}finally{busy=false;controls()}};
$('export').onclick=()=>{if(!run)return;const url=URL.createObjectURL(new Blob([JSON.stringify(run,null,2)],{type:'application/json'})),a=el('a');a.href=url;a.download='FaultLab-AnswerEval-'+run.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),10000)};
window.addEventListener('faultlab:open-answer',async e=>{if(busy)return;busy=true;controls();try{renderService(await api('status'));await history(e.detail)}catch(err){msg(err.message)}finally{busy=false;controls()}});
window.addEventListener('hashchange',()=>{if(location.hash==='#answereval')refresh()});if(location.hash==='#answereval')refresh();else controls();
})();

