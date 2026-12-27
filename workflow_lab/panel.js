;(()=>{
const get=id=>document.getElementById('wf-'+id), txt=(id,v)=>get(id).textContent=v;
let pendingSource=null,modelCatalog=[],modelSeq=0,modelLoading=false,catalog=[],plan=null,run=null,busy=false,archive=null,available=false,remoteReady=false;
const f=v=>v==null?'—':String(Number(Number(v).toPrecision(5))),short=h=>h?h.slice(0,16)+'…':'—';
const tools={
 signal:{name:'信号处理工具',bearing:'时域统计、FFT、包络谱、STFT；按任务可增加 VMD。',diesel:'按 Time_rel 绘制非等间隔过程趋势及统计。'},
 model:{name:'诊断模型工具',bearing:'RF 与轻量 CNN，整份记录按负载留出。',diesel:'随机森林异常检测，整份试验留出，不能定位故障部件。'},
 refs:{name:'RAG 文献检索工具',bearing:'按问题及轴承领域检索 PDF 原文。',diesel:'按问题及柴油机领域检索 PDF 原文。'}
};
const labels={waiting:'待执行',running:'执行中',done:'完成',error:'失败',interrupted:'已中断'};
const plannerNames={local:'本地规则规划',manual:'手动指定工具',deepseek:'DeepSeek 智能规划'};
function status(v){txt('status',v)}
function selection(){return catalog.find(x=>x.id===get('source').value)}
function modelChoice(){return modelCatalog.find(x=>x.id===get("model-select").value)||null}
function modelNote(){const m=modelChoice();txt("model-note",m?m.name+" · "+m.group+" 独立测试组 · "+m.test_samples+" 个测试样本 · 模型 "+short(m.model_sha256)+"。实际执行时校验并重新加载，不重新训练。":modelCatalog.length?"原有基线或选择已训练模型；已训练模型只显示兼容的留出记录。":"暂无适用于当前独立测试记录的已训练模型；可继续使用原有基线模型。")}
async function refreshModels(preferred=null){
 const source=selection(),seq=++modelSeq;if(!source)return;modelLoading=true;get("model-select").disabled=true;const prev=preferred===null?get("model-select").value:preferred;
 try{const j=await wfCall("models?source="+encodeURIComponent(source.id));if(seq!==modelSeq)return;modelCatalog=j.models;get("model-select").replaceChildren(new Option("原有基线模型（按独立记录留出）",""),...modelCatalog.map(m=>new Option((m.config.algorithm==="rf"?"随机森林":"线性 SVM")+" · "+m.group+" · "+m.created.replace("T"," ").slice(0,19)+" · "+m.id.slice(0,8),m.id)));if(modelCatalog.some(m=>m.id===prev))get("model-select").value=prev;modelNote();if(preferred&&get("model-select").value!==preferred)status("所选模型不适用于当前记录，请选择对应的独立测试记录。");return !preferred||get("model-select").value===preferred; }catch(e){if(seq!==modelSeq)return;modelCatalog=[];get("model-select").replaceChildren(new Option("原有基线模型",""));txt("model-note","模型目录暂不可用："+e.message);return false}finally{if(seq===modelSeq){modelLoading=false;get("model-select").disabled=busy}}
}
function updateChannels(){const c=selection()?.channels||[];get('channel').replaceChildren(...c.map(x=>new Option(x.label+' / '+x.unit,x.id)))}
function form(fields){const b=new FormData();for(const [k,v] of Object.entries(fields))b.append(k,String(v));return b}
async function wfCall(path,body){
 const r=await fetch('/workflow/'+path,{method:body?'POST':'GET',headers:{'X-Local':'1'},...(body?{body}:{} )});
 const v=await r.json();if(!r.ok)throw Error(r.status===404?'新服务尚未启动，请重新启动 FaultLab。':typeof v.detail==='string'?v.detail:'请求参数无效');return v;
}
function updatePlanner(){
 const remote=get('planner').value==='deepseek';get('consent-box').hidden=!remote;get('mode').disabled=remote||busy;
 if(remote)get('mode').value='auto';
 txt('planner-status',remote?(remoteReady?'仅在点击生成计划时发送任务；随后所有诊断工具均在本机执行。':'DeepSeek 尚未准备好，可切回本地规则。'):'本地规划不调用外部模型。');
}
function clear(resetConsent=true){
 plan=null;run=null;get('steps').replaceChildren();get('evidence').hidden=true;
 if(resetConsent)get('consent').checked=false;
 txt('plan-note','任务已更新，请生成新计划。');status('等待任务。');
}
function setBusy(v){
 busy=v;for(const id of ['source','channel','model-select','model-refresh','planner','consent','mode','question','example1','example2','example3','plan','run','save','ask'])get(id).disabled=v;
 get('mode').disabled=v||get('planner').value==='deepseek';get('model-select').disabled=v||modelLoading;
}
async function init(){
 try{
  const data=await request('/signal/catalog');catalog=data.sources;
  get('source').replaceChildren(...catalog.map(s=>new Option((s.kind==='bearing'?'CWRU / ':'柴油机 / ')+s.label,s.id)));
  if(catalog.some(s=>s.id==='cwru-105'))get('source').value='cwru-105';
  updateChannels();status(catalog.length+' 份实测记录可用。'+(data.warning||''));if(pendingSource){const p=pendingSource;pendingSource=null;await pickFromDataset(p)}else await refreshModels()
 }catch(e){status('目录连接失败：'+e.message)}
 try{const c=await wfCall('capabilities');available=c.schema===1;remoteReady=c.deepseek_ready;await history()}catch(e){status('新后端尚未连接：'+e.message)}
 updatePlanner();
}
async function pickFromDataset(p){
 if(busy){status('当前任务尚未结束。');return}
 if(!catalog.length){pendingSource=p;return}
 if(!catalog.some(s=>s.id===p.id)){status('该数据暂不支持科研 Agent 的预训练模型。');return}
 get('source').value=p.id;updateChannels();if(p.channel&&[...get('channel').options].some(o=>o.value===p.channel))get('channel').value=p.channel;clear();const ok=await refreshModels(p.model_id||null);if(p.model_id&&ok){get('question').value=examples[0];get('planner').value='local';updatePlanner();get('mode').value='all';status('已选择训练档案中的模型及独立测试记录，点击生成计划或执行 Agent。')}else if(!p.model_id)status('已载入数据中心公开记录，请生成计划。');
}
window.addEventListener('faultlab:workflow-source',e=>pickFromDataset(e.detail));
get('source').onchange=()=>{updateChannels();clear();refreshModels('')};get('model-select').onchange=()=>{clear();modelNote()};get('model-refresh').onclick=async()=>{if(busy)return;clear();await refreshModels()};window.addEventListener('faultlab:open-workflow',async e=>{if(busy)return;await history(e.detail);await viewArchive(e.detail)});
window.addEventListener('hashchange',()=>{if(location.hash==='#workflow'&&catalog.length&&!busy&&!modelLoading)refreshModels()});get('channel').onchange=()=>clear();get('question').oninput=()=>clear();get('mode').onchange=()=>clear();
get('planner').onchange=()=>{clear();updatePlanner()};get('consent').onchange=()=>clear(false);
const examples=['综合分析所选记录，计算信号特征、调用故障模型并检索相关文献，给出复核依据。','分析这份记录的时域信号特征、频谱、包络谱与 STFT。','只检索相关故障检测文献，说明诊断方法和适用范围。'];
examples.forEach((q,i)=>get('example'+(i+1)).onclick=()=>{get('question').value=q;get('mode').value='auto';clear()});
async function create(permitRemote=false){
 if(busy)return null;if(modelLoading){status('正在刷新兼容模型目录，请稍候。');return null}
 const source=selection(),question=get('question').value.trim(),mode=get('mode').value,remote=get('planner').value==='deepseek';
 if(!source){status('请选择一份公开实测记录。');return null}
 if(!question){status('请输入分析任务或选用示例。');get('question').focus();return null}
 const channel=source.channels.find(c=>c.id===get('channel').value);
 let p=workflowPlan(question,mode,source.kind),planner=mode==='auto'?'local':'manual',planId='';
 if(remote){
  if(!permitRemote){status('请先点击生成计划并查看 DeepSeek 的工具选择。');return null}
  if(!available||!remoteReady){status('DeepSeek 规划接口不可用，请切换到本地规则。');return null}
  if(!get('consent').checked){status('勾选发送任务文字的确认项后，再生成计划。');return null}
  setBusy(true);status('正在请求 DeepSeek 生成受控工具计划（不发送实测数据）…');
  try{
   const r=await wfCall('plan',form({question,kind:source.kind,consent:1}));
   const base=workflowPlan(question,'all',source.kind);
   p={tools:r.tools,vmd:r.vmd,notes:r.tools.includes('signal')?base.notes:[]};planner='deepseek';planId=r.plan_id;
  }catch(e){status('DeepSeek 规划未完成：'+e.message+'。可切换本地规则。');return null}
  finally{setBusy(false);get('consent').checked=false}
 }
 if(p.tools.includes('signal')&&!channel){status('请选择信号分析通道。');return null}
 plan={...p,chosenModel:modelChoice(),source:structuredClone(source),question,channel,mode,planner,planId,steps:p.tools.map((k,i)=>({key:k,evidence:'E'+(i+1),state:'waiting',detail:'尚未运行'}))};run=null;
 get('evidence').hidden=true;renderPlan(plan);status(p.tools.length?'计划已生成，请检查后点击执行 Agent。':'没有可执行工具。');return plan;
}
function renderPlan(p){
 txt('plan-note',[plannerNames[p.planner]+' · '+p.tools.length+' 项工具',p.tools.includes('signal')?('\u4fe1\u53f7\u53c2\u6570\uff1a'+p.channel.label+'\uff0c\u524d 4096 \u70b9'+(p.source.kind==='bearing'?(p.vmd?'\uff0cVMD K=3 / alpha=2000':'\uff0c\u4e0d\u542f\u7528 VMD'):'')):'',...p.notes].filter(Boolean).join('\uff1b'));
 const rows=p.steps.map((s,i)=>{
  const box=el('div','wf-step'),n=el('div','wf-num',s.evidence||String(i+1)),desc=el('div'),tag=el('span','wf-state',labels[s.state]||s.state);
  tag.dataset.state=s.state;desc.append(el('b','',tools[s.key].name),el('p','',s.key==='model'&&p.chosenModel?p.chosenModel.name+' · 已训练模型 · '+p.chosenModel.group+'（独立测试）':tools[s.key][p.source.kind]),el('p','',s.detail));box.append(n,desc,tag);return box;
 });
 get('steps').replaceChildren(...rows);
}
get('plan').onclick=()=>create(true);
function getDevice(p){return p.source.kind==='bearing'?'轴承':'柴油机'}
function topPeaks(list){return (list||[]).slice(0,3).map(([hz,a])=>f(hz)+' Hz / '+f(a)).join('、')||'无有效峰'}
function signalText(s){return [s.meta.channel+' ('+s.meta.unit+')',s.count+' 点（起点 '+s.start+'，整条 '+s.total+' 点）',s.stats.map(([k,v])=>k+' '+f(v)).join('；'),s.timed?'真实采样间隔 '+s.interval.map(f).join('–')+' s':'采样率 '+f(s.fs)+' Hz；FFT 前三峰 '+topPeaks(s.fft.peaks)+'；包络谱前三峰 '+topPeaks(s.envelope.peaks),...(s.vmd?['VMD 中心频率 '+s.vmd.centers.map(f).join('、')+' Hz；'+(s.vmd.converged?'收敛':'未收敛')+'；残差 RMS '+f(s.vmd.residual_rms)]:[])].join('\n')}
function addRefs(box,hits){
 if(!hits.length){box.append(el('p','','未取得相关原文。'));return}
 for(const [i,h] of hits.entries()){
  const d=el('details');d.append(el('summary','','['+(i+1)+'] '+(h.title||h.name)+' · PDF 第 '+h.page+' 页'),el('p','',h.text));box.append(d);
 }
}
function resultCard(title){const box=el('div','wf-result');box.append(el('h4','',title));get('results').append(box);return box}
function showSignal(s,step){
 const box=resultCard(step.evidence+' · 信号计算 · '+s.meta.channel);
 box.append(el('p','',s.meta.note),el('div','answerText',signalText(s)));
 const p=run.plan,a=el('a','','打开完整信号处理工具');a.href='#signalview';
 a.onclick=()=>{const sel=$('sl-src');if(sel&&Array.from(sel.options).some(x=>x.value===p.source.id)){sel.value=p.source.id;sel.dispatchEvent(new Event('change'));$('sl-channel').value=p.channel.id;$('sl-vmd').checked=p.vmd;$('sl-vmd').dispatchEvent(new Event('change'))}};
 box.append(a,el('p','wf-help','结果校验值 '+short(step.hash)));
}
function showModel(m,step){
 const box=resultCard(step.evidence+' · 模型输出 · '+m.title);box.append(el('p','',m.method+'；'+m.split),el('p','',m.detail));
 const t=el('div','tablebox');t.append(table(m.heads,m.rows));box.append(t,el('p','',m.note));
 if(m.comparison){const c=m.comparison;box.append(el('b','','公开标签对照（非模型输出） · '+c.label),el('p','',c.text),el('p','',c.tip))}
 if(m.model_artifact){const a=m.model_artifact;box.append(el('p','wf-help','训练档案 '+a.id+' · 模型 SHA-256 '+a.model_sha256+' · 预测复核一致；未重新拟合。'))}
 box.append(el('p','wf-help','结果校验值 '+short(step.hash)));
}
function summaryText(r){
 const p=r.plan,s=r.signal,m=r.model,re=r.refs;
 return ['实验记录：'+(r.id||'未归档'),'任务：'+p.question,'数据选择：'+p.source.id+' · '+p.source.label+'（公开数据标注）','规划器：'+plannerNames[p.planner]+'；'+p.tools.map(k=>tools[k].name).join(' → '),...p.notes,
 ...p.steps.map(x=>x.evidence+' · '+tools[x.key].name+'：'+(labels[x.state]||x.state)+'；'+x.detail+(x.hash?'；结果 SHA-256 '+x.hash:'')),
 ...(s?['信号依据：'+signalText(s),s.timed?'不规则时间戳，未执行频域算法。':'频谱幅值和峰位仅描述当前片段，不单独确定故障。']:[]),
 ...(m?['模型依据：'+m.title+'；'+m.method+'；'+m.split,m.stats.map(([k,v])=>k+' '+v).join('；'),m.heads.join(' / ')+'\n'+m.rows.map(a=>a.join(' / ')).join('\n'),m.note,...(m.model_artifact?['训练档案：'+m.model_artifact.id+' · 模型 SHA-256 '+m.model_artifact.model_sha256+' · 已重新加载并核对归档预测，未重新训练。']:[]),...(m.comparison?['公开标签对照（非模型输出）：'+m.comparison.label+'；'+m.comparison.text]:[])]:[]),
 ...(re?['文献查询：'+re.query+'；命中 '+re.hits.length+' 条原文。资料仅用于解释和复核，不能证明预测正确。']:[]),
 '复核建议：'+(p.source.kind==='bearing'?'核对采样率、转速、轴承几何参数和同工况健康基线，结合包络谱及独立设备数据。':'核对各通道单位、转速与负载切换、传感器漂移和维护记录。模型只识别异常，不定位部件。'),
 '研究用途：缺失的工具证据不可当成已验证结论。'].join('\n');
}
async function execute(){
 if(busy)return;if(modelLoading){status('正在刷新兼容模型目录，请稍候。');return}if(!available){status('新后端尚未加载，请重新启动 FaultLab。');return}
 const p=plan||await create(false);if(!p||!p.tools.length)return;
 run={plan:p,signal:null,model:null,refs:null,id:null};get('results').replaceChildren();txt('summary','准备实验记录…');get('evidence').hidden=false;
 for(const step of p.steps){step.state='waiting';step.detail='尚未运行';delete step.hash}
 setBusy(true);renderPlan(p);
 try{
  let rec;
  try{
   rec=await wfCall('start',form({question:p.question,source:p.source.id,channel:p.channel?.id||'',tools_json:JSON.stringify(p.tools),vmd:p.vmd,planner:p.planner,plan_id:p.planId,model_id:p.tools.includes('model')?(p.chosenModel?.id||''):''}));
   run.id=rec.id;
  }catch(e){status('无法建立实验记录：'+e.message);txt('summary','未开始计算。请检查服务与任务设置。');return}
  for(const [i,step] of p.steps.entries()){
   step.state='running';step.detail='正在调用本地接口';renderPlan(p);status('正在执行 '+step.evidence+'：'+tools[step.key].name);
   let result;
   try{result=await wfCall('step',form({run_id:run.id,tool:step.key}))}
   catch(e){step.state='interrupted';step.detail='连接中断或请求失败：'+e.message+'。请在实验记录中核对实际状态。';renderPlan(p);break}
   step.state=result.state;step.hash=result.result_sha256;step.evidence=result.evidence_id;
   if(result.state==='done'){
    const o=result.output;
    if(step.key==='signal'){run.signal=o;step.detail=o.count+' 点，'+(o.timed?'真实时间戳趋势':'FFT / 包络谱 / STFT'+(o.vmd?' / VMD':''))+'。';showSignal(o,step)}
    else if(step.key==='model'){run.model=o;step.detail=o.title+'；'+o.split+'。';showModel(o,step)}
    else{run.refs=o;step.detail='命中 '+o.hits.length+' 条原文。';const box=resultCard(step.evidence+' · RAG 检索 · '+o.hits.length+' 条原文');box.append(el('p','','查询：'+o.query));addRefs(box,o.hits)}
   }else{step.detail=result.error||'未知错误';const box=resultCard(step.evidence+' · '+tools[step.key].name+'未完成');box.append(el('p','',step.detail))}
   step.detail+=' 耗时 '+result.seconds.toFixed(2)+' s';renderPlan(p);
  }
  const count=p.steps.filter(x=>x.state==='done').length;
  txt('summary',summaryText(run));
  status('执行结束：'+count+'/'+p.steps.length+' 项工具完成。'+(count<p.steps.length?'未完成项已单独标注。':'证据已保存到本地实验记录。'));
  await history(run.id);await viewArchive(run.id);
 }finally{setBusy(false)}
}
get('run').onclick=execute;
get('save').onclick=()=>{if(!run?.id||busy)return;saveReport({title:'科研 Agent · '+getDevice(run.plan)+' · '+run.plan.source.id,local:true,answer:summaryText(run),hits:run.refs?.hits||run.model?.hits||[]})};
get('ask').onclick=()=>{
 if(!run?.id||busy)return;if(pending)return window.alert('请等待当前问答结束。');
 const r=run,p=r.plan;
 const pieces=[p.question.slice(0,140),r.signal?'信号：'+r.signal.stats.slice(1,4).map(([k,v])=>k+' '+f(v)).join('，')+(r.signal.timed?'，非等间隔趋势':'，包络谱主要峰 '+topPeaks(r.signal.envelope.peaks)):'未获得信号结果',r.model?'模型：'+r.model.title+'；'+r.model.split:'未获得模型结果','文献检索：'+(r.refs?r.refs.hits.length+' 条':'未单独执行')];
 newChat();$('scope').value=getDevice(p);$('prompt').value=('请结合文献复核以下工具结果，区分模型输出与数据标签，说明局限和验证方法。\n'+pieces.join('\n')).slice(0,490);$('prompt').dispatchEvent(new Event('input'));
};
async function history(selectId=''){
 try{
  const v=await wfCall('history'),sel=get('history-select');
  sel.replaceChildren(...(v.runs.length?v.runs.map(x=>new Option(x.created.replace('T',' ').slice(0,19)+' · '+x.source.id+' · '+x.states.filter(s=>s==='done').length+'/'+x.states.length+' · '+x.question.slice(0,35),x.id)):[new Option('暂无实验记录','')]));
  if(selectId&&v.runs.some(x=>x.id===selectId))sel.value=selectId;
  txt('history-status','最近 '+v.runs.length+' 条记录；每次实际执行自动保存，最多保存 '+v.limit+' 条，不自动覆盖。');
  archive=null;get('history-export').disabled=true;get('history-detail').replaceChildren();
 }catch(e){txt('history-status','获取记录失败：'+e.message)}
}
function details(label,content){
 const d=el('details');d.append(el('summary','',label),el('pre','',typeof content==='string'?content:JSON.stringify(content,null,2)));return d;
}
function renderArchive(r){
 const area=get('history-detail');area.replaceChildren();
 const meta=el('div','wf-archive-meta');
 meta.append(el('b','','实验 '+r.id),el('div','','时间 '+r.created+' · '+(plannerNames[r.planner.type]||r.planner.type)+(r.planner.model?' · '+r.planner.model:'')),el('div','','数据：'+r.source.id+' · '+r.source.label+'（公开标签）'),el('div','','任务：'+r.question),el('div','','原始数据 SHA-256：'+r.manifest.source.sha256),details('数据来源、运行版本与代码 / 文献校验值',r.manifest));if(r.manifest.saved_model){const a=r.manifest.saved_model;meta.append(el('div','','已训练模型：'+a.name+' / '+a.id+' · 独立测试组 '+a.group),details('训练模型校验信息与参数',a));}
 const reportButton=el("button","","生成科研报告");reportButton.onclick=()=>window.dispatchEvent(new CustomEvent("faultlab:report",{detail:r.id}));meta.append(reportButton);const caseButton=el("button","","续接为多轮任务");caseButton.onclick=()=>window.dispatchEvent(new CustomEvent("faultlab:case-adopt",{detail:r.id}));meta.append(caseButton);area.append(meta);
 for(const s of r.steps){
  const box=el('div','wf-archive-step'),h=el('h4','',s.evidence_id+' · '+tools[s.tool].name),badge=el('span','wf-state',labels[s.state]||s.state);badge.dataset.state=s.state;h.append(badge);box.append(h);
  if(s.started)box.append(el('p','',s.started+(s.finished?' → '+s.finished:'')+(s.seconds!=null?' · '+s.seconds+' s':'')));
  if(s.input)box.append(details('查看实际调用参数',s.input));
  if(s.state==='done'){
   const o=s.output;
   if(s.tool==='signal')box.append(el('div','answerText',signalText(o)));
   else if(s.tool==='model'){
    box.append(el('p','',o.title+'；'+o.split),el('p','',o.note));
    const t=el('div','tablebox');t.append(table(o.heads,o.rows));box.append(t);
    if(o.comparison)box.append(el('p','','公开标签对照（非模型输出）：'+o.comparison.label+'；'+o.comparison.text));
   }else{box.append(el('p','','查询 '+o.query+' · '+o.hits.length+' 条原文'));addRefs(box,o.hits)}
   box.append(details('结果校验值及结构化摘要',{result_sha256:s.result_sha256,summary_sha256:s.summary_sha256,output:o}));
  }else if(s.error)box.append(el('p','',s.error));
  area.append(box);
 }
 area.append(el('p','wf-help','校验值用于研究复现和核对记录，不等于防篡改签名。完整信号图可用记录参数在信号处理页重新计算。'));
}
async function viewArchive(id=get('history-select').value){
 if(!id){txt('history-status','请先选择实验记录。');return}
 try{const r=await wfCall('history/'+encodeURIComponent(id));archive=r;const sel=get('history-select');if(![...sel.options].some(o=>o.value===r.id))sel.prepend(new Option(r.source.id+' · '+r.created.slice(0,19)+' · '+r.question.slice(0,35),r.id));sel.value=r.id;renderArchive(r);get('history-export').disabled=false}
 catch(e){archive=null;get('history-export').disabled=true;txt('history-status','读取证据链失败：'+e.message)}
}
get('history-select').onchange=()=>{archive=null;get('history-export').disabled=true;get('history-detail').replaceChildren()};
get('refresh-history').onclick=()=>history();
get('history-view').onclick=()=>viewArchive();
get('history-export').onclick=()=>{
 if(!archive)return;
 const a=el('a');a.download='FaultLab-Agent-'+archive.id+'.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(archive,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
};
init();
})()

