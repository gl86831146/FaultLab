<script setup lang="ts">
import {ref,onMounted,watch} from 'vue'
import {useRoute} from 'vue-router'
import {ClipboardCheck,SlidersHorizontal,Workflow,Activity,LayoutDashboard,LibraryBig,Blocks,PanelLeft,ArrowUpRight,CircleUserRound,MessagesSquare,ChartNoAxesCombined,BookOpenText} from 'lucide-vue-next'
import {refresh,error,library} from './api'
const route=useRoute()
const open=ref(false)
watch(()=>route.path,()=>open.value=false)
onMounted(()=>{
  refresh()
  window.addEventListener('storage',e=>{if(e.key==='fl-auth-event')location.reload()})
  window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
})
</script>
<template>
<div class="frame" :class="{open}" @keydown.esc="open=false">
  <button v-if="open" class="shade" aria-label="关闭菜单" @click="open=false"></button>
  <aside id="navigation">
    <div class="brand"><Activity/>FaultLab</div>
    <nav @click="open=false">
      <small>工作空间</small>
      <RouterLink to="/"><LayoutDashboard/>科研工作台</RouterLink>
      <RouterLink to="/agent"><Workflow/>自主研究</RouterLink>
      <RouterLink to="/chat"><MessagesSquare/>智能问答</RouterLink>
      <RouterLink to="/library"><LibraryBig/>文献检索</RouterLink>
      <RouterLink to="/signal"><ChartNoAxesCombined/>信号处理</RouterLink>
      <RouterLink to="/training"><SlidersHorizontal/>模型训练</RouterLink>
      <RouterLink to="/reports"><BookOpenText/>实验与报告</RouterLink>
      <RouterLink to="/quality"><ClipboardCheck/>质量评估</RouterLink>
      <RouterLink to="/tools"><Blocks/>全部工具</RouterLink>
    </nav>
    <div class="foot"><a href="/#workbench">返回经典版 <ArrowUpRight/></a><span>FaultLab V2.0 · Vue 预览</span></div>
  </aside>
  <div class="body">
    <header><button class="menu" aria-label="导航" aria-controls="navigation" :aria-expanded="open" @click="open=!open"><PanelLeft/></button>
    <b>{{route.meta.title}}</b><span class="space"></span>
    <span v-if="!error" class="status">{{library?'本地服务已连接':'正在连接'}}</span>
    <RouterLink to="/personal"><CircleUserRound/>个人空间</RouterLink></header>
    <main><button v-if="error" @click="refresh">{{error}} · 重试</button><RouterView/></main>
  </div>
</div>
</template>
