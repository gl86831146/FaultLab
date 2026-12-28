;(()=>{
 const $=id=>document.getElementById('tr-'+id),el=(tag,cls,txt)=>{const d=document.createElement(tag);if(cls)d.className=cls;if(txt!=null)d.textContent=txt;return d};
 let options=null,runs=[],active=null,busy=false,ready=false,pending=null,detailSeq=0;
 const pct=v=>v==null?'—':(v*100).toFixed(2)+'%',fmt=v=>v==null?'—':typeof v==='number'?Number(v.toPrecision(5)).toLocaleString('en-US'):String(v);
 const kindName=k=>k==='bearing'?'CWRU · 轴承':'柴油机 · 异常检测';
 const modelName=a=>a==='rf'?'随机森林':'线性 SVM';
 function status(t){$('status').textContent=t}
 async function api(path,body=null,blob=false){
  const r=await fetch('/training-lab/'+path,{headers:{'X-Local':'1'},cache:'no-store',...(body?{method:'POST',body}:{})});
  if(!r.ok){let message='HTTP '+r.status;try{const j=await r.json();message=typeof j.detail==='string'?j.detail:message}catch{}throw Error(message)}
  return blob?r.blob():r.json();
 }
 function controls(){
  const bearing=$('kind').value==='bearing',rf=$('algorithm').value==='rf';
  $('window-box').hidden=!bearing;$('trees-box').hidden=!rf;$('c-box').hidden=rf;
  $('model-note').textContent=rf?'使用统计特征训练多棵决策树；不需要 GPU。':'训练线性分类超平面；数值标准化仅使用训练集统计量。';
  $('hold-label').textContent=bearing?'独立测试负载（完整 4 条记录）':'独立测试试验（完整 1 条记录）';
  $('run').disabled=busy||!options||!$('hold').value;
  $('batch').disabled=$('run').disabled;
  $('scope').disabled=busy;
  if(options)showPlan();
 }
 function holds(preferred){
  if(!options)return;
  const bearing=$('kind').value==='bearing';
  const a=bearing?Array.from(new Set(options.bearing.map(x=>x.hold))).sort((a,b)=>a-b).map(h=>new Option(h+' HP · 整组留出',String(h))):options.diesel.map(r=>new Option(r.label,r.id));
  $('hold').replaceChildren(...a);if(preferred!=null&&a.some(o=>o.value===String(preferred)))$('hold').value=String(preferred);
  partition();controls();
 }
 function partition(){
  if(!options)return;
  const bearing=$('kind').value==='bearing',src=bearing?options.bearing:options.diesel,hold=$('hold').value;
  const test=src.filter(r=>bearing?String(r.hold)===hold:r.id===hold),train=src.filter(r=>!test.includes(r));
  $('train-n').textContent=train.length;$('test-n').textContent=test.length;
  $('partition').replaceChildren(el('p','tr-help','训练：'+train.map(r=>r.label).join('；')),el('p','tr-help','测试：'+test.map(r=>r.label).join('；')));
 }
 function setBusy(v){
  busy=v;for(const id of ['kind','algorithm','hold','window','trees','c','seed','refresh','recheck','export','agent-use','workbench-use','agent-source'])$(id).disabled=v;
  for(const b of $('history').querySelectorAll('button'))b.disabled=v;
  controls();if(active&&!active.converged){$('agent-use').disabled=true;$('workbench-use').disabled=true;}
 }
 function table(head,rows,cell=null){
  const t=el('table','tr-table'),thead=el('thead'),tr=el('tr');
  for(const h of head)tr.append(el('th','',h));thead.append(tr);const tbody=el('tbody');
  rows.forEach((row,i)=>{const tr=el('tr');row.forEach((v,j)=>{const td=el('td','',fmt(v));if(cell)cell(td,v,i,j);tr.append(td)});tbody.append(tr)});
  t.append(thead,tbody);return t;
 }
 function configText(c){return kindName(c.kind)+' · '+modelName(c.algorithm)+' · '+(c.kind==='bearing'?c.hold+' HP 留出 / 窗长 '+c.window:c.hold+' 整条试验留出')+' · '+(c.algorithm==='rf'?c.trees+' 棵树':'C='+c.c)+' · 种子 '+c.seed}
 function render(r){
  active=r;$('empty').hidden=true;$('result').hidden=false;$('result-info').textContent=configText(r.config);
  $('result-tag').textContent=r.converged?'已训练并保存':'收敛警告';
  const m=r.metrics;
  $('accuracy').textContent=pct(m.accuracy);$('f1').textContent=pct(m.macro_f1);$('balanced').textContent=pct(m.balanced_accuracy);$('time').textContent=fmt(r.timing.training_s)+' s';
  $('limit').textContent=r.limitation+(r.converged?'':' 当前 SVM 未达到收敛条件，暂不应使用。');
  const sum=Math.max(1,...m.matrix.flat());
  $('matrix').replaceChildren(table(['真实 / 预测',...r.labels],m.matrix.map((row,i)=>[r.labels[i],...row]),(td,v,i,j)=>{
   if(!j)return;td.className='tr-matrix-cell';td.style.background=j-1===i?'rgba(8,126,119,'+(v/sum*.70+.08)+')':'rgba(196,123,46,'+(v/sum*.68+.035)+')';if(v/sum>.60)td.style.color='#fff';
  }));
  $('classes').replaceChildren(table(['类别','精确率','召回率','F1','样本'],m.per_class.map(v=>[r.labels[v.class],pct(v.precision),pct(v.recall),pct(v.f1),v.support])));
  $('class-note').textContent='宏平均按 '+m.classes_present+' 个有真实测试样本的类别计算；无分母指标为—。'+(r.config.kind==='diesel'?' 异常召回率 '+pct(m.per_class[1].recall)+'，正常误报率 '+pct(m.per_class[0].support?m.matrix[0][1]/m.per_class[0].support:null)+'。':'');
  $('records').replaceChildren(table(['记录','测试样本','准确率','宏 F1'],r.per_record.map(v=>[v.name,v.support,pct(v.accuracy),pct(v.macro_f1)])));
  $('method').textContent=r.method+' '+r.algorithm_name+'。';$('detail-split').replaceChildren(table(['划分','记录','原始点数','使用样本','各类样本'],r.split.map(v=>[v.role==='test'?'测试':'训练',v.name,v.raw_count,v.samples,v.class_counts.join(' / ')])));
  $('features').textContent='输入 '+r.feature_names.length+' 项特征：'+r.feature_names.join('、')+'。';
  $('model-name').textContent='model.joblib · '+fmt(r.model_bytes/1024)+' KB';
  $('hash').textContent='SHA-256：'+r.model_sha256;
  $('versions').textContent='ID '+r.id+' · '+r.created.replace('T',' ').slice(0,19)+' · sklearn '+r.versions.sklearn+(r.purpose?' · '+r.purpose:'');
  $('agent-source').replaceChildren(...r.split.filter(x=>x.role==='test').map(x=>new Option(x.name,x.id)));$('agent-use').disabled=!r.converged||busy;$('workbench-use').disabled=!r.converged||busy;
  $('model-state').textContent=r.converged?'候选模型':'未收敛';$('artifact-status').textContent='模型与独立测试预测已保存在本机；未替换现有 Agent 模型。';
  renderHistory();
 }
 function renderHistory(){
  $('history').replaceChildren(...runs.map(r=>{
   const b=el('button',active?.id===r.id?'active':'');b.disabled=busy;
   b.append(el('b','',kindName(r.config.kind)+' · '+modelName(r.config.algorithm)),
     el('small','',r.created.replace('T',' ').slice(0,19)+' · '+(r.config.kind==='bearing'?r.config.hold+' HP 留出':r.config.hold)+' · F1 '+pct(r.metrics.macro_f1)+(r.converged?'':' · 收敛警告')));
   b.onclick=()=>view(r.id);return b;
  }));
  if(!runs.length)$('history').append(el('p','tr-help','暂无已保存训练记录。运行一次真实实验后自动保存。'));
 }
 async function view(id){
  if(busy)return;const seq=++detailSeq;try{const r=await api('run/'+encodeURIComponent(id));if(seq===detailSeq)render(r)}catch(e){status('读取训练记录失败：'+e.message)}
 }
 async function refresh(selectLatest=false){
  try{const j=await api('history');runs=j.runs;renderHistory();if(selectLatest&&runs.length&&!active)await view(runs[0].id)}catch(e){status('读取模型档案失败：'+e.message)}
 }
 async function init(){
  if(ready)return;try{options=await api('options');ready=true;holds();if(pending){applySource(pending);pending=null}status('已准备公开数据。选择参数后开始训练。');await refresh(true)}catch(e){status('训练后端未连接：'+e.message)}
 }
 function applySource(p){
  if(busy){status('当前实验尚未结束。');return}
  if(!options){pending=p;return}
  $('kind').value=p.kind;
  const r=(p.kind==='bearing'?options.bearing:options.diesel).find(v=>v.id===p.id);
  holds(r?(p.kind==='bearing'?r.hold:r.id):null);status('已选数据中心对应的独立测试组；不会自动开始训练。');
 }
 window.addEventListener('faultlab:training-source',e=>applySource(e.detail));
 $('kind').onchange=()=>{holds();status('已切换数据集。')};$('algorithm').onchange=controls;$('hold').onchange=()=>{partition();controls()};
 $('run').onclick=async()=>{
  if(busy)return;detailSeq++;setBusy(true);status('正在读取并校验公开数据、拟合模型和独立测试；完成后自动保存模型…');
  const body=new FormData();for(const id of ['kind','algorithm','hold','window','trees','c','seed'])body.append(id,$(id).value);
  try{const r=await api('train',body);render(r);await refresh();status('训练与独立测试完成，模型已保存。');}
  catch(e){status('训练失败：'+e.message)}
  finally{setBusy(false)}
 };
 let stopBatch=false,comparison=[];
 function batchPlan(){
  const kind=$('kind').value;
  const groups=[{kind,hold:$('hold').value}];
  if($('scope').value==='both')groups.push(kind==='bearing'?{kind:'diesel',hold:'marine-4'}:{kind:'bearing',hold:'1'});
  return groups.flatMap(g=>['rf','svm'].map(algorithm=>({...g,algorithm,window:$('window').value,trees:$('trees').value,c:$('c').value,seed:$('seed').value})));
 }
 function showPlan(){
  const plan=batchPlan(),p=plan[0];
  $('plan').textContent=plan.filter(x=>x.algorithm==='rf').map(x=>kindName(x.kind)+' · '+(x.kind==='bearing'?x.hold+' HP / 窗长 '+x.window:x.hold)).join('，')+'。随机森林 '+p.trees+' 棵树，SVM C='+p.c+'，种子 '+p.seed+'。不同数据集分别解读。';
 }
 for(const id of ['window','trees','c','seed','scope'])$(id).addEventListener('change',showPlan);
 $('stop').onclick=()=>{stopBatch=true;$('stop').disabled=true};
 $('batch').onclick=async()=>{
  if(busy||!options)return;
  const plan=batchPlan();stopBatch=false;comparison=[];detailSeq++;
  setBusy(true);$('stop').disabled=false;$('download').disabled=true;$('comparisons').replaceChildren();
  try{
   for(const p of plan){
    if(stopBatch)break;
    $('progress').textContent='正在训练 '+(comparison.length+1)+' / '+plan.length+' · '+kindName(p.kind)+' · '+modelName(p.algorithm);
    const fd=new FormData();for(const [k,v] of Object.entries(p))fd.append(k,v);
    const r=await api('train',fd);render(r);
    const {id,config,metrics,timing,converged,split,source_manifest,versions,code_sha256,limitation,labels}=r;
    comparison.push({id,config,metrics,timing,converged,split,source_manifest,versions,code_sha256,limitation,labels});
    $('comparisons').replaceChildren(table(['数据集','留出组','模型','测试样本','准确率','宏 F1','训练秒数','状态'],comparison.map(x=>[kindName(x.config.kind),x.config.hold,modelName(x.config.algorithm),x.metrics.support,pct(x.metrics.accuracy),pct(x.metrics.macro_f1),x.timing.training_s,x.converged?'已收敛':'未收敛，需复核'])));
   }
   $('progress').textContent=(comparison.length===plan.length?'已完成':'已停止')+' · 已保存 '+comparison.length+' / '+plan.length+' 条训练记录。宏 F1 只计算测试集实际包含的类别。';
  }catch(err){$('progress').textContent='对比中止，已保存 '+comparison.length+' 条。'+err.message}
  finally{await refresh();$('stop').disabled=true;$('download').disabled=!comparison.length;setBusy(false)}
 };
 $('download').onclick=()=>{
  if(!comparison.length)return;
  const a=el('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(comparison,null,2)],{type:'application/json'}));
  a.download='FaultLab-comparison.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
 };
 $('refresh').onclick=()=>refresh();
 $('agent-use').onclick=()=>{if(!active||!active.converged||busy)return;const id=$('agent-source').value;if(!active.split.some(x=>x.role==='test'&&x.id===id))return;location.hash='#workflow';window.dispatchEvent(new CustomEvent('faultlab:workflow-source',{detail:{id,model_id:active.id}}))};
 $('workbench-use').onclick=()=>{if(!active||!active.converged||busy)return;const id=$('agent-source').value;if(!active.split.some(x=>x.role==='test'&&x.id===id))return;window.dispatchEvent(new CustomEvent('faultlab:workbench-source',{detail:{id,model_id:active.id}}))};
 $('recheck').onclick=async()=>{
  if(!active||busy)return;setBusy(true);$('artifact-status').textContent='正在校验模型文件并重新执行相同测试集…';
  try{const j=await api('run/'+encodeURIComponent(active.id)+'/recheck',new FormData());$('artifact-status').textContent=(j.verified?'校验一致。':'校验失败。')+j.message}
  catch(e){$('artifact-status').textContent='复核失败：'+e.message}
  finally{setBusy(false)}
 };
 $('export').onclick=async()=>{
  if(!active||busy)return;setBusy(true);$('artifact-status').textContent='正在检查归档并打包…';
  try{const b=await api('run/'+encodeURIComponent(active.id)+'/export',null,true);const u=URL.createObjectURL(b),a=el('a');a.href=u;a.download='FaultLab-training-'+active.id+'.zip';a.click();setTimeout(()=>URL.revokeObjectURL(u),10000);$('artifact-status').textContent='已导出模型、训练配置、留出集预测与数据哈希。仅加载你信任的模型文件。'}
  catch(e){$('artifact-status').textContent='导出失败：'+e.message}
  finally{setBusy(false)}
 };
 let centerOpening=false;window.addEventListener('faultlab:open-training',async e=>{if(busy)return;centerOpening=true;try{if(!ready)await init();await view(e.detail)}finally{centerOpening=false}});
window.addEventListener('hashchange',()=>{if(location.hash==='#training'&&!centerOpening){if(!ready)init();else if(!busy)refresh()}});
 if(location.hash==='#training')init();else controls();
})();


