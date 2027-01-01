;(()=>{
const $a=id=>document.getElementById('ad-'+id),labels={signal:'信号分析',model:'模型诊断',refs:'文献检索',signal_check:'异段信号复查',refs_retry:'改写检索词'},
states={ready:'等待下一动作',running:'正在执行',complete:'证据采集完成',needs_review:'需要人工复核',interrupted:'执行中断'}, stepState={done:'已取得证据',error:'失败',running:'执行中',interrupted:'中断'};
let catalog=[],models=[],current=null,busy=false,pause=false,ready=false,remoteReady=false,modelSeq=0,loading=false;
function e(tag,t,cls){const n=document.createElement(tag);if(t!=null)n.textContent=String(t);if(cls)n.className=cls;return n}
function say(t,err=false){$a('message').textContent=t;$a('message').classList.toggle('ad-error',err)}
async function api(path,fields){let init={headers:{'X-Local':'1'}};if(fields){const fd=new FormData();for(const [k,v] of Object.entries(fields))fd.append(k,String(v));init.method='POST';init.body=fd}const r=await fetch(path,init);const j=await r.json();if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:'HTTP '+r.status);return j}
const src=()=>catalog.find(x=>x.id===$a('source').value);
/* dialog */
/* insights */
let preview=false;
function networkStatus(message,warn){
 const n=$a('network');n.textContent=(preview?'预览服务 · ':'本机服务 · ')+message+(preview&&warn?' 请在 Windows 项目目录双击 Start.cmd，再刷新本页。':'');
 n.classList.toggle('ad-error',warn);
}
$a('probe').onclick=async()=>{
 const button=$a('probe');button.disabled=true;
 networkStatus('正在验证模型列表…',false);
 try{
  const result=await api('/connection',{});
  networkStatus(result.message,!result.ok);
 }catch{networkStatus('本机接口未响应，请重新打开工作台。',true)}
 finally{button.disabled=false}
};
function outcome(a){
 const box=$a('outcome');box.hidden=!a.remote_enabled;box.replaceChildren();
 if(box.hidden)return;
 const n=a.decisions.filter(d=>['deepseek','deepseek-tools'].includes(d.source)).length;
 const fail=a.decisions.find(d=>d.remote_note);
 const stopped=!!a.remote_stop;
 box.dataset.state=fail||stopped?'needs_review':'complete';
 const label=fail?(n?'部分决策成功，后续转本地':'DeepSeek 决策失败，已转本地'):stopped?'已选择本地继续':n?'DeepSeek 已参与决策':a.status==='running'?'决策中':'尚无远程决策';
 box.append(e('h4',label),e('p','请求尝试 '+a.remote_attempts+' 次 · 有效决策 '+n+' 次 · 本地工具完成 '+[...current.steps,...a.extras].filter(s=>s.state==='done').length+' 次'));
 if(fail)box.append(e('p',fail.remote_note.includes('URLError')?'历史记录显示网络连接异常。请使用「检查 DeepSeek 连接」验证当前服务。':fail.remote_note));
}

function controls(){chatControls();const goal=$a('goal').value,s=src(),lock=busy;
 const mode=$a('mode');mode.disabled=lock||!remoteReady||goal!=='diagnosis';
 if(!remoteReady||goal!=='diagnosis'){mode.value='local';$a('consent').checked=false}
 const online=mode.value!=='local';
 $a('start').disabled=lock||!ready||loading||!s||!$a('channel').value||!$a('question').value.trim()||(online&&!$a('consent').checked);
 for(const k of ['question','goal','source','channel','bearing','diesel'])$a(k).disabled=lock;
 $a('model').disabled=lock||loading||goal!=='diagnosis';$a('vmd').disabled=lock||s?.kind!=='bearing'||goal==='literature';if(s?.kind!=='bearing'||goal==='literature')$a('vmd').checked=false;
 $a('consent').disabled=lock;$a('consent-box').hidden=!online;
 memoryControls();
 const a=current?.adaptive, canCall=a?.remote_enabled&&!a.remote_stop&&a.remote_attempts<(a.remote_limit||1)&&a.status==='ready';
 $a('local-resume').hidden=!canCall||busy;
 $a('resume').textContent=canCall?'继续执行（可能调用 API）':'继续执行';
 $a('pause').hidden=!busy;$a('pause').disabled=!busy||pause;$a('resume').hidden=current?.adaptive.status!=='ready';$a('resume').disabled=busy||current?.adaptive.status!=='ready';
 $a('recover').hidden=!a?.forecast?.recoverable;$a('recover').disabled=busy;
 $a('report').hidden=!current?.steps.some(s=>s.state==='done');$a('report').disabled=busy||!current?.steps.some(s=>s.state==='done');$a('export').hidden=!current;$a('export').disabled=busy||!current;
 for(const k of ['history','load','refresh'])$a(k).disabled=busy;
}
async function refreshModels(){const i=++modelSeq,s=src();loading=true;models=[];$a('model').replaceChildren(new Option('原有基线 · 排除所选记录组',''));controls();try{if(s){const j=await api('/workflow/models?source='+encodeURIComponent(s.id));if(i!==modelSeq)return;models=j.models;$a('model').replaceChildren(new Option('原有基线 · 排除所选记录组',''),...models.map(m=>new Option(m.name+' · '+m.group,m.id)));$a('model').value=''}}catch(err){if(i===modelSeq)say('兼容模型读取失败，可使用原有基线。'+err.message,true)}finally{if(i===modelSeq){loading=false;controls()}}}
async function pick(id,preferred=''){const s=catalog.find(x=>x.id===id);if(!s)return;$a('source').value=s.id;$a('channel').replaceChildren(...s.channels.map(c=>new Option(c.label+' / '+c.unit,c.id)));if(preferred&&s.channels.some(c=>c.id===preferred))$a('channel').value=preferred;await Promise.all([refreshModels(),refreshMemory()])}
async function history(){try{const j=await api('/adaptive/history');$a('history').replaceChildren(new Option(j.runs.length?'请选择历史任务':'暂无自主任务',''),...j.runs.map(r=>new Option(r.created.slice(5,16).replace('T',' ')+' · '+r.source.id+' · '+(states[r.status]||r.status)+' · '+r.question.slice(0,30),r.id)));if(current&&j.runs.some(x=>x.id===current.id))$a('history').value=current.id}catch(err){say('历史记录读取失败：'+err.message,true)}}
async function init(){if(ready||loading)return;loading=true;try{const [cat,cap]=await Promise.all([api('/signal/catalog'),api('/adaptive/capabilities')]);if(cap.version!=='2.0')throw Error('当前后台仍为旧版，请等待任务完成后双击 scripts/windows/Restart.cmd，再刷新此页面。');catalog=cat.sources;remoteReady=cap.deepseek_ready;
 preview=cap.preview===true;
 networkStatus(preview?'当前预览环境可能无法访问外网。':remoteReady?'已读取密钥，尚未验证。检查只读取模型列表。':'请先检查密钥配置。',preview||!remoteReady);for(const op of $a('mode').options)if(op.value!=='local')op.disabled=!remoteReady;
 $a('source').replaceChildren(...catalog.map(x=>new Option(x.label,x.id)));$a('question').value='分析轴承振动信号及模型结果，核对文献证据，说明诊断依据与局限。';
 if(!catalog.length)throw Error('请先准备公开数据集');ready=true;await pick(catalog.find(x=>x.id==='cwru-106')?.id||catalog[0].id);await history();say('已就绪。默认采用本地规则闭环，无 API 请求。');$a('config-note').textContent=remoteReady?'综合诊断可授权 DeepSeek 选择工具。仅有一个选项时自动本地执行，接口失败后停止远程请求。':'DeepSeek 暂不可用；本地证据驱动执行不受影响。';
 }catch(err){say('自主 Agent 加载失败：'+err.message,true)}finally{loading=false;controls()}}
function observation(o){if(!o)return [];const arr=[];if(o.signal_ok)arr.push('信号：'+o.signal_count+' / '+o.signal_total+' 点 · '+(o.timed?'非等间隔趋势':'等间隔频域')+(o.signal_rms!=null?' · RMS '+Number(o.signal_rms).toPrecision(5):''));if(o.model_ok){if(o.model_votes?.length)arr.push('模型窗口多数：'+o.model_votes.map(v=>v.label+' '+(v.share*100).toFixed(1)+'%（'+v.count+'窗）').join(' / ')+'；非置信度');if(o.anomaly_share!=null)arr.push('异常预测比例 '+(o.anomaly_share*100).toFixed(1)+'%（非准确率）');if(o.model_mixed)arr.push('存在混合状态或多数不一致，需要复核')}if(o.refs_ok)arr.push('文献：'+o.ref_count+' 个去重页码 · '+o.ref_documents+' 篇');if(o.segment_check_ok)arr.push('异段复查：起点 '+o.check_start+'，'+o.check_count+' 点'+(o.rms_ratio!=null?' · RMS 比值 '+o.rms_ratio:''));if(o.vmd_converged===false)arr.push('VMD 未收敛');return arr}
function render(){if(!current){controls();return}openChat();const a=current.adaptive;outcome(a); $a('run-title').textContent=states[a.status]||a.status;$a('run-id').textContent=current.source.id+' · '+current.id.slice(0,8);$a('count').textContent=a.decisions.length+' / '+a.max_actions;$a('bar').style.width=(a.decisions.length/a.max_actions*100)+'%';$a('agent-state').textContent=a.remote_enabled?((a.tool_mode?'多轮工具调用':'单次建议')+' · API '+a.remote_attempts+'/'+(a.remote_limit||1)+(a.remote_stop?' · 转本地':'')):'本地自主策略';
 const f=$a('forecast');f.replaceChildren();f.hidden=!a.forecast?.options?.length&&!a.recovery&&!a.memory;
 if(a.memory){f.append(e('h4','参考任务 '+a.memory.id.slice(0,8)),e('p','历史顺序 · '+a.memory.order.map(k=>labels[k]).join(' → ')+'。本次独立计算。'));
 const rms=a.final?.observations?.signal_rms;if(rms!=null&&a.memory.signal_rms!=null)f.append(e('p','同记录 RMS · 历史 '+Number(a.memory.signal_rms).toPrecision(5)+' / 本次 '+Number(rms).toPrecision(5)));}
 if(a.recovery)f.append(e('p','已本地恢复 · 保留证据 '+(a.recovery.preserved.join('、')||'无')+' · 中断动作 '+(a.recovery.interrupted.join('、')||'无')));
 if(a.forecast?.options?.length){f.append(e('h4','下一步候选动作 · 剩余预算 '+a.forecast.remaining+' 次'));for(const item of a.forecast.options)f.append(e('p',(labels[item.action]||item.action)+'：'+item.reason));}
 const b=$a('timeline');b.replaceChildren();for(const d of a.decisions){const s=[...current.steps,...a.extras].find(x=>x.evidence_id===d.evidence_id),box=e('div',null,'ad-step');box.dataset.state=s?.state||'running';const h=e('div',null,'ad-step-head');h.append(e('b',d.number+' · '+labels[d.action]+'  '+d.evidence_id),e('small',(stepState[s?.state]||s?.state||'等待')+' · '+(s?.seconds!=null?s.seconds.toFixed(2)+' s':'')+' · '+(d.source==='deepseek-tools'?'DeepSeek 工具调用':d.source==='deepseek'?'DeepSeek 决策':'本地策略')));box.append(h,e('p',d.reason));
 if(d.candidates?.length)box.append(e('small','可选工具 · '+d.candidates.map(k=>labels[k]||k).join(' / ')+(d.request_number?' ｜ API 第 '+d.request_number+' 次':'')));
 if(d.call_id)box.append(e('p','调用编号 '+d.call_id,'ad-muted'));
 if(d.remote_note)box.append(e('small',d.remote_note));if(s?.error)box.append(e('p',s.error,'ad-error'));
 const observed=observation(d.review);if(observed.length){const det=e('details');det.open=d.number===a.decisions.length;det.append(e('summary','实际观察与复核反馈'));for(const line of observed)det.append(e('p',line));box.append(det)}
 if(s?.state==='done'&&s.output){const o=s.output;if(s.tool==='model')box.append(e('p',o.title));if(s.tool==='refs'){const route=o.retrieval?.route;if(route)box.append(e('p','自动检索 · '+route.label+' ｜ '+route.reason));box.append(e('small','本次命中 '+(o.hits||[]).length+' 个片段'))}box.append(e('small','证据 SHA-256 '+String(s.summary_sha256||'').slice(0,16)+'…'))}b.append(box)}
 if(!a.decisions.length)b.append(e('div','任务已创建，等待首次实际工具调用。','ad-empty'));
 const final=$a('final');final.hidden=!a.final;final.replaceChildren();if(a.final){final.dataset.state=a.final.status;final.append(e('h4',a.final.message));if(a.final.issues?.length){const ul=e('ul');for(const x of a.final.issues)ul.append(e('li',x));final.append(ul)}for(const l of a.final.limitations||[])final.append(e('p',l,'ad-muted'))}controls()}
async function loop(localOnly=false){if(busy||!current||current.adaptive.status!=='ready')return;busy=true;pause=false;controls();try{for(let i=0;i<6&&current.adaptive.status==='ready'&&!pause;i++){say('智能体正在根据证据选择并执行下一项工具…');current=await api('/adaptive/advance',{run_id:current.id,local_only:localOnly,expected_step:current.adaptive.decisions.length});render()}say(pause?'已在安全动作边界暂停，可继续执行。':current.adaptive.remote_stop||(current.adaptive.final?.message||'执行状态已同步。'),!!current.adaptive.remote_stop)}catch(err){say('请求未完成：'+err.message+'。请查看历史记录，避免重复调用。',true);try{current=await api('/adaptive/run/'+current.id);render()}catch{}}finally{busy=false;controls();await history();refreshMemory();refreshEvaluation()}}
$a('start').onclick=async()=>{if($a('start').disabled)return;busy=true;let created=false;controls();try{current=await api('/adaptive/start',{...memoryFields(),question:$a('question').value.trim(),source:$a('source').value,channel:$a('channel').value,goal:$a('goal').value,model_id:$a('goal').value==='diagnosis'?$a('model').value:'',vmd:$a('vmd').checked,remote_enabled:$a('mode').value!=='local',tool_mode:$a('mode').value==='tools',consent:$a('consent').checked?($a('mode').value==='tools'?'tools-v1':'1'):''});created=true;$a('consent').checked=false;$a('mode').value='local';render();say('已建立独立实验记录。')}catch(err){say('创建失败：'+err.message,true)}finally{busy=false;controls()}if(created&&current?.adaptive.status==='ready')await loop()};
$a('recover').onclick=async()=>{if(busy||!current)return;busy=true;controls();let ok=false;try{current=await api('/adaptive/recover',{run_id:current.id});render();say('证据校验通过，恢复为仅本地执行。');ok=true}catch(err){say('无法恢复：'+err.message,true)}finally{busy=false;controls()}if(ok)await loop(true)};
$a('resume').onclick=()=>loop();$a('local-resume').onclick=()=>loop(true);$a('pause').onclick=()=>{pause=true;controls();say('等待本步结束后暂停。')};$a('refresh').onclick=()=>{history();refreshMemory();refreshEvaluation()};
$a('load').onclick=async()=>{if(!$a('history').value)return;busy=true;controls();try{shownId='';current=await api('/adaptive/run/'+encodeURIComponent($a('history').value));render();say('已读取归档。')}catch(err){say(err.message,true)}finally{busy=false;controls()}};
$a('report').onclick=()=>{if(current)window.dispatchEvent(new CustomEvent('faultlab:report',{detail:current.id}))};
$a('export').onclick=()=>{if(!current)return;const url=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='FaultLab-adaptive-'+current.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
$a('bearing').onclick=async()=>{$a('goal').value='diagnosis';$a('question').value='分析轴承振动信号及模型结果，核对文献证据，说明诊断依据与局限。';await pick(catalog.find(x=>x.id==='cwru-106')?.id||catalog.find(x=>x.kind==='bearing')?.id)};
$a('diesel').onclick=async()=>{$a('goal').value='diagnosis';$a('question').value='对柴油机台架记录进行异常识别，检查传感器趋势、异常时段及文献证据，说明误报和局限。';const s=catalog.find(x=>x.id==='marine-4')||catalog.find(x=>x.kind==='diesel');if(s)await pick(s.id,s.channels.find(c=>c.label.includes('Compressor Filter Loss'))?.id)};
$a('source').onchange=()=>pick($a('source').value);
$a('mode').onchange=()=>{$a('memory').value='';$a('consent').checked=false;controls()};
for(const k of ['goal','question','consent','channel','model','vmd'])$a(k).addEventListener(k==='question'?'input':'change',controls);
for(const key of ['goal','channel'])$a(key).addEventListener('change',refreshMemory);
window.addEventListener('hashchange',()=>{if(location.hash==='#workbench')init()});if(location.hash==='#workbench'||!location.hash)init();
})();