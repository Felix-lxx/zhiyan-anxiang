<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { gsap } from 'gsap'
import { reducedMotion } from '../composables/workspaceMotion'
import type { AccountActivity } from '../domain/account'

const props=defineProps<{activity:AccountActivity}>()
const canvas=ref<HTMLCanvasElement>()
const trace={progress:0}
let observer:ResizeObserver|undefined
let reveal:gsap.core.Tween|undefined

// Stitch the completed fraction across the fabric. Empty accounts have an
// unfilled scale. Text reports the exact numbers even with motion disabled.
function draw() {
  const c=canvas.value, ctx=c?.getContext('2d')
  if(!c||!ctx||!c.width)return
  const w=c.width,h=c.height
  ctx.clearRect(0,0,w,h)
  const width=w/28
  const ratio=props.activity.drill_count ? props.activity.completed_count/props.activity.drill_count : 0
  for(let i=0;i<28;i++) {
    const part=Math.max(0,Math.min(1,ratio*trace.progress*28-i))
    ctx.fillStyle='#c5e2ca49'
    ctx.fillRect(i*width,0,width*.65,h)
    ctx.fillStyle='#c7edc5'
    ctx.fillRect(i*width,0,width*.65*part,h)
  }
}
function update(){
  reveal?.kill()
  if(reducedMotion()){trace.progress=1;draw();return}
  reveal=gsap.fromTo(trace,{progress:0},{progress:1,duration:.75,ease:'power3.out',onUpdate:draw})
}
watch(()=>props.activity,update)
onMounted(()=>{
  observer=new ResizeObserver(()=>{
    if(!canvas.value)return
    canvas.value.width=canvas.value.clientWidth*2
    canvas.value.height=canvas.value.clientHeight*2
    draw()
  })
  observer.observe(canvas.value!)
  update()
})
onBeforeUnmount(()=>{observer?.disconnect();reveal?.kill()})
</script>
<template>
  <div class="activity-cover">
    <img src="/assets/exhibits/identity.webp" alt="值守装备中的消防头盔与对讲机"/>
    <div class="activity-total"><b>{{activity.drill_count}}</b> 场演练</div>
    <div class="activity-area">{{activity.community_count}} 个社区</div>
    <canvas ref="canvas" aria-hidden="true"/>
    <span>已结束 {{activity.completed_count}} 场 · 未完成 {{activity.unfinished_count}} 场</span>
  </div>
</template>
<style scoped>
.activity-cover {
  display:flex; flex-direction:column; position:relative; overflow:hidden; isolation:isolate;
  background:#0f2d23; padding:clamp(16px,1.6vw,28px); color:#fff8e7; font-size:var(--ui-meta-size); font-variant-numeric:tabular-nums;
  border-radius:11px; margin-bottom:14px; justify-content:center; min-height:clamp(164px,14vw,240px);
}
.activity-cover img,.activity-cover::before { position:absolute; inset:0; width:100%; height:100%; z-index:-2; object-fit:cover; object-position:75% 54%; }
.activity-cover::before { content:""; background:linear-gradient(90deg,#092c23eb,#0c3021b0 38%,transparent 71%); z-index:-1; }
.activity-total { display:flex; align-items:baseline; gap:9px; font-weight:550; font-size:17px; }
.activity-total b { font-size:clamp(36px,3vw,50px); line-height:1.1; font-weight:650; }
.activity-area { color:#d1dfcd; margin-top:4px; }
.activity-cover canvas { display:block; width:46%; max-width:220px; height:8px; margin:18px 0 8px; }
.activity-cover span { text-shadow:0 1px 5px #17261f; }
@media(max-width:1050px) {
  .activity-cover::before { background:linear-gradient(90deg,#092c23f2,#0c3021ad 54%,transparent); }
}
</style>
