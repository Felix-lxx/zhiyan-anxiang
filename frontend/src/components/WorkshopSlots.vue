<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Scene } from '../domain/models'
import type { Layout } from '../domain/mapDirector'
import AppIcon from './AppIcon.vue'

type Slot = Scene & {updated_at?:string; created_at?:string}
const props=defineProps<{scenes:Slot[]; communityName:string; busy:boolean; issue:string; hasMap:boolean}>()
const emit=defineEmits<{create:[name:string,blank:boolean];open:[scene:Scene];classic:[]}>()
const latest=(s:Scene)=>s.versions[s.versions.length-1]
const slots=computed(()=>props.scenes.filter(s=>latest(s)?.parameters.fire_source_type==='custom')
  .sort((a,b)=>(b.updated_at||'').localeCompare(a.updated_at||'')))
const blank=ref(!props.hasMap)
const name=ref('')
const suggested=computed(()=>{
  let n=slots.value.length+1
  while(slots.value.some(s=>s.name==='自定义巡检 '+n))n++
  return '自定义巡检 '+n
})
const duplicate=computed(()=>slots.value.some(s=>s.name===name.value.trim()))
function create(){
  if(props.busy||duplicate.value)return
  emit('create',name.value.trim()||suggested.value,blank.value)
}
function summary(s:Scene){
  const config=latest(s)?.parameters as unknown as Layout
  const people=(config.resident_count??0)+(config.placements??[]).reduce((n,p)=>n+(p.kind==='elder'?p.count:0),0)
  const fires=(config.placements??[]).filter(p=>p.kind==='fire').length
  return [people+' 人',fires+' 处火点',(config.inspection_tasks?.length??0)+' 项巡检'].join(' · ')
}
function date(s:Slot){
  const raw=s.updated_at||s.created_at
  if(!raw)return ''
  const d=new Date(raw)
  return isNaN(d.valueOf())?'':d.toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})
}
</script>

<template>
  <section class="workshop-slots" aria-labelledby="slots-title" :aria-busy="busy">
    <header>
      <h1 id="slots-title">自定义巡检</h1>
      <span>{{communityName}}</span>
    </header>
    <p v-if="issue" role="alert" class="message message--error">{{issue}}</p>
    <div class="slot-grid">
      <form class="slot-create" @submit.prevent="create">
        <img src="/assets/atlas-patrol.png" alt="老小区内的消防巡检车"/>
        <fieldset :disabled="busy">
          <h2>新建存档</h2>
          <label for="slot-name">存档名称</label>
          <input id="slot-name" v-model="name" maxlength="120" :placeholder="suggested"/>
          <span v-if="duplicate" role="alert">已有同名存档，请换一个名称。</span>
          <span id="map-choice">初始地图</span>
          <div class="slot-map-choice" role="group" aria-labelledby="map-choice">
            <button type="button" :aria-pressed="!blank" :disabled="!hasMap" @click="blank=false"><AppIcon name="building" :size="19"/>沿用社区底图</button>
            <button type="button" :aria-pressed="blank" @click="blank=true"><AppIcon name="pencil" :size="19"/>空白地图</button>
          </div>
          <button type="submit" class="primary-button" :disabled="duplicate"><AppIcon name="plus" :size="19"/>新建存档</button>
        </fieldset>
      </form>
      <section class="slot-list">
        <header><h2>继续编辑</h2><span>{{slots.length}} 份存档</span></header>
        <div class="slot-rows">
          <button v-for="s in slots" :key="s.id" type="button" :disabled="busy" :aria-label="'打开存档 '+s.name" @click="emit('open',s)">
            <span class="slot-info"><strong>{{s.name}}</strong><small>{{summary(s)}}</small></span>
            <span class="slot-meta"><span :class="{'is-published':s.status==='published'}">{{s.status==='published'?'已发布':s.status==='validated'?'已校验':'草稿'}}</span><small>{{date(s)}}</small></span>
            <AppIcon name="arrowRight" :size="20"/>
          </button>
          <p v-if="!slots.length" class="slot-empty">暂无存档。新建后可在这里继续编辑。</p>
        </div>
        <footer><button type="button" :disabled="busy" class="text-action" @click="emit('classic')">盲巡训练 <AppIcon name="arrowRight" :size="16"/></button></footer>
      </section>
    </div>
  </section>
</template>

<style scoped>
.workshop-slots { width:min(100% - 2 * var(--workspace-edge),1480px); margin:auto; padding:clamp(16px,2.3vh,32px) 0; color:var(--text-primary); }
.workshop-slots header { display:flex; align-items:center; gap:16px; }
.workshop-slots>header { margin:0 0 16px; }
.workshop-slots header span { font-size:15px; color:#527065; }
.workshop-slots h1 { margin:0; font:700 clamp(26px,2.2vw,36px)/1.3 var(--atlas-display,serif); }
.workshop-slots h2 { margin:0; font-size:21px; }
.slot-grid { display:grid; grid-template-columns:var(--workspace-grid); gap:var(--workspace-gap); }
.slot-create,.slot-list { min-width:0; border-radius:10px; border:1px solid #c8d3c9; background:#fcfbf6; overflow:hidden; }
.slot-create { grid-column:span 5; }
.slot-create img { display:block; width:100%; height:clamp(165px,29vh,360px); object-fit:cover; object-position:center 67%; }
.slot-create fieldset { border:0; margin:0; padding:clamp(18px,2vw,32px); display:grid; gap:10px; min-width:0; font-weight:600; font-size:15px; }
.slot-create fieldset>label,.slot-create #map-choice { margin-top:6px; }
.slot-create [role=alert] { color:#8d2d20; }
.slot-create input,.slot-map-choice button { border:1px solid #b7c8bf; background:white; color:#1d3e35; border-radius:6px; min-height:44px; min-width:0; padding:8px 12px; font-size:16px; }
.slot-create button { display:flex; align-items:center; justify-content:center; gap:8px; }
.slot-map-choice { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.slot-map-choice button[aria-pressed=true] { color:#133f34; border-color:#1d6556; background:#deeee6; font-weight:650; }
.slot-create .primary-button { margin-top:10px; min-height:46px; }
.slot-list { grid-column:span 7; display:flex; flex-direction:column; padding:0 clamp(18px,2vw,32px); }
.slot-list header,.slot-list footer { justify-content:space-between; padding:18px 0; }
.slot-list header { border-bottom:1px solid #ccd6cd; }
.slot-list footer { margin-top:auto; display:flex; justify-content:flex-end; }
.slot-list footer button { display:flex; gap:6px; align-items:center; }
.slot-rows { flex:1 0 auto; min-height:0; height:0; overflow:auto; }
.slot-rows button { display:flex; width:100%; gap:18px; align-items:center; color:inherit; text-align:left; border:0; border-bottom:1px solid #d6ded6; background:none; padding:18px 6px; }
.slot-rows button:hover,.slot-rows button:focus-visible { background:#e7efe8; }
.slot-info,.slot-meta { display:grid; gap:7px; }
.slot-info { flex:1; overflow-wrap:anywhere; }
.slot-info strong { font-size:18px; }
.slot-rows small,.slot-meta { font-size:14px; line-height:1.45; color:#53675e; }
.slot-meta { text-align:right; }
.slot-meta .is-published { color:#196c4f; font-weight:600; }
.slot-empty { padding:32px 0; color:#53675e; }
.workshop-slots button:not(:disabled) { cursor:pointer; }
.workshop-slots button:disabled { opacity:.55; }
@media(max-width:900px) {
  .slot-create,.slot-list { grid-column:1/-1; }
  .slot-rows { height:auto; }
  .slot-create img { height:180px; }
  .slot-map-choice button { padding-inline:3px; font-size:14px; }
  .slot-rows button { gap:8px; }
  .workshop-slots>header { flex-wrap:wrap; gap:8px 14px; }
  .slot-info strong { font-size:16px; }
}
</style>
