import type { Hit } from './api'

export type Answer={answer:string; hits:Hit[]; audit:{state:string;finish_reason:string|null};model?:string}
export const labels:Record<string,string>={
  numbering_valid:'引用编号已核验，请核对原文',
  model_abstention:'模型提示证据不足',
  no_hits:'未命中文献，未调用模型',
  missing_refs:'缺少引用',invalid_refs:'引用无效',empty:'回答为空',incomplete:'未完整生成'
}

type Packet={type:'sources';hits:Hit[]}|{type:'delta';text:string}|{type:'final';result:Answer}|{type:'error';message:string}

export async function ask(question:string,strategy:string,signal:AbortSignal,
  onSources:(items:Hit[])=>void,onDelta:(s:string)=>void):Promise<Answer>{
  const body=new FormData()
  body.set('q',question)
  const response=await fetch('/ask/stream?'+new URLSearchParams({strategy}),{
    method:'POST',headers:{'X-Local':'1'},body,signal
  })
  if(response.status===401||response.status===403)location.replace('/account?next=vue')
  if(!response.ok){
    const detail=(await response.json().catch(()=>({}))).detail
    throw Error(typeof detail==='string'?detail:'服务暂时不可用，请稍后重试')
  }
  if(!response.body)throw Error('未收到回答')
  const reader=response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer=''
  try{
    while(true){
      const {done,value}=await reader.read()
      buffer+=value??''
      const lines=buffer.split('\n')
      buffer=done?'':lines.pop()!
      for(const line of lines){
        if(!line.trim())continue
        const packet:Packet=JSON.parse(line)
        if(packet.type==='sources')onSources(packet.hits)
        else if(packet.type==='delta')onDelta(packet.text)
        else if(packet.type==='error')throw Error(packet.message)
        else if(packet.type==='final'&&packet.result.audit?.state)return packet.result
        else throw Error('返回格式异常，请重新提问')
      }
      if(done)throw Error('连接中断，未收到最终核验结果')
    }
  }finally{await reader.cancel().catch(()=>{})}
}
