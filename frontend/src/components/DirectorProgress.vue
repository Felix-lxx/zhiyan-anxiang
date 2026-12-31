<script setup lang="ts">
import { computed } from 'vue'
import AppIcon from './AppIcon.vue'
import type { SurveyProjection } from '../domain/patrol'
import { navigation, surveyBeforeIgnition } from '../domain/trainingStatus'
import type { TrainingAction, TrainingJourney } from '../domain/training'

const props=defineProps<{
  overviewOpen?:boolean;patrol?:SurveyProjection;journey:TrainingJourney;status:string;arrived:number;counted:number;population:number;pendingTasks:number;busy:boolean
}>()
const emit=defineEmits<{overview:[];action:[value:TrainingAction];replay:[]}>()
const surveyOnly = computed(()=>surveyBeforeIgnition(props.patrol))
const primary=computed<TrainingAction|undefined>(() => {
  if (props.status==='paused') return props.overviewOpen ? undefined : navigation('resume','继续演练')
  if (props.overviewOpen) {
    if (props.status==='ready') return navigation('missions','查看任务清单')
    if (surveyOnly.value) return navigation('patrol','巡检进度')
    if (props.arrived>props.counted && props.journey.actions[0]?.kind!=='rollcall') return navigation('rollcall','核对到场人员')
    if (!props.journey.completion.ready && props.journey.waiting.length) return navigation('execution','查看执行进度')
    return undefined
  }
  return props.journey.actions[0]
})
const phaseLabels={prepare:'演练准备',detect:'现场确认',respond:'组织处置',verify:'核验清点',review:'结果复盘'}
const detail=computed(()=>{
  if (props.status==='ready') return props.population+' 名居民 · '+props.journey.briefing.priority_people.length+' 名重点人员 · '+props.pendingTasks+' 项任务'
  if (props.patrol && surveyOnly.value) return '已巡检 '+Math.round(props.patrol.covered_m2)+' ㎡ · '+props.pendingTasks+' 项待核查'
  const people = props.population ? '到场 '+props.arrived+'/'+props.population+' 人 · 已清点 '+props.counted+' 人' : '本场无居民'
  return people+' · 待处置 '+props.pendingTasks+' 项'
})
</script>
<template>
  <section class="director-progress" aria-label="当前训练进展">
    <button type="button" class="director-progress__overview" aria-label="查看当前任务详情" @click="emit('overview')">
      <span class="director-progress__phase">{{phaseLabels[journey.phase]}}</span>
      <strong>{{status==='ready' ? journey.briefing.case_title : journey.title}}</strong>
      <small>{{detail}}</small>
    </button>
    <div class="director-progress__actions">
      <button v-if="primary" type="button" class="director-progress__primary" :disabled="busy" :title="primary.detail" @click="emit('action',primary)"><span>{{primary.label}}</span><AppIcon name="arrowRight" :size="18"/></button>
      <button v-if="status!=='ended' && status!=='ready'" type="button" class="director-progress__replay" :disabled="busy" aria-label="进入回放与复盘" @click="emit('replay')"><AppIcon name="history" :size="18"/><span>回放</span></button>
    </div>
  </section>
</template>
<style scoped>
.director-progress { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:16px; align-items:center; width:100%; min-width:0; }
.director-progress button { font:inherit; min-height:44px; border:1px solid #48695e; border-radius:8px; color:var(--field-text); cursor:pointer; }
.director-progress button.director-progress__overview {
  min-width:0; display:grid; grid-template-columns:auto minmax(0,1fr); column-gap:16px; align-items:center;
  padding:0; background:none; border:0; text-align:left;
}
.director-progress__overview .director-progress__phase {
  grid-row:span 2; display:flex; align-items:center; gap:7px; border-right:1px solid var(--field-line);
  align-self:stretch; padding-right:16px; color:var(--field-accent); font-size:var(--ui-label-size); font-weight:600; white-space:nowrap;
}
.director-progress__phase::before { content:""; background:currentColor; width:7px; height:7px; border-radius:50%; }
.director-progress__overview small { font-size:var(--ui-meta-size); font-variant-numeric:tabular-nums; line-height:1.5; color:var(--field-muted); }
.director-progress__overview strong { font-size:var(--ui-body-size); line-height:1.5; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.director-progress__overview:hover strong { color:var(--field-accent); }
.director-progress__actions { display:flex; gap:10px; align-items:center; }
.director-progress__actions button { display:flex; align-items:center; justify-content:center; gap:8px; padding:9px 14px; }
.director-progress__actions .director-progress__primary { background:var(--field-accent); color:#10372c; border-color:var(--field-accent); max-width:330px; font-weight:650; }
.director-progress__actions .director-progress__primary:hover { background:#c5edd9; }
.director-progress__primary span { overflow-wrap:anywhere; }
.director-progress__replay { background:var(--field-control); }
.director-progress__replay:hover { background:var(--field-selected); }
.director-progress button:focus-visible { outline:2px solid var(--field-accent); outline-offset:3px; }
.director-progress button:disabled { opacity:.55; cursor:default; }
@media(max-width:1140px) {
 .director-progress button.director-progress__overview { gap:3px 12px; }
 .director-progress__overview .director-progress__phase { grid-row:auto; padding-right:12px; font-size:var(--ui-meta-size); }
 .director-progress__overview small { grid-column:1/-1; }
 .director-progress__actions button { padding-inline:11px; }
}
@media(max-width:760px) {
 .director-progress { grid-template-columns:minmax(0,1fr); gap:10px; }
 .director-progress__overview strong { font-size:16px; }
 .director-progress__actions { width:100%; }
 .director-progress__actions .director-progress__primary { flex:1; max-width:none; }
 .director-progress__actions button { padding:8px 12px; font-size:14px; }
 .director-progress__overview small { font-size:14px; }
}
</style>
