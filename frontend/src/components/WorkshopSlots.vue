<script setup lang="ts">
import { computed, ref } from 'vue'
import type { ApiClient } from '../api/client'
import type { Scene } from '../domain/models'
import { fireKind, type Layout } from '../domain/mapDirector'
import AppIcon from './AppIcon.vue'
import WorkshopPlan from './WorkshopPlan.vue'
import ScenePlate from './ScenePlate.vue'
import { displayTime } from '../domain/displayTime'

const props=defineProps<{api:ApiClient; scenes:Scene[]; communityName:string; busy:boolean; issue:string; hasMap:boolean}>()
const emit=defineEmits<{create:[name:string,blank:boolean];open:[scene:Scene];classic:[]}>()
const latest=(s:Scene)=>s.versions[s.versions.length-1]
const slots=computed(()=>props.scenes.filter(s=>latest(s)?.parameters.fire_source_type==='custom')
  .sort((a,b)=>(b.updated_at||b.created_at||'').localeCompare(a.updated_at||a.created_at||''))
  .map(scene=>({scene,...summary(scene)})))
const blank=ref(!props.hasMap)
const name=ref('')
const suggested=computed(()=>{
  let n=slots.value.length+1
  while(slots.value.some(s=>s.scene.name==='自定义巡检 '+n))n++
  return '自定义巡检 '+n
})
const duplicate=computed(()=>slots.value.some(s=>s.scene.name===name.value.trim()))
function create(){
  if(props.busy||duplicate.value)return
  emit('create',name.value.trim()||suggested.value,blank.value)
}
function summary(s:Scene){
  const config=latest(s)?.parameters as unknown as Layout
  const placements=config.placements??[]
  const people=(config.resident_count??0)+placements.reduce((n,p)=>n+(p.kind==='elder'?p.count:0),0)
  const fires=placements.filter(p=>fireKind(p.kind)).length
  const timed=placements.filter(p=>p.at_s>0).length
  return {placements,people,fires,timed,tasks:config.inspection_tasks?.length??0,updated:displayTime(s.updated_at||s.created_at,true)}
}
</script>

<template>
  <section class="workshop-slots" aria-labelledby="slots-title" :aria-busy="busy">
    <header>
      <h1 id="slots-title">自定义巡检</h1>
      <span :title="communityName"><AppIcon name="neighborhood" :size="17"/>{{communityName.split(' · ')[0]}}</span>
    </header>
    <p v-if="issue" role="alert" class="message message--error">{{issue}}</p>
    <div class="slot-grid">
      <form class="slot-create" @submit.prevent="create">
        <ScenePlate class="slot-cover" effect="draft" :position="blank?.52:.66"
          :src="blank?'/assets/exhibits/drawing-table.webp':'/assets/atlas-patrol.png'"
          :alt="blank?'等待布置楼栋与道路的绘图桌':'老小区内的消防巡检车'"/>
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
        <div class="slot-rows" :class="{'is-short':slots.length<=3}">
          <button v-for="(slot,index) in slots" :key="slot.scene.id" type="button" :disabled="busy" class="slot-row"
            :class="{'is-recent':index===0}" :aria-label="'打开存档 '+slot.scene.name" @click="emit('open',slot.scene)">
            <WorkshopPlan :api="api" :scene-id="slot.scene.id" :placements="slot.placements"/>
            <span class="slot-info">
              <span class="slot-meta">
                <b v-if="index===0"><AppIcon name="history" :size="15"/>最近编辑</b>
                <span class="slot-status" :data-status="slot.scene.status">{{slot.scene.status==='published'?'已发布':slot.scene.status==='validated'?'已校验':'草稿'}}</span>
                <time v-if="slot.updated">{{slot.updated}}</time>
              </span>
              <strong :title="slot.scene.name">{{slot.scene.name}}</strong>
              <span class="slot-stats">
                <span><AppIcon name="people" :size="16"/>{{slot.people}} 人</span>
                <span><AppIcon name="fire" :size="16"/>{{slot.fires}} 处火点</span>
                <span><AppIcon name="tasks" :size="16"/>{{slot.tasks}} 项巡检</span>
                <span v-if="slot.timed"><AppIcon name="clock" :size="16"/>{{slot.timed}} 项定时</span>
              </span>
            </span>
            <span class="slot-open"><span v-if="index===0">继续编辑</span><AppIcon name="arrowRight" :size="19"/></span>
          </button>
          <div v-if="!slots.length" class="slot-empty">
            <AppIcon name="designMap" :size="42"/><strong>暂无存档</strong><span>新建存档后，地图和演练布置会保存在这里。</span>
          </div>
        </div>
        <footer><button type="button" :disabled="busy" class="text-action" @click="emit('classic')"><AppIcon name="patrolMap" :size="19"/>盲巡训练 <AppIcon name="arrowRight" :size="16"/></button></footer>
      </section>
    </div>
  </section>
</template>

<style scoped>
.workshop-slots {
  width:min(calc(100% - 2 * var(--workspace-edge)),2020px); margin:0 auto; min-height:calc(100dvh - 58px);
  padding:clamp(16px,2.4vh,34px) 0 var(--workspace-edge); color:var(--text-primary);
  display:flex; flex-direction:column; --pad:clamp(20px,1.8vw,36px);
}
.workshop-slots header { display:flex; align-items:center; gap:16px; }
.workshop-slots>header { margin:0 0 clamp(15px,2vh,26px); }
.workshop-slots header span { display:flex; align-items:center; gap:7px; font-size:15px; color:#527065; overflow-wrap:anywhere; }
.workshop-slots>header span { border-left:1px solid var(--atlas-line); padding-left:16px; }
.workshop-slots h1 { flex:none; margin:0; font:700 clamp(26px,2.2vw,38px)/1.3 var(--atlas-display,serif); }
.workshop-slots h2 { margin:0; font-size:clamp(19px,1.35vw,23px); }
.slot-grid { display:grid; grid-template-columns:var(--workspace-grid); gap:var(--workspace-gap); flex:1; }
@media(min-width:901px) {
  .workshop-slots { height:calc(100dvh - 58px); min-height:625px; }
  .slot-grid { grid-template-rows:minmax(0,1fr); min-height:0; }
  .slot-create { overflow-y:auto; }
}
.slot-create,.slot-list {
  display:flex; flex-direction:column; min-width:0; border-radius:13px;
  border:1px solid #c6d1c7; background:#fcfbf7ed; overflow:hidden; box-shadow:0 5px 14px #1d3e3106;
}
.slot-create { grid-column:span 5; }
.slot-create .slot-cover { display:block; flex:1 1 0; min-height:140px; width:100%; height:0; }
.slot-create fieldset { flex:none; border:0; margin:0; padding:var(--pad); display:grid; gap:clamp(8px,1.2vh,14px); min-width:0; font-weight:600; font-size:var(--ui-label-size); }
.slot-create fieldset>label,.slot-create #map-choice { margin-top:6px; }
.slot-create [role=alert] { color:#8d2d20; }
.slot-create input,.slot-map-choice button {
  border:1px solid #b7c8bf; background:#fff; color:#1d3e35; border-radius:8px;
  min-height:clamp(44px,5.4vh,54px); min-width:0; padding:8px 12px; font-size:var(--ui-label-size);
}
.slot-create button { display:flex; align-items:center; justify-content:center; gap:8px; }
.slot-map-choice { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.slot-map-choice button[aria-pressed=true] { color:#133f34; border-color:#1d6556; background:#deeee6; font-weight:650; }
.slot-create .primary-button { margin-top:10px; min-height:clamp(46px,5.5vh,56px); border-radius:8px; background:var(--action-primary); font-size:var(--ui-label-size); }
.slot-create .primary-button:hover { background:var(--action-primary-hover); }
.slot-list { grid-column:span 7; padding-inline:var(--pad); }
.slot-list header,.slot-list footer { flex:none; display:flex; justify-content:space-between; padding-block:clamp(14px,2.1vh,24px); }
.slot-list footer { margin-top:auto; justify-content:flex-end; }
.slot-list footer button { display:flex; gap:7px; align-items:center; text-decoration:none; font-size:15px; color:var(--action-primary); }
.slot-rows {
  display:flex; flex-direction:column; gap:clamp(10px,1.45vh,18px); flex:1 0 auto; height:0; min-height:0;
  overflow:auto; padding:2px 5px; margin:0 -5px; scrollbar-width:thin; overscroll-behavior:contain;
}
.slot-row {
  --plan-size:clamp(86px,11.6vh,128px);
  flex:none; display:grid; grid-template-columns:var(--plan-size) minmax(0,1fr) auto; gap:clamp(14px,1.4vw,24px);
  align-items:center; text-align:left; color:inherit; background:#fffefa; border:1px solid #cdd8cf;
  border-radius:10px; padding:clamp(13px,1.6vh,20px) clamp(14px,1.25vw,24px);
  transition:background-color .16s,border-color .16s; font-variant-numeric:tabular-nums;
}
.slot-row.is-recent {
  --plan-size:clamp(112px,15.5vh,190px); background-color:#193f34; color:#fffdf6; border-color:#193f34;
  color-scheme:dark; background-image:linear-gradient(90deg,#193f34 27%,#193f34b5),url('/assets/patterns/archive.svg');
  background-size:100% 100%,auto 180%; background-position:right 72%; background-repeat:no-repeat;
}
.slot-rows.is-short .slot-row { flex:1 0 auto; max-height:clamp(160px,23vh,270px); }
.slot-rows.is-short .slot-row.is-recent { flex:1.45 0 auto; max-height:clamp(188px,30vh,335px); }
.slot-row .slot-plan { height:auto; aspect-ratio:1; }
.slot-row:hover,.slot-row:focus-visible { background-color:#eff5ee; border-color:#6d9888; }
.slot-row.is-recent:is(:hover,:focus-visible) { background-color:#204d40; }
.slot-row:focus-visible { outline-offset:-3px; }
.slot-row.is-recent:focus-visible { outline-color:#b6ebce; }
.slot-info { display:grid; gap:clamp(7px,1vh,14px); min-width:0; }
.slot-info strong { font-size:clamp(18px,1.28vw,24px); line-height:1.4; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.is-recent .slot-info strong { font:700 clamp(21px,1.7vw,32px)/1.4 var(--atlas-display); }
.slot-meta,.slot-stats,.slot-meta b,.slot-stats span,.slot-status,.slot-open { display:flex; align-items:center; }
.slot-meta,.slot-stats { color:#566b62; font-size:var(--ui-meta-size); flex-wrap:wrap; gap:5px 14px; line-height:1.5; }
.slot-stats span,.slot-meta b { gap:6px; white-space:nowrap; }
.slot-meta b { color:#ace5cb; font-weight:550; }
.slot-status { gap:6px; color:#745322; font-weight:600; }
.slot-status[data-status=published] { color:#23694f; }
.slot-status[data-status=validated] { color:#305f75; }
.slot-status::before { content:""; width:7px; height:7px; border-radius:50%; background:currentColor; }
.is-recent :is(.slot-meta,.slot-stats) { color:#c4d9cf; }
.is-recent .slot-status { color:#efd2a1; }
.is-recent .slot-status[data-status=published] { color:#abe1c5; }
.slot-open { gap:8px; justify-content:center; color:var(--action-primary); font-size:15px; font-weight:600; white-space:nowrap; }
.is-recent .slot-open { background:#d9eee0; min-height:42px; padding:0 14px; border-radius:7px; }
.slot-empty { padding:32px 14px; flex:1; display:grid; place-content:center; justify-items:center; gap:10px; text-align:center; color:var(--text-secondary); }
.slot-empty strong { color:var(--text-primary); font-size:19px; }
.workshop-slots button:not(:disabled) { cursor:pointer; }
.workshop-slots button:disabled { opacity:.55; }
@media(max-height:800px) {
  .workshop-slots { --pad:18px; padding-block:14px 18px; }
  .slot-create fieldset { gap:8px; }
  .slot-row { padding-block:10px; }
  .slot-list header,.slot-list footer { padding-block:14px; }
}
@media(max-width:1180px) {
  .slot-create fieldset { padding:18px; }
  .slot-map-choice button { padding-inline:5px; font-size:14px; }
  .slot-row { padding-inline:12px; gap:12px; }
  .slot-open span { display:none; }
  .is-recent .slot-open { min-height:34px; padding-inline:7px; }
}
@media(max-width:900px) {
  .workshop-slots { --pad:16px; padding-block:16px; }
  .slot-create,.slot-list { grid-column:1/-1; }
  .slot-rows { height:auto; }
  .slot-rows.is-short .slot-row,.slot-rows.is-short .slot-row.is-recent { max-height:none; }
  .slot-create .slot-cover { height:185px; min-height:0; flex:none; }
  .slot-empty { padding:24px 8px; }
  .workshop-slots>header { flex-wrap:wrap; gap:8px 14px; }
}
@media(max-width:600px) {
  .workshop-slots { --pad:12px; }
  .slot-create fieldset { padding:14px; }
  .slot-create .slot-cover { height:140px; }
  .slot-map-choice { gap:6px; }
  .slot-map-choice button { gap:4px; font-size:13px; padding:6px 2px; }
  .slot-row,.slot-row.is-recent { --plan-size:64px; grid-template-columns:var(--plan-size) minmax(0,1fr); gap:11px; padding:12px 10px; }
  .slot-meta { gap:3px 8px; font-size:13px; }
  .slot-meta b { display:none; }
  .slot-open,.slot-row.is-recent .slot-open { display:none; }
  .slot-info { gap:5px; }
  .slot-info strong,.is-recent .slot-info strong { font-size:17px; }
  .slot-stats { gap:4px 9px; font-size:13px; }
  .slot-stats svg { display:none; }
}
</style>
