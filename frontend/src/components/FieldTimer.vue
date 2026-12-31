<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { gsap } from 'gsap'
import { reducedMotion } from '../composables/workspaceMotion'
import { elapsedClock } from '../domain/displayTime'

// The clock is driven exclusively by server snapshots. No timer keeps ticking
// after pause or disconnect, even when the tab is visible in the background.
const props=defineProps<{seconds:number;running:boolean;alarm:boolean}>()
const canvas=ref<HTMLCanvasElement>()
const needle={second:props.seconds}
let motion:gsap.core.Tween|undefined
const circle=Math.PI*2
function paint(){
  const ctx=canvas.value?.getContext('2d')
  if(!ctx)return
  ctx.setTransform(2,0,0,2,112,122)
  ctx.clearRect(-56,-61,112,118)
  const y=-Math.PI/2
  const brass=ctx.createLinearGradient(-30,-40,30,36)
  brass.addColorStop(0,'#f5e2ab')
  brass.addColorStop(.5,'#ab945a')
  brass.addColorStop(1,'#f9e3b0')
  ctx.fillStyle=brass
  ctx.fillRect(-5,-54,10,7)
  ctx.beginPath()
  ctx.roundRect(-9,-60,18,8,2)
  ctx.fill()
  ctx.save()
  ctx.rotate(.76)
  ctx.fillRect(-5,-53,10,7)
  ctx.restore()
  ctx.beginPath()
  ctx.arc(0,0,49,0,circle)
  ctx.fillStyle='#0d302a'
  ctx.fill()
  ctx.lineWidth=2
  ctx.strokeStyle=brass
  ctx.stroke()
  for(let i=0;i<60;i++) {
    ctx.save()
    ctx.rotate(i*circle/60)
    ctx.fillStyle=i%5?'#75978a':'#d5e4d9'
    ctx.fillRect(i%5?-.55:-.95,-45,i%5?1.1:1.9,i%5?3:5.8)
    ctx.restore()
  }
  const angle=y+circle*(needle.second%60)/60
  ctx.strokeStyle=props.alarm?'#ffa078':props.running?'#99e2bd':'#f1d49f'
  ctx.fillStyle=ctx.strokeStyle
  ctx.lineWidth=3
  ctx.lineCap='round'
  ctx.beginPath()
  ctx.arc(0,0,35,y,angle)
  ctx.stroke()
  ctx.beginPath()
  ctx.arc(35*Math.cos(angle),35*Math.sin(angle),3.5,0,circle)
  ctx.fill()
  ctx.font='600 10px system-ui, sans-serif'
  ctx.textAlign='center'
  ctx.fillText('计 时',0,-13)
}
watch(()=>[props.seconds,props.running,props.alarm],()=>{
  motion?.kill()
  if(props.running&&!reducedMotion()&&props.seconds>=needle.second&&props.seconds-needle.second<=3){
    motion=gsap.to(needle,{second:props.seconds,duration:.34,ease:'power2.out',onUpdate:paint})
  }else{
    needle.second=props.seconds
    paint()
  }
})
onMounted(paint)
onBeforeUnmount(()=>motion?.kill())
</script>

<template>
  <strong class="field-timer" :class="{'is-long':seconds>=6000}" role="timer" :aria-label="'演练计时 '+elapsedClock(seconds)">
    <canvas ref="canvas" width="224" height="236" aria-hidden="true"/>
    <time :datetime="'PT'+Math.floor(seconds)+'S'">{{elapsedClock(seconds)}}</time>
  </strong>
</template>

<style scoped>
.field-timer { flex:none; display:grid; width:clamp(86px,24vw,112px); grid-template-columns:1fr; align-items:center; justify-items:center; }
.field-timer canvas,.field-timer time { grid-area:1 / 1; }
.field-timer canvas { display:block; width:100%; }
.field-timer time { line-height:1; color:#fffbef; font-size:clamp(15px,4.1vw,19px); font-weight:630; font-variant-numeric:tabular-nums; transform:translateY(40%); }
.field-timer.is-long time { font-size:14px; }
</style>
