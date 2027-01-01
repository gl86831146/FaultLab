<script setup lang="ts">
import {ref,computed,onMounted,watch} from 'vue'
import {api,download,states} from './agent'
import {ArrowUpRight} from 'lucide-vue-next'
import './records.css'
type Entry={id:string;created:string;question:string;source:{id:string;label:string};states:string[];planner:{type:string}}
type Report={html:string;figures:number;replay?:string}
const list=ref<Entry[]>([]),statuses=ref<Record<string,string>>({}),ids=ref<string[]>([])
const report=ref<Report>(),busy=ref(''),error=ref(''),filter=ref('')
const visible=computed(()=>list.value.filter(r=>[r.question,r.source.label,r.source.id,r.id].join(' ').toLowerCase().includes(filter.value.trim().toLowerCase())))
const usable=computed(()=>ids.value.length>=1&&ids.value.length<=6&&!busy.value)
const filename=computed(()=>'FaultLab-'+ids.value.map(id=>id.slice(0,8)).join('-'))
watch(ids,()=>{report.value=undefined;error.value=''})
function status(r:Entry){
 const state=statuses.value[r.id]
 if(state)return states[state]||state
 if(r.planner.type.startsWith('adaptive'))return '自主任务 · 查看详情'
 return r.states.length&&r.states.every(s=>s==='done')?'执行完成':'请核对步骤'
}
async function load(){
 busy.value='读取实验记录…';error.value=''
 try{
  const [history,adaptive]=await Promise.all([api<{runs:Entry[]}>('/workflow/history'),api<{runs:{id:string;status:string}[]}>('/adaptive/history')])
  list.value=history.runs
  statuses.value=Object.fromEntries(adaptive.runs.map(r=>[r.id,r.status]))
  ids.value=[];filter.value=''
 }catch(e){error.value=String(e)}finally{busy.value=''}
}
onMounted(load)
async function openReport(zip=false){
 if(!usable.value)return
 busy.value=zip?'打包图表和数据…':'正在核验档案并生成报告…';error.value=''
 const path=ids.value.length===1?'/report-lab/run/'+encodeURIComponent(ids.value[0])+(zip?'/charts':''):
  '/report-lab/compare'+(zip?'/export':'')+'?'+new URLSearchParams({ids:ids.value.join(',')})
 try{
  if(!zip){report.value=await api<Report>(path);return}
  const res=await fetch(path,{headers:{'X-Local':'1'}})
  if(!res.ok)throw Error((await res.json()).detail||'导出失败')
  if(!res.headers.get('content-type')?.includes('zip'))throw Error('返回的文件格式不符')
  const link=document.createElement('a')
  link.href=URL.createObjectURL(await res.blob());link.download=filename.value+'.zip';link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),30000)
 }catch(e){error.value=String(e)}finally{busy.value=''}
}
</script>
<template>
<div class="records lab">
<div class="intro"><div><small>FAULTLAB / EXPERIMENTS</small><h1>实验记录与报告</h1></div><a href="/#researchcenter">经典科研中心 <ArrowUpRight/></a></div>
<section>
 <div class="row"><h2>最近实验 · {{list.length}}</h2><span class="space"></span><button :disabled="!!busy" @click="load">刷新记录</button></div>
 <p>显示最近 50 条工作流记录。选一条生成报告，选 2–6 条对比实验。切换筛选条件会清空选择。</p>
 <input v-model="filter" type="search" :disabled="!!busy" placeholder="搜索设备、记录编号或研究问题" aria-label="筛选实验" @input="ids=[]">
 <div class="scroll">
  <label v-for="r in visible" :key="r.id" class="entry">
   <input type="checkbox" :disabled="!!busy||(!ids.includes(r.id)&&ids.length>=6)" :value="r.id" v-model="ids">
   <span><b>{{r.question}}</b><small>{{r.created.slice(0,16).replace('T',' ')}} · {{r.source.id}} · {{r.source.label}} · {{r.id.slice(0,8)}}</small></span>
   <em>{{status(r)}}</em>
  </label>
 </div>
 <p v-if="!visible.length&&!busy">暂无匹配实验。<RouterLink to="/agent">创建研究任务 →</RouterLink></p>
 <div class="choices">
  <button class="primary" :disabled="!usable" @click="openReport()">{{ids.length>1?'对比实验':'预览报告'}} · {{ids.length}}</button>
  <button :disabled="!usable" @click="openReport(true)">导出图表 ZIP</button>
  <button v-if="report" :disabled="!!busy" @click="download(filename+'.html',report.html,'text/html;charset=utf-8')">下载 HTML</button>
 </div>
 <p v-if="busy" role="status">{{busy}}</p><p v-if="error" role="alert">{{error}}</p>
</section>
<section v-if="report">
 <h2>报告预览 · {{report.figures}} 张图</h2>
 <p v-if="report.replay">信号复算状态 · {{report.replay==='verified'?'校验通过':report.replay}}</p>
 <iframe sandbox="" title="科研报告预览" referrerpolicy="no-referrer" :srcdoc="report.html"></iframe>
</section>
</div>
</template>
