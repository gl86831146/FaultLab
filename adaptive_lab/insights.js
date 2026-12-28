let memories=[],memoryRequest=0,memoryError='',evalRequest=0,evalSnapshot=null;
const memorySelect=$a('memory');
function selectedHint(){return memories.find(m=>m.id===memorySelect.value)}
function memoryFields(){
 const m=selectedHint();
 return m&&$a('mode').value==='local'?{memory_id:m.id,memory_digest:m.digest}:{};
}
function memoryControls(){
 const local=$a('mode').value==='local',m=selectedHint();
 memorySelect.disabled=busy||!local||!memories.length;
 $a('memory-note').textContent=!local?'历史步骤仅在本地模式下使用。':memoryError||
 (m?'复用顺序 · '+m.order.map(k=>labels[k]).join(' → ')+(m.check_segment?'。历史任务做过异段复查。':'。')+'所有证据重新计算。':
 memories.length?'找到 '+memories.length+' 条同记录、通道和范围的经验。默认独立执行。':'暂无匹配经验。运行一次后可在这里选择历史步骤。');
}
memorySelect.onchange=memoryControls;
async function refreshMemory(){
 const seq=++memoryRequest;
 memories=[];memoryError='正在查找历史步骤…';
 memorySelect.replaceChildren(new Option('独立执行',''));memoryControls();
 const q=new URLSearchParams({source:$a('source').value,channel:$a('channel').value,goal:$a('goal').value});
 try{
  const result=await api('/adaptive/experience?'+q);
  if(seq!==memoryRequest)return;
  memories=result.items;memoryError='';
  for(const m of memories)memorySelect.add(new Option(m.created.slice(0,16).replace('T',' ')+' · '+states[m.status]+' · '+m.id.slice(0,8),m.id));
 }catch(err){if(seq===memoryRequest)memoryError='经验读取失败，可独立执行。请检查是否已重启 V2.0 服务。'}
 if(seq===memoryRequest)memoryControls();
}
const evaluation=$a('eval');
const rate=(n,total)=>total?(100*n/total).toFixed(1)+'%':'—';
async function refreshEvaluation(){
 if(!evaluation.open)return;
 const seq=++evalRequest,kind=$a('eval-kind').value,mode=$a('eval-mode').value;
 const cards=$a('eval-cards'),note=$a('eval-note'),rows=$a('eval-rows');
 evalSnapshot=null;renderBenchmark(null);cards.replaceChildren();rows.replaceChildren();note.textContent='正在校验任务摘要…';$a('eval-export').disabled=true;
 try{
  const j=await api('/adaptive/evaluation?'+new URLSearchParams({kind,mode}));
  if(seq!==evalRequest)return;
  evalSnapshot={kind,mode,generated:new Date().toISOString(),...j};
  for(const [label,value,detail] of [
   ['证据覆盖率',rate(j.covered,j.terminal),j.covered+' / '+j.terminal+' 个终态任务'],
   ['工具摘要校验通过率',rate(j.verified,j.actions),j.verified+' / '+j.actions+' 次动作'],
   ['待人工复核',j.counts.needs_review||0,'中断 '+(j.counts.interrupted||0)+' 个'],
   ['复用经验',j.reused,'远程请求尝试 '+j.requests+' 次']]){
    const card=e('div');card.append(e('small',label),e('strong',value),e('small',detail));cards.append(card);
  }
  note.textContent='最近 '+j.limit+' 份工作流档案内匹配 '+j.rows.length+' 个自主任务。统计已完成、待复核和中断任务。覆盖要求各项工具均有校验通过的非空结果，空检索只算调用成功。此处不评价诊断准确率。摘要异常 '+j.invalid+' 个，无法读取 '+j.skipped+' 份。';
  renderBenchmark(j.benchmark);
  $a('eval-export').disabled=!j.benchmark&&!j.rows.length;
  if(!j.rows.length){rows.append(e('p','暂无匹配记录。','ad-muted'));return}
  $a('eval-export').disabled=false;
  for(const item of j.rows){
   const line=e('div',null,'ad-eval-line');
   line.append(e('b',item.source+' · '+item.id.slice(0,8)),e('span',item.created.slice(0,16).replace('T',' ')),e('span',item.invalid?'摘要异常':states[item.status]+(item.missing.length?' · 缺'+item.missing.map(k=>labels[k]).join('、'):'')),e('span',item.verified+' / '+item.actions+' 动作通过'));
   rows.append(line);
  }
 }catch(err){if(seq===evalRequest)note.textContent='无法读取评测，请检查 V2.0 服务。'+err.message}
}
function renderBenchmark(result){
 const box=$a('check-rows'),note=$a('check-summary');
 box.replaceChildren();
 if(!result){note.textContent='当前没有可用验收记录。';return}
 const goals={signal:'信号分析',literature:'文献检索',diagnosis:'综合诊断'};
 note.textContent=result.created.slice(0,19).replace('T',' ')+' · '+result.passed+' / '+result.total+' 通过 · 耗时中位数 '+result.median_ms+' ms。'+result.note;
 for(const x of result.rows){
  const line=e('div',null,'ad-eval-line');
  line.append(e('b',x.source),e('span',goals[x.goal]||x.goal),e('span',x.passed?'通过':'未通过'),e('span',x.ms+' ms'));
  box.append(line);
 }
}
evaluation.ontoggle=refreshEvaluation;
$a('eval-refresh').onclick=refreshEvaluation;
$a('eval-kind').onchange=$a('eval-mode').onchange=refreshEvaluation;
$a('eval-export').onclick=()=>{
 if(!evalSnapshot)return;
 const a=e('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(evalSnapshot,null,2)],{type:'application/json'}));
 a.download='FaultLab-Agent-evaluation.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};