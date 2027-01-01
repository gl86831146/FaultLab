/* GraphRAG is opt-in; all graph metadata is rendered as text, never HTML. */
function kgStrategy(prefix){return ['auto','graph','graph-local','graph-global','semantic'].includes($(prefix+'-retrieval').value)?$(prefix+'-retrieval').value:$(prefix+'-fusion').checked?'fusion':$(prefix+'-retrieval').value}
function kgSetMode(prefix,mode){$(prefix+'-retrieval').value=mode;$(prefix+'-fusion').checked=mode==='fusion'}
for(const prefix of ['chat','kb'])$(prefix+'-retrieval').addEventListener('change',()=>kgSetMode(prefix,$(prefix+'-retrieval').value));
function kgPath(path,proofLabel=null){
 const card=el('div','kg-path'),chain=el('div','kg-chain');
 chain.append(el('span','kg-node',path[0].from));
 for(const step of path){
  const arrow=step.direction==='undirected'?'↔':step.direction==='reverse'?'←':'→';
  chain.append(el('span','kg-edge',step.relation+' '+arrow),el('span','kg-node',step.to));
 }
 const details=el('details','kg-proof');details.append(el('summary','',proofLabel||path.length+' 跳 · 查看各关系的原文证据'));
 for(const e of path){
  const source=e.evidence;
  details.append(el('strong','',e.subject+' · '+e.relation+' · '+e.object));
  if(e.subject_type&&e.object_type)details.append(el('small','',e.subject_type+' → '+e.object_type+' · '+(e.extraction==='co_mention'?'同句共现，不表示因果':'规则候选，需复核')));
  if(e.support)details.append(el('small','',e.support.pages+' 个去重页码 · '+e.support.documents+' 篇文献含此类边证据（当前范围）'));
  if(e.matched?.predicate)details.append(el('small','','匹配词组：'+e.matched.subject_alias+' / '+e.matched.predicate+' / '+e.matched.object_alias));
  details.append(el('small','',source.title+' · PDF 第 '+source.page+' 页'),el('p','',source.text));
 }
 card.append(chain,details);return card;
}
function kgHit(h){
 const wrap=el('div','kg-hit');
 if(h.auto_route){
  wrap.append(el('small','kg-muted','自动检索 · '+h.auto_route.label+' ｜ '+h.auto_route.reason));
  if(!h.graph_mode)return wrap;
 }
 if(h.graph_origin==='community'&&h.graph_community){
  const c=h.graph_community;
  wrap.append(el('small','kg-badge','全局搜索 · 社区证据'),el('p','kg-muted',c.title));
  if(c.matched_entities?.length)wrap.append(el('small','kg-muted','匹配主题词：'+c.matched_entities.join('、')));
  if(c.evidence)wrap.append(kgPath([c.evidence],'查看社区内部关系的原文证据'));
  return wrap;
 }
 if(h.graph_origin!=='graph'||!h.graph_path?.length){
  wrap.append(el('small','kg-muted','GraphRAG · 原融合保留证据'));return wrap
 }
 wrap.append(el('small','kg-badge',(h.graph_mode==='local'?'局部搜索':'图谱扩展')+' · '+h.graph_path.length+' 跳'),kgPath(h.graph_path));
 return wrap;
}
function kgResponseNote(hits){
 const route=hits[0]?.auto_route;
 if(route)return '自动检索 · '+route.label+' ｜ '+route.reason;
 const mode=hits.find(h=>h.graph_mode)?.graph_mode;
 const paths=hits.filter(h=>h.graph_origin==='graph').length;
 const themes=hits.filter(h=>h.graph_origin==='community');
 const expansion=hits.find(h=>h.graph_query_expansion)?.graph_query_expansion;
 const suffix=expansion?.length?' · 已补充领域同义词':'';
 if(mode==='global')return 'GraphRAG 全局 · '+(themes.length?themes.length+' 条社区证据 / '+new Set(themes.map(h=>h.graph_community.id)).size+' 个主题':'无足够相关的社区证据，保留原融合')+suffix;
 if(mode==='local')return 'GraphRAG 局部 · '+(paths?paths+' 条关系扩展证据':'无足够相关的关系证据，保留原融合')+suffix;
 return 'GraphRAG · 图谱选取证据 '+paths+' 条（打开参考片段查看检索路径）';
}
let kgSerial=0;
async function kgApi(url){
 const resp=await fetch(url,{headers:{'X-Local':'1'},cache:'no-store'});
 if(!resp.ok){if(resp.status===404)throw Error('图谱服务尚未加载。请保存工作后双击 scripts/windows/Restart.cmd。');const d=await resp.json();throw Error(typeof d.detail==='string'?d.detail:'请求失败')}
 return resp.json();
}
async function kgExplore(reset=false){
 const task=++kgSerial,kind=$('kg-kind').value,term=reset?(kind==='柴油机'?'柴油机':'轴承'):$('kg-term').value||'轴承';
 $('kg-status').textContent='正在从本地文献建立或读取证据图谱…';$('kg-refresh').disabled=true;
 try{
  const data=await kgApi('/graphrag/graph?'+new URLSearchParams({term,kind}));
  if(task!==kgSerial)return;
  $('kg-term').replaceChildren(...data.entities.map(n=>new Option(n.id+' · '+(n.type||'领域术语')+' ('+(n.pages==null?n.mentions+' 片段':n.pages+' 页')+')',n.id)));
  if(data.entities.some(n=>n.id===term))$('kg-term').value=term;
  else if(data.entities.length){$('kg-term').value=data.entities[0].id;return kgExplore()}
  $('kg-metrics').replaceChildren();
  for(const [label,value] of [['领域实体',data.entities.length],['关系边（含共现）',data.edge_count],['显式候选关系',data.explicit_count]]){
   const box=el('div','kg-stat');box.append(el('small','',label),el('strong','',String(value)));$('kg-metrics').append(box);
  }
  $('kg-paths').replaceChildren();
  for(const depth of [1,2]){
   const paths=data.paths.filter(p=>p.length===depth);
   if(!paths.length)continue;
   const group=el('details','kg-group');group.open=depth===1;group.append(el('summary','',depth===1?'直接关系 · '+paths.length+' 条':'两跳证据路径 · '+paths.length+' 条'));
   paths.forEach(p=>group.append(kgPath(p)));$('kg-paths').append(group);
  }
  $('kg-status').textContent=data.paths.length?'已生成 '+data.paths.length+' 条可复核路径 · '+Object.keys(data.entity_types||{}).length+' 类实体。':'当前实体没有可展示的关系。';
 }catch(e){if(task===kgSerial){$('kg-status').textContent=e.message;$('kg-paths').replaceChildren();$('kg-metrics').replaceChildren()}}
 finally{if(task===kgSerial)$('kg-refresh').disabled=false}
}
let kgCommunitySerial=0,kgCommunityScope=null;
async function kgCommunities(force=false){
 const panel=$('kg-community-panel'),kind=$('kg-kind').value,status=$('kg-community-status'),list=$('kg-community-list');
 if(force)kgCommunityScope=null;
 if(!panel.open){if(force){++kgCommunitySerial;status.textContent='';list.replaceChildren()}return}
 if(kgCommunityScope===kind)return;
 const request=++kgCommunitySerial;kgCommunityScope=kind;
 status.textContent='正在发现研究主题并整理原文证据…';list.replaceChildren();
 try{
  const data=await kgApi('/graphrag/communities?'+new URLSearchParams({kind}));
  if(request!==kgCommunitySerial||kind!==$('kg-kind').value)return;
  status.textContent=data.community_count?data.community_count+' 个主题 · '+data.assigned_count+'/'+data.node_count+' 个实体已归组'+(data.ungrouped.length?' · '+data.ungrouped.length+' 个未形成社区':''):(data.node_count?'当前范围内的关联不足以形成主题社区。':'当前范围暂无图谱实体。');
  for(const theme of data.communities){
   const item=el('details','kg-topic');
   const title=el('summary','',theme.title);
   title.append(el('small','kg-topic-count',theme.entity_count+' 个实体 · '+theme.documents+' 篇文献 · '+theme.pages+' 页'));
   item.append(title,el('p','',theme.summary));
   item.append(el('p','kg-muted','成员：'+theme.members.map(member=>member.id).join('、')));
   for(const hit of theme.evidence){
    const src=hit.source, proof=el('details','kg-proof');
    proof.append(el('summary','',src.title+' · PDF 第 '+src.page+' 页'));
    proof.append(el('small','',hit.relations.map(r=>r.subject+' '+(r.candidate?'候选·'+r.relation:'同句共现')+' '+r.object).join('；')));
    proof.append(el('p','',src.text));item.append(proof);
   }
   list.append(item);
  }
  if(data.ungrouped.length)list.append(el('p','kg-muted','未形成社区：'+data.ungrouped.join('、')));
 }catch(e){if(request===kgCommunitySerial){status.textContent=e.message;kgCommunityScope=null}}
}
$('kg-community-panel').addEventListener('toggle',()=>{if($('kg-community-panel').open)kgCommunities(true)});
$('kg-refresh').onclick=()=>{kgExplore();kgCommunities(true)};
$('kg-kind').onchange=()=>{kgExplore(true);kgCommunities(true)};
$('kg-term').onchange=()=>kgExplore();
document.querySelector('.kg-legacy').addEventListener('toggle',e=>{if(e.target.open)graph()});
$('kg-search').onclick=()=>{
 const q=$('kg-query').value.trim()||$('kg-term').value;
 if(!q)return;
 $('q').value=q;$('filter').value=$('kg-kind').value;kgSetMode('kb',$('kg-search-mode').value);location.hash='kb';$('ask').click();
};
$('kg-chat').onclick=()=>{
 const q=$('kg-query').value.trim()||$('kg-term').value;
 if(!q)return;
 newChat();$('prompt').value=q;$('scope').value=$('kg-kind').value;kgSetMode('chat',$('kg-search-mode').value);
};
$('kg-query').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)$('kg-search').click()};
$('kg-eval-run').onclick=async()=>{
 const b=$('kg-eval-run'),target=$('kg-eval-result');b.disabled=true;target.textContent='正在运行原有 23 道问题，不调用 DeepSeek…';
 try{
  const x=await kgApi('/graphrag/evaluate'),table=el('table','kg-eval-table');
  const head=el('tr');for(const t of ['问题组','方案','Hit@5','MRR@5','页召回@5','无匹配','两跳证据数','社区证据数'])head.append(el('th','',t));table.append(head);
  const pct=v=>v==null?'—':(v*100).toFixed(1)+'%';
  for(const [split,name] of [['test','留出测试'],['dev','开发集'],['negative','库外对照']]){
   for(const [mode,title] of [['fusion','原融合'],['graph','原图谱（使用中）'],['enhanced','增强图谱（试验）'],['local','局部搜索'],['global','全局搜索'],['auto','Agent 自动选择']]){
    const m=x.summary[split][mode];if(!m)continue;const row=el('tr');
    for(const v of [name+' · '+x.summary[split].n,title,pct(m.hit5),m.mrr5==null?'—':m.mrr5.toFixed(3),pct(m.recall5),m.no_hits,m.two_hop_hits,m.community_hits??'—'])row.append(el('td','',String(v)));
    table.append(row);
   }
  }
  const scroll=el('div','kg-table-scroll');scroll.append(table);target.replaceChildren(scroll,el('p','kg-muted',x.limitations));
 }catch(e){target.textContent='评估失败：'+e.message}finally{b.disabled=false}
};
