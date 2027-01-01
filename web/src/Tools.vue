<script setup lang="ts">
import {computed,ref} from 'vue'
import {ArrowRight,Search,ArrowUpRight} from 'lucide-vue-next'
const groups=[
 ['科研工作台','workbench:自主研究','workflow:手动工作流','casework:案例工单'],
 ['知识问答','chat:智能问答','kb:文献检索','papers:文献管理','graphview:文献关联图','history:问答记录'],
 ['数据与信号','datasets:数据管理','signalview:信号处理','agent:自动诊断','detect:故障检测'],
 ['模型实验','training:模型训练','experiment:轴承实验','marine:柴油机实验'],
 ['科研成果','researchcenter:科研中心','researchreport:科研报告','reports:报告记录'],
 ['评估与系统','rageval:检索评估','answereval:答案评估','settings:模型与服务','maintenance:维护','releaseguide:使用指南']
]
const query=ref('')
const classic=ref(false)
const routes:Record<string,string>={
  workbench:'/agent',chat:'/chat',kb:'/library',signalview:'/signal',training:'/training',
  researchreport:'/reports',rageval:'/quality',answereval:'/quality?tab=answers'
}
const filtered=computed(()=>{
  const term=query.value.trim().toLowerCase()
  return groups.map(([name,...items])=>({
    name,items:items.map(item=>{
      const [key,label]=item.split(':')
      return {key,label,to:classic.value?'':routes[key]}
    }).filter(item=>(name+item.label+item.key+(item.key==='workbench'?'agent':'')).toLowerCase().includes(term))
  })).filter(group=>group.items.length)
})
</script>
<template>
<div class="intro"><div><small>FAULTLAB / TOOLS</small><h1>全部工具</h1></div></div>
<div class="finder">
  <form @submit.prevent><Search/><input type="search" v-model="query" aria-label="搜索工具" placeholder="按名称查找，如信号、报告"/></form>
  <label><input type="checkbox" v-model="classic"/> 全部用经典版打开</label>
</div>
<p v-if="!filtered.length" role="status">没有找到匹配的工具。<button @click="query=''">清空搜索</button></p>
<div class="quick tools">
  <section v-for="group in filtered" :key="group.name"><h2>{{group.name}}</h2>
    <template v-for="item in group.items" :key="item.key">
      <RouterLink v-if="item.to" :to="item.to">{{item.label}}<ArrowRight/></RouterLink>
      <a v-else :href="'/#'+item.key">{{item.label}}<span>经典版 <ArrowUpRight/></span></a>
    </template>
  </section>
</div>
</template>
<style scoped>
.finder,.finder label,.tools span{display:flex;align-items:center;gap:8px}
.finder{margin-top:20px;gap:16px;flex-wrap:wrap}
.finder form{flex:1 1 260px;margin:0;max-width:460px}
.finder input[type=checkbox]{width:auto;flex:none;accent-color:var(--blue)}
.tools span{font-size:12px;color:#63718a;gap:4px}
.tools span svg{width:14px}
.tools a[href^="#"] svg,.finder button{color:var(--blue)}
</style>
