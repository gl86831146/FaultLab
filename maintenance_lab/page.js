;(()=>{
const $=x=>document.getElementById('mt-'+x), n=(t,v,cls)=>{const e=document.createElement(t);if(v!==undefined)e.textContent=String(v);if(cls)e.className=cls;return e};
let busy=false,online=false,backups=[],lastAudit=null,verified=new Set(),selected=null;
const fmt=b=>b>=1024*1024?(b/1024/1024).toFixed(1)+' MB':(b/1024).toFixed(1)+' KB';
const date=x=>x.replace('T',' ');
const say=(s,bad=false)=>{$('status').textContent=s;$('status').className=bad?'mt-bad':''};
function metric(k,v){const x=n('div',undefined,'mt-metric');x.append(n('span',k),n('b',v));return x}
function controls(){for(const id of ['create','audit','refresh','public'])$(id).disabled=busy||(id!=='refresh'&&!online);for(const b of $('backups').querySelectorAll('button'))b.disabled=busy||!online}
function summary(){$('summary').replaceChildren(metric('本地服务',online?'在线':'未连接'),metric('已保存备份',backups.length+' 份'),metric('最近完整性检查',lastAudit?(lastAudit.healthy?'无异常':'需复核'):'待检查'))}
async function request(url,opt={}){const r=await fetch(url,{cache:'no-store',...opt,headers:{'X-Local':'1'}});if(!r.ok){let detail;try{detail=(await r.json()).detail}catch{}throw Error(typeof detail==='string'?detail:'HTTP '+r.status)}return r}
const api=async(url,opt)=>await(await request('/maintenance'+url,opt)).json();
function download(blob,name){const link=document.createElement('a'),url=URL.createObjectURL(blob);link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),30000)}
const button=(text,fn)=>{const b=n('button',text,'mt-secondary');b.type='button';b.onclick=fn;return b};
function render(){
 const box=$('backups');box.replaceChildren();
 if(!backups.length)box.append(n('p','当前没有已读取的本地备份。'));
 for(const x of backups){
  const card=n('div',undefined,'mt-backup'),head=n('div',undefined,'mt-head'),left=n('div');
  left.append(n('b',date(x.created)+' · '+(x.public_data?'含公开原始数据':'科研档案')),n('p',x.id,'mt-id'),n('p',x.files+' 个文件 · '+fmt(x.bytes)+' · '+(verified.has(x.id)?'本次校验通过':'待手动校验')));
  head.append(left,n('span',x.public_data?'完整档案':'轻量档案','mt-chip'));card.append(head);
  const actions=n('div',undefined,'mt-actions');actions.append(button('校验 ZIP',()=>run(async()=>{const r=await api('/backup/'+x.id+'/verify',{method:'POST'});if(r.verified)verified.add(x.id);render();say('备份文件逐项 SHA-256 校验通过。')})),button('下载 ZIP',()=>run(async()=>{say('正在校验并读取备份…');const r=await request('/maintenance/backup/'+x.id+'/download');download(await r.blob(),'FaultLab-backup-'+x.id+'.zip');verified.add(x.id);render();say('已提交备份下载。')})));
  card.append(actions);box.append(card);
 }
 summary();controls();
}
async function refresh(){try{const r=await api('/status');online=true;backups=r.backups;render();say(r.unreadable?r.unreadable+' 个备份清单无法读取，请勿恢复。':'已同步本地备份。',!!r.unreadable)}catch(e){online=false;render();say('维护服务未响应。旧服务可能尚未加载新接口，请通过 Start.cmd 重新启动，已有档案不会删除。',true)}}
async function run(fn){if(busy)return;busy=true;controls();try{await fn()}catch(e){say('操作未完成：'+e.message,true)}finally{busy=false;controls()}}
$('refresh').onclick=()=>run(refresh);
$('create').onclick=()=>run(async()=>{say('正在创建备份并逐项校验 SHA-256，请勿关闭窗口…');const f=new FormData();f.append('include_public',String($('public').checked));const r=await api('/backup',{method:'POST',body:f});verified.add(r.id);await refresh();say('备份创建成功，'+r.files+' 个文件已校验。')});
$('audit').onclick=()=>run(async()=>{say('正在只读检查档案和引用…');const a=await api('/audit');lastAudit=a;const box=$('audit-result');box.replaceChildren(n('b',a.healthy?'完整性检查通过':'发现待复核项目',a.healthy?'mt-good':'mt-bad'),n('p','公开文件 '+a.public_files+' / '+a.public_total+' · 已检查 '+Object.values(a.counts).reduce((p,c)=>p+c,0)+' 条归档和文献 · '+date(a.checked_at)));for(const i of a.issues)box.append(n('p',i.file+'：'+i.reason,'mt-bad'));for(const i of a.interrupted)box.append(n('p',i.type+' / '+i.id+'：历史步骤中断 · '+i.tool,'mt-bad'));summary();say('只读检查完成；未重新执行实验。')});
const text=(x,max=100000)=>typeof x==='string'&&x.length<=max;
const validRows=x=>Array.isArray(x)&&x.length<=1000&&x.every(r=>Array.isArray(r)&&r.length<=100&&r.every(v=>v===null||typeof v==='number'&&Number.isFinite(v)||text(v,100000)));
const validHits=x=>Array.isArray(x)&&x.length<=30&&x.every(h=>h&&text(h.title||h.name,1000)&&text(h.name,1000)&&text(h.text,30000)&&Number.isInteger(h.page)&&h.page>0);
function diagnosis(d){return d&&['轴承','柴油机'].includes(d.device)&&['caseId','when','title','summary','source','method','detail','split','note','notes'].every(k=>text(d[k],100000))&&Array.isArray(d.heads)&&d.heads.every(x=>text(x,1000))&&validRows(d.rows)&&validRows(d.stats)&&validHits(d.hits)&&Array.isArray(d.review)&&d.review.every(x=>x&&text(x.text,1000)&&typeof x.done==='boolean')&&(!d.comparison||text(d.comparison.label,1000)&&text(d.comparison.text,10000)&&Array.isArray(d.comparison.heads)&&d.comparison.heads.every(x=>text(x,1000))&&validRows(d.comparison.rows))}
function validChat(c){return c&&Array.isArray(c.turns)&&c.turns.length>0&&c.turns.length<=500&&(!c.diagnosis||diagnosis(c.diagnosis))&&c.turns.every(t=>t&&text(t.q,1000)&&text(t.answer)&&['全部','轴承','柴油机','通用'].includes(t.kind)&&validHits(t.hits)&&(!t.audit||(typeof t.audit.state==='string'&&(!t.audit.cited_ids||Array.isArray(t.audit.cited_ids)&&t.audit.cited_ids.every(Number.isInteger)))))}
const chatSay=(s,bad=false)=>{$('chat-status').textContent=s;$('chat-status').className=bad?'mt-bad':''};
function chatCount(){$('chat-count').textContent=sessions.length+' 个对话';$('chat-export').disabled=!sessions.length||!!pending}
$('chat-export').onclick=()=>{if(pending)return chatSay('等待当前问答结束后再导出。',true);download(new Blob([JSON.stringify({schema:1,type:'FaultLab-chat-backup',created:new Date().toISOString(),sessions},null,2)],{type:'application/json'}),'FaultLab-chats-'+new Date().toISOString().slice(0,10)+'.json');chatSay('已提交当前标签页对话下载。请妥善保管。')};
$('chat-file').onchange=async()=>{selected=null;$('chat-import').disabled=true;try{const f=$('chat-file').files[0];if(!f)return;if(f.size>5*1024*1024)throw Error('文件超过 5 MB');const obj=JSON.parse(await f.text());if(!obj||obj.type!=='FaultLab-chat-backup'||obj.schema!==1||!Array.isArray(obj.sessions)||obj.sessions.length>25||!obj.sessions.every(validChat))throw Error('对话备份格式或内容不受支持');selected=obj.sessions;$('chat-import').disabled=false;chatSay('已读取 '+selected.length+' 个对话。确认合并后只增加未重复对话，不覆盖现有会话。')}catch(e){chatSay('无法导入：'+e.message,true)}};
$('chat-import').onclick=()=>{if(!selected||pending)return chatSay('请先等待当前问答完成。',true);try{const seen=new Set(sessions.map(x=>JSON.stringify(x))),added=[];for(const c of selected){const key=JSON.stringify(c);if(!seen.has(key)){seen.add(key);added.push(c)}}const merged=[...sessions,...added];if(merged.length>25)throw Error('合并后超过 25 个对话，请先另行保存现有对话；未修改记录');localStorage.setItem('faultChats',JSON.stringify(merged));sessionStorage.removeItem('faultChats');sessions=merged;historyView();paint();chatCount();chatSay('已合并 '+added.length+' 个新对话，重复会话保留原有版本。');selected=null;$('chat-import').disabled=true;$('chat-file').value=''}catch(e){chatSay('未导入：'+e.message,true)}};
function show(){chatCount();if(!busy)run(refresh)}
window.addEventListener('hashchange',()=>{if(location.hash==='#maintenance')show()});
summary();controls();if(location.hash==='#maintenance')show();
})();
