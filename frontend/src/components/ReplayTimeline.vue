<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { gsap } from 'gsap'
import type { DrillEvent } from '../domain/drill'
import { reducedMotion } from '../composables/workspaceMotion'
import { elapsedClock as time } from '../domain/displayTime'
import AppIcon from './AppIcon.vue'

const props=defineProps<{ events:DrillEvent[]; duration:number; at:number; playing:boolean; loading:boolean }>()
const emit=defineEmits<{seek:[second:number]; play:[]}>()
const canvas=ref<HTMLCanvasElement>()
const hover=ref<number>()
const position=computed(()=>props.duration>0 ? Math.min(1, props.at/props.duration) : 0)
const peak=ref(1)
const intro={scale:1}
let reveal:gsap.core.Tween|undefined
let size:ResizeObserver|undefined
let frame=0
let width=0,height=0
let inside=0
type Bin={received:number; recorded:number}
let bins=new Map<number,Bin>()


const ratio=(second:number)=>props.duration ? second/props.duration : 0
const preview=computed(()=>{
  if(hover.value==null)return ''
  const s=hover.value
  let count=0
  for(const event of props.events)if(event.elapsed_seconds===s)count++
  return time(s)+(count?' · '+count+' 条记录':'')
})
function track(e:PointerEvent){
  if(!props.duration){ hover.value=undefined;return }
  const box=(e.currentTarget as HTMLInputElement).getBoundingClientRect()
  const part=(e.clientX-box.left-8)/Math.max(1,box.width-16)
  hover.value=Math.round(Math.min(1,Math.max(0,part))*props.duration)
}

// Group neighbouring seconds only when they would occupy the same six pixels.
// A tall bar is a busy moment, never a synthetic pulse or a risk score.
function layout(){
  const surface=canvas.value
  if(!surface||!surface.clientWidth)return
  const scale=Math.min(devicePixelRatio,2)
  width=surface.clientWidth
  height=surface.clientHeight
  inside=Math.max(1,width-16)
  surface.width=Math.round(width*scale)
  surface.height=Math.round(height*scale)
  surface.getContext('2d')?.scale(scale,scale)
  const n=Math.max(1,Math.min(props.duration,Math.floor(inside/6)))
  bins=new Map()
  let max=1
  for(const event of props.events){
    if(event.elapsed_seconds>props.duration||event.elapsed_seconds<0)continue
    const x=Math.round(ratio(event.elapsed_seconds)*n)*inside/n
    const bucket=bins.get(x)??{received:0,recorded:0}
    if(event.event_type==='command.accepted')bucket.received++
    else bucket.recorded++
    max=Math.max(max,bucket.received+bucket.recorded)
    bins.set(x,bucket)
  }
  peak.value=max
  schedule()
}
function schedule(){
  if(!frame)frame=requestAnimationFrame(draw)
}
function draw(){
  frame=0
  const ctx=canvas.value?.getContext('2d')
  if(!ctx)return
  const line=height-22
  const active=inside*position.value
  ctx.clearRect(0,0,width,height)
  ctx.save()
  ctx.translate(8,0)
  ctx.font='12px ui-monospace, Consolas, monospace'
  ctx.textBaseline='bottom'
  // Use whole-second ticks even for a one-second or empty drill.
  const labels=Math.max(1,Math.min(props.duration,Math.floor(inside/87)))
  for(let i=0;i<=labels;i++){
    if(!props.duration&&i>0)break
    const second=Math.round(i*props.duration/labels)
    const x=ratio(second)*inside
    ctx.fillStyle='#a9c9bc'
    ctx.textAlign=i===0?'left':i===labels?'right':'center'
    ctx.fillText(time(second),x,height-1)
    ctx.fillStyle='#d5eddf55'
    ctx.fillRect(x,line+2,1,4)
  }
  for(let x=0;x<inside;x+=8){
    ctx.fillStyle=x<=active?'#98d1b882':'#b1cec13d'
    ctx.fillRect(Math.round(x),line-(x%40===0?8:4),1, x%40===0?7:3)
  }
  for(const [x,b] of bins){
    const total=b.recorded+b.received
    const h=(8+(line-13)*Math.sqrt(total/peak.value))*intro.scale
    const pivot=h*b.recorded/total
    ctx.fillStyle='#78d6aa'
    ctx.fillRect(x-2.2,line-pivot,4.4,pivot)
    ctx.fillStyle='#f6b770'
    ctx.fillRect(x-2.2,line-h,4.4,h-pivot)
  }
  ctx.fillStyle='#587668'
  ctx.fillRect(0,line,inside,2)
  ctx.fillStyle='#97e2ba'
  ctx.fillRect(0,line,active,2)
  if(hover.value!=null){
    ctx.fillStyle='#ffebb185'
    ctx.fillRect(inside*ratio(hover.value),2,1,line)
  }
  ctx.fillStyle='#fffbdf'
  ctx.fillRect(active-1,1,2,line)
  ctx.beginPath()
  ctx.moveTo(active-5.5,1)
  ctx.lineTo(active+5.5,1)
  ctx.lineTo(active+5.5,7)
  ctx.lineTo(active,12)
  ctx.lineTo(active-5.5,7)
  ctx.closePath()
  ctx.fill()
  ctx.restore()
}
onMounted(()=>{
  size=new ResizeObserver(layout)
  if(canvas.value)size.observe(canvas.value)
  if(!reducedMotion())reveal=gsap.fromTo(intro,{scale:0},{scale:1,ease:'power2.out',duration:.55,onUpdate:schedule})
  layout()
})
onBeforeUnmount(()=>{reveal?.kill();size?.disconnect();cancelAnimationFrame(frame)})
watch([()=>props.duration,()=>props.events],layout)
watch([position,hover],schedule)
</script>

<template>
 <footer class="atlas-replay__timeline" :aria-busy="loading" aria-label="历史快照时间线">
  <div class="transport">
    <button :disabled="loading" aria-label="回到开始" title="回到开始" @click="emit('seek',0)"><AppIcon name="back"/></button>
    <button class="play" :disabled="!duration" :aria-label="playing?'暂停复盘':'播放复盘'" @click="emit('play')">
      <AppIcon :name="playing?'pause':'play'"/>
    </button>
    <button :disabled="loading" aria-label="向前十秒" title="向前十秒" @click="emit('seek',Math.min(duration,at+10))">
      <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
       <path d="M20.5 10a9 9 0 1 1-4.8-5.7L19 6m0-5v5h-5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
       <text x="12" y="16" font-size="10" font-weight="600" text-anchor="middle" fill="currentColor">10</text>
      </svg>
    </button>
  </div>
  <div class="timeline-readout">
    <div><b>{{time(at)}}</b> / {{time(duration)}}</div>
    <small>{{loading?'正在读取历史现场':playing?'1.0 × · 回放中':'事件时间线'}}</small>
  </div>
  <div class="timeline-track">
    <canvas ref="canvas" aria-hidden="true"/>
    <input type="range" aria-label="复盘时刻" :aria-valuetext="time(at)" min="0" :max="duration" :value="at" :disabled="!duration"
      @pointermove="track" @pointerleave="hover=undefined" @pointercancel="hover=undefined" @input="emit('seek',Number(($event.target as HTMLInputElement).value))"/>
    <span v-if="hover!=null" aria-hidden="true" class="timeline-hint" :style="{left:'clamp(62px, '+ratio(hover)*100+'%, 100% - 62px)'}">{{preview}}</span>
  </div>
  <div class="timeline-key"><span>现场记录</span><span>指令回执</span></div>
 </footer>
</template>

<style scoped>
.atlas-replay__timeline {
  display:grid; grid-template-columns:auto auto minmax(0,1fr) auto; align-items:center; gap:clamp(14px,1.65vw,30px);
  padding:12px var(--field-pad); background:var(--field-surface); border:1px solid var(--field-line); border-radius:12px;
  color:var(--field-muted); font-size:14px; font-variant-numeric:tabular-nums;
}
.transport { display:flex; align-items:center; gap:6px; }
.atlas-replay__timeline .transport button {
  width:44px; height:44px; display:grid; place-items:center; padding:0; border-radius:50%;
  background:transparent; border:0; color:var(--field-text); cursor:pointer;
}
.atlas-replay__timeline .transport button:not(:disabled):hover { background:var(--field-selected); }
.atlas-replay__timeline .transport button.play { width:50px; height:50px; background:var(--field-accent); color:#0c3429; }
.atlas-replay__timeline .transport button.play:not(:disabled):hover { background:#d3ffe2; }
.atlas-replay__timeline button:disabled { opacity:.6; cursor:default; }
.timeline-readout { min-width:128px; }
.timeline-readout b { font-size:22px; color:var(--field-text); letter-spacing:.025em; }
.timeline-readout small { font-size:13px; }
.timeline-track { position:relative; height:62px; min-width:0; }
.timeline-track canvas,.timeline-track input { display:block; position:absolute; width:100%; height:100%; inset:0; margin:0; padding:0; }
.timeline-track input {
  appearance:none; opacity:0; box-sizing:border-box; cursor:ew-resize; border:none; touch-action:pan-y;
}
.timeline-track input::-webkit-slider-thumb { appearance:none; width:16px; height:22px; }
.timeline-track input::-moz-range-thumb { width:16px; height:22px; border:0; }
.timeline-track:focus-within { outline:2px solid var(--field-accent); outline-offset:5px; border-radius:5px; }
.timeline-hint {
  position:absolute; pointer-events:none; top:-29px; transform:translateX(-50%); white-space:nowrap;
  padding:5px 9px; border-radius:6px; background:#f7efd7; color:#17392e; font-size:13px; font-weight:600;
}
.timeline-key { display:grid; gap:7px; }
.timeline-key span { display:flex; gap:8px; align-items:center; white-space:nowrap; }
.timeline-key span::before { content:''; width:6px; height:12px; border-radius:2px; background:#78d6aa; }
.timeline-key span+span::before { background:#f6b770; }
@media (max-width:880px) {
 .atlas-replay__timeline { grid-template-columns:auto minmax(0,1fr) auto; gap:9px; }
 .timeline-track { grid-row:1; grid-column:1/-1; height:48px; }
 .timeline-readout { justify-self:center; }
 .timeline-key { font-size:12px; }
}
@media (max-width:520px) {
 .atlas-replay__timeline { padding:8px; grid-template-columns:1fr auto; }
 .timeline-key { display:none; }
 .transport { gap:0; }
 .timeline-readout b { font-size:18px; }
 .timeline-readout { text-align:right; min-width:0; }
}
@media (forced-colors:active){
 .timeline-track input { appearance:auto; opacity:1; }
}
</style>
