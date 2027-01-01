<script setup lang="ts">
import {computed,ref,onBeforeUnmount,watch} from 'vue'
import {useRoute} from 'vue-router'
import {Send,Plus,Search,Square,BookOpen,ArrowUpRight} from 'lucide-vue-next'
import {library,request,modes,mode,type Hit} from './api'
import {ask,labels,type Answer} from './stream'
import Evidence from './Evidence.vue'
import './chat.css'

type Turn={q:string;strategy:string;hits:Hit[];result?:Answer;info?:string}
const route=useRoute()
const question=ref(''),strategy=ref('auto'),consent=ref(false)
const turns=ref<Turn[]>([]),active=ref(-1)
const current=computed(()=>turns.value[active.value])
const sources=ref<InstanceType<typeof Evidence>>()
const draft=ref(''),busy=ref(''),editor=ref<HTMLTextAreaElement>()
const ready=computed(()=>library.value?.ready&&!library.value.offline)
let controller:AbortController|undefined
watch(()=>route.fullPath,()=>{
  if(route.path!='/chat')return
  question.value=String(route.query.q??'').slice(0,500)
  strategy.value=mode(route.query.strategy)
  consent.value=false
},{immediate:true})
watch([question,strategy],()=>consent.value=false)
onBeforeUnmount(()=>controller?.abort())
function reset(){
  active.value=-1;question.value='';consent.value=false
  editor.value?.focus()
}
function restore(turn:Turn){
  question.value=turn.q;strategy.value=turn.strategy;consent.value=false
  editor.value?.focus()
}
async function run(remote:boolean){
  const q=question.value.trim()
  if(!q||busy.value||(remote&&(!consent.value||!ready.value)))return
  const method=strategy.value
  const ac=new AbortController()
  controller=ac
  const timeout=setTimeout(()=>ac.abort('timeout'),120000)
  turns.value.push({q,strategy:method,hits:[]})
  if(turns.value.length>20)turns.value.shift()
  active.value=turns.value.length-1
  const turn=current.value
  consent.value=false;question.value=remote?'':q;draft.value=''
  busy.value='检索本地文献中…'
  try{
    if(remote){
      const result=await ask(q,method,ac.signal,hits=>{
        turn.hits=hits;busy.value='等待 DeepSeek 回答…'
      },text=>{draft.value+=text;busy.value='生成中 · 草稿尚未核验'})
      ac.signal.throwIfAborted()
      turn.hits=result.hits
      turn.result=result
    }else{
      turn.hits=await request<Hit[]>('/search?'+new URLSearchParams({q,strategy:method}),ac.signal)
      turn.info=turn.hits.length?'已找到 '+turn.hits.length+' 条原文，未调用 DeepSeek。':'没有匹配的原文，请尝试其他关键词。'
    }
  }catch(e){
    turn.info=ac.signal.aborted?(ac.signal.reason==='timeout'?'请求超时，已清除草稿。':'已停止接收，未保留草稿。'):
      e instanceof Error&&!(e instanceof SyntaxError||e instanceof TypeError)?e.message:'回答中断，请检查网络或服务后重试。'
  }finally{
    clearTimeout(timeout);controller=undefined;busy.value='';draft.value=''

  }
}
function cite(s:string){
  const match=s.match(/^\[(\d+)\]$/)
  const n=Number(match?.[1])
  return n>0&&n<=current.value.hits.length?n:0
}
function parts(s:string){return s.split(/(\[\d+\]|\*\*[^*\n]+\*\*)/g)}
</script>
<template>
<div class="chat">
 <div class="topline">
  <button :disabled="!!busy" @click="reset"><Plus/>新问题</button>
  <select v-if="turns.length" v-model="active" aria-label="本页提问记录" :disabled="!!busy">
   <option :value="-1">本页记录 · {{turns.length}}</option>
   <option v-for="(t,i) in turns" :key="i" :value="i">{{i+1}}. {{t.q.slice(0,28)}}</option>
  </select>
  <span class="space"></span><a href="/#chat">经典问答 <ArrowUpRight/></a>
 </div>
 <div class="dialog-grid">
  <section class="conversation">
   <div v-if="!current" class="welcome">
    <small>FAULTLAB / RESEARCH</small>
    <h1>想从论文里了解什么？</h1>
    <p>先查原文，或让 DeepSeek 根据检索结果回答。</p>
    <button v-for="q in ['如何区分轴承内圈与外圈故障的包络谱？','柴油机微弱故障有哪些检测方法？']" :key="q" @click="question=q;editor?.focus()">{{q}} <ArrowUpRight/></button>
   </div>
   <div v-else class="turn">
    <div class="question">{{current.q}}</div>
    <b>FaultLab</b> <span class="badge">{{modes[current.strategy]}}</span>
    <p role="status">{{busy||current.info||labels[current.result?.audit.state??'']||'请复核原文'}}</p>
    <div v-if="draft" class="response draft">{{draft}}</div>
    <div v-if="current.result" class="response"><template v-for="(part,i) in parts(current.result.answer)" :key="i"><button class="citation" v-if="cite(part)" @click="sources?.reveal(cite(part))">{{part}}</button><b v-else-if="part.startsWith('**')">{{part.slice(2,-2)}}</b><template v-else>{{part}}</template></template></div>
    <button v-if="!busy" class="restore" @click="restore(current)">重新编辑问题</button>
   </div>
   <div class="composer">
    <textarea ref="editor" v-model="question" :disabled="!!busy" rows="3" maxlength="500" aria-label="输入问题" placeholder="输入研究问题，Enter 换行"></textarea>
    <div class="actions">
     <select v-model="strategy" :disabled="!!busy" aria-label="检索方式"><option v-for="(name,key) in modes" :key="key" :value="key">{{name}}</option></select>
     <span class="space"></span>
     <button v-if="busy" @click="controller?.abort()"><Square/>停止</button>
     <template v-else>
      <button :disabled="!question.trim()" @click="run(false)"><Search/>只查原文</button>
      <button class="send" :disabled="!question.trim()||!consent||!ready" @click="run(true)"><Send/>发送</button>
     </template>
    </div>
    <label v-if="ready"><input type="checkbox" v-model="consent" :disabled="!!busy||!question.trim()">同意本次将问题和命中片段发给 DeepSeek，可能产生费用。</label>
    <p v-else>本地检索可用。<a href="/#settings">检查 DeepSeek 配置</a></p>
   </div>
   <p class="hint">每次独立提问。仅保留本页最近 20 条，离开后清空。</p>
  </section>
  <section class="refs" :key="active">
   <h2><BookOpen/>参考原文 · {{current?.hits.length??0}}</h2>
   <Evidence v-if="current?.hits.length" ref="sources" :hits="current.hits"/>
   <p v-else>检索后在这里查看论文、页码和图谱证据。</p>
  </section>
 </div>
</div>
</template>
