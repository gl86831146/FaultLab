import type {Hit} from './api'
export type Source={id:string;label:string;kind:string;channels:{id:string;label:string;unit:string}[]}
export type Model={id:string;name:string;group:string}
export type Row={id:string;question:string;status:string;created:string;source:Source}
export type Observation={
 signal_ok:boolean;signal_rms?:number;signal_count:number;timed:boolean;vmd_converged?:boolean
 model_votes:{label:string;share:number;count:number}[];anomaly_share?:number
 refs_ok:boolean;ref_count:number;ref_documents:number;segment_check_ok:boolean;rms_ratio?:number
}
type Step={evidence_id:string;state:string;error?:string;seconds?:number;output?:{hits?:Hit[];heads?:string[];stats?:[string,string][]}}
type Decision={number:number;action:string;source:string;reason:string;evidence_id:string;review?:Observation;call_id?:string;request_number?:number;remote_note?:string}
export type Run=Omit<Row,'status'> & {
 steps:Step[];channel:Source['channels'][number]
 adaptive:{status:string;max_actions:number;decisions:Decision[];extras:Step[];forecast:{recoverable:boolean}
 remote_attempts:number;remote_stop?:string
 final?:{message:string;issues:string[];limitations:string[]}}
}
export const states:Record<string,string>={ready:'等待继续',running:'执行中',complete:'证据采集完成',needs_review:'需要人工复核',interrupted:'执行中断'}
export const actions:Record<string,string>={signal:'信号分析',model:'模型诊断',refs:'文献检索',signal_check:'异段复查',refs_retry:'改写检索词'}
export const stepLabels:Record<string,string>={done:'已完成',error:'失败',running:'执行中',interrupted:'中断'}
export function summary(action:string,o?:Observation,output?:Step['output']){
 if(!o)return ''
 if(action==='signal'&&o.signal_ok)return [o.timed?'按原时间戳分析':'等间隔采样',o.signal_count+' 点',o.signal_rms!=null?'RMS '+o.signal_rms.toPrecision(5):'',o.vmd_converged===false?'VMD 未收敛':''].filter(Boolean).join(' · ')
 if(action==='model'){
  const share=output?.stats?.find(([label])=>label==='异常点占比')?.[1]
  if(share)return '异常预测占比 '+share+'（非准确率）'
  if(o.anomaly_share!=null)return '异常预测占比 '+(100*o.anomaly_share).toFixed(1)+'%（非准确率）'
  if(o.model_votes?.length)return o.model_votes.map((v,i)=>(output?.heads?.[i+1]||'预测 '+(i+1))+' · '+v.label+'占 '+(100*v.share).toFixed(1)+'%（共 '+v.count+' 窗）').join(' / ')+'，占比不代表置信度'
 }
 if(action==='signal_check'&&o.segment_check_ok)return '已复查另一段信号'+(o.rms_ratio!=null?' · RMS 比值 '+o.rms_ratio:'')
 if(action.startsWith('refs')&&o.refs_ok)return '累计命中 '+o.ref_documents+' 篇文献 · '+o.ref_count+' 个去重页码'
 return ''
}
export async function api<T>(path:string,fields?:Record<string,string|boolean|number>):Promise<T>{
 const body=new FormData()
 for(const [key,value] of Object.entries(fields??{}))body.set(key,String(value))
 const res=await fetch(path,{headers:{'X-Local':'1'},cache:'no-store',...(fields?{method:'POST',body}:{})})
 if(res.status===401||res.status===403)location.replace('/account?next=vue')
 const data=await res.json()
 if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'请求未成功，请刷新任务状态')
 return data
}
export function download(name:string,data:string,type:string){
 const url=URL.createObjectURL(new Blob([data],{type}))
 const a=document.createElement('a')
 a.href=url;a.download=name;a.click()
 setTimeout(()=>URL.revokeObjectURL(url),30000)
}
