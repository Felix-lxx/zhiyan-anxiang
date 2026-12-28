<script setup lang="ts">
import { eventJournal } from '../domain/eventJournal'
import { computed, ref, watch } from 'vue'
import type { Drill, DrillEvent } from '../domain/drill'
import DigitalTwinArena from './DigitalTwinArena.vue'
import AppIcon from './AppIcon.vue'
import TrainingOutcome from './TrainingOutcome.vue'
import TrainingArchivePanel from './TrainingArchivePanel.vue'
import PatrolEvidence from './PatrolEvidence.vue'
import type { SurveyProjection } from '../domain/patrol'
import ReportExport from './ReportExport.vue'
import ProfessionalReview from './ProfessionalReview.vue'
const analysisPending = ref(false)
import type { ReportFormat } from '../api/client'
const props=defineProps<{drill:Drill;displayed:Drill;at:number;playing:boolean;busy:boolean;loading:boolean;exporting:boolean;apiBaseUrl:string;accessToken:string}>()
const emit=defineEmits<{back:[];seek:[at:number];play:[];fork:[at:number,sequence?:number];compare:[];export:[format:ReportFormat];knowledge:[documentId:string];assistant:[context?:{kind:'score'|'replay';id?:string;label:string;type?:string;detail?:string}]}>()
const selected=ref<string>(''), evidenceIndex=ref(0)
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
function clock(n:number){return String(Math.floor(n/60)).padStart(2,'0')+':'+String(Math.floor(n%60)).padStart(2,'0')}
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
watch(() => props.drill.id, () => { selected.value = ''; evidenceIndex.value = 0 })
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
  <header class="atlas-replay__header"><button @click="emit('back')"><AppIcon name="back"/>返回现场</button><strong>智演安巷 <span>演练复盘</span></strong><small>{{ drill.status==='ended'?'现场已冻结':'历史过程只读，实时演练仍在运行' }}</small></header>
  <div class="atlas-replay__heading"><div><h1>{{drill.name}}</h1><p>演练时长 {{clock(drill.elapsed_seconds)}} · {{drill.simulation.summary.total}} 位居民 · {{events.length}} 条过程记录</p></div><div class="atlas-replay__score"><span>{{drill.score?'最终得分':'当前过程得分'}}</span><b>{{score.total_score}}</b><span>/ 100</span></div><div class="atlas-replay__heading-actions"><button @click="emit('assistant',{kind:'replay',label:'历史时刻 '+clock(at),type:'演练复盘',detail:'当前正在查看的只读历史快照'})"><AppIcon name="brain"/>AI 解读 {{clock(at)}}</button><ReportExport :label="analysisPending ? '导出数据版' : '导出本场报告'" :disabled="!drill.score||busy" :exporting="exporting" @export="emit('export', $event)"/></div></div>
  <div class="atlas-replay__grid">
   <aside class="atlas-replay__events"><header><h2>过程事件 <small>{{events.length}}</small></h2><button :disabled="!canFork" :title="branchHint" @click="fork"><AppIcon name="split"/>创建决策分支</button></header><ol><li v-for="(event,index) in events" :key="event.id"><button :aria-current="cursor?.id===event.id ? 'time' : undefined" :aria-pressed="chosen?.id===event.id" @click="choose(event)"><span class="atlas-replay__number">{{String(index+1).padStart(2,'0')}}</span><div><time>{{clock(event.elapsed_seconds)}}</time><strong>{{event.message}}</strong><small>{{event.source}} #{{event.sequence}} · {{event.actor}}</small></div></button></li></ol><p v-if="!events.length">本场尚无过程记录。</p></aside>
   <div class="atlas-replay__world"><nav aria-label="复盘世界"><span>{{loading ? '读取中' : '历史现场'}} · {{clock(at)}}</span><button :disabled="!canFork" :title="branchHint" @click="fork">创建可操作分支</button><button :disabled="busy" @click="emit('compare')">双世界比较</button><label v-if="indoorFloors.length">观察楼层<select aria-label="复盘楼层" :value="indoorFloor??displayed.simulation.environment.indoor?.zones.find(zone=>zone.id===displayed.simulation.environment.indoor?.source_zone_id)?.floor" @change="indoorFloor=Number(($event.target as HTMLSelectElement).value);arena?.focusIndoorFloor(indoorFloor)"><option v-for="floor in indoorFloors" :key="floor" :value="floor">{{floor}} 层</option></select></label></nav><DigitalTwinArena ref="arena" :patrol-evidence="patrolEvidence" :key="drill.id" status="paused" :elapsed-seconds="displayed.elapsed_seconds" :robot="displayed.robot" :simulation="displayed.simulation" :events="displayed.events" compact :high-contrast="false"/><footer><div><h2>原决策 <small>当前回放 {{clock(displayed.elapsed_seconds)}}</small></h2><p>到达集合点 <strong>{{displayed.simulation.summary.evacuated}}</strong> / {{displayed.simulation.summary.total}} 人</p></div><div><p>烟气暴露 {{displayed.simulation.summary.smoke_exposed??0}} 人</p><p>拥堵 {{displayed.simulation.summary.congested??0}} 人 · 失联 {{displayed.simulation.summary.missing}} 人</p></div></footer></div>
   <aside class="atlas-replay__evidence">
        <ProfessionalReview v-if="drill.status==='ended'" :key="drill.id" :drill-id="drill.id"
          :api-base-url="apiBaseUrl" :access-token="accessToken" @pending="analysisPending=$event"
          @seek="seek"/>
        <PatrolEvidence v-if="displayed.simulation.patrol" :simulation="displayed.simulation" :drill-id="drill.id" :at="at" :api-base-url="apiBaseUrl" :access-token="accessToken" historical :max-at="drill.elapsed_seconds" :final-patrol="drill.simulation.patrol"
          @view="(mode,id)=>arena?.patrolView(mode,id)" @evidence="value=>patrolEvidence=value"
          @seek="seek" @focus="(x,y)=>arena?.focusPoint(x,y)"/>
        <header>
          <h2>{{drill.score?'全场最终评分证据':'当前过程评分证据'}}</h2>
          <div>
            <button aria-label="上一项评分证据" :disabled="evidenceIndex===0" @click="evidenceIndex--"><AppIcon name="back"/></button>
            <button aria-label="下一项评分证据" :disabled="evidenceIndex>=score.details.length-1" @click="evidenceIndex++"><AppIcon name="arrowRight"/></button>
          </div>
        </header>
        <TrainingArchivePanel :api-base-url="apiBaseUrl" :access-token="accessToken" :drill-id="drill.id" :status="drill.status" @knowledge="id=>emit('knowledge',id)"/>
        <TrainingOutcome :drill="drill"/>
        <template v-if="evidence">
          <h3>{{evidence.name}} <b>{{evidence.score}} / {{evidence.max_score??'—'}}</b></h3>
          <div class="atlas-replay__rule">
            <h4>计分依据</h4><p>{{evidence.evidence}}</p>
            <p v-if="evidence.observed_at_seconds!==undefined">状态观察于 {{clock(evidence.observed_at_seconds)}}；回看定位采用{{evidence.time_basis==='occurrence'?'结果发生时刻':evidence.time_basis==='observation'?'状态观察时刻':'关联事件时刻'}}。</p>
            <p v-if="evidence.related_command_at_seconds!=null">关联疏散指令：{{clock(evidence.related_command_at_seconds)}}，与结果发生时刻分别记录。</p>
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
              <button v-if="evidence.at_seconds!==undefined" @click="seek(evidence.at_seconds)">回看 {{clock(evidence.at_seconds)}} {{evidence.time_basis==='occurrence'?'结果发生时刻':evidence.time_basis==='observation'?'状态观察时刻':'关联事件'}}</button>
            </div>
          </div>
        </template>
        <div class="atlas-replay__rule"><h4>当前回放时刻的人员状态</h4><p>移动中 {{displayed.simulation.summary.moving}} 人 · 尚未到达 {{displayed.simulation.summary.total-displayed.simulation.summary.evacuated}} 人</p></div>
        <div class="atlas-replay__rule"><h4>评分规则反馈</h4><p v-for="recommendation in score.recommendations" :key="recommendation">{{recommendation}}</p><p v-if="!score.recommendations.length">暂无额外建议，可按事件与人员轨迹检查处置过程。</p></div>
        <small>证据来自本场仿真与操作记录；历史冻结评分保留原始口径。</small>
      </aside>
  </div>
  <footer class="atlas-replay__timeline"><label>事件时间线 <span>{{clock(at)}} / {{clock(drill.elapsed_seconds)}}</span><input aria-label="复盘时刻" type="range" min="0" :max="drill.elapsed_seconds" :value="at" @input="seek(Number(($event.target as HTMLInputElement).value))"/></label><div><button :disabled="loading" aria-label="回到开始" @click="seek(0)"><AppIcon name="back"/></button><button :disabled="!drill.elapsed_seconds" :aria-label="playing?'暂停复盘':'播放复盘'" @click="togglePlayback"><AppIcon :name="playing?'pause':'play'"/></button><button :disabled="loading" aria-label="向前十秒" @click="seek(Math.min(drill.elapsed_seconds,at+10))"><AppIcon name="arrowRight"/></button><span>{{loading?'正在读取历史现场':'1.0 × · 历史快照'}}</span></div></footer>
 </section>
</template>
<style scoped>
section.atlas-replay .atlas-replay__world>nav { position:static; transform:none; flex-wrap:wrap; flex-shrink:0; justify-content:flex-start; border:0; border-bottom:1px solid #345348; border-radius:0; white-space:normal; padding:8px; gap:8px; }
section.atlas-replay .atlas-replay__world>nav label { display:flex; align-items:center; gap:8px; font-size:16px; }
section.atlas-replay .atlas-replay__world>nav select { width:auto; min-height:44px; font:inherit; color:inherit; background:#123b2e; border:1px solid #547d65; border-radius:6px; padding:8px; }
section.atlas-replay .atlas-replay__world>nav button { min-height:44px; font-size:16px; }
.atlas-replay{height:100dvh;position:fixed;inset:0;z-index:60;background:#051d17;color:#e5eee7;display:flex;flex-direction:column;font-size:14px;padding:0 14px 14px;gap:12px}.atlas-replay button{min-height:36px;border:1px solid #34574a;background:#123b2e;color:#dbefe2;border-radius:5px;padding:7px 12px;display:inline-flex;align-items:center;justify-content:center;gap:7px}.atlas-replay button:disabled{opacity:.45;cursor:not-allowed}.atlas-replay button:hover:not(:disabled){background:#205b44}.atlas-replay__header{min-height:64px;display:flex;align-items:center;gap:22px;border-bottom:1px solid #345045}.atlas-replay__header strong{font-size:21px}.atlas-replay__header strong span{margin-left:22px;padding-left:22px;border-left:1px solid #688b7c}.atlas-replay__header small{margin-left:auto;color:#a6bcae}.atlas-replay__heading{display:flex;gap:24px;align-items:center;padding:3px 14px}.atlas-replay__heading h1{font-size:25px;margin:0 0 8px}.atlas-replay__heading p{color:#a6bcae;margin:0;font-size:13px}.atlas-replay__heading-actions{display:flex;align-items:center;gap:8px}.atlas-replay__heading-actions button:first-child{background:#1d5741}.atlas-replay__heading-actions button:last-child{background:#b1d6ba;color:#123427;font-weight:700}.atlas-replay__score{margin-left:auto;display:flex;align-items:baseline;gap:8px;white-space:nowrap}.atlas-replay__score b{font-size:38px;color:#7adbb0}.atlas-replay__grid{display:grid;grid-template-columns:minmax(240px,21%) minmax(0,1fr) minmax(260px,24%);gap:8px;flex:1;min-height:0}.atlas-replay__events,.atlas-replay__evidence{border:1px solid #294d3d;border-radius:8px;min-height:0;overflow:auto}.atlas-replay h2{font-size:17px;margin:0}.atlas-replay h2 small{color:#76dcad;margin-left:5px}.atlas-replay__events>header,.atlas-replay__evidence>header{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px;border-bottom:1px solid #2a483a;position:sticky;top:0;background:#08251b;z-index:1}.atlas-replay__events>header button{font-size:12px;padding:5px}.atlas-replay__events ol{padding:8px;margin:0;list-style:none}.atlas-replay__events li>button{width:100%;background:transparent;border-color:transparent;text-align:left;justify-content:flex-start;align-items:flex-start;gap:12px;padding:16px 8px}.atlas-replay__events li>button[aria-pressed=true]{border-color:#8bdfb5;background:#153c2e}.atlas-replay__number{border:1px solid #547d65;min-width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font-size:12px}.atlas-replay__events li div{display:grid;gap:10px}.atlas-replay__events time,.atlas-replay__events small{color:#b2c3b8;font-size:13px}.atlas-replay__events strong{font-size:14px;line-height:1.65}.atlas-replay__world{min-height:0;position:relative;display:flex;flex-direction:column;border:1px solid #345348;border-radius:7px;overflow:hidden}.atlas-replay__world>nav{position:absolute;top:14px;left:50%;transform:translateX(-50%);z-index:3;display:flex;align-items:center;border:1px solid #729b83;background:#09251c;border-radius:8px;overflow:hidden;white-space:nowrap}.atlas-replay__world>nav span{padding:12px 20px;color:#98efbb}.atlas-replay__world>nav button{border:0;background:transparent}.atlas-replay__world :deep(.twin-stage){flex:1;min-height:0;height:100%}.atlas-replay__world :deep(.twin-stage__viewport){height:100%;min-height:0}.atlas-replay__world>footer{display:flex;justify-content:space-between;padding:16px 20px;gap:20px;border-top:1px solid #37513e;background:#08281c}.atlas-replay__world footer p{font-size:13px;color:#b5cbbd}.atlas-replay__world footer strong{font-size:22px;color:#76deb0}.atlas-replay__evidence{padding:0 14px 14px}.atlas-replay__evidence>header{padding-inline:0}.atlas-replay__evidence>header>div{display:flex;gap:4px}.atlas-replay__evidence>header button{padding:5px;min-height:30px}.atlas-replay__evidence h3{display:flex;justify-content:space-between;gap:12px;font-size:16px;line-height:1.7}.atlas-replay__evidence h3 b{color:#e49b65;white-space:nowrap}.atlas-replay__rule{border:1px solid #365448;border-radius:6px;padding:14px;margin-bottom:14px}.atlas-replay__rule>svg{float:left;margin-right:8px;color:#90d8b1}.atlas-replay h4{margin:0 0 10px}.atlas-replay__rule p{line-height:1.85;color:#ccdbd1;margin:7px 0;font-size:14px}.atlas-replay__evidence>small{color:#a5baaf;font-size:13px}.atlas-replay__timeline{border:1px solid #2e5040;border-radius:7px;padding:14px 18px}.atlas-replay__timeline label{display:block;font-weight:600}.atlas-replay__timeline label span{font-weight:400;font-size:13px;margin-left:18px;color:#b5cabb}.atlas-replay__timeline input{display:block;width:100%;margin:16px 0 10px;accent-color:#76dba8;height:12px;min-height:12px;padding:0}.atlas-replay__timeline>div{display:flex;align-items:center;justify-content:center;gap:10px}.atlas-replay__timeline>div span{font-size:13px;color:#a8bead}@media(max-width:1100px){.atlas-replay__grid{grid-template-columns:210px minmax(0,1fr) 250px}.atlas-replay__events>header{flex-wrap:wrap}.atlas-replay__heading{gap:14px}.atlas-replay__heading h1{font-size:20px}.atlas-replay__heading-actions{flex-direction:column;align-items:stretch}.atlas-replay__header small{display:none}}@media(max-width:760px){.atlas-replay{overflow:auto;height:100dvh}.atlas-replay__grid{display:flex;flex-direction:column;flex:none}.atlas-replay__world{order:-1;height:420px}.atlas-replay__events{max-height:300px}.atlas-replay__heading{flex-wrap:wrap}.atlas-replay__heading>div:first-child{width:100%}.atlas-replay__score{margin-left:0}.atlas-replay__heading-actions{margin-left:auto;flex-direction:row;flex-wrap:wrap}.atlas-replay__heading-actions button{min-height:44px}.atlas-replay__header{gap:8px}.atlas-replay__header strong{font-size:16px}.atlas-replay__header strong span{margin-left:8px;padding-left:8px}}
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
@media(min-width:1101px) and (max-height:760px) {
 .atlas-replay { gap:8px; padding-bottom:10px; }
 .atlas-replay__header { min-height:50px; }
 .atlas-replay__heading { gap:14px; }
 .atlas-replay__heading h1 { font-size:22px; }
 .atlas-replay__timeline { padding:10px 16px; }
 .atlas-replay__timeline input { margin:8px 0; }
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
.atlas-replay__events li > button[aria-current="time"] { background:#113c30; box-shadow:inset 3px 0 #91e5be; }
.atlas-replay__events button[aria-current="time"] .atlas-replay__number { background:#b6e4c6; color:#10382c; }
</style>
