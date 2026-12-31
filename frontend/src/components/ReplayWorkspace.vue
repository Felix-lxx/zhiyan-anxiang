<script setup lang="ts">
import { eventJournal } from '../domain/eventJournal'
import { computed, nextTick, ref, watch } from 'vue'
import { firstLoss, scoreReferences } from '../domain/trainingStatus'
import TrainingComparison from './TrainingComparison.vue'
import type { Drill, DrillEvent } from '../domain/drill'
import DigitalTwinArena from './DigitalTwinArena.vue'
import AppIcon from './AppIcon.vue'
import TrainingOutcome from './TrainingOutcome.vue'
import TrainingArchivePanel from './TrainingArchivePanel.vue'
import PatrolEvidence from './PatrolEvidence.vue'
import type { SurveyProjection } from '../domain/patrol'
import ReportExport from './ReportExport.vue'
import ReplayTimeline from './ReplayTimeline.vue'
import { useReveal } from '../composables/workspaceMotion'
import ProfessionalReview from './ProfessionalReview.vue'
const analysisPending = ref(false)
import type { ReportFormat } from '../api/client'
const props=defineProps<{drill:Drill;displayed:Drill;at:number;playing:boolean;busy:boolean;loading:boolean;exporting:boolean;apiBaseUrl:string;accessToken:string;canRetrain?:boolean}>()
const emit=defineEmits<{back:[];retrain:[];'open-drill':[id:string];seek:[at:number];play:[];fork:[at:number,sequence?:number];compare:[];export:[format:ReportFormat];knowledge:[documentId:string];assistant:[context?:{kind:'score'|'replay';id?:string;label:string;type?:string;detail?:string}]}>()
const selected=ref<string>(''), evidenceIndex=ref(0)
useReveal(evidenceIndex,['.atlas-replay__evidence > h3','.atlas-replay__rule:first-of-type,.replay-references'])
const root = ref<HTMLElement | null>(null)
const arena = ref<InstanceType<typeof DigitalTwinArena> | null>(null)
const patrolEvidence=ref<SurveyProjection|null>(null)
const indoorFloors=computed(()=>[...new Set(props.displayed.simulation.environment.indoor?.zones.filter(zone=>zone.floor>0).map(zone=>zone.floor)??[])].sort((a,b)=>a-b))
const indoorFloor=ref<number>()
watch(()=>props.drill.id,()=>{indoorFloor.value=undefined})
function reveal(section: 'events' | 'report' | 'branch' | 'focus', residentId?: string) {
  if (section === 'branch') selected.value = ''
  if (section === 'focus' && residentId) arena.value?.focusResident(residentId)
  const selector = section === 'branch' ? '.atlas-replay__events header button' : section === 'report' ? '.atlas-replay__evidence' : section === 'focus' ? '.atlas-replay__world' : '.atlas-replay__events'
  const target = root.value?.querySelector<HTMLElement>(selector)
  if (target) { target.tabIndex = -1; target.scrollIntoView({ block: 'nearest' }); target.focus({ preventScroll: true }) }
}
defineExpose({ reveal })
const events=computed(()=>eventJournal(props.drill.events).sort((a,b)=>a.sequence-b.sequence))
const score=computed(()=>props.drill.score??props.drill.score_preview)
const evidence=computed(()=>score.value.details[evidenceIndex.value])
const compareOpen=ref(false)
const previousRound=computed(() => {
  if (props.drill.retraining) return props.drill.retraining.drill_id
  try { return sessionStorage.getItem('training-baseline:'+props.drill.id) ?? undefined }
  catch { return undefined }
})
const lost = computed(() => score.value.details.map((row,index) => ({row,index}))
  .filter(({row}) => row.applicable!==false && row.max_score!=null && row.score < row.max_score))
const relatedEvents = computed(() => scoreReferences(evidence.value, events.value))
async function openEvidence(index:number) {
  evidenceIndex.value=index
  await nextTick()
  const header = root.value?.querySelector<HTMLElement>('.atlas-replay__evidence>header')
  header?.scrollIntoView({block:'start'})
  header?.focus({preventScroll:true})
}
async function toggleComparison() {
  compareOpen.value=!compareOpen.value
  await nextTick()
  root.value?.querySelector('.comparison-sheet')?.scrollIntoView({block:'nearest'})
}
import { elapsedClock as clock } from '../domain/displayTime'
// Pin a sequence only for an explicit event choice. A time seek uses the full
// snapshot at that second, even when several events share the same clock.
const chosen = computed(() => events.value.find(e => e.id === selected.value && e.elapsed_seconds === props.at))
const cursor = computed(() => {
  if (chosen.value) return chosen.value
  const list = events.value
  for (let i = list.length - 1; i >= 0; i--) {
    if (list[i].elapsed_seconds <= props.at) return list[i]
  }
})
const branchHint = computed(() => {
  if (chosen.value?.event_type === 'drill.created') return '创建场次之前没有可回放的现场，请先选择后续事件'
  if (props.playing) return '请先暂停回放'
  return chosen.value ? '从所选事件发生前创建分支' : '从当前回放时刻创建分支'
})
const canFork = computed(() => chosen.value?.event_type !== 'drill.created' && !props.busy && !props.loading && !props.playing && props.at === props.displayed.elapsed_seconds)
function seek(at: number, eventId = '') {
  if (props.playing) emit('play')
  selected.value = eventId
  emit('seek', at)
}
function choose(event: DrillEvent) { seek(event.elapsed_seconds, event.id) }
function fork() {
  if (canFork.value) emit('fork', props.at, chosen.value?.sequence)
}
function togglePlayback() {
  selected.value = ''
  if (!props.playing && props.at >= props.drill.elapsed_seconds) emit('seek', 0)
  emit('play')
}
watch(() => props.at, () => { if (!chosen.value) selected.value = '' })
watch([() => props.drill.id, () => props.drill.status], () => {
  selected.value = ''
  compareOpen.value = false
  evidenceIndex.value = Math.max(0, firstLoss(score.value))
}, {immediate:true})
watch(() => cursor.value?.id, () => {
  // Move only this scroll pane. Never scroll the entire mobile page or steal focus.
  const pane = root.value?.querySelector<HTMLElement>('.atlas-replay__events')
  const row = pane?.querySelector<HTMLElement>('[aria-current="time"]')
  if (!pane || !row) return
  const header = pane.querySelector('header')?.offsetHeight ?? 0
  const { top, bottom } = pane.getBoundingClientRect()
  const bounds = row.getBoundingClientRect()
  if (bounds.top < top + header || bounds.bottom > bottom) {
    pane.scrollTop += bounds.top - top - header - Math.max(0, (pane.clientHeight - header - bounds.height) / 2)
  }
}, { flush: 'post' })
</script>
<template>
 <section ref="root" class="atlas-replay" aria-label="演练复盘" data-ui-theme="immersive">
  <header class="atlas-replay__header"><button @click="emit('back')"><AppIcon name="back"/>返回现场</button><strong>智演安巷 <span>演练复盘</span></strong><small>{{ drill.status==='ended'?'现场已冻结':drill.status==='paused'?'只读回放 · 现场暂停':drill.status==='ready'?'只读回放 · 尚未开演':'历史过程只读，实时演练仍在运行' }}</small></header>
  <div class="atlas-replay__heading"><div><h1>{{drill.name}}</h1><p>演练时长 {{clock(drill.elapsed_seconds)}} · {{drill.simulation.summary.total}} 位居民 · {{events.length}} 条过程记录</p></div><div class="atlas-replay__score"><span>{{drill.score?'最终得分':'当前过程得分'}}</span><b>{{score.total_score}}</b><span>/ 100</span></div><div class="atlas-replay__heading-actions"><button @click="emit('assistant',{kind:'replay',label:'历史时刻 '+clock(at),type:'演练复盘',detail:'当前正在查看的只读历史快照'})"><AppIcon name="brain"/>AI 解读 {{clock(at)}}</button><ReportExport :label="analysisPending ? '导出数据版' : '导出本场报告'" :disabled="!drill.score||busy" :exporting="exporting" @export="emit('export', $event)"/></div></div>
  <div class="atlas-replay__grid">
   <aside class="atlas-replay__events">
     <header>
       <h2>过程事件 <small>{{events.length}}</small></h2>
       <button :disabled="!canFork" :title="branchHint" @click="fork"><AppIcon name="split"/>创建决策分支</button>
     </header>
     <ol>
       <li v-for="(event,index) in events" :key="event.id" :class="{'is-receipt':event.event_type==='command.accepted'}">
         <button :aria-current="cursor?.id===event.id ? 'time' : undefined" :aria-pressed="chosen?.id===event.id" @click="choose(event)">
           <span class="atlas-replay__number">{{String(index+1).padStart(2,'0')}}</span>
           <div>
             <time>{{clock(event.elapsed_seconds)}}</time>
             <strong>{{event.message}}</strong>
             <small>{{event.source}} #{{event.sequence}} · {{event.actor}}</small>
           </div>
         </button>
       </li>
     </ol>
     <p v-if="!events.length">本场尚无过程记录。</p>
   </aside>
   <div class="atlas-replay__world"><nav aria-label="复盘世界"><span>{{loading ? '读取中' : '历史现场'}} · {{clock(at)}}</span><button :disabled="!canFork" :title="branchHint" @click="fork">创建可操作分支</button><button :disabled="busy" @click="emit('compare')">双世界比较</button><label v-if="indoorFloors.length">观察楼层<select aria-label="复盘楼层" :value="indoorFloor??displayed.simulation.environment.indoor?.zones.find(zone=>zone.id===displayed.simulation.environment.indoor?.source_zone_id)?.floor" @change="indoorFloor=Number(($event.target as HTMLSelectElement).value);arena?.focusIndoorFloor(indoorFloor)"><option v-for="floor in indoorFloors" :key="floor" :value="floor">{{floor}} 层</option></select></label></nav><DigitalTwinArena ref="arena" :patrol-evidence="patrolEvidence" :key="drill.id" status="paused" :elapsed-seconds="displayed.elapsed_seconds" :robot="displayed.robot" :simulation="displayed.simulation" :events="displayed.events" compact :high-contrast="false"/><footer><div><h2>原决策 <small>当前回放 {{clock(displayed.elapsed_seconds)}}</small></h2><p>到达集合点 <strong>{{displayed.simulation.summary.evacuated}}</strong> / {{displayed.simulation.summary.total}} 人</p></div><div><p>烟气暴露 {{displayed.simulation.summary.smoke_exposed??0}} 人</p><p>拥堵 {{displayed.simulation.summary.congested??0}} 人 · 失联 {{displayed.simulation.summary.missing}} 人</p></div></footer></div>
   <aside class="atlas-replay__evidence">
        <TrainingOutcome :drill="drill" />
        <section v-if="drill.status==='ended' && drill.scene_id" class="replay-training" aria-label="复训与结果对比">
          <div>
            <button type="button" :disabled="busy||!canRetrain" title="按当前发布配置复训，保留原场次" @click="emit('retrain')"><AppIcon name="refresh" :size="17"/>再练一轮</button>
            <button type="button" :aria-expanded="compareOpen" :disabled="busy" @click="toggleComparison"><AppIcon name="compare" :size="17"/>对比两轮结果</button>
          </div>
          <p v-if="!canRetrain">发布场景后可复训</p>
          <TrainingComparison v-if="compareOpen" :api-base-url="apiBaseUrl" :access-token="accessToken"
            :scene-id="drill.scene_id" :scene-name="drill.journey?.briefing.case_title ?? drill.name"
            :current-id="drill.id" :previous-id="previousRound" @close="compareOpen=false" @open-drill="id=>emit('open-drill',id)"/>
        </section>
        <section v-if="lost.length" class="replay-loss" aria-label="待改进的评分项">
          <h3>待改进 <small>{{lost.length}} 项</small></h3>
          <button v-for="{row,index} in lost" :key="index" type="button" :aria-pressed="index===evidenceIndex"
            @click="openEvidence(index)">
            <span>{{row.name}}</span>
            <i aria-hidden="true"><i :style="{width:Math.max(0,Math.min(100,100*row.score/(row.max_score || 1)))+'%'}"/></i>
            <b>{{row.score}} / {{row.max_score}}</b><AppIcon name="arrowRight" :size="16"/>
          </button>
        </section>
        <PatrolEvidence v-if="displayed.simulation.patrol" :simulation="displayed.simulation" :drill-id="drill.id" :at="at" :api-base-url="apiBaseUrl" :access-token="accessToken" historical :max-at="drill.elapsed_seconds" :final-patrol="drill.simulation.patrol"
          @view="(mode,id)=>arena?.patrolView(mode,id)" @evidence="value=>patrolEvidence=value"
          @seek="seek" @focus="(x,y)=>arena?.focusPoint(x,y)"/>
        <header tabindex="-1">
          <h2>{{drill.score?'全场最终评分证据':'当前过程评分证据'}}</h2>
          <div>
            <button aria-label="上一项评分证据" :disabled="evidenceIndex===0" @click="evidenceIndex--"><AppIcon name="back"/></button>
            <button aria-label="下一项评分证据" :disabled="evidenceIndex>=score.details.length-1" @click="evidenceIndex++"><AppIcon name="arrowRight"/></button>
          </div>
        </header>
        <template v-if="evidence">
          <h3>{{evidence.name}} <b>{{evidence.score}} / {{evidence.max_score??'—'}}</b></h3>
          <div class="atlas-replay__rule">
            <h4>计分依据</h4><p>{{evidence.evidence}}</p>
            <div v-if="relatedEvents.length" class="replay-references">
              <button v-for="event in relatedEvents" :key="event.id" type="button" @click="choose(event)">
                <time>#{{event.sequence}} · {{clock(event.elapsed_seconds)}}</time>{{event.message}}
              </button>
            </div>
            <p v-else-if="evidence.evidence_status==='missing'||evidence.evidence_status==='not_recorded'">尚无对应操作记录，按观察时刻核对现场。</p>
            <p v-if="evidence.observed_at_seconds!==undefined && evidence.time_basis!=='observation'">统计截至 {{clock(evidence.observed_at_seconds)}}</p>
            <p v-if="evidence.related_command_at_seconds!=null">关联疏散指令 · {{clock(evidence.related_command_at_seconds)}}</p>
            <details v-if="evidence.occurrences?.length" class="atlas-replay__occurrences">
              <summary>涉及 {{evidence.affected_count}} 名居民 · 查看发生时刻与位置</summary>
              <ul><li v-for="item in evidence.occurrences" :key="item.resident_id+item.kind">
                <strong>{{item.label}}</strong> · {{item.kind==='missing'?'失联':'烟气暴露超阈值'}}
                <span>{{item.at_seconds==null?'未记录发生时刻':clock(Math.ceil(item.at_seconds))}}{{item.location?' · '+item.location:''}}</span>
              </li></ul>
              <p v-if="(evidence.occurrence_count??0)>evidence.occurrences.length">此处显示最早 {{evidence.occurrences.length}} 条，完整人员状态可在现场回放查看。</p>
            </details>
            <div class="atlas-replay__rule-actions">
              <button @click="emit('assistant',{kind:'score',id:evidence.name,label:evidence.name,type:'评分证据',detail:evidence.evidence})"><AppIcon name="brain"/>AI 解释此项得分</button>
              <button v-if="evidence.at_seconds!=null && !(evidence.at_seconds===0 && !relatedEvents.length && ['missing','not_recorded'].includes(evidence.evidence_status??''))" @click="seek(evidence.at_seconds)">回看 {{clock(evidence.at_seconds)}} {{evidence.time_basis==='occurrence'?'结果发生时刻':evidence.time_basis==='observation'?'状态观察时刻':'关联事件'}}</button>
            </div>
          </div>
        </template>
        <div class="atlas-replay__rule"><h4>当前回放时刻的人员状态</h4><p>移动中 {{displayed.simulation.summary.moving}} 人 · 尚未到达 {{displayed.simulation.summary.total-displayed.simulation.summary.evacuated}} 人</p></div>
        <div v-if="score.recommendations.length" class="atlas-replay__rule"><h4>评分规则反馈</h4><p v-for="recommendation in score.recommendations" :key="recommendation">{{recommendation}}</p></div>
        <ProfessionalReview v-if="drill.status==='ended'" :key="drill.id" :drill-id="drill.id"
          :api-base-url="apiBaseUrl" :access-token="accessToken" @pending="analysisPending=$event"
          @seek="seek"/>
        <TrainingArchivePanel :api-base-url="apiBaseUrl" :access-token="accessToken" :drill-id="drill.id" :status="drill.status" @knowledge="id=>emit('knowledge',id)"/>
      </aside>
  </div>
  <ReplayTimeline :events="events" :duration="drill.elapsed_seconds" :at="at" :playing="playing" :loading="loading"
    @play="togglePlayback" @seek="seek"/>
 </section>
</template>
<style scoped>
.replay-training,.replay-loss{min-width:0;padding-bottom:15px;border-bottom:1px solid var(--border-default);margin-bottom:16px}
.replay-training>div{display:flex;flex-wrap:wrap;gap:8px}
.replay-training>div>button,.replay-loss button,.replay-references button{display:flex;align-items:center;justify-content:center;gap:7px;min-height:44px;cursor:pointer;color:#daefe7;background:#163f36;border:1px solid #477565;padding:8px 11px;border-radius:6px;font:inherit;line-height:1.5;white-space:normal;overflow-wrap:anywhere}
.replay-training>div>button{flex:auto}
.replay-training>div>button:first-child{background:#b7e8d6;color:#103b31;font-weight:600}
.replay-training>div>button:disabled{opacity:.6;cursor:default}
.replay-training>p{font-size:14px;line-height:1.6;margin:10px 0 0;color:#bcd7cd}
.replay-loss h3{margin:0 0 8px;font-size:17px;display:flex;justify-content:space-between;align-items:center}
.replay-loss button{width:100%;background:transparent;padding:8px;border:0;justify-content:flex-start;text-align:left}
.replay-loss button[aria-pressed=true],.replay-loss button:hover{background:#17433a}
.replay-loss button b{margin-left:auto;white-space:nowrap;font-weight:600;color:#ffcd93}
.replay-references button{display:block;text-align:left;font-size:14px;width:100%;margin-top:7px}
.replay-references time{color:#a6dfcc;margin-right:10px}

section.atlas-replay .atlas-replay__world>nav { position:static; transform:none; flex-wrap:wrap; flex-shrink:0; justify-content:flex-start; border:0; border-bottom:1px solid #345348; border-radius:0; white-space:normal; padding:8px; gap:8px; }
section.atlas-replay .atlas-replay__world>nav label { display:flex; align-items:center; gap:8px; font-size:16px; }
section.atlas-replay .atlas-replay__world>nav select { width:auto; min-height:44px; font:inherit; color:inherit; background:#123b2e; border:1px solid #547d65; border-radius:6px; padding:8px; }
section.atlas-replay .atlas-replay__world>nav button { min-height:44px; font-size:16px; }
.atlas-replay{height:100dvh;position:fixed;inset:0;z-index:60;background:var(--field-inset) url("/assets/patterns/history.svg") right bottom / 52% auto no-repeat;color:var(--field-text);display:flex;flex-direction:column;font-size:14px;padding:0 14px 14px;gap:12px}
.atlas-replay button{min-height:36px;border:1px solid #34574a;background:var(--field-control);color:var(--field-text);border-radius:7px;padding:7px 12px;display:inline-flex;align-items:center;justify-content:center;gap:7px}
.atlas-replay button:disabled{opacity:.45;cursor:not-allowed}
.atlas-replay button:hover:not(:disabled){background:#205b44}
.atlas-replay__header{min-height:64px;display:flex;align-items:center;gap:22px;border-bottom:1px solid #345045}
.atlas-replay__header strong{font-size:21px}
.atlas-replay__header strong span{margin-left:22px;padding-left:22px;border-left:1px solid #688b7c}
.atlas-replay__header small{margin-left:auto;color:#a6bcae}
.atlas-replay__heading{display:flex;gap:24px;align-items:center;padding:3px 14px}
.atlas-replay__heading h1{font-size:25px;margin:0 0 8px}
.atlas-replay__heading p{color:#a6bcae;margin:0;font-size:13px}
.atlas-replay__heading-actions{display:flex;align-items:center;gap:8px}
.atlas-replay__heading-actions button:first-child{background:#1d5741}
.atlas-replay__heading-actions button:last-child{background:#b1d6ba;color:#123427;font-weight:700}
.atlas-replay__score{margin-left:auto;display:flex;align-items:baseline;gap:8px;white-space:nowrap}
.atlas-replay__score b{font-size:38px;color:var(--field-accent);font-variant-numeric:tabular-nums}
.atlas-replay__grid{display:grid;gap:8px;flex:1;min-height:0}
.atlas-replay__events,.atlas-replay__evidence{border:1px solid var(--field-line);border-radius:12px;background:var(--field-surface);min-height:0;overflow:auto}
.atlas-replay h2{font-size:17px;margin:0}
.atlas-replay h2 small{color:#76dcad;margin-left:5px}
.atlas-replay__events>header,.atlas-replay__evidence>header{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px;border-bottom:1px solid #2a483a;position:sticky;top:0;background:var(--field-toolbar);z-index:1}
.atlas-replay__events>header button{font-size:12px;padding:5px}
.atlas-replay__events ol{padding:8px;margin:0;list-style:none}
.atlas-replay__events li>button{width:100%;background:transparent;border-color:transparent;text-align:left;justify-content:flex-start;align-items:flex-start;gap:12px;padding:13px 10px}
.atlas-replay__events li>button[aria-pressed=true]{border-color:#618d7e;background:#153c2e}
.atlas-replay__number{border:1px solid #547d65;min-width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font-size:12px}
.atlas-replay__events li div{display:grid;gap:4px}
.atlas-replay__events time,.atlas-replay__events small{color:#b2c3b8;font-size:13px}
.atlas-replay__events strong{font-size:14px;line-height:1.65}
.atlas-replay__world{min-height:0;position:relative;display:flex;flex-direction:column;border:1px solid var(--field-line);border-radius:12px;overflow:hidden}
.atlas-replay__world>nav{position:absolute;top:14px;left:50%;transform:translateX(-50%);z-index:3;display:flex;align-items:center;border:1px solid #729b83;background:var(--field-toolbar);border-radius:8px;overflow:hidden;white-space:nowrap}
.atlas-replay__world>nav span{padding:12px 20px;color:#98efbb}
.atlas-replay__world>nav button{border:0;background:transparent}
.atlas-replay__world :deep(.twin-stage){flex:1;min-height:0;height:100%}
.atlas-replay__world :deep(.twin-stage__viewport){height:100%;min-height:0}
.atlas-replay__world>footer{display:flex;justify-content:space-between;padding:16px 20px;gap:20px;border-top:1px solid #37513e;background:var(--field-toolbar)}
.atlas-replay__world footer p{font-size:13px;color:#b5cbbd}
.atlas-replay__world footer strong{font-size:22px;color:#76deb0}
.atlas-replay__evidence{padding:13px 14px 14px}
.atlas-replay__evidence>header{padding-inline:0;top:-13px;background:var(--field-surface)}
.atlas-replay__evidence>header>div{display:flex;gap:4px}
.atlas-replay__evidence>header button{padding:5px;min-height:30px}
.atlas-replay__evidence h3{display:flex;justify-content:space-between;gap:12px;font-size:16px;line-height:1.7}
.atlas-replay__evidence h3 b{color:#e49b65;white-space:nowrap}
.atlas-replay__rule{border:1px solid #365448;border-radius:6px;padding:14px;margin-bottom:14px}
.atlas-replay__rule>svg{float:left;margin-right:8px;color:#90d8b1}
.atlas-replay h4{margin:0 0 10px}
.atlas-replay__rule p{line-height:1.85;color:#ccdbd1;margin:7px 0;font-size:14px}
.atlas-replay__evidence>small{color:#a5baaf;font-size:13px}
@media(max-width:1100px){.atlas-replay__grid{grid-template-columns:210px minmax(0,1fr) 250px}
.atlas-replay__events>header{flex-wrap:wrap}
.atlas-replay__heading{gap:14px}
.atlas-replay__heading h1{font-size:20px}
.atlas-replay__heading-actions{flex-direction:column;align-items:stretch}
.atlas-replay__header small{display:none}
}
@media(max-width:760px){.atlas-replay{overflow:auto;height:100dvh}
.atlas-replay__grid{display:flex;flex-direction:column;flex:none}
.atlas-replay__world{order:-1;height:420px}
.atlas-replay__events{max-height:300px}
.atlas-replay__heading{flex-wrap:wrap}
.atlas-replay__heading>div:first-child{width:100%}
.atlas-replay__score{margin-left:0}
.atlas-replay__heading-actions{margin-left:auto;flex-direction:row;flex-wrap:wrap}
.atlas-replay__heading-actions button{min-height:44px}
.atlas-replay__header{gap:8px}
.atlas-replay__header strong{font-size:16px}
.atlas-replay__header strong span{margin-left:8px;padding-left:8px}
}
.atlas-replay__rule-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}.atlas-replay__rule-actions button{flex:1;min-width:150px}.atlas-replay__rule-actions button:first-child{border-color:#6fbf9a;background:#174b39;color:#e6f6ec}@media(max-width:760px){.atlas-replay__rule-actions{display:grid}.atlas-replay__rule-actions button{width:100%;min-height:44px}}
section.atlas-replay .atlas-replay__events > header > button {
  min-height: 44px;
  font-size: 15px;
  line-height: 1.4;
}
.atlas-replay__occurrences summary { min-height:44px; display:list-item; cursor:pointer; line-height:1.7; font-size:14px; }
.atlas-replay__occurrences ul { margin:8px 0; padding-left:20px; }
.atlas-replay__occurrences li { margin-block:12px; line-height:1.7; font-size:14px; overflow-wrap:anywhere; }
.atlas-replay__occurrences li span { display:block; color:#b5cbbd; }
.atlas-replay__evidence > header > div > button { min-width:44px; min-height:44px; }
/* Preserve a useful scene area on laptops; keep evidence readable on tablets. */
@media(min-width:1101px) and (max-height:840px) {
 .atlas-replay { gap:8px; padding-bottom:10px; }
 .atlas-replay__header { min-height:50px; }
 .atlas-replay__heading { gap:14px; }
 .atlas-replay__heading h1 { font-size:22px; }
 .atlas-replay__timeline { padding-block:7px; }
 .atlas-replay__world>footer { padding:10px 16px; gap:12px; }
 .atlas-replay__world>footer h2 { font-size:16px; margin:0; }
 .atlas-replay__world>footer p { margin:6px 0; font-size:14px; }
 .atlas-replay__world footer strong { font-size:20px; }
}
@media(min-width:761px) and (max-width:1100px) {
 .atlas-replay { overflow:auto; }
 .atlas-replay__grid { display:flex; flex-direction:column; flex:none; }
 .atlas-replay__world { order:-1; height:460px; }
 .atlas-replay__events { max-height:300px; }
 .atlas-replay__evidence { overflow:visible; }
 .atlas-replay__heading { flex-wrap:wrap; }
 .atlas-replay__heading-actions { flex-direction:row; flex-wrap:wrap; }
}
/* Event numbers remain secondary, but must stay legible during long reviews. */
.atlas-replay__number { min-width:28px; height:28px; font-size:14px; }
.atlas-replay__world footer small { font-size:14px; line-height:1.6; }
.atlas-replay__events li { --dot:var(--field-accent); position:relative; }
.atlas-replay__events li.is-receipt { --dot:var(--field-amber); }
.atlas-replay__events li:not(:last-child)::before {
  content:''; position:absolute; width:1px; background:#78b99b5c; top:41px; bottom:-15px; left:25px; pointer-events:none;
}
.atlas-replay__events li > button { border-radius:9px; }
.atlas-replay__events li > button[aria-current="time"] { background:var(--field-selected); }
.atlas-replay__events .atlas-replay__number {
  position:relative; color:var(--dot); font-variant-numeric:tabular-nums;
  border-color:color-mix(in srgb,var(--dot) 46%,transparent); background:var(--field-surface);
}
.atlas-replay__events button[aria-current="time"] .atlas-replay__number { background:var(--dot); color:#10382c; }
.atlas-replay__events li time { color:var(--dot); font-weight:600; font-variant-numeric:tabular-nums; }
.atlas-replay__events li small { color:var(--field-muted); }
.atlas-replay__events>header h2 { margin:0; }
.atlas-replay__events>p { padding:0 16px; }
.atlas-replay .replay-loss button {
  display:grid; grid-template-columns:minmax(6em,1.1fr) minmax(0,1fr) 4.6em 16px; gap:8px;
  padding:8px; background:transparent; border:none; border-bottom:1px solid #36584c; border-radius:0; font-size:14px;
}
.atlas-replay .replay-loss button:is([aria-pressed=true],:hover) { background:var(--field-selected); border-radius:6px; }
.replay-loss button i { display:block; height:5px; border-radius:3px; background:#46655b; }
.replay-loss button i i { background:var(--field-amber); }
.atlas-replay__world>footer :is(h2,p) { margin:4px 0; }
.atlas-replay__world>footer h2 small { margin-left:6px; }
.atlas-replay__world>nav span { margin-right:auto; font-variant-numeric:tabular-nums; }
.atlas-replay .atlas-replay__world>nav button { background:var(--field-control); border:1px solid var(--field-line); }
@media(max-width:540px){
 .atlas-replay { padding-inline:8px; gap:10px; }
 .atlas-replay__header strong { font-size:17px; }
 .atlas-replay__header strong span { padding-left:8px; margin-left:8px; }
 .atlas-replay__heading { padding:3px; }
 .atlas-replay__score b { font-size:28px; }
 .atlas-replay__heading-actions { width:100%; }
 .atlas-replay__world>nav span { margin-right:0; }
 .atlas-replay__timeline { position:sticky; bottom:0; order:1; z-index:4; }
}
</style>
