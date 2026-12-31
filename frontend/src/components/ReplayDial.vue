<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { gsap } from 'gsap'
import { reducedMotion } from '../composables/workspaceMotion'
import type { DrillIndex } from '../domain/drill'
import AppIcon from './AppIcon.vue'

const props=defineProps<{run?:DrillIndex}>()
const emit=defineEmits<{replay:[second:number]}>()
const canvas=ref<HTMLCanvasElement>()
const duration=computed(()=>Math.max(0,Math.floor(props.run?.elapsed_seconds??0)))
const seconds=ref(0)
const motion={value:0}
let observer:ResizeObserver|undefined, sweep:gsap.core.Tween|undefined
const start=Math.PI*.72,arc=Math.PI*1.56
const pad=(n:number)=>String(n).padStart(2,'0')
function time(s:number) {
  return (s>=3600?pad(Math.floor(s/3600))+':':'')+pad(Math.floor(s/60)%60)+':'+pad(s%60)
}
function draw(){
  const surface=canvas.value, ctx=surface?.getContext('2d')
  if(!surface||!ctx||surface.width===0)return
  ctx.setTransform(surface.width/240,0,0,surface.height/240,0,0)
  ctx.clearRect(0,0,240,240)
  ctx.translate(119,130)
  function disk(r:number,fill:string|CanvasGradient) {
    ctx!.beginPath();ctx!.arc(0,0,r,0,Math.PI*2);ctx!.fillStyle=fill;ctx!.fill()
  }
  function ring(r:number,stroke:string,width=.9,from=0,to=Math.PI*2) {
    ctx!.beginPath();ctx!.arc(0,0,r,from,to);ctx!.strokeStyle=stroke;ctx!.lineWidth=width;ctx!.stroke()
  }
  function metal(horizontal:boolean,size:number) {
    const g=horizontal?ctx!.createLinearGradient(-size,0,size,0):ctx!.createLinearGradient(-size,-size,size,size)
    for(const [offset,color] of [[0,'#8b5e32'],[.19,'#ffd998'],[.35,'#fff6c8'],[.56,'#b3844e'],[.71,'#87613d'],[.92,'#e7c489'],[1,'#ffe5a0']] as const)g.addColorStop(offset,color)
    return g
  }
  ctx.save()
  ctx.shadowColor='#011912ab';ctx.shadowBlur=13;ctx.shadowOffsetY=7
  disk(96,'#07241d')
  ctx.restore()
  for(const a of [0,Math.PI/4,-Math.PI/4]) {
    ctx.save();ctx.rotate(a)
    ctx.fillStyle=metal(true,11)
    ctx.fillRect(-5,-109,10,22)
    const width=a?10:14
    const y=a?-114:-121
    ctx.beginPath();ctx.roundRect(-width,y,2*width,14,3);ctx.fill()
    ctx.fillStyle='#79572a87'
    for(let x=2-width;x<width;x+=3)ctx.fillRect(x,y+1,1,12)
    ctx.restore()
  }
  disk(96,metal(false,84));ring(95,'#ffeabe',1)
  disk(90,'#523e28');ring(88,'#fce5ac',1.3)
  const face=ctx.createRadialGradient(-35,-42,2,0,0,90)
  face.addColorStop(0,'#fdf7df');face.addColorStop(.85,'#e8e5ce');face.addColorStop(1,'#b8bea8')
  disk(86,face)
  ring(81,'#b2a989',.7)
  ring(67,'#b2ad91',.8)
  ring(56,'#c9c4ae',.55)
  ctx.fillStyle='#234538'
  for(let i=0;i<=60;i++){
    ctx.save();ctx.rotate(start+arc*i/60)
    const len=i%5===0?9:4
    ctx.fillRect(78-len,-(len===9?1:.48),len,len===9?2:.96)
    ctx.restore()
  }
  ctx.font='600 11px system-ui';ctx.textAlign='center';ctx.textBaseline='middle'
  for(let i=0;i<=4;i++) {
    const a=start+arc*i/4
    ctx.fillText(i*25+'',Math.cos(a)*58,Math.sin(a)*58)
  }
  const theta=start+arc*motion.value
  ctx.lineCap='round'
  ring(82,'#25473842',4,start,start+arc)
  if(duration.value)ring(82,'#cb512e',4,start,theta)
  ctx.fillStyle='#487263'
  ctx.font='650 10px system-ui'
  ctx.fillText('进 度  %',0,32)
  ctx.save();ctx.translate(0,-28)
  ring(16,'#979f84')
  for(let i=0;i<12;i++){ctx.rotate(Math.PI/6);ctx.fillRect(12,-.5,3,1)}
  ctx.rotate(-Math.PI/2+motion.value*Math.PI*7)
  ctx.fillRect(-3,-1,14,2);disk(2,'#2a5948');ctx.restore()
  ctx.save();ctx.rotate(theta)
  ctx.shadowColor='#40271466';ctx.shadowBlur=3;ctx.shadowOffsetY=2
  ctx.fillStyle='#b6341a';ctx.beginPath()
  ctx.moveTo(-18,-2);ctx.lineTo(0,-3);ctx.lineTo(71,0);ctx.lineTo(0,3);ctx.lineTo(-18,2);ctx.closePath();ctx.fill()
  ctx.restore()
  disk(7,'#243f34');disk(4,metal(false,3))
  ctx.fillStyle='#1c4338';ctx.beginPath();ctx.roundRect(-23,43,46,19,4);ctx.fill()
  ctx.fillStyle='#fff6d6';ctx.font='650 12px system-ui';ctx.fillText(duration.value?Math.round(motion.value*100)+'%':'—',0,53)
}
function resize(){
  if(!canvas.value)return
  const size=Math.ceil(canvas.value.clientWidth*Math.min(2.5,Math.max(1.5,devicePixelRatio)))
  canvas.value.width=canvas.value.height=size
  draw()
}
function reset(){
  sweep?.kill()
  seconds.value=duration.value
  const value=duration.value?1:0
  if(reducedMotion()){motion.value=value;draw();return}
  sweep=gsap.fromTo(motion,{value:0},{value,duration:.82,ease:'power3.out',onUpdate:draw})
}
function seek(s:number) {
  if(!duration.value)return
  sweep?.kill()
  seconds.value=Math.min(duration.value,Math.max(0,Math.round(s)))
  motion.value=seconds.value/duration.value
  draw()
}
function drag(e:PointerEvent){
  const c=canvas.value
  if(!duration.value||!c||!e.isPrimary)return
  if(e.type==='pointerdown'){if(e.button!==0)return;c.setPointerCapture(e.pointerId)}
  else if(!c.hasPointerCapture(e.pointerId))return
  const b=c.getBoundingClientRect()
  const x=(e.clientX-b.left)*240/b.width-119,y=(e.clientY-b.top)*240/b.height-130
  if(Math.hypot(x,y)<10)return
  let angle=(Math.atan2(y,x)-start+2*Math.PI)%(2*Math.PI)
  if(angle>arc)angle=angle>Math.PI+arc/2?0:arc
  seek(angle*duration.value/arc)
}
function key(e:KeyboardEvent) {
  const targets:Record<string,number>={Home:0,End:duration.value,ArrowRight:seconds.value+1,ArrowUp:seconds.value+1,ArrowDown:seconds.value-1,ArrowLeft:seconds.value-1,PageUp:seconds.value+10,PageDown:seconds.value-10}
  if(targets[e.key]!==undefined){e.preventDefault();seek(targets[e.key])}
}
watch(()=>[props.run?.id,duration.value],reset)
onMounted(()=>{observer=new ResizeObserver(resize);observer.observe(canvas.value!);resize();reset()})
onBeforeUnmount(()=>{observer?.disconnect();sweep?.kill()})
</script>
<template>
  <aside class="review-dial" aria-label="复盘时间定位">
    <div>
      <span><AppIcon name="history" :size="16"/>回放定位</span>
      <strong :title="run?.name">{{run?.name??'暂无演练'}}</strong>
      <time>{{time(seconds)}}<small> / {{time(duration)}}</small></time>
      <button v-if="run" type="button" @click="emit('replay',seconds)">从这里回放 <AppIcon name="arrowRight" :size="16"/></button>
    </div>
    <canvas ref="canvas" role="slider" :tabindex="duration?0:-1" aria-label="回放起点" aria-valuemin="0" :aria-valuemax="duration" :aria-valuenow="seconds" :aria-valuetext="time(seconds)"
      :aria-disabled="!duration" title="拖动表针定位，方向键微调一秒" @pointerdown="drag" @pointermove="drag" @keydown="key"/>
  </aside>
</template>
<style scoped>
.review-dial { container-type:inline-size; min-width:0; isolation:isolate; position:relative; border-radius:13px; overflow:hidden; background:radial-gradient(ellipse at 75% 25%,#366955,#153b32 65%,#0e2d26); color:#fff8e7; display:grid; grid-template-columns:minmax(0,1fr) 48%; align-items:center; }
.review-dial::before { content:""; position:absolute; inset:0; background:url('/assets/patterns/history.svg') right bottom / 100% auto no-repeat; color-scheme:dark; opacity:.15; z-index:-1; }
.review-dial>div { display:grid; gap:8px; padding:15px 0 15px clamp(15px,4.4cqw,26px); min-width:0; }
.review-dial span { font-size:14px; color:#bbe3cf; display:flex; gap:7px; align-items:center; }
.review-dial strong { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; font-size:clamp(16px,4.2cqw,20px); line-height:1.4; text-wrap:pretty; overflow-wrap:anywhere; }
.review-dial time { font:650 clamp(21px,6cqw,30px)/1.3 system-ui,sans-serif; font-variant-numeric:tabular-nums; }
.review-dial small { font-size:13px; color:#bbd0c5; font-weight:450; white-space:nowrap; }
.review-dial canvas { width:100%; aspect-ratio:1; display:block; min-width:0; max-height:225px; max-width:225px; justify-self:center; touch-action:none; }
.review-dial canvas[aria-disabled=false] { cursor:grab; }
.review-dial canvas:active { cursor:grabbing; }
.review-dial canvas:focus-visible { outline:2px solid #ffdc97; outline-offset:-7px; border-radius:32px; }
.review-dial button { color:#193e30; font-size:14px; background:#cce9d7; border:0; padding:9px 12px; min-height:38px; display:inline-flex; gap:7px; align-items:center; justify-self:start; border-radius:7px; font-weight:600; }
.review-dial button:hover { background:#f2f4df; }
@container(max-width:350px){.review-dial small{display:block}.review-dial>div{gap:5px}}
</style>
