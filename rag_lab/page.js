;(()=>{
const $=id=>document.getElementById('rag-'+id), el=(t,txt,cls)=>{const e=document.createElement(t);if(txt!=null)e.textContent=txt;if(cls)e.className=cls;return e};
let active=null, status=null, busy=false, ready=false, selected=null;
async function api(path, data){const r=await fetch('/rag-eval/'+path,{headers:{'X-Local':'1'},...(data===undefined?{}:{method:'POST',body:data})});let j=await r.json();if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:'请求失败');return j}
function msg(s){$('message').textContent=s}
const pct=x=>(x*100).toFixed(1)+'%';
function controls(){
 $('run').disabled=busy;$('history').disabled=busy;
 $('export').disabled=busy||!active;
 $('apply').disabled=busy||!active||!active.eligible||!status||active.library_sha256!==status.library_sha256||status.active===status.hybrid;
 $('rollback').disabled=busy||!status||status.active===status.legacy;
}
function renderStatus(s){status=s;$('active').textContent=s.active===s.hybrid?'混合检索 · 已启用':'原方案 · TF-IDF + LSA';$('corpus').textContent=s.files+' 篇文献 · '+s.chunks+' 个文本块 · 语料指纹 '+s.library_sha256.slice(0,12);controls()}
function chartMetric(label,a,b,fmt){const card=el('div',null,'rag-metric');card.append(el('h4',label));const vals=el('div',null,'rag-values');vals.append(el('span',fmt(a)),el('span','→'),el('strong',fmt(b)));card.append(vals);
 for(const [v,cls] of [[a,'old'],[b,'new']]){const bar=el('div',null,'rag-bar'),fill=el('i',null,cls);fill.style.width=(100*v)+'%';bar.append(fill);card.append(bar)}return card}
function render(){
 $('fusion').replaceChildren();$('metrics').replaceChildren();$('other').replaceChildren();$('cases').replaceChildren();$('detail').replaceChildren();
 if(!active){$('metrics').append(el('p','请先运行本地评估。'));controls();return}
 const test=active.metrics.test,a=test.legacy,b=test.hybrid;
 const panel=$('fusion'),f=test.fusion;
 if(f){
 const table=el('table',null,'rag-table'),wrap=el('div',null,'rag-table-wrap');
 const header=el('tr');for(const t of ['策略','首位命中','前五命中','MRR@5','标注页召回','库外返回'])header.append(el('th',t));table.append(header);
 for(const [k,label] of [['legacy','原方案'],['hybrid','混合'],['fusion','V1.3 融合']]){
 const row=el('tr'),m=test[k],n=active.metrics.negative[k];if(k==='fusion')row.className='selected';
 for(const v of [label,Math.round(m.hit1*m.n)+'/'+m.n,m.hit5_count+'/'+m.n,m.mrr5.toFixed(3),pct(m.known_page_recall5),n.any_hit_count+'/'+n.n])row.append(el('td',v));table.append(row)}
 wrap.append(table);panel.append(wrap,el('p','V1.3 将 BM25、TF-IDF 和 LSA 的排名融合，再按术语覆盖与同页证据重排。库外返回越少越好。可在文献检索或智能问答单独勾选，不改变 Agent 默认策略。'),el('h4','原方案与混合方案 · 默认策略评估'));
 }else panel.append(el('p','此历史记录未包含 V1.3。运行本地评估可生成三组结果。'));
 $('metrics').append(chartMetric('Hit@5 · 已标注页命中率',a.hit5,b.hit5,pct),chartMetric('MRR@5 · 首个命中排名',a.mrr5,b.mrr5,x=>x.toFixed(3)),chartMetric('已标注页召回率@5',a.known_page_recall5,b.known_page_recall5,pct));
 const dev=active.metrics.dev,neg=active.metrics.negative,one=el('div'),two=el('div');
 one.append(el('strong','开发集：'+dev.legacy.hit5_count+'/8 → '+dev.hybrid.hit5_count+'/8'),el('p','留出测试：'+a.hit5_count+'/12 → '+b.hit5_count+'/12。'+(active.eligible?'达到本次候选切换条件。':'未达到本次候选切换条件。')));
 two.append(el('strong','库外问题返回片段：'+neg.legacy.any_hit_count+'/3 → '+neg.hybrid.any_hit_count+'/3'),el('p','理想目标是避免无依据的回答；当前仍需人工核对。'));
 $('other').append(one,two); renderRows();controls()
}
function rank(r,neg){return neg?r.returned+' 条':r.first_rank==null?'未命中':'第 '+r.first_rank+' 位'}
function renderRows(){
 const list=active?active.cases.filter(c=>c.split===$('split').value):[];$('cases').replaceChildren();
 selected=list.find(c=>c.id===selected)?.id||list[0]?.id||null;
 for(const c of list){const tr=el('tr');if(c.id===selected)tr.className='selected';const td=el('td'),btn=el('button',c.id+' · '+c.query,'rag-question');btn.type='button';btn.onclick=()=>{selected=c.id;renderRows()};td.append(btn);tr.append(td);
 const a=c.results.legacy,b=c.results.hybrid,neg=c.split==='negative';
 for(const r of [a,b])tr.append(el('td',rank(r,neg),neg?'rag-grey':r.first_rank?'rag-good':'rag-miss'));
 const f=c.results.fusion;tr.append(el('td',f?rank(f,neg):'—',!f||neg?'rag-grey':f.first_rank?'rag-good':'rag-miss'));
 let delta=!f?'—':neg?'人工检查':f.rr>b.rr?'改善':f.rr<b.rr?'下降':f.rr===0?'均未命中':'持平';
 tr.append(el('td',delta,delta==='改善'?'rag-good':delta==='下降'||delta==='均未命中'?'rag-miss':'rag-grey'));$('cases').append(tr)}
 renderDetail(list.find(c=>c.id===selected))
}
function column(title,hits,marked){const box=el('div',null,'rag-column');box.append(el('h4',title+' · '+hits.length+' 条'));if(!hits.length)box.append(el('p','无检索片段。'));
 hits.forEach((h,i)=>{const details=el('details',null,'rag-hit'+(h.known_relevant?' matched':'')),su=el('summary',(i+1)+'. '+h.title+' · PDF 第 '+h.page+' 页');
 if(marked)su.append(el('span',h.known_relevant?'命中已标注参考页':'未标注（尚未判断是否相关）','rag-match-label'));
 details.append(su);if(h.ranks&&Object.keys(h.ranks).length)details.append(el('p','召回排名 '+Object.entries(h.ranks).map(([k,v])=>k.toUpperCase()+' #'+v).join(' / ')+' · 重排分 '+h.rank_score+'（非概率）'));details.append(el('p',h.text||''));box.append(details)});return box}
function renderDetail(c){$('detail').replaceChildren();if(!c)return;const head=el('div',null,'rag-detail-head');head.append(el('h4',c.query),el('p',c.reason),el('p',c.gold.length?'参考页：'+c.gold.map(g=>g.title+' p.'+g.page).join('；'):'库外对照：未建立相关页标签。'));const cols=el('div',null,'rag-columns');cols.append(column('原方案',c.results.legacy.hits,c.gold.length>0),column('混合方案',c.results.hybrid.hits,c.gold.length>0));if(c.results.fusion)cols.append(column('V1.3 融合',c.results.fusion.hits,c.gold.length>0));$('detail').append(head,cols)}
async function history(prefer){const j=await api('history');$('history').replaceChildren();if(!j.runs.length){$('history').append(new Option('暂无评估记录',''));active=null;render();return}for(const r of j.runs)$('history').append(new Option(r.created.replace('T',' ').slice(0,19)+' · '+r.metrics.test.hybrid.hit5_count+'/12',r.id));$('history').value=j.runs.some(x=>x.id===prefer)?prefer:j.runs[0].id;active=await api('run/'+$('history').value);render()}
async function refresh(){if(busy)return;busy=true;controls();try{renderStatus(await api('status'));await history(active?.id);ready=true}catch(e){msg('载入失败：'+e.message)}finally{busy=false;controls()}}
$('run').onclick=async()=>{if(busy)return;busy=true;controls();msg('正在比较 23 道问题的检索结果…');try{const x=await api('run',new FormData());await history(x.id);renderStatus(await api('status'));msg('评估已完成并保存。'+(x.eligible?'候选方案可启用。':'候选方案未通过切换条件。'))}catch(e){msg('评估失败：'+e.message)}finally{busy=false;controls()}};
async function switchMethod(method){busy=true;controls();try{const fd=new FormData();fd.set('method',method);fd.set('run_id',active?.id||'');renderStatus(await api('activate',fd));msg(method==='hybrid'?'问答与新建科研 Agent 已使用混合检索。':'已切回原方案。')}catch(e){msg('切换失败：'+e.message)}finally{busy=false;controls()}}
$('apply').onclick=()=>switchMethod('hybrid');$('rollback').onclick=()=>switchMethod('legacy');
$('history').onchange=async()=>{try{active=await api('run/'+$('history').value);render()}catch(e){msg(e.message)}};
$('split').onchange=()=>{selected=null;renderRows()};
$('export').onclick=()=>{if(!active)return;const u=URL.createObjectURL(new Blob([JSON.stringify(active,null,2)],{type:'application/json'})),a=el('a');a.href=u;a.download='FaultLab-RAG-'+active.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),10000)};
$('compare-form').onsubmit=async e=>{e.preventDefault();const q=$('query').value.trim();if(!q)return;$('compare').replaceChildren(el('p','本地检索中…'));try{const x=await api('compare?'+new URLSearchParams({q,kind:$('kind').value}));$('compare').replaceChildren(column('原方案',x.legacy,false),column('混合方案',x.hybrid,false),column('V1.3 融合',x.fusion,false))}catch(err){$('compare').replaceChildren(el('p','检索失败：'+err.message))}};
window.addEventListener('faultlab:open-rag',async e=>{if(busy)return;busy=true;controls();try{renderStatus(await api('status'));await history(e.detail);ready=true}catch(err){msg(err.message)}finally{busy=false;controls()}});
window.addEventListener('hashchange',()=>{if(location.hash==='#rageval')refresh()});if(location.hash==='#rageval')refresh();else controls();
})();

