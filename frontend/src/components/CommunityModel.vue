<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { gsap } from 'gsap'
import type { ApiClient } from '../api/client'
import type { SurveySite } from '../domain/patrol'
import { reducedMotion } from '../composables/workspaceMotion'
import { drawCommunity } from '../domain/communityIllustration'
import AppIcon from './AppIcon.vue'

const props=defineProps<{api:ApiClient;communityId:string;name:string}>()
const emit=defineEmits<{open:[]}>()
const canvas=ref<HTMLCanvasElement>(),host=ref<HTMLButtonElement>()
const map=shallowRef<SurveySite>()
const failed=ref(false)
const controls={angle:.53,rise:0}
let observer:IntersectionObserver|undefined,resize:ResizeObserver|undefined
const request=new AbortController()
function paint(){if(map.value&&canvas.value)drawCommunity(canvas.value,map.value,controls.angle,controls.rise)}
function turn(active:boolean){
  if(!map.value||reducedMotion())return
  gsap.to(controls,{angle:active?.81:.53,duration:.65,ease:'power3.out',overwrite:'auto',onUpdate:paint})
}
async function load(){
  observer?.disconnect()
  try {
    map.value=await props.api.get<SurveySite>('/communities/'+props.communityId+'/exercise-map',{signal:request.signal})
    if(request.signal.aborted)return
    if(reducedMotion()){controls.rise=1;paint()}
    else gsap.to(controls,{rise:1,duration:.7,ease:'power2.out',onUpdate:paint})
  } catch {if(!request.signal.aborted)failed.value=true}
}
onMounted(()=>{
  const el=canvas.value
  if(!el||!host.value)return
  resize=new ResizeObserver(()=>{
    const scale=Math.min(2.5,Math.max(devicePixelRatio,1.5))
    el.width=Math.ceil(el.clientWidth*scale)
    el.height=Math.ceil(el.clientHeight*scale)
    paint()
  })
  resize.observe(el)
  if('IntersectionObserver' in window){
    observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting))void load()},{rootMargin:'80px'})
    observer.observe(host.value)
  }else void load()
})
onBeforeUnmount(()=>{
  gsap.killTweensOf(controls)
  request.abort();resize?.disconnect();observer?.disconnect()
})
</script>
<template>
  <button type="button" ref="host" class="community-model" :aria-label="'打开'+name+'的社区地图'" title="查看并编辑社区地图"
    @pointerenter="turn(true)" @pointerleave="turn(false)" @focus="turn(true)" @blur="turn(false)" @click="emit('open')">
    <canvas ref="canvas" aria-hidden="true"/>
    <span v-if="failed||map&&!map.nodes.length&&!map.objects.length" class="community-blank">
      <AppIcon name="designMap" :size="24"/>{{failed?'打开地图':'布置底图'}}
    </span>
    <small v-else-if="map">{{map.objects.filter(o=>o.type==='building').length}} 栋 · {{map.edges.length}} 段路</small>
  </button>
</template>
<style scoped>
.community-model {
  width:100%; position:relative; display:block; min-height:120px; aspect-ratio:1.54; min-width:0;
  background:radial-gradient(ellipse at top,#3e7562,#113c32); overflow:hidden; border-radius:10px; border:0; padding:0;
}
.community-model canvas { position:absolute; inset:0; width:100%; height:100%; }
.community-model small { position:absolute; bottom:8px; left:10px; color:#e7f8e6; font-size:12px; text-shadow:0 1px 3px #0b1e19; font-variant-numeric:tabular-nums; }
.community-blank { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; flex-direction:column; gap:6px; color:white; font-weight:600; background:#0e392a8c; }
@media(max-width:600px){ .community-model { min-height:84px; } .community-model small { display:none; } }
</style>
