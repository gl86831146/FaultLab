<script setup lang="ts">
import {nextTick} from 'vue'
import type {Hit} from './api'
const props=defineProps<{hits:Hit[];expanded?:boolean}>()
function edges(h:Hit){
  return h.graph_community?.evidence?[h.graph_community.evidence]:(h.graph_path??[])
}
const blocks:Record<number,HTMLDetailsElement>={}
async function reveal(id:number){
  await nextTick()
  const block=blocks[id]
  if(block){block.open=true;block.scrollIntoView({block:'nearest'});block.querySelector('summary')?.focus({preventScroll:true})}
}
defineExpose({reveal})
</script>
<template>
<div class="evidence">
 <p v-if="props.hits[0]?.auto_route" class="route">{{hits[0].auto_route?.label}} · {{hits[0].auto_route?.reason}}</p>
 <article v-for="(h,i) in hits" :key="i">
  <details :ref="el=>{if(el)blocks[i+1]=el as HTMLDetailsElement}" :open="expanded">
   <summary>[{{i+1}}] {{h.title}} · 第 {{h.page}} 页
    <span v-if="h.graph_community">社区证据</span>
    <span v-else-if="h.graph_path?.length">图谱 · {{h.graph_path.length}} 跳</span>
    <span v-else-if="h.graph_mode">融合保留</span>
   </summary>
   <div v-if="h.graph_community" class="theme">{{h.graph_community.title}} · {{h.graph_community.matched_entities?.join('、')}}</div>
   <div v-for="(step,j) in edges(h)" :key="j" class="edge">
    <b>{{step.from}}</b> {{step.relation}} {{step.direction==='reverse'?'←':step.direction==='undirected'?'↔':'→'}} <b>{{step.to}}</b>
    <details v-if="step.evidence"><summary>查看关系原文 · {{step.extraction==='co_mention'?'同句共现，不代表因果':'规则提取，待复核'}}</summary>
     <p>{{step.evidence.title}} · 第 {{step.evidence.page}} 页</p><p>{{step.evidence.text}}</p>
    </details>
   </div>
   <p>{{h.text}}</p>
  </details>
 </article>
</div>
</template>
<style scoped>
.evidence{min-width:0;overflow-wrap:anywhere}
article{margin:0;padding:14px 0}
summary{cursor:pointer;font-weight:600;line-height:1.9}
summary span,.theme,.route{color:#355bb8;font-size:12px}
.route,.theme{padding:10px 0}
summary span{margin-left:7px;white-space:nowrap}
.edge{padding:12px;background:#f3f6fe;border-radius:8px;margin:10px 0;color:#3159ae}
.edge summary{font-weight:400;font-size:12px;color:#53617c}
</style>
