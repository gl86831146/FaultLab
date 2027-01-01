<script setup lang="ts">
import {ArrowUpRight} from 'lucide-vue-next'
const groups=[
 ['科研工作台','workbench:自主研究','workflow:手动工作流','casework:案例工单'],
 ['知识问答','chat:智能问答','kb:文献检索','papers:文献管理','graphview:文献关联图','history:问答记录'],
 ['数据与信号','datasets:数据管理','signalview:信号处理','agent:自动诊断','detect:故障检测'],
 ['模型实验','training:模型训练','experiment:轴承实验','marine:柴油机实验'],
 ['科研成果','researchcenter:科研中心','researchreport:科研报告','reports:报告记录'],
 ['评估与系统','rageval:检索评估','answereval:答案评估','settings:模型与服务','maintenance:维护','releaseguide:使用指南']
]
</script>
<template><div class="intro"><div><small>FAULTLAB / TOOLS</small><h1>全部工具</h1></div></div>
<p>以下功能在经典版打开，使用浏览器后退可返回预览版。</p>
<div class="quick tools"><section v-for="[name,...items] in groups" :key="name"><h2>{{name}}</h2>
<a v-for="item in items" :key="item" :href="'/#'+item.split(':')[0]">{{item.split(':')[1]}}<ArrowUpRight/></a>
</section></div></template>
