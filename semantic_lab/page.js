/* Optional local E5/FAISS/cross-encoder mode. No model setup from the browser. */
function semHit(h){
 const div=el('small','sem-hit','语义余弦 '+Number(h.semantic_cosine).toFixed(3)+' · 重排序 logit '+Number(h.reranker_logit).toFixed(3)+'（非概率）')
 return div;
}
let semTimer=null;
function semAvailable(ready){
 for(const prefix of ['chat','kb']){
  const select=$(prefix+'-retrieval'),opt=select.querySelector('option[value="semantic"]');
  opt.disabled=!ready;opt.textContent=ready?'语义融合 · E5 + Reranker':'语义融合 · 待准备';
  // Do not silently change a selected strategy when its index becomes stale.
 }
}
function semTable(data){
 const host=$('sem-result');host.replaceChildren();
 if(!data)return;
 host.append(el('p','','最近一次评估：'+data.created));
 const table=el('table'),head=el('tr');
 ['数据组','方法','Hit@5','MRR@5','Recall@5','库外无命中','均耗时'].forEach(t=>head.append(el('th','',t)));
 table.append(head);
 for(const group of ['dev','test','negative'])for(const key of ['fusion','semantic']){
  const x=data.summary[group][key],tr=el('tr'),pct=v=>Number.isFinite(v)?(v*100).toFixed(1)+'%':'—';
  [group==='dev'?'开发集':group==='test'?'留出测试':'库外对照',key==='fusion'?'多路融合':'语义融合',pct(x.hit5),
   Number.isFinite(x.mrr5)?x.mrr5.toFixed(3):'—',pct(x.recall5),x.no_hit_count===undefined?'—':x.no_hit_count+' / '+x.n,x.latency_seconds+' s'].forEach(t=>tr.append(el('td','',String(t))));
  table.append(tr)
 }
 host.append(table,el('small','',data.limitations))
}
async function semRefresh(){
 clearTimeout(semTimer);
 try{
  const res=await fetch('/semantic/status',{headers:{'X-Local':'1'},cache:'no-store'})
  if(!res.ok)throw Error(res.status===404?'请重启 FaultLab 后启用语义检索。':'语义检索状态暂不可用。');
  const d=await res.json(),j=d.job,busy=j.state==='running';
  put('sem-status',d.message+(d.ready?' · '+d.chunks+' 文本块 · '+d.dimension+' 维 · '+d.index_backend:''));
  semAvailable(d.ready&&!d.building);
  $('sem-build').disabled=!d.installed||busy||d.building;
  $('sem-eval').disabled=!d.ready||busy||d.building;
  put('sem-progress',busy?(j.kind==='build'?'正在建立索引：':'正在评估：')+j.completed+' / '+(j.total||'…'):j.message||'');
  semTable(d.evaluation);
  if(busy||d.building)semTimer=setTimeout(semRefresh,2500);
 }catch(e){semAvailable(false);put('sem-status',e.message);$('sem-build').disabled=$('sem-eval').disabled=true}
}
async function semStart(kind){
 const b=kind==='build'?$('sem-build'):$('sem-eval');
 b.disabled=true;put('sem-progress','正在提交本地任务…');
 try{
  const res=await fetch('/semantic/'+kind,{method:'POST',headers:{'X-Local':'1'}});
  const x=await res.json();if(!res.ok)throw Error(typeof x.detail==='string'?x.detail:'无法启动任务');
  await semRefresh()
 }catch(e){put('sem-progress',e.message);b.disabled=false}
}
$('sem-refresh').onclick=semRefresh;
$('sem-build').onclick=()=>semStart('build');
$('sem-eval').onclick=()=>semStart('evaluate');
$('sem-panel').addEventListener('toggle',()=>{if($('sem-panel').open)semRefresh()});
semRefresh();
