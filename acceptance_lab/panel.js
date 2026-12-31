;(()=>{
const data=ACCEPTANCE_SNAPSHOT;
const $=id=>document.getElementById('acc-'+id), el=(tag,t,cls)=>{const n=document.createElement(tag);if(t!==undefined)n.textContent=t;if(cls)n.className=cls;return n};
const cards=new Map(), rate=x=>x===null||x===undefined?'无对应样本':(x*100).toFixed(2)+'%';
const action=(t,fn)=>{const b=el('button',t,'wb-alt');b.type='button';b.disabled=true;b.onclick=fn;return b};
const dispatch=(name,detail)=>window.dispatchEvent(new CustomEvent('faultlab:'+name,{detail}));
const info=(k,v)=>{const n=el('div');n.append(el('span',k),el('strong',String(v)));return n};
function paint(){
 $('cards').replaceChildren();
 for(const v of data.samples){
   const card=el('div',undefined,'acc-sample'),head=el('div',undefined,'acc-heading'),status=el('span','待复核','acc-state');
   head.append(el('h4',v.name+' · '+v.source),status);card.append(head,el('p',v.label+'（数据集标签）','acc-label'),el('p',v.model_name+' · '+v.channel+' / '+v.unit,'acc-label'));
   const figure=el('div',undefined,'acc-figure'),r=v.result;
   if(v.kind==='bearing')figure.append(el('b',r.correct+' / '+r.total),el('span','留出记录正确窗口 · '+rate(r.fraction)));
   else figure.append(el('b',rate(r.recall)),el('span','异常点召回率'));
   card.append(figure,el('p',v.model_title,'acc-label'));
   const details=el('div',undefined,'acc-details');
   details.append(info('信号片段',v.samples+' 点 · '+(v.timed?'原始时间戳':v.fs+' Hz')),info('模型评估',v.kind==='bearing'?'记录内窗口分类':'正常误报率 '+rate(r.fpr)),info('文献原文',v.ref_count+' 条'),info('已验收报告',v.report.figures+' 张图 · PNG/SVG/CSV'));
   card.append(details);
   const buttons=el('div',undefined,'wb-actions'),task=action('打开完整会话',()=>dispatch('workbench-case',{case_id:v.case_id,project_id:data.project_id})),report=action('查看科研报告',()=>dispatch('report',v.run_id));
   buttons.append(task,report);card.append(buttons);$('cards').append(card);cards.set(v.case_id,{status,task,report});
 }
 $('snapshot').textContent='验收时间：'+data.verified_at.replace('T',' ')+' · 已检查报告重算及 ZIP 校验、跨设备隔离、历史复用。';
}
async function get(path){const res=await fetch(path,{headers:{'X-Local':'1'},cache:'no-store'});if(!res.ok)throw Error('HTTP '+res.status);return res.json()}
let token=0,busy=false;
async function check(){
 if(busy)return;busy=true;const run=++token;$('refresh').disabled=true;$('project').disabled=true;$('status').textContent='正在检查原始会话、实验以及项目引用…';
 for(const x of cards.values()){x.status.textContent='复核中';x.status.dataset.state='';x.task.disabled=x.report.disabled=true}
 let ok=0,projectOk=false;
 await Promise.all([...data.samples.map(async v=>{
   const x=cards.get(v.case_id);
   try{
     const c=await get('/case-lab/case/'+encodeURIComponent(v.case_id));
     if(run!==token)return;
     const t=c.turns.find(z=>z.run_id===v.run_id);
     const verified=!!(c.source_current&&c.source.id===v.source&&c.model?.id===v.model_id&&t?.state==='completed'&&t.steps.length===3&&t.steps.every(s=>s.ref?.run_id===v.run_id&&s.evidence?.verification==='verified'));
     x.task.disabled=false;x.report.disabled=!verified;
     x.status.textContent=verified?'3 项原始证据一致':'档案需复查';x.status.dataset.state=verified?'ok':'warn';if(verified)ok++;
   }catch{if(run===token){x.status.textContent='原记录不可读取';x.status.dataset.state='warn'}}
 }), (async()=>{
   try{const d=await get('/research-center/project/'+encodeURIComponent(data.project_id));if(run!==token)return;projectOk=!d.broken.length&&data.samples.every(v=>d.nodes.some(n=>n.ref.type==='case'&&n.ref.id===v.case_id)&&d.nodes.some(n=>n.ref.type==='workflow'&&n.ref.id===v.run_id));$('project').disabled=false}catch{}
 })()]);
 if(run!==token)return;$('status').textContent=ok+' / '+data.samples.length+' 套示例原始证据一致 · '+(projectOk?'科研项目引用完整':'科研项目待复核')+'。';$('refresh').disabled=false;busy=false;
}
paint();$('refresh').onclick=check;$('project').onclick=()=>dispatch('open-project',data.project_id);
window.addEventListener('faultlab:workbench-view',e=>{if(e.detail==='eval'&&location.hash==='#workbench')check()});
window.addEventListener('hashchange',()=>{if(location.hash==='#workbench'&&!document.getElementById('wb-view-eval').hidden)check()});
})();
