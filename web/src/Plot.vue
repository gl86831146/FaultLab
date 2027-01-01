<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref,watch} from 'vue'
type Curve={x:number[];y:number[]}
type Heat={t_edges:number[];f_edges:number[];db:number[][]}
const props=defineProps<{curve?:Curve;heat?:Heat;title:string;unit:string}>()
const canvas=ref<HTMLCanvasElement>()
const cursor=ref('')
let observer:ResizeObserver
const fmt=(v:number)=>Number(v.toPrecision(5)).toString()
function draw(e?:PointerEvent){
 const el=canvas.value
 if(!el)return
 const w=el.clientWidth,h=el.clientHeight,scale=window.devicePixelRatio||1
 el.width=w*scale;el.height=h*scale
 const ctx=el.getContext('2d')!
 ctx.scale(scale,scale)
 ctx.fillStyle='#ffffff';ctx.fillRect(0,0,w,h)
 const heat=props.heat
 const x=heat?.t_edges??props.curve!.x,y=heat?.f_edges??props.curve!.y
 const xmin=x[0],xmax=x[x.length-1]
 let lo=Math.min(...y),hi=Math.max(...y)
 if(lo===hi){hi+=1;lo-=1}
 const left=59,top=14,width=w-left-20,height=h-top-31
 if(width<=0)return
 const X=(v:number)=>left+width*(v-xmin)/(xmax-xmin||1)
 const Y=(v:number)=>top+height*(hi-v)/(hi-lo)
 ctx.font='11px Segoe UI, sans-serif';ctx.fillStyle='#63718a';ctx.strokeStyle='#e4e9f3'
 const ticks=w<480?3:5
 for(let i=0;i<=ticks;i++){
  const v=i/ticks,px=left+v*width,py=top+v*height
  ctx.beginPath();ctx.moveTo(px,top);ctx.lineTo(px,top+height);ctx.moveTo(left,py);ctx.lineTo(left+width,py);ctx.stroke()
  ctx.textAlign='right';ctx.fillText(fmt(hi-(hi-lo)*v),left-8,py+4,left-10)
  ctx.textAlign='center';ctx.fillText(fmt(xmin+(xmax-xmin)*v),px,top+height+21,Math.max(32,width/ticks-4))
 }
 if(heat){
  heat.db.forEach((row,j)=>row.forEach((v,i)=>{
   const t=Math.max(0,Math.min(1,(v+80)/80))
   ctx.fillStyle='hsl('+(235-t*195)+' 84% '+(13+t*51)+'%)'
   ctx.fillRect(X(x[i]),Y(y[j+1]),X(x[i+1])-X(x[i])+.4,Y(y[j])-Y(y[j+1])+.4)
  }))
 }else{
  ctx.beginPath();ctx.strokeStyle='#345be7';ctx.lineWidth=1.1
  x.forEach((v,i)=>ctx.lineTo(X(v),Y(y[i])))
  ctx.stroke()
 }
 cursor.value=''
 if(!e)return
 const px=Math.min(width,Math.max(0,e.offsetX-left))
 const v=xmin+px/width*(xmax-xmin)
 let i=x.findIndex(t=>t>=v)
 if(i<0)i=x.length-1
 if(heat){
  const freq=hi-(e.offsetY-top)/height*(hi-lo)
  if(freq<lo||freq>hi)return
  const j=Math.max(0,y.findIndex(f=>f>=freq)-1)
  cursor.value=fmt(v)+' s · '+fmt(freq)+' Hz · '+heat.db[j][Math.max(0,i-1)]+' dB'
 }else{
  if(i>0&&v-x[i-1]<x[i]-v)i--
  cursor.value=fmt(x[i])+' '+props.unit+' · '+fmt(y[i])
 }
 ctx.strokeStyle=heat?'#fff':'#52648a';ctx.setLineDash([4,3]);ctx.beginPath()
 ctx.moveTo(left+px,top);ctx.lineTo(left+px,top+height);ctx.stroke()
}
onMounted(()=>{observer=new ResizeObserver(()=>draw());observer.observe(canvas.value!)})
onBeforeUnmount(()=>observer.disconnect())
watch(()=>[props.heat,props.curve],()=>draw(),{flush:'post'})
function save(){
 const a=document.createElement('a')
 draw()
 const image=document.createElement('canvas')
 const source=canvas.value!
 image.width=source.width;image.height=source.height+100
 const ctx=image.getContext('2d')!
 ctx.fillStyle='#fff';ctx.fillRect(0,0,image.width,image.height)
 ctx.fillStyle='#18243d';ctx.font='16px sans-serif'
 ctx.fillText(props.title,16,30,image.width-32)
 ctx.drawImage(source,0,48)
 ctx.fillText(props.heat?'时间 / s · 频率 / Hz · −80 至 0 dB':'横轴 / '+props.unit,16,image.height-20,image.width-32)
 a.download='FaultLab-'+props.title+'.png'
 a.href=image.toDataURL();a.click()
}
</script>
<template>
<div class="plot">
 <div class="row"><b>{{title}}</b><span class="space"></span><button @click="save">保存 PNG</button></div>
 <canvas ref="canvas" :aria-label="title" role="img" @pointermove="draw" @pointerleave="draw()"></canvas>
 <p>{{cursor||(heat?'时间 / s · 频率 / Hz · 颜色由深蓝到黄色对应 −80 至 0 dB':'横轴 / '+unit+' · 移动指针查看数值')}}</p>
</div>
</template>
<style scoped>
.plot{margin-top:16px}
canvas{width:100%;height:260px;display:block;cursor:crosshair}
.plot p{font-size:12px;text-align:center}
</style>
