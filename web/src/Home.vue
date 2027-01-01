<script setup lang="ts">
import {ref,computed,watch} from 'vue'
import {ArrowRight,ArrowUpRight,Download,Search,Database,ScanLine,FileChartColumn,BookOpen} from 'lucide-vue-next'
import {library,samples} from './api'
const kind=ref('bearing')
const data=ref<number[]>([])
const failed=ref(false)
const q=ref('')
const pages=computed(()=>library.value?.files.reduce((n,f)=>n+f.pages,0))
watch(kind,async(value,_,cleanup)=>{
  const controller=new AbortController()
  cleanup(()=>controller.abort())
  data.value=[]
  failed.value=false
  try{
    const a=await samples(value,controller.signal)
    if(!controller.signal.aborted)data.value=a
  }catch{if(!controller.signal.aborted)failed.value=true}
},{immediate:true})
const plot=computed(()=>{
  const a=data.value
  if(!a.length)return ''
  const lo=Math.min(...a),hi=Math.max(...a)
  return a.map((v,i)=> (i*800/(a.length-1)).toFixed(2)+','+(154-148*(v-lo)/(hi-lo||1)).toFixed(2)).join(' ')
})
const tools=[
 {name:'导入数据',note:'选择公开记录或本地文件',id:'datasets',icon:Database},
 {name:'分析信号',note:'查看时域与频谱特征',id:'signalview',icon:ScanLine},
 {name:'诊断任务',note:'调用 Agent 收集证据',id:'workbench',icon:FileChartColumn}
]
</script>
<template>
<div class="intro"><div><small>FAULTLAB / RESEARCH</small><h1>从哪里开始研究？</h1></div>
<RouterLink to="/tools">全部工具 <ArrowRight/></RouterLink></div>
<div class="quick">
<a v-for="t in tools" :key="t.id" :href="t.id==='workbench'?'#/agent':t.id==='signalview'?'#/signal':'/#'+t.id"><i><component :is="t.icon"/></i><div><b>{{t.name}}</b><p>{{t.note}}</p></div><ArrowUpRight/></a>
</div>
<div class="grid">
<section class="signal">
  <div class="row"><h2>信号预览</h2><span class="badge">模拟数据</span><span class="space"></span>
    <div class="tabs"><button v-for="(label,k) in {bearing:'轴承',diesel:'柴油机'}" :key="k" :aria-pressed="kind===k" @click="kind=String(k)">{{label}}</button></div></div>
  <p>{{kind==='bearing'?'振动加速度 / g':'排气温度 / °C'}} · {{data.length.toLocaleString()}} 个采样点</p>
  <div class="chart">
   <svg v-if="plot" viewBox="0 0 800 160" preserveAspectRatio="none" role="img" :aria-label="kind==='bearing'?'轴承模拟振动波形':'柴油机模拟排气温度'"><polyline :points="plot" fill="none" stroke="#426aff" stroke-width="1" vector-effect="non-scaling-stroke"/></svg>
   <span v-else>{{failed?'样例加载失败':'读取样例中…'}}</span>
  </div>
  <div class="axis"><span>0 s</span><span>1 s</span><span>2 s</span><span>3 s</span><span>4 s</span></div>
  <div class="row bottom"><a :href="'/sample/'+kind" :download="kind+'.csv'"><Download/>下载 CSV</a><span class="space"></span><a class="primary" href="/#detect">打开故障检测 <ArrowUpRight/></a></div>
</section>
<section class="stats"><h2><BookOpen/> 本地文献库</h2>
<div class="counts"><div v-for="(n,label) in {'篇文献':library?.files.length,'页原文':pages,'个文本块':library?.chunks}" :key="label"><strong>{{n?.toLocaleString()??'—'}}</strong><p>{{label}}</p></div></div>
<form @submit.prevent="$router.push({path:'/library',query:{q:q.trim()}})"><input v-model="q" maxlength="500" placeholder="输入关键词检索原文" aria-label="文献关键词"><button aria-label="检索"><Search/></button></form>
<p>试试以下问题</p>
<RouterLink v-for="x in ['柴油机微弱故障如何检测？','如何区分轴承内外圈故障？']" :key="x" :to="{path:'/library',query:{q:x}}">{{x}}<ArrowRight/></RouterLink>
</section></div>
</template>
