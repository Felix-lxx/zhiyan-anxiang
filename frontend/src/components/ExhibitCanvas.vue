<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import type { AnchorMap, mountExhibit } from '../three/exhibits/viewport'
import type { ExhibitKind } from '../three/exhibits/catalog'

export interface ExhibitPoint {
  id:string
  name:string
  count?:number
  side:'left'|'right'
  top:number
}
const props=defineProps<{kind:ExhibitKind;label:string;points?:ExhibitPoint[];selected?:string}>()
const emit=defineEmits<{pick:[point:ExhibitPoint]}>()
const canvas=ref<HTMLCanvasElement>()
const marks=shallowRef<AnchorMap>({})
const ready=ref(false), failed=ref(false)
const targets=new Set<string>()
const pins=computed(()=>(props.points??[]).map(point=>({...point,anchor:marks.value[point.id]})))
let stage:ReturnType<typeof mountExhibit>|undefined
let generation=0
function pick(id:string) {
  const point=props.points?.find(p=>p.id===id)
  if(point)emit('pick',point)
}
function unavailable(){
  stage?.dispose()
  stage=undefined
  marks.value={}
  failed.value=true
}
async function load(){
  const current=++generation
  stage?.dispose()
  stage=undefined
  marks.value={}
  ready.value=false
  failed.value=false
  try {
    const [{mountExhibit},{exhibit}]=await Promise.all([import('../three/exhibits/viewport'),import('../three/exhibits/catalog')])
    if(current!==generation||!canvas.value)return
    const el=canvas.value
    if(!el.getContext('webgl2',{antialias:true,alpha:true,powerPreference:'low-power'})){unavailable();return}
    const {model,view}=exhibit(props.kind)
    stage=mountExhibit(el,model,view,anchors=>{
      marks.value=anchors
      ready.value=true
    },pick,targets)
    stage.highlight(props.selected)
  } catch {
    if(current===generation)unavailable()
  }
}
watch(()=>props.points,points=>{targets.clear();for(const point of points??[])targets.add(point.id)},{immediate:true})
watch(()=>props.kind,load,{flush:'post'})
watch(()=>props.selected,id=>stage?.highlight(id))
onMounted(load)
onBeforeUnmount(()=>{generation++;stage?.dispose()})
</script>
<template>
  <div class="exhibit" :data-kind="kind" :class="{'is-ready':ready||failed,'is-static':failed}" role="group" :aria-label="label">
    <div class="exhibit-art">
      <div class="exhibit-orbit" aria-hidden="true"/>
      <canvas v-if="!failed" ref="canvas" :key="kind" :aria-label="label" role="img" @webglcontextlost="unavailable"/>
      <img v-else :src="'/assets/exhibits/'+kind+'.webp'" :alt="label"/>
      <template v-if="points?.length && !failed">
        <svg class="exhibit-leaders" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <template v-for="p in pins" :key="p.id">
            <polyline v-if="p.anchor" :points="[p.side==='left'?11:89,p.top,p.side==='left'?23:77,p.top,p.anchor.x,p.anchor.y].join(' ')" :data-active="p.id===selected"/>
          </template>
        </svg>
        <template v-for="p in pins" :key="p.id">
          <i v-if="p.anchor" class="exhibit-pin" :class="{'is-selected':p.id===selected}" :style="{left:p.anchor.x+'%',top:p.anchor.y+'%'}"/>
        </template>
      </template>
    </div>
    <div v-if="points?.length" class="exhibit-links">
      <button v-for="p in points" :key="p.id" type="button" class="exhibit-label" :data-side="p.side"
        :style="{top:p.top+'%'}" :aria-pressed="selected===p.id" @click="pick(p.id)">
        <span>{{p.name}}</span><b v-if="p.count!==undefined">{{p.count}}</b>
      </button>
    </div>
    <slot/>
  </div>
</template>
<style scoped>
.exhibit {
  --showcase-light:#3e7661; --showcase-dark:#0c2c26;
  position:relative; isolation:isolate; min-width:0; overflow:hidden; container-type:inline-size;
  border-radius:12px; color:#f7f4e9; background:radial-gradient(ellipse 62% 100% at 54% 47%,var(--showcase-light),var(--showcase-dark) 96%);
}
.exhibit-art { position:absolute; inset:0; overflow:hidden; }
.exhibit-art>canvas,.exhibit-art>img,.exhibit-leaders { position:absolute; inset:0; width:100%; height:100%; display:block; object-fit:contain; }
.exhibit-art>canvas { touch-action:pan-y; }
.exhibit-art>img { pointer-events:none; }
.exhibit-orbit {
  position:absolute; inset:34% 5% -11%; transform:scaleY(.77); opacity:.48; pointer-events:none;
  border-radius:50%; border:1px solid #b8d7ad54; outline:1px dashed #b8d7ad47; outline-offset:17px;
  background:radial-gradient(ellipse closest-side,#02171090 45%,transparent 98%);
}
.exhibit-art::before {
  content:""; position:absolute; inset:0; pointer-events:none; opacity:.45;
  background:radial-gradient(#e0eacf5e .7px,transparent .95px) 50% 50%/18px 18px;
  mask-image:linear-gradient(0deg,#000 20%,transparent);
}
.exhibit-leaders { overflow:visible; pointer-events:none; }
.exhibit-leaders polyline { stroke:#eef3d1a8; vector-effect:non-scaling-stroke; fill:none; stroke-width:1.1; }
.exhibit-leaders polyline[data-active=true] { stroke:#ffce80; stroke-width:1.9; }
.exhibit-pin {
  position:absolute; width:9px; height:9px; background:#fff7d2; box-shadow:0 0 0 4px #e8c07747,0 2px 5px #071e1aad;
  border-radius:50%; pointer-events:none; transform:translate(-50%,-50%);
}
.exhibit-pin.is-selected { background:#ffc565; box-shadow:0 0 0 7px #f3c6614d; }
.exhibit .exhibit-label {
  position:absolute; display:inline-flex; align-items:center; justify-content:center; gap:8px; transform:translateY(-50%);
  padding:8px 11px; min-height:38px; color:#f2f6ec; background:#12352deb; border:1px solid #b7dbb978;
  border-radius:8px; font-size:14px; font-weight:550; line-height:1.25; cursor:pointer; box-shadow:0 5px 15px #04150b19;
}
.exhibit .exhibit-label[data-side=left] { left:3.2%; }
.exhibit .exhibit-label[data-side=right] { right:3.2%; }
.exhibit-label b { font-size:13px; font-weight:600; color:#acdfc4; font-variant-numeric:tabular-nums; }
.exhibit .exhibit-label:is(:hover,:focus-visible,[aria-pressed=true]) { background:#f9efd7; color:#183b30; border-color:#fffce4; }
.exhibit-label:is(:hover,:focus-visible,[aria-pressed=true]) b { color:#9c4c26; }
.exhibit .exhibit-label:focus-visible { outline:2px solid #ffda96; outline-offset:3px; }
.exhibit:not(.is-ready) :is(.exhibit-leaders,.exhibit-links,.exhibit-pin) { visibility:hidden; }
@media(prefers-reduced-motion:no-preference) {
  :root:not([data-reduce-motion=true]) .exhibit.is-ready :is(.exhibit-links,.exhibit-pin,.exhibit-leaders) {
    animation:reveal-mark .33s .28s both;
  }
  .exhibit-label { transition:color .2s,background .2s,border-color .2s; }
}
@keyframes reveal-mark { from { opacity:0; } }
@container (max-width:625px) {
  .exhibit .exhibit-leaders,.exhibit-pin { display:none; }
  .exhibit-art:has(.exhibit-leaders),.is-static:has(.exhibit-links) .exhibit-art { bottom:96px; }
  .exhibit-links { position:absolute; bottom:12px; inset-inline:12px; display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:6px; }
  .exhibit .exhibit-links .exhibit-label { position:static; transform:none; padding:6px; min-height:39px; font-size:14px; gap:5px; }
}
</style>
