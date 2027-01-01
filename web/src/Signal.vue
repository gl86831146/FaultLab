<script setup lang="ts">
import {computed,ref,shallowRef,onMounted,watch} from 'vue'
import {ArrowUpRight,Activity} from 'lucide-vue-next'
import {api,download,type Source} from './agent'
import Plot from './Plot.vue'
import './lab.css'
type Curve={x:number[];y:number[];peaks?:number[][]}
type Result={wave:Curve;fft?:Curve;envelope?:Curve;timed:boolean;stats:[string,number|null][];start:number;count:number;total:number;fs:number;meta:{source:string;unit:string;channel:string;note:string};stft?:{t_edges:number[];f_edges:number[];db:number[][]};vmd?:{modes:Curve[];centers:number[];converged:boolean;count:number}}
const catalog=ref<Source[]>([]),source=ref(''),channel=ref(''),file=ref<File>()
const col=ref(1),fs=ref<number>(),start=ref(0),count=ref(4096),windowSize=ref(512),lo=ref(0),hi=ref(0),vmd=ref(false),k=ref(3),alpha=ref(2000)
const active=ref('wave'),result=shallowRef<Result>(),busy=ref(false),error=ref(''),warning=ref(''),used=ref('')
const item=computed(()=>catalog.value.find(s=>s.id===source.value))
const timed=computed(()=>item.value?.kind==='diesel')
const upload=computed(()=>source.value==='upload')
watch(source,()=>{
 const channels=item.value?.channels??[]
 channel.value=(channels.find(c=>c.label.includes('Compressor Filter Loss'))??channels[0])?.id??''
 start.value=0;lo.value=0;hi.value=0;vmd.value=false;file.value=undefined;result.value=undefined
},{flush:'sync'})
onMounted(async()=>{
 try{
  const data=await api<{sources:Source[];warning:string}>('/signal/catalog')
  catalog.value=data.sources;warning.value=data.warning
  source.value=data.sources.find(s=>s.id==='cwru-106')?.id??data.sources[0]?.id??'upload'
 }catch{source.value='upload';error.value='公开数据目录暂不可用'}
})
const tabs=computed(()=>{
 const t:Record<string,string>={wave:'时域波形'}
 if(result.value&&!result.value.timed)Object.assign(t,{fft:'FFT 频谱',envelope:'包络谱',stft:'时频图'})
 result.value?.vmd?.modes.forEach((_,i)=>t['mode'+i]='模态 '+(i+1))
 return t
})
const curve=computed(()=>{
 const r=result.value
 if(!r||active.value==='stft')return
 if(active.value.startsWith('mode'))return r.vmd?.modes[Number(active.value.slice(4))]
 return r[active.value as 'wave'|'fft'|'envelope']
})
const spectral=computed(()=>['fft','envelope'].includes(active.value))
const parameters=computed(()=>JSON.stringify([source.value,channel.value,start.value,count.value,fs.value,col.value,windowSize.value,lo.value,hi.value,vmd.value,k.value,alpha.value]))
async function analyze(){
 if(busy.value)return
 busy.value=true;error.value=''
 try{
  const body=new FormData()
  if(upload.value){
   if(!file.value||file.value.size>16*1024*1024||!fs.value||!Number.isInteger(col.value)||col.value<1)throw Error('请选择不超过 16 MB 的文件，填写列号与真实采样率。')
   body.set('file',file.value)
  }
  const values={source:source.value,channel:upload.value?col.value-1:channel.value,fs:upload.value?fs.value:0,start:start.value,count:count.value,window:windowSize.value,lo:lo.value,hi:hi.value,vmd:vmd.value,k:k.value,alpha:alpha.value}
  for(const [key,value] of Object.entries(values))body.set(key,String(value))
  const response=await fetch('/signal/analyze',{method:'POST',body,headers:{'X-Local':'1'}})
  if([401,403].includes(response.status))location.replace('/account?next=vue')
  const data=await response.json()
  if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'请核对数字参数和文件格式')
  active.value='wave';result.value=data;used.value=parameters.value
 }catch(e){error.value=e instanceof Error?e.message:'分析失败';result.value=undefined}
 finally{busy.value=false}
}
function save(){
 const c=curve.value!
 download('FaultLab-'+active.value+'.csv',(spectral.value?'frequency_hz':'time_s')+',value\n'+c.x.map((x,i)=>x+','+c.y[i]).join('\n'),'text/csv')
}
</script>
<template>
<div class="lab">
<div class="intro"><div><small>FAULTLAB / SIGNAL</small><h1>信号分析</h1></div><a href="/#signalview">经典版与特征频率计算 <ArrowUpRight/></a></div>
<div class="lab-grid">
<section><h2>数据与采样</h2>
<fieldset :disabled="busy||!source">
<label>选择记录<select v-model="source"><option v-for="s in catalog" :value="s.id" :key="s.id">{{s.kind==='bearing'?'轴承':'柴油机'}} · {{s.label}}</option><option value="upload">本地文件 · CSV / XLSX</option></select></label>
<p v-if="warning">{{warning}}</p>
<template v-if="upload">
<label>含表头的等间隔信号，限 16 MB<input type="file" accept=".csv,.xlsx" @change="file=($event.target as HTMLInputElement).files?.[0];result=undefined"></label>
<div class="pair"><label>列号（从 1 起）<input type="number" min="1" v-model.number="col"></label><label>采样率 / Hz<input type="number" min="0" v-model.number="fs"></label></div>
</template>
<label v-else>通道<select v-model="channel"><option v-for="c in item?.channels" :key="c.id" :value="c.id">{{c.label}} / {{c.unit}}</option></select></label>
<div class="pair"><label>起点（从 0 起）<input type="number" min="0" v-model.number="start"></label><label>片段点数<input type="number" min="64" max="65536" v-model.number="count"></label></div>
<p v-if="timed">柴油机按原始时间戳绘制趋势，不做等间隔频谱分析。</p>
<details v-else><summary>频域与分解设置</summary>
<label>时频分析窗长<select v-model="windowSize"><option v-for="n in [128,256,512,1024,2048]" :key="n" :value="n">{{n}}</option></select></label>
<p>包络带通范围，两个值均为 0 时关闭。</p>
<div class="pair"><label>下限 / Hz<input type="number" v-model.number="lo"></label><label>上限 / Hz<input type="number" v-model.number="hi"></label></div>
<label><input type="checkbox" v-model="vmd"> 启用 VMD 分解（最多 8192 点）</label>
<div v-if="vmd" class="pair"><label>模态数<select v-model="k"><option v-for="n in [2,3,4,5]" :key="n" :value="n">{{n}}</option></select></label><label>惩罚系数<input type="number" v-model.number="alpha"></label></div>
</details>
<button class="run" @click="analyze" :disabled="!source"><Activity/>{{busy?'正在计算…':'开始分析'}}</button>
</fieldset>
<p v-if="error" role="alert">{{error}}</p>
</section>
<section>
<template v-if="result">
<h2>{{result.meta.source}} · {{result.meta.channel}}</h2>
<p>起点 {{result.start}} · {{result.count}} / {{result.total}} 点 · {{result.timed?'原始时间戳':result.fs+' Hz'}}</p>
<p v-if="parameters!==used" role="alert">参数已更改，下方仍是上次结果。请重新分析。</p>
<div class="choices"><button v-for="(name,key) in tabs" :key="key" :aria-pressed="active===key" @click="active=String(key)">{{name}}</button></div>
<Plot v-if="curve" :curve="curve" :title="tabs[active]+' · '+result.meta.unit" :unit="spectral?'Hz':active.startsWith('mode')?'s（相对片段起点）':'s'"/>
<Plot v-else-if="active==='stft'&&result.stft" :heat="result.stft" title="STFT 时频图" unit="s"/>
<p v-if="curve?.peaks?.length">主要峰值 / Hz　{{curve.peaks.map(p=>p[0].toFixed(2)).join('　')}}</p>
<p v-if="result.vmd">VMD {{result.vmd.converged?'已收敛':'未收敛，请勿据此判断故障'}} · 前 {{result.vmd.count}} 点 · 中心频率 {{result.vmd.centers.map(x=>x.toFixed(1)).join(' / ')}} Hz</p>
<div class="metrics"><div v-for="[label,v] in result.stats" :key="label"><p>{{label}}</p><b>{{v==null?'—':Number(v.toPrecision(5))}}</b></div></div>
<p>{{result.meta.note}}</p>
<button v-if="curve" @click="save">导出绘图点 CSV</button>
</template>
<template v-else><h2>从一段波形开始</h2><p>选择公开记录，点击“开始分析”。先观察幅值随时间的变化，再查看频谱中的主要峰值。峰值本身不能确定故障类型。</p><p>已有自己的数据？在记录列表末尾选择本地文件，填写信号所在列及采样率。</p></template>
</section>
</div></div>
</template>
