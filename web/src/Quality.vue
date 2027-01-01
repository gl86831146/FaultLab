<script setup lang="ts">
import {ref,onMounted,computed,watch} from 'vue'
import {useRoute} from 'vue-router'
import {ArrowUpRight} from 'lucide-vue-next'
import {api,download} from './agent'
import {library,type Hit} from './api'
import {labels} from './stream'
import Evidence from './Evidence.vue'
import './records.css'
type Metric={hit5:number;mrr5:number;known_page_recall5:number;n:number}
type RecordInfo={id:string;created:string;library_sha256:string}
type Retrieval=RecordInfo&{metrics:{test:Record<string,Metric>;negative:Record<string,{no_hit_count:number;n:number}>}}
type Question={id:string;title:string;query:string;criteria:string;review_note:string;state:string;hits:Hit[];result?:{answer:string;raw_answer?:string;audit:{state:string}};review?:{scores:Record<string,number>;note:string}}
type Review=RecordInfo&{cases:Question[];dimensions:Record<string,{label:string;help:string}>;metrics:{total:number;generated:number;reviewed:number;failed:number}}
type Evaluation={terminal:number;covered:number;verified:number;actions:number;counts:Record<string,number>;requests:number;invalid:number;skipped:number}
const tab=ref(useRoute().query.tab==='answers'?'answers':'rag'),busy=ref(false),error=ref(''),note=ref(''),allow=ref(false)
const retrievals=ref<Retrieval[]>([]),reviews=ref<RecordInfo[]>([]),review=ref<Review>(),evaluation=ref<Evaluation>()
const index=ref(0),caseIndex=ref(0),scores=ref<Record<string,number>>({})
const rag=computed(()=>retrievals.value[index.value])
const row=computed(()=>review.value?.cases[caseIndex.value])
const fp=ref('')
const names:Record<string,string>={legacy:'基础检索',hybrid:'混合检索',fusion:'多路融合'}
const percent=(n:number,d=1)=>d?(n*100/d).toFixed(1)+'%':'—'
const stamp=(r:RecordInfo)=>r.created.slice(0,19).replace('T',' ')+' · '+r.id.slice(0,8)
watch(row,r=>{allow.value=false;scores.value={...r?.review?.scores};note.value=r?.review?.note??''})
watch(tab,()=>{allow.value=false;error.value=''})
async function run(action:string,id=''){
 if(busy.value)return
 busy.value=true;error.value=''
 try{
  if(action==='refresh'){
   const [status,r,a,e]=await Promise.all([api<{library_sha256:string}>('/rag-eval/status'),api<{runs:Retrieval[]}>('/rag-eval/history'),api<{runs:RecordInfo[]}>('/answer-eval/history'),api<Evaluation>('/adaptive/evaluation')])
   fp.value=status.library_sha256;retrievals.value=r.runs;reviews.value=a.runs;evaluation.value=e;index.value=0
   if(a.runs.length){review.value=await api<Review>('/answer-eval/run/'+encodeURIComponent(a.runs[0].id));caseIndex.value=0}
   else review.value=undefined
  }else if(action==='rag'){
   const r=await api<Retrieval>('/rag-eval/run',{})
   retrievals.value.unshift(r);index.value=0;fp.value=r.library_sha256
  }else if(action==='prepare'){
   const r=await api<Review>('/answer-eval/prepare',{})
   review.value=r;reviews.value.unshift(r);caseIndex.value=0
  }else if(action==='open'){
   review.value=await api<Review>('/answer-eval/run/'+encodeURIComponent(id));caseIndex.value=0
  }else if(review.value&&row.value){
   const fields={run_id:review.value.id,case_id:row.value.id}
   if(action==='generate'&&allow.value)review.value=await api<Review>('/answer-eval/generate',{...fields,consent:'1'})
   if(action==='review')review.value=await api<Review>('/answer-eval/review',{...fields,scores_json:JSON.stringify(scores.value),note:note.value.trim()})
  }
 }catch(e){error.value=String(e)}
 finally{allow.value=false;busy.value=false}
}
onMounted(()=>run('refresh'))
</script>
<template>
<div class="records lab">
 <div class="intro"><div><small>FAULTLAB / EVALUATION</small><h1>质量评估</h1></div><button @click="run('refresh')" :disabled="busy">刷新记录</button></div>
 <div class="choices"><button v-for="(name,k) in {rag:'检索表现',answers:'回答评审',agent:'Agent 执行'}" :key="k" :disabled="busy" :aria-pressed="tab===k" @click="tab=String(k)">{{name}}</button></div>
 <p v-if="busy" role="status">正在处理，请稍候…</p><p v-if="error" role="alert">{{error}}</p>
 <section v-if="tab==='rag'">
  <h2>前五条结果能找到正确页吗？</h2>
  <p>使用已有页码标注题库，本地运行会保存新记录。不会改动默认检索策略。</p>
  <div class="choices"><button class="primary" :disabled="busy" @click="run('rag')">运行本地检索评估</button><a href="/#rageval">更多检索策略 <ArrowUpRight/></a></div>
  <template v-if="rag">
   <label>评估记录<select v-model="index" :disabled="busy"><option v-for="(r,i) in retrievals" :key="r.id" :value="i">{{stamp(r)}}</option></select></label>
   <p v-if="fp!==rag.library_sha256" role="alert">此记录的文献库与当前文献库不同。</p>
   <div class="table-scroll"><table><thead><tr><th>留出题</th><th>命中率 @5</th><th>MRR @5</th><th>页召回率 @5</th><th>库外题无命中</th></tr></thead>
    <tbody><tr v-for="(v,key) in rag.metrics.test" :key="key"><th>{{names[key]||key}} · {{v.n}} 题</th><td>{{percent(v.hit5)}}</td><td>{{v.mrr5.toFixed(3)}}</td><td>{{percent(v.known_page_recall5)}}</td><td>{{rag.metrics.negative[key]?.no_hit_count}} / {{rag.metrics.negative[key]?.n}}</td></tr></tbody></table></div>
   <p>命中率看是否找到至少一个标注页，MRR 看第一个正确页的排名，页召回率看找全了多少标注页。命中原文仍需另行检查回答是否正确。</p>
  </template>
  <p v-else-if="!busy">暂无评估档案。需要与题库匹配的文献。</p>
 </section>
 <section v-else-if="tab==='answers'">
  <h2>回答是否有证据支持？</h2>
  <p>先在本地固定题目和片段。每次仅授权生成一题，人工评分前请对照原文。</p>
  <div class="choices"><button :disabled="busy" @click="run('prepare')">准备本地评审题</button><a href="/#answereval">经典评审 <ArrowUpRight/></a></div>
  <label v-if="reviews.length">评审记录<select :value="review?.id" :disabled="busy" @change="run('open',($event.target as HTMLSelectElement).value)"><option v-for="r in reviews" :key="r.id" :value="r.id">{{stamp(r)}}</option></select></label>
  <template v-if="review&&row">
   <p v-if="review.library_sha256!==fp" role="alert">本次评审使用历史文献快照。</p>
   <p>共 {{review.metrics.total}} 题 · 已生成 {{review.metrics.generated}} · 已评审 {{review.metrics.reviewed}} · 失败 {{review.metrics.failed}}</p>
   <label>评审题目<select v-model="caseIndex" :disabled="busy"><option v-for="(q,i) in review.cases" :key="q.id" :value="i">{{q.id}} · {{q.title}}</option></select></label>
   <h3>{{row.query}}</h3><Evidence :key="review.id+row.id" :hits="row.hits"/>
   <template v-if="row.state==='ready'">
    <label v-if="library?.ready&&!library.offline"><input v-model="allow" type="checkbox" :disabled="busy"> 同意把本题问题和证据片段发给 DeepSeek，可能产生费用。</label>
    <p v-else>请先配置 DeepSeek 并确认在线模式。</p>
    <button :disabled="busy||!allow" @click="run('generate')">生成本题回答</button>
   </template>
   <p v-if="row.result" class="answer">{{labels[row.result.audit.state]}} · {{row.result.answer}}</p>
   <p v-else-if="row.state!=='ready'">生成状态 · {{row.state}}。如请求中断，请刷新记录核对。</p>
   <fieldset v-if="row.state==='generated'" :disabled="busy">
    <details v-if="row.result?.raw_answer"><summary>核对待评原始输出（未经核验）</summary><p class="answer">{{row.result.raw_answer}}</p></details>
    <h3>人工评审</h3><p>{{row.criteria}} {{row.review_note}}</p>
    <label v-for="(d,k) in review.dimensions" :key="k">{{d.label}} · {{d.help}}<select v-model="scores[k]"><option v-for="n in [0,1,2]" :key="n" :value="n">{{n}} 分</option></select></label>
    <textarea v-model="note" placeholder="写下核对依据" maxlength="1500"></textarea>
    <button :disabled="!note.trim()||Object.keys(review.dimensions).some(k=>scores[k]==null)" @click="run('review')">{{row.review?'更新评分':'保存评分'}}</button>
    <p v-if="row.review">此题已评审 · {{row.review.note}}</p>
   </fieldset>
  </template>
 </section>
 <section v-else-if="evaluation">
  <h2>工具执行和证据覆盖</h2>
  <div class="metrics">
   <div><p>已结束任务</p><b>{{evaluation.terminal}}</b></div>
   <div><p>证据覆盖率</p><b>{{percent(evaluation.covered,evaluation.terminal)}}</b></div>
   <div><p>摘要校验通过</p><b>{{evaluation.verified}} / {{evaluation.actions}}</b></div>
   <div><p>待人工复核</p><b>{{evaluation.counts.needs_review??0}}</b></div>
  </div>
  <p>包括已完成、待复核与中断的任务。覆盖率只反映所需工具是否取得可核验的非空证据，不能当作诊断准确率。</p>
  <p>远程请求 {{evaluation.requests}} 次 · 无效摘要 {{evaluation.invalid}} 项 · 跳过 {{evaluation.skipped}} 份档案</p>
  <button @click="download('FaultLab-agent.json',JSON.stringify(evaluation,null,2),'application/json')">导出执行评估</button>
 </section>
</div>
</template>
