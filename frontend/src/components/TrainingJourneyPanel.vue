<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Drill } from '../domain/drill'
import type { TrainingAction, TrainingJourney } from '../domain/training'
import { navigation, statusOfTraining } from '../domain/trainingStatus'
import AppIcon from './AppIcon.vue'
import TrainingChecks from './TrainingChecks.vue'

const props = defineProps<{ journey: TrainingJourney; drill: Drill; busy: boolean }>()
const emit = defineEmits<{ action: [action: TrainingAction]; ask: [] }>()
const phases = [
  { id: 'prepare', label: '简报' }, { id: 'detect', label: '确认' },
  { id: 'respond', label: '执行' }, { id: 'verify', label: '核验' }, { id: 'review', label: '复盘' },
]
const phaseIndex = computed(() => phases.findIndex(phase => phase.id === props.journey.phase))
const isReady = computed(() => props.drill.status === 'ready')
const isEnded = computed(() => props.drill.status === 'ended')
const patrol = computed(() => props.drill.simulation.patrol)
const robotCount = computed(() => patrol.value?.vehicles?.length ?? (props.journey.resources.robot_state ? 1 : 0))
const state = computed(() => statusOfTraining(props.drill))
const showExtra = ref(false)
const briefOpen = ref(isReady.value)
watch(isReady, ready => { briefOpen.value = ready; showExtra.value = false })
watch(() => props.journey.phase, () => { showExtra.value = false })
const suggestions = computed(() => [...props.journey.actions, ...(showExtra.value ? props.journey.additional_actions ?? [] : [])])
const waiting = computed(() => props.journey.waiting.filter(row => !suggestions.value.some(s => s.id === row.id)))
const risk = computed(() => {
  const sim = props.drill.simulation
  const hints = []
  if (sim.environment.south_lane === 'blocked') hints.push('南侧通道封闭')
  else if (sim.environment.south_lane === 'restricted') hints.push('南侧通道受限')
  if (sim.environment.east_hydrant === 'failed') hints.push('东侧消火栓失效')
  if (props.journey.resources.staff_available < props.journey.briefing.priority_people.length) hints.push('重点人员多于可用岗位')
  return hints.join(' · ')
})
const tip = computed(() => {
  if (!patrol.value || props.journey.briefing.mode !== 'teaching' || isEnded.value) return ''
  if (patrol.value.state === 'surveying') return '采样连续命中后开放核查任务'
  if (patrol.value.state === 'detected') return '单人练习可由总控代办'
  return ''
})
const showDetail = (action: TrainingAction, index:number) =>
  index === 0 || action.severity === 'urgent' || ['plan','locate','vehicles','robot'].includes(action.kind)
const icons:Partial<Record<TrainingAction['kind'],string>> = {
  start:'play', finish:'award', plan:'route', task:'tasks', locate:'target', rollcall:'rollcall', map:'map',
  vehicles:'truck', patrol:'route', robot:'robot', indoor:'building', acknowledge:'alert', review:'history',
  households:'door', execution:'pulse', missions:'tasks',
}
function go(kind:TrainingAction['kind'], label:string, target?:string) {
  emit('action', navigation(kind, label, target))
}
</script>

<template>
  <div class="training-journey">
    <ol class="training-journey__stages" aria-label="本次训练流程">
      <li v-for="(phase,i) in phases" :key="phase.id" :data-past="i < phaseIndex"
          :aria-current="journey.phase===phase.id?'step':undefined">
        <span aria-hidden="true"><AppIcon v-if="i < phaseIndex" name="check" :size="13" :stroke-width="2.4"/><template v-else>{{i+1}}</template></span>
        {{ phase.label }}
      </li>
    </ol>
    <section class="training-journey__current" aria-label="当前任务">
      <h3><span>{{ isReady ? journey.briefing.case_title : journey.title }}</span>
        <button class="training-journey__ask" aria-label="询问当前任务与依据" title="询问依据" type="button" :disabled="busy" @click="emit('ask')"><AppIcon name="book" :size="16"/>询问依据</button>
      </h3>
      <p v-if="isReady || journey.summary">{{ isReady ? journey.briefing.objective : journey.summary }}</p>
      <p v-if="isReady && drill.retraining" class="patrol-tip">上轮 {{ drill.retraining.score }} 分<template v-if="drill.retraining.focus"> · 重点复练 {{ drill.retraining.focus.name }} {{ drill.retraining.focus.score }}/{{ drill.retraining.focus.max_score }}</template></p>
      <p v-else-if="tip" class="patrol-tip">{{tip}}</p>
      <p v-if="isReady && risk" class="journey-warning"><AppIcon name="alert" :size="17"/>{{risk}}</p>
      <dl v-if="!isReady && !state.noFireDrill" class="journey-figures">
        <div><dt>已到场</dt><dd>{{state.arrived}}<small> / {{state.total}} 人</small></dd></div>
        <div><dt>已清点</dt><dd>{{state.counted}}<small> / {{state.total}} 人</small></dd></div>
        <div><dt>已核验</dt><dd>{{state.verified}}<small> / {{drill.tasks.length}} 项</small></dd></div>
      </dl>
      <p v-if="state.overdue" class="journey-warning"><AppIcon name="clock" :size="17"/>{{state.overdue}} 项超时待核验</p>
      <div v-if="journey.paused" class="training-journey__pause">
        <span>移动与计时已暂停</span>
        <button type="button" :disabled="busy" @click="go('resume','继续训练')"><AppIcon name="play" :size="16"/>继续训练</button>
      </div>
      <ol class="training-journey__actions">
        <li v-for="(action,i) in suggestions" :key="action.id">
          <button type="button" :disabled="busy || (journey.paused && action.kind==='acknowledge')"
            :data-urgent="action.severity==='urgent'" :data-primary="i===0" @click="emit('action',action)">
            <i class="journey-action-symbol"><AppIcon :name="icons[action.kind]??'tasks'" :size="19"/></i>
            <span><strong>{{ action.label }}</strong><small v-if="showDetail(action,i) && action.detail">{{journey.paused && action.kind==='acknowledge'?'继续训练后可确认':action.detail}}</small></span>
            <AppIcon :name="i===0?'arrowRight':'chevron'" :size="17"/>
          </button>
        </li>
      </ol>
      <div v-if="journey.additional_action_count" class="training-journey__links">
        <button v-if="journey.additional_actions?.length" type="button" :aria-expanded="showExtra" @click="showExtra=!showExtra">
          {{ showExtra ? '收起' : '更多待办 · '+journey.additional_action_count }}<AppIcon name="chevron" :size="16"/>
        </button>
        <button v-else-if="journey.additional_action_count" type="button" @click="go('missions','全部处置任务')">查看全部处置任务</button>
      </div>
    </section>
    <section v-if="waiting.length" class="training-journey__waiting" aria-label="正在等待">
      <h3>执行进度 <small v-if="journey.paused">已暂停</small></h3>
      <button v-for="row in waiting" :key="row.id" :disabled="busy" :data-urgent="row.severity==='urgent'" @click="emit('action',row)">
        <i class="journey-waiting-dot" aria-hidden="true"/>
        <span><strong>{{row.label}}</strong><small>{{row.detail}}</small></span><AppIcon name="chevron" :size="16"/>
      </button>
    </section>
    <details class="training-journey__brief" :open="briefOpen" @toggle="briefOpen=($event.target as HTMLDetailsElement).open">
      <summary>{{isReady?'人员与资源':'训练简报'}} · {{journey.briefing.mode==='teaching'?'教学':'考核'}}</summary>
      <p v-if="!isReady">{{journey.briefing.objective}}</p>
      <dl class="training-journey__facts">
        <div v-if="!isReady"><dt>场景</dt><dd>{{journey.briefing.case_title}}</dd></div>
        <div><dt>{{patrol?'隐患位置':isReady&&journey.briefing.fire_location.includes('触发')?'事件安排':'事发位置'}}</dt><dd>{{journey.briefing.fire_location}}</dd></div>
        <div><dt>人员范围</dt><dd>{{journey.briefing.population}} 人，含 {{journey.briefing.priority_people.length}} 名重点人员</dd></div>
        <div><dt>护送岗位</dt><dd>{{journey.resources.staff_available}}/{{journey.resources.staff_total}} 个可用</dd></div>
        <div><dt>设备资源</dt><dd>{{robotCount?'机器人 '+robotCount+' 台':'无机器人'}} · 应急车 {{journey.resources.vehicles.length}} 辆</dd></div>
      </dl>
      <p v-if="journey.briefing_origin!=='frozen'" class="training-journey__meta">历史场次 · 简报由场景配置生成</p>
      <h4 v-if="journey.briefing.priority_people.length">重点人员</h4>
      <ul v-if="journey.briefing.priority_people.length" class="training-journey__people">
        <li v-for="person in journey.briefing.priority_people" :key="person.id">
          <button type="button" @click="go('locate',person.label,person.id)"><AppIcon name="target" :size="16"/>{{person.label}}{{person.floor?' · '+person.floor+' 层':''}}</button>
        </li>
      </ul>
      <h4 v-if="journey.briefing.responsibilities.length">责任任务</h4>
      <ul class="training-journey__responsibilities"><li v-for="task in journey.briefing.responsibilities" :key="task.id">
        <button type="button" @click="go('task',task.title,task.id)"><span>{{task.title}}<small>{{task.role}}</small></span><AppIcon name="arrowRight" :size="16"/></button>
      </li></ul>
      <details class="journey-rules"><summary>完成条件与评分项</summary>
      <ul class="journey-conditions"><li v-for="condition in journey.briefing.completion_conditions" :key="condition">{{condition}}</li></ul>
      <p class="training-journey__meta">评分项 · {{journey.briefing.measures.join('、')}}</p>
      </details>
    </details>
    <section v-if="!isReady" class="training-journey__completion" aria-label="完成条件">
      <h3>{{isEnded?'遗留事项':'结束前核对'}}</h3>
      <TrainingChecks :completion="journey.completion" :readonly="isEnded" :busy="busy" @action="emit('action',$event)"/>
      <p v-if="state.active" class="journey-warning"><AppIcon name="fire" :size="17"/>{{state.fireText}}</p>
      <div class="training-journey__links">
        <button type="button" @click="go('missions','处置与执行')"><AppIcon name="tasks" :size="17"/>处置与执行</button>
        <button type="button" @click="go('rollcall','集合清点')"><AppIcon name="rollcall" :size="17"/>集合清点</button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.training-journey {
  display:flex; flex-direction:column; min-height:100%; min-width:0; color:var(--field-text);
  font-size:var(--ui-body-size); line-height:1.55; overflow-wrap:anywhere; font-variant-numeric:tabular-nums;
}
.training-journey :is(p,h3,h4,ul,ol,dl,dd) { margin:0; }
.training-journey :is(ul,ol) { padding:0; list-style:none; }
.training-journey h3 { font-size:18px; line-height:1.45; margin-bottom:8px; display:flex; align-items:center; justify-content:space-between; gap:8px; }
.training-journey h3>span,.training-journey strong { text-wrap:pretty; }
.training-journey h4 { font-size:16px; margin:20px 0 6px; }
.training-journey button {
  display:flex; gap:9px; align-items:center; min-height:44px; max-width:100%; font:inherit; line-height:1.45; color:inherit;
  border:0; border-radius:6px; padding:7px 0; text-align:left; cursor:pointer; background:none; overflow-wrap:anywhere;
}
.training-journey button>span { min-width:0; flex:1; }
.training-journey svg { flex:none; }
.training-journey button:hover { color:var(--field-accent); }
.training-journey button:disabled { opacity:.7; cursor:default; }
.training-journey :is(small,dt,.training-journey__meta) { display:block; color:var(--field-muted); font-size:var(--ui-meta-size); font-weight:400; }
.training-journey :is(button,summary):focus-visible { outline:2px solid var(--field-accent); outline-offset:-2px; }
.training-journey .training-journey__stages {
  display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); margin:18px -5px 20px;
}
.training-journey__stages li {
  position:relative; display:grid; justify-items:center; gap:5px; color:var(--field-muted); font-size:var(--ui-meta-size);
}
.training-journey__stages li span {
  display:grid; place-items:center; width:23px; height:23px; border-radius:50%;
  border:1px solid #55786b; font-size:13px; line-height:1; font-weight:600;
}
.training-journey__stages li:not(:last-child)::after {
  content:""; position:absolute; top:11px; left:calc(50% + 15px); width:calc(100% - 30px); height:1px; background:#416558;
}
.training-journey__stages [data-past=true] span { color:var(--field-accent); border-color:#77ab92; }
.training-journey__stages li[data-past=true]::after { background:#77ab92; }
.training-journey__stages [aria-current] { color:var(--field-accent); font-weight:650; }
.training-journey__stages [aria-current] span { border-color:var(--field-accent); background:var(--field-accent); color:#133b2d; }
.training-journey__current>p:not(.journey-warning) { font-size:var(--ui-meta-size); color:#c1d6cb; text-wrap:pretty; }
.training-journey .training-journey__actions { margin-top:12px; }
.training-journey__actions button { width:100%; padding:12px 5px; gap:10px; align-items:flex-start; }
.training-journey__actions button>span { padding-top:3px; }
.training-journey__actions strong,.training-journey__waiting strong { font-weight:600; }
.training-journey__actions li+li+li { border-top:1px solid var(--field-line); }
.training-journey__actions button[data-primary=true] {
  border:1px solid #507c69; border-radius:9px; background:var(--field-selected); padding:12px 10px;
}
.training-journey__actions button[data-primary=true] small { color:#cbe2d6; }
.journey-action-symbol {
  display:grid; place-items:center; flex:none; width:31px; height:31px; color:var(--field-accent);
  background:#a7e3c615; border-radius:8px;
}
.training-journey button[data-urgent=true] .journey-action-symbol { color:var(--field-amber); background:#efba741c; }
.training-journey__actions button>svg,.training-journey__waiting button>svg { align-self:center; color:var(--field-muted); }
.training-journey__actions button[data-primary=false]>svg,.training-journey__waiting button>svg { transform:rotate(-90deg); }
.training-journey__actions button:not(:disabled):hover,.training-journey__waiting button:hover { background:var(--field-control); }
.training-journey__actions button[data-primary=true]:not(:disabled):hover { background:#2d614f; color:#fff; }
.training-journey button small { line-height:1.55; margin-top:4px; }
.training-journey .journey-warning { display:flex; align-items:center; gap:8px; color:var(--field-amber); margin-top:10px; font-size:var(--ui-meta-size); }
.training-journey .patrol-tip { padding-left:12px; border-left:2px solid #75baa3; margin:10px 0; }
.training-journey__pause { display:flex; justify-content:space-between; align-items:center; gap:8px; font-size:var(--ui-meta-size); color:#c9ded6; }
.training-journey__pause button { flex-shrink:0; padding:8px; color:var(--field-accent); background:var(--field-control); }
.training-journey__links { display:flex; gap:0 16px; flex-wrap:wrap; justify-content:space-between; align-items:center; margin:2px 0; }
.training-journey__links button,.training-journey h3 .training-journey__ask { color:var(--field-accent); font-size:var(--ui-meta-size); font-weight:500; white-space:nowrap; gap:6px; }
.training-journey__links [aria-expanded=true] svg { transform:rotate(180deg); }
.training-journey h3 .training-journey__ask { margin:-8px 0; flex:none; }
.training-journey__current { padding-bottom:8px; }
.training-journey .journey-figures {
  display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); margin:15px 0;
  padding:12px 0; border-block:1px solid var(--field-line); text-align:center;
}
.journey-figures>div+div { border-left:1px solid var(--field-line); }
.journey-figures dd { font-size:21px; line-height:1.4; font-weight:650; }
.training-journey .journey-figures dd small { display:inline; white-space:nowrap; margin-left:3px; }
.training-journey__waiting,.training-journey__brief,.training-journey__completion { border-top:1px solid var(--field-line); padding:14px 0 12px; }
.training-journey__waiting button,.training-journey__responsibilities button { width:100%; padding:9px 2px; justify-content:space-between; }
.training-journey__waiting button+button,.training-journey__responsibilities li+li { border-top:1px solid var(--field-line); border-radius:0; }
.journey-waiting-dot { align-self:flex-start; width:7px; height:7px; border-radius:50%; background:#87b9a3; margin:9px 5px; flex:none; }
[data-urgent=true] .journey-waiting-dot { background:var(--field-amber); }
.training-journey__brief summary{min-height:44px;align-content:center;cursor:pointer;font-weight:600}
.training-journey__facts>div{display:grid;grid-template-columns:80px 1fr;gap:6px;align-items:baseline;border-bottom:1px solid var(--border-default);padding:11px 0}
.training-journey .training-journey__meta{margin-top:12px}
.training-journey__people{display:flex;flex-wrap:wrap;gap:6px}
.training-journey__people button{padding:8px 10px;background:#163b34}
.journey-rules{margin-top:12px}
.training-journey .journey-conditions{list-style:disc;padding-left:20px}
.training-journey__completion{margin-top:auto;padding-bottom:0}
@media(min-height:960px){.training-journey__current{padding-bottom:10px}.training-journey__actions button{padding:14px}.training-journey__facts>div{padding:13px 0}}
@media(max-width:400px){.training-journey__actions button{gap:8px;padding-inline:8px}.training-journey__facts>div{grid-template-columns:64px minmax(0,1fr)}}
</style>
