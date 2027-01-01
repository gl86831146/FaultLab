<script setup lang="ts">
import {computed,onBeforeUnmount,onMounted,ref,watch} from 'vue'
import {useRoute} from 'vue-router'
import {Play,Pause,Download,RefreshCw,ArrowUpRight} from 'lucide-vue-next'
import {actions,states,stepLabels,summary,api,download,type Source,type Model,type Row,type Run} from './agent'
import Evidence from './Evidence.vue'
import './agent.css'

const route=useRoute()
let preset=String(route.query.model??'')
const sources=ref<Source[]>([]),models=ref<Model[]>([]),runs=ref<Row[]>([])
const selected=ref(''),channel=ref(''),model=ref(''),goal=ref('diagnosis'),question=ref('')
const device=computed(()=>sources.value.find(s=>s.id===selected.value))
const remote=ref(false),allow=ref(false),vmd=ref(false)
const current=ref<Run>(),a=computed(()=>current.value?.adaptive)
const rows=computed(()=>a.value?.decisions.map(d=>{
 const step=[...current.value!.steps,...a.value!.extras].find(s=>s.evidence_id===d.evidence_id)
 return {d,step}
})??[])
const busy=ref(''),pause=ref(false),warning=ref(''),problem=ref(''),archiveError=ref('')
const loading=ref(true),loadingModels=ref(false),modelWarning=ref(false)
const advancing=ref(false)
let left=false
onBeforeUnmount(()=>{left=true;pause.value=true})
const valid=computed(()=>!busy.value&&question.value.trim()&&device.value&&channel.value&&(!loadingModels.value||goal.value!=='diagnosis'))
function example(kind:string){
 const s=sources.value.find(x=>x.id===(kind==='bearing'?'cwru-106':'marine-4'))??sources.value.find(x=>x.kind===kind)
 if(!s)return
 selected.value=s.id;goal.value='diagnosis'
 question.value=kind==='bearing'?'分析轴承振动与模型预测，核对文献依据并说明局限。':'检查柴油机传感器趋势与异常预测，结合文献分析误报风险。'
}
watch(selected,async(id,_,cleanup)=>{
 let stale=false
 cleanup(()=>stale=true)
 const channels=device.value?.channels??[]
 channel.value=(channels.find(c=>c.label.includes('Compressor Filter Loss'))??channels[0])?.id??''
 vmd.value=false;models.value=[];model.value='';modelWarning.value=false;loadingModels.value=true
 try{
  const data=await api<{models:Model[]}>('/workflow/models?source='+encodeURIComponent(id))
  if(!stale){
   models.value=data.models
   if(preset&&id===route.query.source){
    if(data.models.some(m=>m.id===preset))model.value=preset
    else problem.value='指定模型与该记录不兼容，请核对模型选项。'
    preset=''
   }
  }
 }catch{if(!stale)modelWarning.value=true}
 finally{if(!stale)loadingModels.value=false}
},{flush:'sync'})
watch([selected,channel,model,goal,vmd,question],()=>allow.value=false,{flush:'sync'})
async function history(){
 try{runs.value=(await api<{runs:Row[]}>('/adaptive/history')).runs;archiveError.value=''}
 catch{archiveError.value='读取记录失败，请重试'}
}
onMounted(async()=>{
 history()
 try{
  const [catalog,cap]=await Promise.all([api<{sources:Source[];warning:string}>('/signal/catalog'),api<{deepseek_ready:boolean}>('/adaptive/capabilities')])
  sources.value=catalog.sources;warning.value=catalog.warning;remote.value=cap.deepseek_ready
  const source=sources.value.find(s=>s.id===route.query.source)
  if(source){example(source.kind);selected.value=source.id}
  else if(sources.value.length)example(sources.value.some(s=>s.kind==='bearing')?'bearing':'diesel')
 }catch{problem.value='无法读取数据目录，请刷新页面或检查服务。'}
 finally{loading.value=false}
})
const read=(id:string)=>api<Run>('/adaptive/run/'+encodeURIComponent(id))
async function task(op:'start'|'load'|'resume'|'recover'|'report',id=current.value?.id??''){
 if(busy.value||op==='start'&&!valid.value)return
 busy.value='正在读取任务…';problem.value='';pause.value=false
 const online=op==='start'&&remote.value&&allow.value&&goal.value==='diagnosis'
 allow.value=false
 try{
  if(op==='load'){current.value=await read(id);return}
  if(op==='report'){
   busy.value='正在核验并生成报告…'
   const result=await api<{html:string;id:string}>('/report-lab/run/'+encodeURIComponent(id))
   if(!left&&result.id===id)download('FaultLab-'+id+'.html',result.html,'text/html;charset=utf-8')
   return
  }
  if(op==='start'){
   current.value=undefined;busy.value='正在建立实验档案…'
   current.value=await api<Run>('/adaptive/start',{
    source:selected.value,channel:channel.value,question:question.value.trim(),goal:goal.value,
    model_id:goal.value==='diagnosis'?model.value:'',vmd:device.value?.kind==='bearing'&&goal.value!=='literature'&&vmd.value,
    remote_enabled:online,tool_mode:online,consent:online?'tools-v1':''
   })
  }
  if(op==='recover')current.value=await api<Run>('/adaptive/recover',{run_id:id})
  advancing.value=true
  for(let i=0;i<6&&!left&&!pause.value&&current.value?.adaptive.status==='ready';i++){
   const run:Run=current.value
   busy.value='正在执行第 '+(run.adaptive.decisions.length+1)+' 步…'
   current.value=await api<Run>('/adaptive/advance',{run_id:run.id,local_only:!online,expected_step:run.adaptive.decisions.length})
  }
 }catch(e){
  problem.value=e instanceof Error?e.message:'操作失败'
  if(op!=='report'&&op!=='load'){
   problem.value+='。请先核对历史记录，避免重复执行。'
   if(current.value)try{current.value=await read(current.value.id)}catch{current.value=undefined}
  }
 }finally{
  busy.value='';advancing.value=false
  if(!left)await history()
 }
}
</script>
<template>
<div class="lab-agent">
 <div class="intro"><div><small>FAULTLAB / AGENT</small><h1>自主研究</h1></div><a href="/#workbench">经典工作台 <ArrowUpRight/></a></div>
 <p v-if="problem" role="alert">{{problem}}</p>
 <div class="agent-grid">
  <section>
   <h2>1 · 选择数据</h2>
   <p v-if="loading">正在读取公开记录…</p>
   <p v-else-if="!sources.length">本机没有可用的公开记录。<a href="/#datasets">查看数据管理</a></p>
   <p v-if="warning">{{warning}}</p>
   <fieldset v-if="sources.length" :disabled="!!busy">
    <div class="row"><button v-for="(name,k) in {bearing:'轴承示例',diesel:'柴油机示例'}" :key="k" :disabled="!sources.some(x=>x.kind===k)" :aria-pressed="device?.kind===k" @click="example(k)">{{name}}</button></div>
    <label>公开记录<select v-model="selected"><option v-for="s in sources" :key="s.id" :value="s.id">{{s.label}}</option></select></label>
    <label>信号通道<select v-model="channel"><option v-for="c in device?.channels" :key="c.id" :value="c.id">{{c.label}} / {{c.unit}}</option></select></label>
    <h2>2 · 提出问题</h2>
    <textarea v-model="question" maxlength="500" rows="3" aria-label="研究问题"></textarea>
    <label>任务范围<select v-model="goal"><option value="diagnosis">综合诊断 · 信号、模型与文献</option><option value="signal">仅分析信号</option><option value="literature">仅查文献</option></select></label>
    <details v-if="goal!=='literature'" :open="!!model"><summary>模型与分析选项</summary>
     <label v-if="goal==='diagnosis'">兼容模型<select v-model="model"><option value="">原有基线 · 排除所选记录组</option><option v-for="m in models" :key="m.id" :value="m.id">{{m.name}} · {{m.group}}</option></select></label>
     <p v-if="modelWarning">兼容模型读取失败，仍可使用基线。</p>
     <label v-if="device?.kind==='bearing'" class="tick"><input type="checkbox" v-model="vmd">启用 VMD 信号分解</label>
    </details>
    <label v-if="remote&&goal==='diagnosis'" class="tick"><input type="checkbox" v-model="allow">同意本任务向 DeepSeek 发送问题、设备类型、候选工具、调用记录及指标摘要，最多请求 2 次，可能收费。</label>
    <button class="run" :disabled="!valid" @click="task('start')"><Play/>{{allow?'授权并开始新任务':'开始本地任务'}}</button>
    <p>每次新建独立档案，最多执行 5 步。{{allow?'已选择远程工具决策。':'本地执行不调用 DeepSeek。'}}</p>
   </fieldset>
  </section>
  <section>
   <div class="row"><h2>3 · 核对证据</h2><span class="space"></span><button v-if="advancing" :disabled="pause" @click="pause=true"><Pause/>{{pause?'本步结束后暂停':'暂停'}}</button></div>
   <p role="status">{{busy||(a?states[a.status]:'等待任务开始')}}</p>
   <template v-if="current&&a">
    <div class="run-title"><b>{{current.question}}</b><p>{{current.source.id}} · {{current.channel.label}} · {{current.id.slice(0,8)}}</p>
     <p>已记录 {{a.decisions.length}} 步 · API 请求 {{a.remote_attempts}} 次</p></div>
    <p v-if="a.remote_stop">{{a.remote_stop}}</p>
    <article v-for="{d,step} in rows" :key="current.id+d.number">
     <b>{{d.number}} · {{actions[d.action]}}　{{d.evidence_id}}</b>
     <span class="badge">{{stepLabels[step?.state??'']||'等待'}}</span>
     <p v-if="step?.state==='done'">{{summary(d.action,d.review,step.output)}}</p>
     <p v-if="step?.error" role="alert">{{step.error}}</p>
     <details><summary>决策依据与执行记录</summary>
      <p>{{d.reason}}</p><p>{{d.source}} · {{step?.seconds??'—'}} s</p>
      <p v-if="d.request_number">API 第 {{d.request_number}} 次 {{d.call_id}}</p><p v-if="d.remote_note">{{d.remote_note}}</p>
      <Evidence v-if="step?.output?.hits?.length" :hits="step.output.hits"/>
     </details>
    </article>
    <div v-if="a.final" class="conclusion"><b>{{a.final.message}}</b><p v-for="issue in a.final.issues" :key="issue" role="alert">{{issue}}</p>
     <details><summary>解读限制</summary><p v-for="s in a.final.limitations" :key="s">{{s}}</p></details>
    </div>
    <div v-if="!busy" class="row">
     <button v-if="a.status==='ready'" @click="task('resume')">仅本地继续</button>
     <button v-if="a.status==='running'" @click="task('load')">刷新状态</button>
     <button v-if="a.forecast?.recoverable" @click="task('recover')">校验并本地恢复</button>
     <button v-if="['complete','needs_review'].includes(a.status)" @click="task('report')"><Download/>下载报告</button>
     <button v-if="a.status!=='running'" @click="download(current.id+'.json',JSON.stringify(current,null,2),'application/json')">导出证据</button>
    </div>
   </template>
   <div v-else-if="!busy" class="empty-agent"><b>第一次使用？</b><p>选一个示例，保留默认问题，点击“开始本地任务”。已有公开数据时，无需自行训练。</p><p>这里会按实际调用顺序显示工具结果。采集完成后，请核对原文和模型适用范围。</p></div>
  </section>
 </div>
 <details class="archive"><summary>历史任务 · 最近 {{runs.length}} 条</summary>
  <button :disabled="!!busy" @click="history"><RefreshCw/>刷新记录</button><p v-if="archiveError">{{archiveError}}</p>
  <button v-for="r in runs" :key="r.id" :disabled="!!busy" @click="task('load',r.id)"><span>{{r.created.slice(0,16).replace('T',' ')}} · {{r.source.id}} · {{r.question}}</span><b>{{states[r.status]||r.status}}</b></button>
 </details>
</div>
</template>
