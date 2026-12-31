;(()=>{
const $=id=>document.getElementById('wb-'+id),el=(tag,txt,cls)=>{const n=document.createElement(tag);if(txt!==undefined)n.textContent=String(txt);if(cls)n.className=cls;return n};
const name={signal:'信号处理',model:'模型诊断',refs:'RAG 文献检索'},state={completed:'已完成',partial:'部分完成',running:'执行中',interrupted:'中断',done:'新调用完成',reused:'历史证据复用',waiting:'等待执行',error:'失败',unavailable:'证据不可用',planned:'待执行',failed:'失败'};
let catalog=[],cases=[],projects=[],active=null,creating=false,loaded=false,busy=false,modelLoading=false,modelSeq=0,models=[],pendingNav=null,timer=null,autoTitle='';
const fmt=x=>typeof x==='number'?String(Number(x.toPrecision(6))):String(x??'—');
const short=x=>String(x||'').slice(0,8);
const form=x=>{const f=new FormData();for(const [k,v] of Object.entries(x))f.append(k,String(v));return f};
async function api(path,fields=null){const r=await fetch(path,{cache:'no-store',headers:{'X-Local':'1'},...(fields?{method:'POST',body:form(fields)}:{})});let x;try{x=await r.json()}catch{throw Error('服务响应不是有效 JSON（HTTP '+r.status+'）')}if(!r.ok)throw Error(typeof x.detail==='string'?x.detail:'请求未完成（HTTP '+r.status+'）');return x}
const say=(t='',bad=false)=>{$('status').textContent=t;$('status').className=bad?'wb-error':''};
const selectSource=()=>catalog.find(s=>s.id===$('source').value);
const chosenProject=()=>projects.find(p=>p.id===$('project').value);
const validEvidence=k=>active?.memory?.[k]?.evidence?.verification==='verified'?active.memory[k]:null;
const attached=(p,c=active)=>!!(p&&c&&p.items.some(i=>i.type==='case'&&i.id===c.id));
function runOptions(){
 const r=new Map();if(!active)return r;
 for(const t of active.turns)for(const s of t.steps)if(s.evidence?.verification==='verified'&&s.ref?.run_id){const id=s.ref.run_id;if(!r.has(id))r.set(id,{id,tools:new Set(),turns:new Set()});r.get(id).tools.add(name[s.tool]||s.tool);r.get(id).turns.add(t.number)}
 return r;
}
function stillMatching(){const d=active?.draft;return !!d&&active.source_current&&!active.running&&d.question===$('question').value.trim()&&d.mode===$('mode').value&&!!d.prefer_reuse===$('reuse').checked}
function button(label,fn,cls='wb-alt'){const b=el('button',label,cls);b.type='button';b.onclick=fn;return b}
function controls(){
 const p=chosenProject(),c=active,locked=busy||!!c?.running,ready=!!c&&!creating;
 $('refresh').disabled=busy||creating;$('case-select').disabled=busy||creating;$('new').disabled=locked||creating||!loaded;$('project').disabled=busy;
 $('link').disabled=busy||!ready||!p||attached(p);$('open-project').disabled=!p||busy;
 $('create').disabled=busy||modelLoading||!creating||!selectSource()||!$('channel').value||!$('title').value.trim()||$('model').value==='__choose';
 $('cancel-create').disabled=busy;for(const k of ['title','domain','source','channel'])$(k).disabled=busy;$('model').disabled=busy||modelLoading;
 for(const k of ['question','mode','reuse'])$(k).disabled=locked||!ready||!c?.source_current;
 for(const b of $('examples').querySelectorAll('button'))b.disabled=locked||!ready||!c?.source_current;
 $('plan').disabled=locked||!ready||!c?.source_current||!$('question').value.trim()||$('question').value.trim().length>220||c.turns.length>=50;
 $('execute').disabled=locked||!ready||!stillMatching();
 for(const k of ['open-data','open-signal','open-case','timeline'])$(k).disabled=!ready||busy;
 $('open-model').disabled=!ready||!c?.model||busy;
 $('report').disabled=!ready||!$('report-select').value||busy;
 $('ask').disabled=!ready||busy||!c?.source_current||!['signal','model','refs'].some(validEvidence);
}
function counts(){ $('counts').replaceChildren(...[['公开实测记录',catalog.length],['科研会话',cases.length],['科研项目',projects.length]].map(([k,v])=>{const d=el('div',undefined,'wb-metric');d.append(el('small',k),el('b',v));return d})) }
function projectOptions(prefer){const prev=prefer!==undefined?prefer:$('project').value;const p=$('project');p.replaceChildren(new Option('暂不关联',''),...projects.map(r=>new Option(r.title,r.id)));p.value=projects.some(r=>r.id===prev)?prev:'';projectNote()}
function projectNote(){const p=chosenProject(),linked=active?projects.filter(x=>attached(x)).map(x=>x.title):[];
 let s=p?(creating?'创建后将尝试关联到该项目；若关联失败，任务仍保存在本地。':!active?'请先选择或创建任务。':attached(p)?'当前任务已直接关联到该项目。':'当前任务尚未关联所选项目，可点击右侧按钮。'):'未选择关联项目；任务仍保存在科研会话档案。';
 if(linked.length&&!creating&&(!attached(p)||linked.length>1))s+=' 当前任务已归入：'+linked.join('、');$('project-note').textContent=s;controls()}
function caseOptions(){const s=$('case-select');s.replaceChildren(new Option(cases.length?'选择已有会话':'尚无会话',''),...cases.map(c=>new Option(c.title+' · '+c.source.id+' · '+c.turn_count+' 轮',c.id)));if(active)s.value=active.id}
function item(label,val,cls='wb-context-item'){const d=el('div',undefined,cls);d.append(el('small',label),el('b',val??'—'));return d}
function stage(i,title,desc,style){const d=el('div',undefined,'wb-stage');d.dataset.state=style;d.append(el('span',i,'wb-no'),el('h4',title),el('p',desc));return d}
function renderPipeline(){const r=runOptions();$('pipeline').replaceChildren(stage('1','公开数据',active.source_current?'数据指纹一致':'原始数据已变化',active.source_current?'ok':'warn'),...['signal','model','refs'].map((k,i)=>stage(String(i+2),name[k],validEvidence(k)?(active.source_current?'已有核验归档':'历史归档 · 数据变更'):'待取得核验结果',validEvidence(k)?(active.source_current?'ok':'warn'):'wait')),stage('5','科研报告',r.size?r.size+' 条原始实验可生成':'待取得工具证据',r.size?'ok':'wait'))}
function renderContext(){const c=active;$('task-name').textContent=c.title;$('source-state').textContent=c.running?'本轮执行中':c.source_current?'原始数据校验一致':'原始数据已变化 · 禁止继续';
 $('context-grid').replaceChildren(item('公开实测记录',c.source.id+' · '+c.source.label),item('信号通道',c.channel.label+' / '+(c.channel.unit||'原始单位')),item('固定模型',c.model?c.model.name+' · '+short(c.model.id):'原有独立留出基线'));
 $('turn-count').textContent=c.turns.length+' 轮已保存';renderPipeline()}
function renderPlan(){const b=$('plan-view'),d=active?.draft;b.hidden=!d;b.replaceChildren();if(d){b.append(el('h4','第 '+d.number+' 轮计划 · '+(stillMatching()?'待确认执行':'当前条件已变更，需重新规划')),el('p',d.question));
 for(const s of d.steps){const row=el('div',undefined,'wb-step'),v=el('div');v.append(el('b',name[s.tool]||s.tool),el('p',s.action==='reuse'?'从第 '+s.from_turn+' 轮归档复用 · '+short(s.ref?.run_id):'本轮实际调用本地工具'));row.append(v,el('span',s.action==='reuse'?'复用历史':'新调用','wb-pill'));b.append(row)}
 for(const n of d.notes||[])b.append(el('p',n));if(d.vmd)b.append(el('p','本轮轴承信号计划额外执行 VMD。'));
 if(!stillMatching())b.append(el('p','编辑问题、范围或复用选项后，必须重新生成计划。','wb-error'));
 }controls()}
function renderLatest(){const b=$('latest'),t=active.turns.at(-1);b.replaceChildren();if(!t){b.append(el('p','新任务尚无已执行的轮次。先生成计划。'));return}b.append(el('h4','第 '+t.number+' 轮 · '+(state[t.state]||t.state)),el('p',t.question));for(const s of t.steps){const row=el('div',undefined,'wb-step'),left=el('div');left.append(el('b',name[s.tool]||s.tool),el('p',s.ref?'原始实验 '+short(s.ref.run_id)+' / '+s.ref.evidence_id+(s.evidence?' · '+(s.evidence.verification==='verified'?'摘要已核验':'证据待核查'):''):s.error||'尚无归档证据'));row.append(left,el('span',state[s.state]||s.state,'wb-pill'));b.append(row)}}
function renderEvidence(){const b=$('evidence');b.replaceChildren();let n=0;for(const k of ['signal','model','refs']){const v=validEvidence(k),d=el('div',undefined,'wb-evidence-card'),h=el('div',undefined,'wb-head');h.append(el('h4',name[k]),el('span',v?'已核验归档':'待取得证据','wb-pill'));d.append(h);if(!v){d.append(el('p','当前没有通过校验的该工具结果。'));b.append(d);continue}n++;let o=v.evidence.output||{};
 d.append(el('small','第 '+v.turn+' 轮引用 · 原计算 '+short(v.ref.run_id)+' / '+v.ref.evidence_id));
 if(k==='signal'){d.append(el('p',(o.channel||'')+' · '+fmt(o.count)+' 点 · '+(o.timed?'真实时间戳':fmt(o.fs)+' Hz')+' · '+(o.unit||'')));let g=el('div',undefined,'wb-stats');for(const q of (o.stats||[]).slice(0,6))if(Array.isArray(q))g.append(item(q[0],fmt(q[1]),'wb-stat'));d.append(g);if(o.note)d.append(el('p',o.note));}
 if(k==='model'){d.append(el('p',o.title||'模型结果'),el('small',[o.method,o.split].filter(Boolean).join(' · ')));for(const row of (o.rows||[]).slice(0,12))d.append(el('p',Array.isArray(row)?row.map(fmt).join(' / '):fmt(row)));if(o.note)d.append(el('p',o.note))}
 if(k==='refs'){let hits=o.hits||[];d.append(el('p',hits.length+' 条归档文献片段'));for(const [i,x] of hits.slice(0,3).entries()){let a=el('div',undefined,'wb-hit'),dt=el('details');dt.append(el('summary','查看原文片段'),el('p',x.text||'无片段文本'));a.append(el('b','['+(i+1)+'] '+(x.title||x.name||'论文')+' · PDF 第 '+x.page+' 页'),dt);d.append(a)}if(hits.length>3)d.append(el('small','其余引用可在原始实验或多轮时间线中查看。'))}
 d.append(button('查看原始实验',()=>open('workflow','open-workflow',v.ref.run_id)));b.append(d)
 }$('evidence-count').textContent=n+' / 3 项归档'}
function renderReports(){const s=$('report-select'),prev=s.value,rs=runOptions();s.replaceChildren(...(rs.size?[...rs.values()].reverse().sort((a,b)=>b.tools.size-a.tools.size).map(x=>new Option(short(x.id)+' · '+[...x.tools].join(' / ')+' · 引用轮次 '+[...x.turns].join('、'),x.id)):[new Option('尚无可核验原始实验','')]));if(rs.has(prev))s.value=prev}
function renderExamples(){const d=$('examples');d.replaceChildren();const ex=active.source.kind==='bearing'?[['完整轴承诊断','综合分析轴承公开记录的振动信号、诊断模型和相关故障文献，给出复核依据。','all'],['包络谱复核','重新分析轴承时域、频谱和包络谱特征。','signal']]:[['完整柴油机诊断','综合分析柴油机公开试验的过程趋势、状态识别模型和文献证据，说明局限。','all'],['过程趋势复核','重新计算柴油机真实时间戳下的通道趋势与统计特征。','signal']];ex.push(['仅回顾证据','回顾已完成的历史证据。','review']);for(const [label,q,m] of ex)d.append(button(label,()=>{$('question').value=q;$('mode').value=m;$('reuse').checked=m!=='signal';renderPlan()}))}
function render(restore=false){
 $('main').hidden=!active||creating;$('empty').hidden=!!active||creating;$('create-form').hidden=!creating;caseOptions();projectNote();
 if(!active||creating){controls();return}
 renderContext();renderExamples();if(restore){if(active.draft){$('question').value=active.draft.question;$('mode').value=active.draft.mode;$('reuse').checked=active.draft.prefer_reuse}else{$('question').value='';$('mode').value='all';$('reuse').checked=true}}
 renderPlan();renderLatest();renderEvidence();renderReports();controls();poll()
}
function poll(){clearTimeout(timer);if(active?.running&&location.hash==='#workbench')timer=setTimeout(async()=>{if(busy||!active?.running||location.hash!=='#workbench')return;try{const id=active.id,x=await api('/case-lab/case/'+id);if(active?.id!==id||busy)return;active=x;render(false);if(!x.running){await updateCases();say('本轮状态已同步。')}}catch(e){say('状态同步失败，请刷新：'+e.message,true)}},2300)}
async function updateCases(){cases=(await api('/case-lab/history')).cases;caseOptions();counts()}
async function refresh(prefer=null){
 if(busy)return;busy=true;controls();say('正在同步本地科研数据和归档…');
 try{const [a,b,p]=await Promise.all([api('/signal/catalog'),api('/case-lab/history'),api('/research-center/projects')]);catalog=a.sources;cases=b.cases;projects=p.projects;loaded=true;creating=false;
 const id=prefer||active?.id||cases[0]?.id||'';const prev=active?.id;active=cases.some(c=>c.id===id)?await api('/case-lab/case/'+id):null;
 let target=chosenProject()?.id;if(!target&&active)target=projects.find(p=>attached(p))?.id;projectOptions(target||'');counts();render(prev!==active?.id||!!active?.draft);say(a.warning||'本地工作台已同步。',!!a.warning)
 }catch(e){say('读取工作台失败：'+e.message,true)}finally{busy=false;controls();if(loaded&&pendingNav)consumePending()}
}
async function selectCase(id){if(busy)return;if(!id){active=null;render();return}busy=true;controls();try{active=await api('/case-lab/case/'+encodeURIComponent(id));creating=false;let attachedProject=projects.find(p=>attached(p));if(attachedProject)projectOptions(attachedProject.id);render(true);say('已载入固定科研任务。')}catch(e){say('读取任务失败：'+e.message,true);caseOptions()}finally{busy=false;controls();if(pendingNav)consumePending()}}
function fillChannels(ch=''){const s=selectSource();$('channel').replaceChildren(...(s?.channels||[]).map(c=>new Option(c.label+' / '+(c.unit||'原始单位'),c.id)));if(s?.channels.some(c=>c.id===ch))$('channel').value=ch}
async function fillModels(preferred=''){let seq=++modelSeq;modelLoading=true;models=[];$('model').replaceChildren(new Option('正在读取兼容模型…','__choose'));$('model-note').textContent='只列出该记录未参与训练的兼容模型。';controls();try{const s=selectSource();if(!s)throw Error('请选择公开数据');const j=await api('/workflow/models?source='+encodeURIComponent(s.id));if(seq!==modelSeq)return;models=j.models;$('model').replaceChildren(new Option('原有基线模型（独立记录留出）',''),...models.map(m=>new Option(m.name+' · '+m.group+' · '+short(m.id),m.id)));
 if(preferred){if(models.some(m=>m.id===preferred))$('model').value=preferred;else{$('model').prepend(new Option('传入模型不适用，请重新选择','__choose'));$('model').value='__choose';$('model-note').textContent='传入的模型未通过兼容性筛选，禁止静默改用其它模型。';return}}
 modelNote()
 }catch(e){if(seq!==modelSeq)return;$('model').replaceChildren(new Option('模型目录读取失败，请刷新来源','__choose'),new Option('原有基线模型（由你显式选择）',''));$('model-note').textContent='无法读取已保存模型：'+e.message}finally{if(seq===modelSeq){modelLoading=false;controls()}}}
function modelNote(){const m=models.find(x=>x.id===$('model').value);$('model-note').textContent=m?'已保存模型 · 此记录属于独立测试组 · '+m.test_samples+' 个留出样本；实际创建时校验模型文件。':$('model').value==='__choose'?'请选择一个明确的可用模型。':'使用平台已有基线；不重新训练用户模型，不代表实际设备分类准确率。'}
function fillSources(preferred='',ch='',model=''){
 const list=catalog.filter(s=>s.kind===$('domain').value);$('source').replaceChildren(...list.map(s=>new Option(s.label+' · '+s.id,s.id)));if(list.some(x=>x.id===preferred))$('source').value=preferred;else if(list.some(x=>x.id==='cwru-106'))$('source').value='cwru-106';
 fillChannels(ch);const old=autoTitle;autoTitle=(selectSource()?.kind==='bearing'?'轴承诊断':'柴油机诊断')+' · '+(selectSource()?.id||'未选记录');if(!$('title').value.trim()||$('title').value===old)$('title').value=autoTitle;fillModels(model)
}
function startNew(pref={}){if(busy||active?.running){say('当前任务仍在执行，请稍候或刷新状态。',true);return}creating=true;$('title').value='';autoTitle='';const s=catalog.find(c=>c.id===pref.id);$('domain').value=s?.kind||'bearing';if(pref.project_id&&projects.some(p=>p.id===pref.project_id))projectOptions(pref.project_id);fillSources(s?.id||'',pref.channel||'',pref.model_id||'');render();if(pref.id&&!s)say('传入记录不属于工作台支持的公开数据，请重新选择。',true);else say(pref.id?'已加载传入的数据配置，请核对后创建任务。':'请核对数据、通道与模型配置；创建本身不运行工具。');$('title').focus({preventScroll:true})}
async function attachCase(p,c){let d=await api('/research-center/project/'+p.id),items=d.project.items;if(items.some(i=>i.type==='case'&&i.id===c.id))return d.project;return api('/research-center/project/'+p.id+'/members',{revision:d.project.revision,items_json:JSON.stringify([...items,{type:'case',id:c.id}])})}
function updateProject(p){projects=projects.map(x=>x.id===p.id?p:x);projectOptions(p.id);counts()}
function open(page,event,detail){if(event)window.dispatchEvent(new CustomEvent('faultlab:'+event,{detail}));location.hash=page}
async function consumePending(){if(!pendingNav||busy)return;const p=pendingNav;pendingNav=null;if(!loaded){pendingNav=p;return refresh(p.case_id)}if(p.case_id){await selectCase(p.case_id);if(p.project_id)projectOptions(p.project_id)}else startNew(p)}
$('case-select').onchange=()=>selectCase($('case-select').value);$('refresh').onclick=()=>refresh();$('project').onchange=projectNote;$('new').onclick=()=>startNew();
$('cancel-create').onclick=()=>{creating=false;modelSeq++;modelLoading=false;render(false);say('已取消新任务配置，旧档案保留。')};
$('domain').onchange=()=>fillSources();$('source').onchange=()=>{fillChannels();const prev=autoTitle;autoTitle=(selectSource()?.kind==='bearing'?'轴承诊断':'柴油机诊断')+' · '+(selectSource()?.id||'未选记录');if($('title').value===prev||!$('title').value.trim())$('title').value=autoTitle;fillModels()};$('model').onchange=()=>{modelNote();controls()};$('title').oninput=controls;$('channel').onchange=controls;
$('create-form').onsubmit=async e=>{e.preventDefault();if($('create').disabled)return;busy=true;controls();const target=chosenProject();let made=false;try{const c=await api('/case-lab/create',{title:$('title').value.trim(),source:$('source').value,channel:$('channel').value,model_id:$('model').value});active=c;made=true;creating=false;cases=[{...c,turn_count:c.turns.length},...cases.filter(x=>x.id!==c.id)];counts();render(true);
 if(target){try{updateProject(await attachCase(target,c));say('已创建任务并关联项目，尚未执行工具。')}catch(err){say('任务已成功保存，但项目关联失败：'+err.message+'。可点击“关联当前任务”重试。',true)}}else say('新任务已保存。请填写研究问题并生成计划。')
 }catch(e){say((made?'任务已保存，请刷新状态：':'创建失败：')+e.message,true)}finally{busy=false;controls();if(pendingNav)consumePending()}};
$('link').onclick=async()=>{const p=chosenProject(),c=active;if(!p||!c||busy||creating)return;busy=true;controls();try{updateProject(await attachCase(p,c));say('当前任务已关联到科研项目，不复制原始数据。')}catch(e){say('关联失败：'+e.message+'。请刷新后重试。',true)}finally{busy=false;controls()}};
$('open-project').onclick=()=>{let p=chosenProject();if(p)window.dispatchEvent(new CustomEvent('faultlab:open-project',{detail:p.id}))};
for(const k of ['question','mode','reuse'])$(k).addEventListener(k==='question'?'input':'change',renderPlan);
$('plan').onclick=async()=>{if($('plan').disabled)return;busy=true;controls();say('正在使用本地规则生成受控计划…');try{active=await api('/case-lab/plan',{case_id:active.id,question:$('question').value.trim(),mode:$('mode').value,reuse:$('reuse').checked});render(false);say('本轮计划已保存；请核对工具列表后确认执行。')}catch(e){say('规划失败：'+e.message,true)}finally{busy=false;controls();if(pendingNav)consumePending()}};
$('execute').onclick=async()=>{if($('execute').disabled||!stillMatching())return;busy=true;controls();const id=active.id,plan=active.draft.id;say('正在执行本轮本地工具，结果由后端逐项归档…');try{active=await api('/case-lab/execute',{case_id:id,plan_id:plan});render(true);await updateCases();const t=active.turns.at(-1);say('本轮结束：'+(state[t.state]||t.state)+' · 新调用 '+t.steps.filter(s=>s.state==='done').length+' 项 · 复用 '+t.steps.filter(s=>s.state==='reused').length+' 项。',t.state!=='completed')}catch(e){try{active=await api('/case-lab/case/'+id);render(true)}catch{}say('请求未正常返回：'+e.message+'。请查看实际轮次状态，不自动重跑。',true)}finally{busy=false;controls();poll();if(pendingNav)consumePending()}};
$('open-data').onclick=()=>{if(active)open('datasets','open-data',{id:active.source.id,channel:active.channel.id})};
$('open-signal').onclick=()=>{if(active)open('signalview','signal-source',{id:active.source.id,channel:active.channel.id})};
$('open-model').onclick=()=>{if(active?.model)open('training','open-training',active.model.id)};
$('open-case').onclick=$('timeline').onclick=()=>{if(active)open('casework','open-case',active.id)};
$('report-select').onchange=controls;$('report').onclick=()=>{if($('report-select').value)window.dispatchEvent(new CustomEvent('faultlab:report',{detail:$('report-select').value}))};
$('ask').onclick=()=>{if($('ask').disabled)return;if(typeof pending!=='undefined'&&pending){say('请先等待正在运行的问答。');return}const sig=validEvidence('signal')?.evidence.output,m=validEvidence('model')?.evidence.output,refs=validEvidence('refs')?.evidence.output;const lines=['请复核公开记录的证据、局限和下一步实验建议，不要把数据标签当作预测。','数据编号：'+active.source.id+'；信号通道：'+active.channel.label,'任务：'+(active.turns.at(-1)?.question||'').slice(0,80),sig?'信号：'+(sig.stats||[]).slice(0,4).map(x=>x.join(' ')).join('；')+(sig.timed?'；真实时间戳':'；'+fmt(sig.fs)+' Hz'):'无已核验信号',m?'模型：'+String(m.title||'').slice(0,65)+'；'+String(m.split||'').slice(0,45):'无已核验模型',refs?'原始检索已保存 '+(refs.hits||[]).length+' 条片段；本次重新检索。':'无已核验文献'];newChat();document.getElementById('scope').value=active.source.kind==='bearing'?'轴承':'柴油机';const input=document.getElementById('prompt');input.value=lines.join('\n').slice(0,490);input.dispatchEvent(new Event('input'))};
const tabs=[...document.querySelectorAll('#workbench [data-wb-view]')];
let view='agent';
function selectView(next,focus=false){
 if(!tabs.some(t=>t.dataset.wbView===next))return;
 view=next;
 for(const t of tabs){const yes=t.dataset.wbView===next;t.setAttribute('aria-selected',String(yes));t.tabIndex=yes?0:-1;document.getElementById(t.getAttribute('aria-controls')).hidden=!yes;if(yes&&focus)t.focus()}
 if(location.hash==='#workbench'){
  if(next==='manual'&&!creating){if(pendingNav){if(loaded)consumePending();else refresh()}else if(!loaded)refresh()}
  if(next==='eval'&&!loaded&&!creating)refresh();
  window.dispatchEvent(new CustomEvent('faultlab:workbench-view',{detail:next}));
 }
}
for(const [i,t] of tabs.entries()){
 t.onclick=()=>selectView(t.dataset.wbView);
 t.onkeydown=e=>{const ix=e.key==='ArrowRight'?(i+1)%tabs.length:e.key==='ArrowLeft'?(i+tabs.length-1)%tabs.length:e.key==='Home'?0:e.key==='End'?tabs.length-1:-1;if(ix>=0){e.preventDefault();selectView(tabs[ix].dataset.wbView,true)}};
}
function openManual(detail){
 pendingNav=detail;selectView('manual');
 if(location.hash!=='#workbench')location.hash='workbench';
}
window.addEventListener('faultlab:workbench-primary',()=>selectView('agent'));
window.addEventListener('faultlab:workbench-source',e=>openManual(e.detail));
window.addEventListener('faultlab:workbench-case',e=>openManual(typeof e.detail==='string'?{case_id:e.detail}:e.detail));
window.addEventListener('hashchange',()=>{if(location.hash==='#workbench'){if(pendingNav){selectView('manual');}else {selectView(view);if(view==='manual'&&loaded&&!creating)refresh()}}else clearTimeout(timer)});
controls();
})();
