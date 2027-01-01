<script setup lang="ts">
import {ref,onMounted,watch} from 'vue'
import {request,library,type Hit} from './api'
import Evidence from './Evidence.vue'
import {ArrowUpRight} from 'lucide-vue-next'
import './records.css'
type User={id:number;name:string;owner:boolean;ai:boolean}
type Data={papers:{name:string;created:number}[];turns:{question:string;answer:string;refs:Hit[];created:number}[]}
const user=ref<User>(),data=ref<Data>(),busy=ref(false),message=ref(''),error=ref('')
const file=ref<HTMLInputElement>(),query=ref(''),consent=ref(false),answer=ref(''),hits=ref<Hit[]>([])
watch(query,()=>{consent.value=false;answer.value='';hits.value=[]})
const date=(n:number)=>new Date(n*1000).toLocaleDateString('zh-CN')
async function personal<T>(action:string,body?:FormData):Promise<T>{
 const r=await fetch('/account/'+action,{headers:{'X-Local':'1','X-Account':String(user.value!.id)},cache:'no-store',...(body?{method:'POST',body}:{})})
 const result=await r.json()
 if(!r.ok){
  if(r.status===401||r.status===409&&result.detail?.includes('账号已切换')){data.value=undefined;location.replace('/account')}
  throw Error(typeof result.detail==='string'?result.detail:'操作失败')
 }
 return result
}
async function act(name:'load'|'paper'|'search'|'ask'|'logout'){
 if(busy.value)return
 busy.value=true;error.value='';message.value=''
 const fd=new FormData()
 try{
  if(name==='load')user.value=(await request<{user?:User}>('/account/status')).user
  if(!user.value)return
  if(name==='logout'){
   await personal(name,fd);localStorage.setItem('fl-auth-event',String(Date.now()));location.replace('/account');return
  }
  if(name==='paper'){
   const f=file.value?.files?.[0]
   if(!f||f.size>10000000)throw Error('请选择不超过 10 MB 的文档')
   fd.set('file',f);await personal(name,fd);file.value!.value=''
   message.value='已导入个人文献库';hits.value=[];answer.value=''
  }
  if(name==='search'||name==='ask'){
   if(!query.value.trim()||name==='ask'&&!consent.value)return
   fd.set('q',query.value.trim())
   if(name==='ask')fd.set('consent','1')
   hits.value=[];answer.value=''
   const result=await personal<{hits:Hit[];answer?:string}>(name,fd)
   hits.value=result.hits;answer.value=result.answer??''
   message.value='命中 '+hits.value.length+' 条个人文献片段'
  }
  if(name!=='search')data.value=await personal<Data>('data')
 }catch(e){error.value=String(e)}finally{busy.value=false;consent.value=false}
}
onMounted(()=>act('load'))
</script>
<template>
<div class="records lab">
 <div class="intro"><div><small>FAULTLAB / PERSONAL</small><h1>个人空间</h1></div><a href="/account">账号管理 <ArrowUpRight/></a></div>
 <p v-if="error" role="alert">{{error}}</p>
 <p role="status">{{busy?'处理中…':message}}</p>
 <div v-if="!user&&!busy"><a href="/account">登录或启用个人账号 →</a></div>
 <template v-if="user">
 <div class="lab-grid">
  <section><div class="row"><h2>{{user.name}}</h2><span class="space"></span><button :disabled="busy" @click="act('logout')">退出登录</button></div>
   <p>个人文献 · {{data?.papers.length??0}} / 30 篇。与科研工作台分开存储，仅保存提取文本。</p>
   <label>文本型 PDF、TXT 或 Markdown<input :disabled="busy" type="file" accept=".txt,.md,.pdf" ref="file"></label>
   <p>每份不超过 10 MB、50 万字。</p>
   <button class="run" :disabled="busy" @click="act('paper')">导入个人文献</button>
   <div class="scroll"><p v-for="p in data?.papers" :key="p.name">{{p.name}} · {{date(p.created)}}</p></div>
  </section>
  <section><h2>在个人文献中查找</h2>
   <textarea aria-label="个人文献问题" v-model="query" rows="4" maxlength="500" :disabled="busy" placeholder="输入问题或关键词"></textarea>
   <label v-if="user.ai&&library?.ready&&!library.offline"><input type="checkbox" v-model="consent" :disabled="busy||!query.trim()"> 同意本次将问题与命中片段发送给 DeepSeek，可能产生费用。</label>
   <div class="choices"><button :disabled="busy||!query.trim()" @click="act('search')">检索个人文献</button>
   <button v-if="user.ai" :disabled="busy||!query.trim()||!consent" @click="act('ask')">DeepSeek 问答</button></div>
   <p v-if="answer" class="answer">{{answer}}</p><Evidence v-if="hits.length" :hits="hits" expanded/>
  </section>
 </div>
 <section><h2>最近问答</h2><p>仅显示本账号最近 50 条个人文献问答。</p>
  <details v-for="(t,i) in data?.turns" :key="i"><summary>{{date(t.created)}} · {{t.question}}</summary><p class="answer">{{t.answer}}</p><Evidence :hits="t.refs"/></details>
 </section>
 </template>
</div>
</template>
