import {ref} from 'vue'
export type Hit={title:string;page:number;text:string}
type Library={files:{title:string;pages:number;kind:string}[];chunks:number}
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
