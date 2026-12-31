<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { gsap } from 'gsap'
import { reducedMotion } from '../composables/workspaceMotion'

/** A short canvas wipe between two full-resolution stills. Decode the next
 * picture before switching, and never leave a drawing buffer around at idle. */
const props=withDefaults(defineProps<{
  src:string;alt:string;position?:number;align?:number;effect?:'sweep'|'draft'|'chapter';priority?:boolean
}>(),{position:.5,align:.5,effect:'sweep'})
const photo=ref<HTMLImageElement>()
const layer=ref<HTMLCanvasElement>()
const current=ref(props.src)
const position=ref(props.position)
const align=ref(props.align)
const moving=ref(false)
let motion:gsap.core.Tween|undefined,serial=0
onBeforeUnmount(()=>{serial++;motion?.kill()})
watch(()=>props.src,async next=>{
  const ticket=++serial
  motion?.kill()
  moving.value=false
  if(current.value===next)return
  const image=new Image()
  image.src=next
  try { await image.decode() } catch { return }
  if(ticket!==serial)return
  const old=photo.value,oldPosition=position.value,oldAlign=align.value
  current.value=next
  position.value=props.position
  align.value=props.align
  if(!old?.naturalWidth||reducedMotion())return
  moving.value=true
  await nextTick()
  const canvas=layer.value
  if(ticket!==serial||!canvas)return
  const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(devicePixelRatio,1.5)
  if(!w||!h){moving.value=false;return}
  canvas.width=Math.round(w*dpr); canvas.height=Math.round(h*dpr)
  const ctx=canvas.getContext('2d')
  if(!ctx){moving.value=false;return}
  ctx.scale(dpr,dpr)
  const scale=Math.max(w/old.naturalWidth,h/old.naturalHeight)
  const a=old.naturalWidth*scale,b=old.naturalHeight*scale
  const slope=props.effect==='chapter'?0:props.effect==='draft' ? .24 : .13
  const state={progress:0}
  const paint=()=>{
    const x=state.progress*(w+slope*h+10)-6
    ctx!.clearRect(0,0,w,h)
    ctx!.save()
    ctx!.beginPath()
    ctx!.moveTo(x,0)
    ctx!.lineTo(x-slope*h,h)
    ctx!.lineTo(w+8,h)
    ctx!.lineTo(w+8,0)
    ctx!.closePath()
    ctx!.clip()
    ctx!.drawImage(old,(w-a)*oldAlign,(h-b)*oldPosition,a,b)
    ctx!.restore()
    ctx!.beginPath()
    ctx!.moveTo(x,0)
    ctx!.lineTo(x-slope*h,h)
    ctx!.lineWidth=1.8
    ctx!.strokeStyle=props.effect==='draft'?'#f0ba6d':'#b5e6cf'
    ctx!.stroke()
    if(props.effect==='draft'){
      ctx!.fillStyle='#edcb99'
      for(let i=0;i<h;i+=10)ctx!.fillRect(x-slope*i,i,i%50?6:14,1)
    }
  }
  paint()
  motion=gsap.to(state,{progress:1,duration:props.effect==='chapter' ? .44 : .62,ease:'power3.inOut',onUpdate:paint,
    onComplete:()=>{moving.value=false;motion=undefined}})
})
</script>
<template>
  <span class="scene-plate">
    <img :key="current" ref="photo" :src="current" :alt="alt" :style="{objectPosition:align*100+'% '+position*100+'%'}" :fetchpriority="priority?'high':'auto'"/>
    <canvas v-if="moving" ref="layer" aria-hidden="true"/>
  </span>
</template>
<style scoped>
.scene-plate { display:block; position:relative; overflow:hidden; min-width:0; isolation:isolate; }
.scene-plate img,.scene-plate canvas { display:block; position:absolute; inset:0; width:100%; height:100%; object-fit:cover; pointer-events:none; }
</style>
