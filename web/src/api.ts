import {ref} from 'vue'
type Source={title:string;page:number;text:string}
export type Edge={from:string;to:string;direction:string;relation:string;extraction:string;evidence:Source}
export type Hit=Source & {
  auto_route?:{label:string;reason:string}
  graph_mode?:string
  graph_origin?:string
  graph_path?:Edge[]
  graph_community?:{title:string;matched_entities?:string[];evidence?:Edge}
}
export const modes:Record<string,string>={
  auto:'自动检索',fusion:'多路融合',graph:'图谱检索',
  'graph-local':'图谱 · 局部搜索','graph-global':'图谱 · 全局搜索',semantic:'E5 + 重排序'
}
export function mode(value:unknown){
  return typeof value==='string' && Object.hasOwnProperty.call(modes,value)?value:'auto'
}
type Library={ready:boolean;offline:boolean;files:{title:string;pages:number;kind:string}[];chunks:number}
export const library=ref<Library>()
export const error=ref('')
export async function request<T>(path:string,signal?:AbortSignal):Promise<T>{
  const res=await fetch(path,{signal,cache:'no-store'})
  if(res.status===401 || res.status===403){
    location.replace('/account')
    throw Error('请登录管理员账号')
  }
  if(!res.ok)throw Error('请求失败，请稍后重试（'+res.status+'）')
  return res.json()
}
export async function refresh(){
  error.value=''
  try{library.value=await request<Library>('/library')}
  catch{error.value='文献库连接失败'}
}
export function samples(kind:string,signal:AbortSignal){
  return fetch('/sample/'+kind,{signal}).then(async response=>{
    if(!response.ok)throw Error('样例读取失败')
    const rows=(await response.text()).trim().split(/\r?\n/).slice(1)
    const values=rows.map(row=>Number(row.split(',')[0]))
    if(!values.length||!values.every(Number.isFinite))throw Error('样例格式错误')
    return values
  })
}
