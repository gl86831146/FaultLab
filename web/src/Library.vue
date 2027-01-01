<script setup lang="ts">
import {ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {Search,ArrowUpRight} from 'lucide-vue-next'
import {library,request,type Hit} from './api'
const route=useRoute(),router=useRouter()
const q=ref(''),strategy=ref('auto'),pending=ref(false),error=ref('')
const hits=ref<Hit[]>([])
const revision=ref(0)
function submit(){
  const query={q:q.value.trim(),strategy:strategy.value}
  if(route.query.q===query.q && route.query.strategy===query.strategy)revision.value++
  else router.push({path:'/library',query})
}
watch([()=>route.fullPath,revision],async(_,__,cleanup)=>{
  if(route.path!='/library')return
  const abort=new AbortController()
  cleanup(()=>abort.abort())
  q.value=String(route.query.q??'').trim().slice(0,500)
  strategy.value=['graph','fusion'].includes(String(route.query.strategy))?String(route.query.strategy):'auto'
  hits.value=[];error.value='';pending.value=!!q.value
  if(!pending.value)return
  try{
    const result=await request<Hit[]>('/search?'+new URLSearchParams({q:q.value,strategy:strategy.value}),abort.signal)
    if(!abort.signal.aborted)hits.value=result
  }catch{if(!abort.signal.aborted)error.value='检索失败，请检查服务后重试'}
  finally{if(!abort.signal.aborted)pending.value=false}
},{immediate:true})
</script>
<template>
<div class="intro"><div><small>LIBRARY / LOCAL</small><h1>检索论文原文</h1></div><a href="/#papers">管理文献 <ArrowUpRight/></a></div>
<section>
<form @submit.prevent="submit"><input v-model="q" maxlength="500" aria-label="研究问题" placeholder="输入研究问题"><select v-model="strategy" aria-label="检索方式"><option value="auto">自动检索</option><option value="fusion">多路融合</option><option value="graph">图谱检索</option></select><button aria-label="搜索"><Search/></button></form>
<p role="status">{{pending?'正在检索…':error||($route.query.q?hits.length+' 条结果 · 仅检索本地原文':'当前文献 · '+(library?.files.length??'—')+' 篇')}}</p>
<article v-for="(h,i) in hits" :key="i"><b>{{h.title}} · 第 {{h.page}} 页</b><p>{{h.text}}</p></article>
<template v-if="!$route.query.q"><article v-for="f in library?.files" :key="f.title">{{f.title}} · {{f.pages}} 页</article><p v-if="library&&!library.files.length">请先在文献管理中导入资料。</p></template>
<p v-else-if="!hits.length&&!pending&&!error">未找到匹配原文。请更换关键词或检索方式。</p>
</section></template>
