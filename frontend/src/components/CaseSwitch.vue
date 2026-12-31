<script setup lang="ts">
import { ref, onBeforeUnmount, onMounted } from 'vue'
import { gsap } from 'gsap'
import { reducedMotion } from '../composables/workspaceMotion'
import AppIcon from './AppIcon.vue'

const props=defineProps<{kind:'charging'|'kitchen'|'patrol';selected:boolean}>()
const fallback={charging:'charging',kitchen:'kitchenFire',patrol:'patrolMap'}
const canvas=ref<HTMLCanvasElement>()
const loaded=ref(false)
const pose={frame:0}
let tween:gsap.core.Tween|undefined
let sheet:HTMLImageElement|undefined
let frame=-1

function draw(){
  const surface=canvas.value,ctx=surface?.getContext('2d')
  const i=Math.round(pose.frame)
  if(!ctx||!surface||!sheet?.naturalWidth||frame===i)return
  frame=i
  const {width,height}=surface
  ctx.clearRect(0,0,width,height)
  ctx.drawImage(sheet,width*i,0,width,height,0,0,width,height)
  loaded.value=true
}

function turn(event:Event){
  const button=event.currentTarget as HTMLButtonElement
  const active=button.matches(':hover,:focus-visible')&&!reducedMotion()
  tween?.kill()
  if(reducedMotion()){pose.frame=0;draw();return}
  tween=gsap.to(pose,{frame:active?15:0,duration:.45,ease:'power2.out',onUpdate:draw})
}

onMounted(()=>{
  sheet=new Image()
  sheet.onload=draw
  sheet.src='/assets/exhibits/'+props.kind+'.webp'
})
onBeforeUnmount(()=>{
  tween?.kill()
  if(sheet)sheet.onload=null
})
</script>

<template>
  <button type="button" :aria-pressed="selected" :data-case="kind" @pointerenter="turn" @pointerleave="turn" @focus="turn" @blur="turn">
    <span class="case-symbol" aria-hidden="true">
      <canvas v-show="loaded" ref="canvas" width="256" height="166"/>
      <AppIcon v-if="!loaded" :name="fallback[kind]" :size="25"/>
    </span>
    <strong><slot/></strong>
  </button>
</template>

<style scoped>
canvas { width:100%; height:100%; object-fit:contain; pointer-events:none; }
</style>
