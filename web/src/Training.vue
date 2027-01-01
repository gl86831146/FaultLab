<script setup lang="ts">
import {computed,onMounted,ref,watch} from 'vue'
import {ArrowUpRight,Play} from 'lucide-vue-next'
import {api,type Source} from './agent'
import './lab.css'
type Kind='bearing'|'diesel'
type Options={bearing:(Source&{hold:number})[];diesel:Source[];windows:number[];trees:number[];svm_c:number[];seeds:number[]}
type Config={kind:Kind;algorithm:string;hold:string;window:number;trees:number;c:number;seed:number}
type Score={accuracy:number;macro_f1:number;balanced_accuracy:number;matrix:number[][];per_class:{class:number;support:number;precision:number;recall:number;f1:number}[]}
type Saved={id:string;config:Config;created:string;metrics:Score;converged:boolean;algorithm_name:string}
type Run=Saved&{labels:string[];limitation:string;method:string;timing:{training_s:number};split:{id:string;role:string;name:string;samples:number}[];feature_names:string[]}
const opts=ref<Options>(),history=ref<Saved[]>([]),run=ref<Run>()
const kind=ref<Kind>('bearing'),algorithm=ref('rf'),hold=ref(''),windowSize=ref(2048),trees=ref(120),c=ref(1),seed=ref(42)
const busy=ref(''),error=ref(''),checked=ref(''),historyError=ref(''),target=ref('')
const groups=computed(()=>{
 const o=opts.value
 if(!o)return []
 if(kind.value==='diesel')return o.diesel.map(s=>({value:s.id,label:s.label}))
 return [...new Set(o.bearing.map(x=>String(x.hold)))].sort().map(h=>({value:h,label:h+' hp · 完整负载组'}))
})
watch(groups,rows=>{
 const preferred=kind.value==='bearing'?'1':'marine-4'
 hold.value=rows.find(r=>r.value===preferred)?.value??rows[0]?.value??''
})
const enough=computed(()=>kind.value==='bearing'?opts.value?.bearing.length===16:opts.value?.diesel.length===15)
const tests=computed(()=>run.value?.split.filter(s=>s.role==='test')??[])
const pct=(v:number|null|undefined)=>v==null?'—':(v*100).toFixed(2)+'%'
const title=(cfg:Config)=>(cfg.kind==='bearing'?'轴承 · '+cfg.hold+' hp':'柴油机 · '+cfg.hold)+' · '+(cfg.algorithm==='rf'?'随机森林':'线性 SVM')
const best=computed(()=>Math.max(1,...(run.value?.metrics.matrix.flat()??[])))
async function refresh(){
 try{history.value=(await api<{runs:Saved[]}>('/training-lab/history')).runs;historyError.value=''}
 catch{historyError.value='训练历史读取失败'}
}
onMounted(async()=>{
 refresh()
 try{opts.value=await api<Options>('/training-lab/options')}
 catch{error.value='未能读取训练配置，请检查后台服务。'}
})
async function execute(action:'train'|'load'|'recheck'|'export',id=run.value?.id){
 if(busy.value)return
 const url='/training-lab/run/'+encodeURIComponent(id??'')
 busy.value={train:'正在训练并测试，请留在本页…',load:'读取模型记录…',recheck:'正在重新计算测试结果…',export:'正在导出…'}[action]
 checked.value='';error.value=''
 try{
  if(action==='export'){
   const response=await fetch(url+'/export',{headers:{'X-Local':'1'}})
   if(!response.ok||!response.headers.get('content-type')?.includes('application/zip'))throw Error('导出失败，请检查模型文件和登录状态。')
   const a=document.createElement('a')
   a.href=URL.createObjectURL(await response.blob());a.download='FaultLab-training-'+id+'.zip';a.click()
   setTimeout(()=>URL.revokeObjectURL(a.href),30000)
   return
  }
  if(action==='recheck'){
   const info=await api<{verified:boolean;message:string}>(url+'/recheck',{})
   if(!info.verified)throw Error(info.message)
   checked.value='复核一致 · '+info.message
   return
  }
  run.value=undefined
  if(action==='train'){
   run.value=await api<Run>('/training-lab/train',{kind:kind.value,algorithm:algorithm.value,hold:hold.value,window:windowSize.value,trees:trees.value,c:c.value,seed:seed.value})
  }else run.value=await api<Run>(url)
  target.value=tests.value[0]?.id??''
 }catch(e){error.value=(e instanceof Error?e.message:'操作失败')+(action==='train'?'。如连接中断，请先刷新训练历史。':'')}
 finally{busy.value='';if(action==='train')await refresh()}
}
</script>
<template>
<div class="lab">
 <div class="intro"><div><small>FAULTLAB / TRAINING</small><h1>模型训练</h1></div><a href="/#training">经典版与批量实验 <ArrowUpRight/></a></div>
 <div class="lab-grid">
 <section><h2>新建实验</h2>
 <fieldset :disabled="!!busy||!opts">
  <label>任务<select v-model="kind"><option value="bearing">轴承 · 故障分类</option><option value="diesel">柴油机 · 异常检测</option></select></label>
  <label>模型<select v-model="algorithm"><option value="rf">随机森林</option><option value="svm">线性 SVM</option></select></label>
  <p>{{algorithm==='rf'?'多棵决策树投票，适合首次尝试。':'使用训练集标准化，再学习线性分类边界。'}}</p>
  <label>留作测试的数据<select v-model="hold"><option v-for="g in groups" :key="g.value" :value="g.value">{{g.label}}</option></select></label>
  <p>{{kind==='bearing'?'用其他三个负载组训练，选中的四条记录只用于测试。':'留出整条试验，其余试验用于训练。模型只区分正常与异常。'}}</p>
  <details><summary>训练参数</summary>
   <label v-if="kind==='bearing'">窗口长度<select v-model="windowSize"><option v-for="n in opts?.windows" :key="n" :value="n">{{n}}</option></select></label>
   <label v-if="algorithm==='rf'">决策树数量<select v-model="trees"><option v-for="n in opts?.trees" :key="n" :value="n">{{n}}</option></select></label>
   <label v-else>惩罚参数 C<select v-model="c"><option v-for="n in opts?.svm_c" :key="n" :value="n">{{n}}</option></select></label>
   <label>随机种子<select v-model="seed"><option v-for="n in opts?.seeds" :key="n" :value="n">{{n}}</option></select></label>
  </details>
  <button class="run" :disabled="!enough||!hold" @click="execute('train')"><Play/>开始训练</button>
  <p v-if="opts&&!enough">数据不足，需要{{kind==='bearing'?'完整 16 条轴承记录':'完整 15 份柴油机试验'}}。<a href="/#datasets">查看公开数据</a></p>
  <p v-else>在本机 CPU 上运行。每次保存一个新模型，保留现有模型。</p>
 </fieldset>
 <p role="status">{{busy}}</p><p v-if="error" role="alert">{{error}}</p>
 </section>
 <section>
 <template v-if="run">
  <h2>测试结果 · {{title(run.config)}}</h2>
  <p>{{run.created.slice(0,19).replace('T',' ')}} · {{run.id.slice(0,8)}} · 训练耗时 {{run.timing.training_s}} 秒</p>
  <p v-if="!run.converged" role="alert">模型未收敛，请勿用于诊断。</p>
  <div class="metrics"><div><p>准确率</p><b>{{pct(run.metrics.accuracy)}}</b></div><div><p>宏平均 F1</p><b>{{pct(run.metrics.macro_f1)}}</b></div><div><p>平衡准确率</p><b>{{pct(run.metrics.balanced_accuracy)}}</b></div></div>
  <p v-if="run.config.kind==='diesel'">异常召回率 {{pct(run.metrics.per_class[1].recall)}} · 正常误报率 {{pct(run.metrics.per_class[0].support?run.metrics.matrix[0][1]/run.metrics.per_class[0].support:null)}}</p>
  <h3>混淆矩阵</h3><p>每行是真实类别，每列是模型预测。对角线外的数字是误判数量。</p>
  <div class="table-scroll"><table><thead><tr><th>实际 / 预测</th><th v-for="l in run.labels" :key="l">{{l}}</th></tr></thead>
  <tbody><tr v-for="(row,i) in run.metrics.matrix" :key="i"><th>{{run.labels[i]}}</th><td v-for="(v,j) in row" :key="j" :style="{background:'rgba('+(i===j?'48,95,220,':'218,103,38,')+(v?0.1+0.35*v/best:0)+')'}">{{v}}</td></tr></tbody></table></div>
  <p>{{run.limitation}}</p>
  <details><summary>分类指标和数据划分</summary>
   <div class="table-scroll"><table><thead><tr><th>类别</th><th>精确率</th><th>召回率</th><th>F1</th><th>样本</th></tr></thead>
   <tbody><tr v-for="r in run.metrics.per_class" :key="r.class"><th>{{run.labels[r.class]}}</th><td>{{pct(r.precision)}}</td><td>{{pct(r.recall)}}</td><td>{{pct(r.f1)}}</td><td>{{r.support}}</td></tr></tbody></table></div>
   <p>— 表示该指标没有可用分母。{{run.method}}</p>
   <p>{{run.config.trees?run.config.trees+' 棵树':'C = '+run.config.c}} · 随机种子 {{run.config.seed}} · {{run.feature_names.length}} 项特征</p>
   <p v-for="s in run.split" :key="s.id">{{s.role==='test'?'测试':'训练'}} · {{s.name}} · {{s.samples}} 个样本</p>
  </details>
  <div class="choices"><button :disabled="!!busy" @click="execute('recheck')">复核模型</button><button :disabled="!!busy" @click="execute('export')">导出模型与预测 ZIP</button></div>
  <p v-if="checked">{{checked}}</p>
  <template v-if="run.converged&&tests.length">
   <label>选择留出记录<select v-model="target"><option v-for="s in tests" :key="s.id" :value="s.id">{{s.name}}</option></select></label>
   <RouterLink :to="{path:'/agent',query:{source:target,model:run.id}}">带入自主研究 <ArrowUpRight/></RouterLink>
  </template>
 </template>
 <template v-else><h2>第一次训练怎么做？</h2><p>保留默认的轴承数据和随机森林，点击“开始训练”。平台会从原始信号提取特征，再用没有参加训练的记录测试模型。</p><p>训练后，先看哪些类别容易混淆，再检查数据划分。想比较算法时，保持测试数据与窗口长度一致，只更换模型。</p></template>
 </section></div>
 <details class="archives"><summary>训练历史 · {{history.length}} 次</summary>
 <button @click="refresh" :disabled="!!busy">刷新记录</button><p v-if="historyError">{{historyError}}</p>
 <button v-for="r in history" :key="r.id" @click="execute('load',r.id)" :disabled="!!busy">{{r.created.slice(0,16).replace('T',' ')}} · {{title(r.config)}} · F1 {{pct(r.metrics.macro_f1)}}</button></details>
</div>
</template>
