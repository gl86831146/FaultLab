;(()=>{
const $=id=>document.getElementById('cs-'+id),el=(t,txt,cls)=>{const e=document.createElement(t);if(txt!=null)e.textContent=txt;if(cls)e.className=cls;return e};
const names={signal:'信号处理',model:'诊断模型',refs:'RAG 文献检索'},state={planned:'已规划',running:'运行中',waiting:'待执行',completed:'本轮完成',partial:'部分完成',interrupted:'已中断',done:'新调用完成',reused:'历史证据',error:'失败',unavailable:'不可用'};
let active=null,catalog=[],busy=false,setupMode='new',modelSeq=0,modelLoading=false,pendingImport=null,refreshTimer=null;
const fmt=v=>typeof v==='number'?Number(v.toPrecision(5)).toString():v==null?'—':String(v);
function msg(s){$('status').textContent=s}
function fd(data){const b=new FormData();for(const [k,v] of Object.entries(data))b.set(k,String(v));return b}
async function call(path,body){const r=await fetch(path,{headers:{'X-Local':'1'},...(body===undefined?{}:{method:'POST',body})});const j=await r.json();if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:'请求失败');return j}
const api=(p,b)=>call('/case-lab/'+p,b);
function badge(t,cls){return el('span',t,'cs-state '+(cls||''))}
function stillMatching(){const d=active?.draft;return !!d&&d.question===$('question').value.trim()&&d.mode===$('mode').value&&d.prefer_reuse===$('reuse').checked}
function controls(){
 const locked=busy||active?.running;
 for(const id of ['history','new','import','create','close','source','channel','model','title','run-select','refresh','question','mode','reuse','example1','example2','example3'])$(id).disabled=!!locked;
 $('create').disabled=!!locked||modelLoading;
 $('plan').disabled=!!locked||!active||!active.source_current||!$('question').value.trim();
 $('execute').disabled=!!locked||!active?.source_current||!stillMatching();
 $('export').disabled=!active||busy;$('workbench').disabled=!active||busy;$('chat').disabled=!active||busy||!active.source_current||!Object.keys(active.memory||{}).length;
}
function openReport(runId){window.dispatchEvent(new CustomEvent('faultlab:report',{detail:runId}))}
function btn(t,fn){const b=el('button',t,'cs-secondary');b.type='button';b.onclick=fn;return b}
function asTable(heads,rows){const wrap=el('div',null,'cs-table-wrap'),table=el('table'),h=el('tr');for(const x of heads||[])h.append(el('th',fmt(x)));table.append(h);for(const row of rows||[]){const tr=el('tr');for(const x of row)tr.append(el('td',fmt(x)));table.append(tr)}wrap.append(table);return wrap}
function evidenceBox(e){
 const box=el('div');if(!e||e.verification!=='verified'){box.append(el('p','原始证据不可用或摘要校验失败，不能用于复用。'));return box}
 const o=e.output,k=e.ref.tool;box.append(el('p','原始实验 '+e.ref.run_id.slice(0,8)+' · '+e.ref.evidence_id+' · '+e.original_created.replace('T',' ').slice(0,19)+' · 摘要校验一致','cs-small'));
 if(k==='signal'){
  box.append(el('p',o.channel+' / '+o.unit+' · '+o.count+' 点 · '+(o.timed?'非等间隔真实时间戳':fmt(o.fs)+' Hz')));
  const pairs=el('div',null,'cs-data');for(const [key,v] of (o.stats||[]).slice(0,8)) {const item=el('div',key);item.append(el('strong',fmt(v)));pairs.append(item)}box.append(pairs);
  if(o.peaks?.length)box.append(el('p','包络谱主要峰：'+o.peaks.slice(0,3).map(p=>fmt(p[0])+' Hz / '+fmt(p[1])).join('；')));
  if(o.vmd)box.append(el('p','VMD '+(o.vmd.converged?'收敛':'未收敛')+' · 中心频率 '+o.vmd.centers.map(fmt).join('、')+' Hz'));
  if(o.note)box.append(el('p',o.note));
 }else if(k==='model'){
  box.append(el('p',o.title+' · '+o.split),el('p',o.method||''));if(o.rows?.length)box.append(asTable(o.heads,o.rows));
  if(o.model_artifact)box.append(el('p','已训练模型：'+o.model_artifact.id+' · '+o.model_artifact.name));
  if(o.note)box.append(el('p',o.note));if(o.comparison)box.append(el('p','公开标签对照（非模型预测）：'+o.comparison.label));
 }else{
  box.append(el('p','查询：'+o.query+' · '+o.hits.length+' 条原文'));
  for(const [i,h] of o.hits.entries()){const d=el('details',null,'cs-ref');d.append(el('summary','['+(i+1)+'] '+h.title+' · PDF 第 '+h.page+' 页'),el('p',h.text));box.append(d)}
 }
 box.append(el('p','摘要 SHA-256：'+e.ref.summary_sha256,'cs-small'),btn('打开原始实验报告',()=>openReport(e.ref.run_id)));
 return box
}
function renderTurns(){
 $('turns').replaceChildren();if(!active.turns.length){$('turns').append(el('p','尚无已执行任务。请在下方输入本轮问题并生成计划。'));return}
 for(const t of active.turns){
  const card=el('div',null,'cs-turn'),head=el('div',null,'cs-turn-head'),caption=el('small','第 '+t.number+' 轮 · '+t.created.replace('T',' ').slice(0,19)+(t.planner==='imported'?' · 导入原实验':''));
  head.append(caption,badge(state[t.state]||t.state,t.state));card.append(head,el('p',t.question,'cs-question'));
  for(const step of t.steps){const d=el('details',null,'cs-step'),s=el('summary');s.append(el('span',names[step.tool]),badge(step.evidence&&step.evidence.verification!=='verified'?'校验失败':state[step.state]||step.state,step.evidence&&step.evidence.verification!=='verified'?'error':step.state));d.append(s);
    if(step.from_turn)d.append(el('p','复用第 '+step.from_turn+' 轮记录的证据（不重新计算）。'));
    if(step.evidence)d.append(evidenceBox(step.evidence));else if(step.error)d.append(el('p',step.error));else d.append(el('p','尚无可核验结果。'));card.append(d)}
  if(t.run_id)card.append(btn(t.planner==='imported'?'查看导入的原始报告':'查看本轮新调用报告',()=>openReport(t.run_id)));
  for(const n of t.notes||[])card.append(el('p',n,'cs-small'));$('turns').append(card)
 }
}
function renderMemory(){
 $('memory').replaceChildren();for(const k of ['signal','model','refs']){const entry=el('div',null,'cs-memory-entry'),m=active.memory[k];entry.append(el('h4',names[k]));
 if(!m){entry.append(el('p','暂无可复用记录。'));$('memory').append(entry);continue}
 const e=m.evidence,o=e.output;
 entry.append(el('p','最近可用：第 '+m.turn+' 轮 · 实验 '+m.ref.run_id.slice(0,8)+' / '+m.ref.evidence_id));
 if(k==='signal')entry.append(el('p',o.channel+' · '+o.count+' 点 · '+(o.timed?'真实时间戳':fmt(o.fs)+' Hz')));
 else if(k==='model')entry.append(el('p',o.title));
 else entry.append(el('p',o.hits.length+' 条文献片段'));
 const d=el('details',null,'cs-step');d.append(el('summary','查看归档证据'),evidenceBox(e));entry.append(d);$('memory').append(entry)}
}
function renderDraft(restore=false){
 const d=active?.draft;$('plan-box').hidden=!d;$('plan-steps').replaceChildren();if(!d){controls();return}
 if(restore){$('question').value=d.question;$('mode').value=d.mode;$('reuse').checked=d.prefer_reuse}
 $('context').textContent=d.context?.length?'上下文：'+d.context.map(x=>'第 '+x.turn+' 轮「'+x.question+'」').join('；')+'。本轮检索问题：'+d.effective_question:'本轮无历史任务上下文。';
 for(const s of d.steps){const row=el('div',null,'cs-plan-row');row.append(el('span',names[s.tool]+(s.action==='reuse'?' · 来源第 '+s.from_turn+' 轮':'')),badge(s.action==='reuse'?'复用历史':'新调用',s.action==='reuse'?'reused':'done'));$('plan-steps').append(row)}
 $('plan-notes').textContent=(d.notes||[]).join('；')+(stillMatching()?'':'；本轮输入已修改，请重新生成计划。');controls()
}
function render(restore=false){
 $('main').hidden=!active;$('empty').hidden=!!active;if(!active){controls();return}
 $('name').textContent=active.title;$('fixed-info').textContent='会话 '+active.id.slice(0,8)+' · 创建于 '+active.created.replace('T',' ').slice(0,19)+' · 数据指纹 '+active.source_manifest.sha256.slice(0,12);
 $('fixed-source').textContent=active.source.id+' · '+active.source.label;$('fixed-channel').textContent=active.channel.label+' / '+active.channel.unit;$('fixed-model').textContent=active.model?active.model.name+' · '+active.model.id.slice(0,8):'原有基线模型';
 $('source-state').textContent=active.source_current?'原始数据校验一致':'原始数据已变化 · 禁止继续';
 $('turn-count').textContent=active.turns.length+' 轮';
 renderTurns();renderMemory();
 if(restore&&!active.draft){$('question').value='';$('mode').value='auto';$('reuse').checked=true}
 renderDraft(restore);controls()
}
async function history(preferred){const j=await api('history');$('history').replaceChildren();if(!j.cases.length){$('history').append(new Option('尚无会话',''));active=null;render();return}
 for(const c of j.cases)$('history').append(new Option(c.title+' · '+c.source.id+' · '+c.turn_count+' 轮',c.id));
 $('history').value=j.cases.some(c=>c.id===preferred)?preferred:j.cases[0].id;active=await api('case/'+$('history').value);render(true);
 if(active.running)scheduleRefresh()
}
function scheduleRefresh(){if(refreshTimer)clearTimeout(refreshTimer);refreshTimer=setTimeout(async()=>{if(location.hash!=='#casework'||busy||!active?.running)return;try{active=await api('case/'+active.id);render(false);if(active.running)scheduleRefresh();else msg('任务状态已更新。')}catch(e){msg(e.message)}},3000)}
async function refresh(){if(busy)return;busy=true;controls();try{await history(active?.id)}catch(e){msg('读取会话失败：'+e.message)}finally{busy=false;controls()}}
function channels(){const s=catalog.find(x=>x.id===$('source').value);$('channel').replaceChildren(...(s?.channels||[]).map(c=>new Option(c.label+' / '+c.unit,c.id)))}
async function models(){
 const seq=++modelSeq;modelLoading=true;$('model').replaceChildren(new Option('原有基线模型',''));$('create').disabled=true;
 try{const j=await call('/workflow/models?source='+encodeURIComponent($('source').value));if(seq!==modelSeq)return;
 for(const m of j.models)$('model').append(new Option(m.name+' · '+m.group+' 独立测试 · '+m.id.slice(0,8),m.id))}
 catch(e){msg('已训练模型目录未能加载，仍可选择基线。')}finally{if(seq===modelSeq){modelLoading=false;controls()}}
}
async function setup(mode,preferred=null){
 if(busy||active?.running)return;setupMode=mode;$('setup').hidden=false;$('setup-title').textContent=mode==='new'?'新建科研会话':'续接已有科研 Agent 实验';
 $('new-fields').hidden=mode!=='new';$('import-fields').hidden=mode!=='import';$('title').value='';busy=true;controls();
 try{
  if(mode==='new'){const j=await call('/signal/catalog');catalog=j.sources;$('source').replaceChildren(...catalog.map(s=>new Option((s.kind==='bearing'?'CWRU / ':'柴油机 / ')+s.label,s.id)));if(catalog.some(s=>s.id==='cwru-105'))$('source').value='cwru-105';channels();await models()}
  else{const j=await call('/workflow/history');const runs=j.runs.filter(r=>r.states.includes('done')&&!r.states.includes('running'));$('run-select').replaceChildren(...(runs.length?runs.map(r=>new Option(r.source.id+' · '+r.created.slice(0,19).replace('T',' ')+' · '+r.question.slice(0,35),r.id)):[new Option('暂无可导入实验','')]));if(preferred&&runs.some(r=>r.id===preferred))$('run-select').value=preferred;$('title').value='续接 · '+(runs.find(r=>r.id===$('run-select').value)?.source.id||'科研任务')}
 }catch(e){msg('读取配置失败：'+e.message)}finally{busy=false;controls()}
}
$('new').onclick=()=>setup('new');$('import').onclick=()=>setup('import');$('close').onclick=()=>{$('setup').hidden=true};$('source').onchange=()=>{channels();models()};
$('create').onclick=async()=>{if(busy)return;const title=$('title').value.trim();if(!title){msg('请填写科研会话名称。');return}busy=true;controls();try{const x=setupMode==='new'?await api('create',fd({title,source:$('source').value,channel:$('channel').value,model_id:$('model').value})):await api('adopt',fd({title,run_id:$('run-select').value}));$('setup').hidden=true;await history(x.id);msg(setupMode==='import'?'已有实验已导入，未重新执行工具。':'新会话已创建，数据和模型配置已固定。')}catch(e){msg('创建失败：'+e.message)}finally{busy=false;controls()}};
$('history').onchange=async()=>{if(busy||!$('history').value)return;busy=true;controls();try{active=await api('case/'+$('history').value);render(true);if(active.running)scheduleRefresh()}catch(e){msg(e.message)}finally{busy=false;controls()}};
$('refresh').onclick=refresh;
$('question').oninput=()=>renderDraft();$('mode').onchange=()=>renderDraft();$('reuse').onchange=()=>renderDraft();
$('example1').onclick=()=>{$('question').value='结合上次信号和模型结果，检索文献说明如何进一步复核。';$('mode').value='auto';$('reuse').checked=true;renderDraft()};
$('example2').onclick=()=>{$('question').value='重新计算所选记录的信号特征。';$('mode').value='signal';$('reuse').checked=false;renderDraft()};
$('example3').onclick=()=>{$('question').value='回顾已完成的历史证据。';$('mode').value='review';renderDraft()};
$('plan').onclick=async()=>{if(busy||!active)return;busy=true;controls();try{active=await api('plan',fd({case_id:active.id,question:$('question').value.trim(),mode:$('mode').value,reuse:$('reuse').checked}));render(false);msg('本轮计划已保存，请核对新调用与复用项后执行。')}catch(e){msg('规划失败：'+e.message)}finally{busy=false;controls()}};
$('execute').onclick=async()=>{if(busy||!stillMatching())return;busy=true;controls();msg('正在执行本轮本地工具；已确认的历史证据无需重新计算。');try{active=await api('execute',fd({case_id:active.id,plan_id:active.draft.id}));await history(active.id);const t=active.turns.at(-1),fresh=t.steps.filter(s=>s.state==='done').length,reused=t.steps.filter(s=>s.state==='reused').length;msg('本轮结束：新调用 '+fresh+' 项，复用 '+reused+' 项。'+(t.state==='completed'?'证据已归档。':'未完成项见时间线。'))}catch(e){msg('执行请求未完成：'+e.message+'；请刷新会话核对实际状态。')}finally{busy=false;controls()}};
$('export').onclick=()=>{if(!active)return;const u=URL.createObjectURL(new Blob([JSON.stringify(active,null,2)],{type:'application/json'})),a=el('a');a.href=u;a.download='FaultLab-Case-'+active.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),10000)};
$('workbench').onclick=()=>{if(active&&!busy)window.dispatchEvent(new CustomEvent('faultlab:workbench-case',{detail:active.id}))};
$('chat').onclick=()=>{
 if(!active||!active.source_current)return;if(typeof pending!=='undefined'&&pending){msg('请先等待正在运行的智能问答。');return}
 const m=active.memory,latest=active.turns.at(-1),sig=m.signal?.evidence?.output,model=m.model?.evidence?.output,refs=m.refs?.evidence?.output;
 const pieces=['请复核这份公开记录的工具依据，说明当前证据和局限，勿把公开标签当作预测。','本轮任务：'+(latest?.question||'').slice(0,85),'数据编号：'+active.source.id,
 sig?'信号：'+sig.stats.slice(0,4).map(([k,v])=>k+' '+fmt(v)).join('；')+'（'+sig.unit+'）'+(sig.timed?'，真实时间戳':'，采样率 '+fmt(sig.fs)+' Hz'):'无已核验信号结果',
 model?'模型：'+model.title.slice(0,70)+'；'+String(model.split||'').slice(0,50)+'；'+(model.rows||[]).slice(0,3).map(x=>x.join('/')).join('；').slice(0,70):'无已核验模型结果',
 refs?'已归档 '+refs.hits.length+' 条论文片段（本次问答重新检索）':'没有已归档文献结果'];
 newChat();document.getElementById('scope').value=active.source.kind==='bearing'?'轴承':'柴油机';const input=document.getElementById('prompt');input.value=pieces.join('\n').slice(0,490);input.dispatchEvent(new Event('input'));
};
window.addEventListener('faultlab:case-adopt',e=>{pendingImport=e.detail;location.hash='casework';if(!busy){const p=pendingImport;pendingImport=null;setup('import',p)}});
window.addEventListener('faultlab:open-case',async e=>{if(busy)return;busy=true;controls();try{$('setup').hidden=true;await history(e.detail)}catch(err){msg(err.message)}finally{busy=false;controls()}});
window.addEventListener('hashchange',async()=>{if(location.hash==='#casework'){if(pendingImport){const p=pendingImport;pendingImport=null;await setup('import',p)}else if($('setup').hidden)refresh()}});
if(location.hash==='#casework')refresh();else controls()
})();

