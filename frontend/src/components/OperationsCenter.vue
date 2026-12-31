<script setup lang="ts">
import { eventJournal } from '../domain/eventJournal'
import ScoreBasis from './ScoreBasis.vue'
import type { DrillIndex, DrillEvent, DrillTask, Resident, Simulation, Robot, Vehicle, Drill, BranchComparison, SpatialIntent, SpatialPreview, CommandReceipt } from '../domain/drill'
import { createApiClient, type ReportFormat } from '../api/client'
import ReportExport from './ReportExport.vue'
import ProfessionalReview from './ProfessionalReview.vue'
import { playback } from '../audio/playback'
import { eligibleAlert } from '../audio/speechStream'
import alertPhrases from '../audio/alertPhrases.json'
import { connectLive, isNewerState } from '../api/live'
import type { TaskActionKind } from '../domain/task'
import type { AgentLiveState } from '../domain/agent'
import { buildingReleaseSignals } from '../domain/agent'
import { sendCommand } from '../api/commands'
import { useDrillPreview } from '../composables/useDrillPreview'
import ExecutionFeedback from './ExecutionFeedback.vue'
import VehicleDispatchPanel from './VehicleDispatchPanel.vue'
import ResponseStaffPanel from './ResponseStaffPanel.vue'
import IndoorFirePanel from './IndoorFirePanel.vue'
import AssemblyRollcall from './AssemblyRollcall.vue'
import type { ResponseStaff } from '../domain/drill'
import { useRoute, useRouter } from 'vue-router'

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Community } from '../domain/models'
import MapBoard from './MapBoard.vue'
import { liveSite, title as mapTitle, type Placement, type DirectorSimulation } from '../domain/mapDirector'
import DigitalTwinArena, { type AssistantSceneContext } from './DigitalTwinArena.vue'
import AppIcon from './AppIcon.vue'
import TaskWorkflow from './TaskWorkflow.vue'
import GuidedExercise from './GuidedExercise.vue'
import TrainingJourneyPanel from './TrainingJourneyPanel.vue'
import TrainingOutcome from './TrainingOutcome.vue'
import TrainingChecks from './TrainingChecks.vue'
import { navigation, surveyBeforeIgnition } from '../domain/trainingStatus'
import CommunityOperations from './CommunityOperations.vue'
import type {HouseholdNotice} from '../domain/community'
import type { TrainingAction } from '../domain/training'
import SpatialTrainingLab from './SpatialTrainingLab.vue'
import SceneAssistant, { type AssistantAction, type AssistantFocusContext } from './SceneAssistant.vue'
import DirectorTopbar from './DirectorTopbar.vue'
import DirectorDock from './DirectorDock.vue'
import DirectorProgress from './DirectorProgress.vue'
import ReplayWorkspace from './ReplayWorkspace.vue'
import PatrolEvidence from './PatrolEvidence.vue'
import type { SurveyProjection } from '../domain/patrol'
import UiDrawer from './ui/UiDrawer.vue'
import UiToast from './ui/UiToast.vue'
import UiConfirmDialog from './ui/UiConfirmDialog.vue'
import UiSelect from './ui/UiSelect.vue'
import '../director.css'
import '../director-layout.css'
import '../atlas-director.css'
import '../styles/director-readability.css'
import { useReveal } from '../composables/workspaceMotion'

interface Scene { id: string; name: string; status: string }

const props = defineProps<{ apiBaseUrl: string; accessToken: string; community: Community }>()
const api = createApiClient(props.apiBaseUrl, () => props.accessToken)
const route = useRoute(), router = useRouter()
const emit = defineEmits<{ back: []; participant: [] }>()
const scenes = ref<Scene[]>([]), drills = ref<Array<DrillIndex | Drill>>([])
const drillLoading=ref(false)
let drillGeneration=0
const indexLoading = ref(false)
let indexGeneration = 0, sceneGeneration = 0
let sceneRequest: AbortController | null = null, indexRequest: AbortController | null = null, drillRequest: AbortController | null = null
function loadFailure(cause: unknown) {
  return cause instanceof Error && ['TimeoutError', 'AbortError'].includes(cause.name)
    ? '现场读取超时。请重试；历史演练和操作记录不会被重置。'
    : cause instanceof Error ? cause.message : '现场读取失败，请检查服务后重试。'
}
async function loadSelectedDrill(id:string) {
  const generation=++drillGeneration
  drillRequest?.abort(); const controller = new AbortController(); drillRequest = controller
  const timeout = window.setTimeout(() => controller.abort(new DOMException('现场读取超时', 'TimeoutError')), 20000)
  drillLoading.value=true; error.value=''
  try { const data=await api.get<Drill>('/drills/'+id, { signal:controller.signal }); if(generation===drillGeneration)selectDrill(data) }
  catch(cause) { if(generation===drillGeneration)error.value=loadFailure(cause) }
  finally { window.clearTimeout(timeout); if(generation===drillGeneration)drillLoading.value=false }
}
function cancelSceneLoad() {
  sceneGeneration++; indexGeneration++; drillGeneration++
  sceneRequest?.abort(); indexRequest?.abort(); drillRequest?.abort()
  loading.value=false; indexLoading.value=false; drillLoading.value=false
  error.value='已取消现场读取。可以重试或返回项目，演练记录没有改变。'
}
const selectedSceneId = ref(''), current = ref<Drill | null>(null)
const agentFeed = ref<AgentLiveState|null>(null)
const loading = ref(true), busy = ref(false), isPreparingDemo = ref(false)
const autoStartAttempted = ref(false)
const error = ref(''), form = ref({ name: '', time_scale: 1, training_mode: 'teaching' as 'teaching'|'assessment' })
type DirectorDrawerName = 'none' | 'training' | 'patrol' | 'missions' | 'vehicles' | 'indoor' | 'events' | 'branches' | 'report' | 'more' | 'participant' | 'settings' | 'rollcall'
const indoorFocus = ref<{buildingId:string;floor:number}|null>(null)
const selectedIndoorDoor = ref<string>()
const selectedIndoorZone = ref<string>()
const focusedHouseholdId=ref<string>()
const householdBack=ref<{kind:'agent'|'indoor';door?:string;zone?:string}>()
watch(()=>current.value?.id,()=>{focusedHouseholdId.value=undefined;householdBack.value=undefined})
async function openHousehold(id:string,kind:'agent'|'indoor'){
  if(replay.value||!displayed.value?.simulation.community?.households.some(h=>h.id===id))return
  householdBack.value={kind,door:selectedIndoorDoor.value,zone:selectedIndoorZone.value}
  closeFloatingPanels();focusedHouseholdId.value=undefined;await nextTick()
  focusedHouseholdId.value=id;drawer.value='training'
  await nextTick();document.querySelector('.community-operations')?.scrollIntoView({block:'start'})
}
async function returnFromHousehold(){
  const back=householdBack.value
  if(back?.kind==='indoor'){
    if(back.door)await inspectIndoor(back.door)
    else if(back.zone)inspectIndoorZone(back.zone)
    else await inspectIndoor()
    return
  }
  openAssistant(null);await nextTick();assistant.value?.showPlan()
}

const focusedTaskId = ref<string>()
const taskDrafts = ref<Record<string, string>>({})
const lastAction = ref<TrainingAction>()
function rememberTaskDraft(id:string, text:string) {
  if (text) taskDrafts.value[id] = text
  else delete taskDrafts.value[id]
}
async function inspectTask(id:string) {
  if(!displayed.value?.tasks.some(task=>task.id===id)){
    error.value='当前场次没有这项任务，请在处置任务中核对最新记录。'
    return
  }
  closeFloatingPanels(); focusedTaskId.value=id; drawer.value='missions'
  await nextTick()
  const card = document.getElementById('focused-task-'+id)
  card?.closest('.drawer-list')?.scrollTo({top:0})
  card?.focus({preventScroll:true})
}
function inspectDevice(deviceId:string) {
  const task=displayed.value?.tasks.find(item=>item.target_device_id===deviceId)
  if(task)void inspectTask(task.id)
  else inspectIndoor()
}
watch(()=>current.value?.id,()=>{focusedTaskId.value=undefined})
watch(() => current.value?.id, () => { selectedIndoorDoor.value=undefined; selectedIndoorZone.value=undefined; indoorFocus.value=null })
function inspectIndoorZone(id:string){
  const indoor=displayed.value?.simulation.environment.indoor
  if(!indoor?.zones.some(zone=>zone.id===id))return
  closeFloatingPanels();drawer.value='indoor'
  selectedIndoorZone.value=id;selectedIndoorDoor.value=undefined
  arena.value?.focusIndoorZone(id)
}
async function inspectIndoor(doorId?:string) {
  const indoor=displayed.value?.simulation?.environment.indoor
  const door=indoor?.doors.find(item=>item.id===doorId)
  closeFloatingPanels()
  selectedIndoorDoor.value=door?.id
  if(door){selectedIndoorZone.value=door.room_id;arena.value?.focusIndoorZone(door.room_id)}
  drawer.value='indoor'
  if(door){
    await nextTick()
    const target=document.getElementById('indoor-door-'+door.id)
    target?.scrollIntoView({block:'start',behavior:'instant'})
    target?.focus({preventScroll:true})
  }
}
type DirectorPanel = DirectorDrawerName | 'assistant' | 'guide' | 'comparison' | 'branch-evidence'
const activePanel = ref<DirectorPanel>('none')
const mapBoard = ref<InstanceType<typeof MapBoard>|null>(null)
const mapOpen = ref(false), flatMap = ref(false)
const mapSimulation = computed<DirectorSimulation|undefined>(()=>current.value?.simulation)
const mapEnabled=computed(()=>mapSimulation.value?.world?.scenario_contract?.code==='outdoor_patrol'&&
  ['running','paused'].includes(current.value?.status??''))
const mapSite=computed(()=>mapOpen.value&&mapSimulation.value?liveSite(mapSimulation.value):null)
watch(mapEnabled,enabled=>{if(!enabled)mapOpen.value=false})
watch(activePanel,panel=>{if(panel!=='none')mapOpen.value=false})
function openMap(){
  if(!mapEnabled.value||replay.value)return
  closeFloatingPanels();directorMode.value='observe';mapOpen.value=true
}
let mapQueue=Promise.resolve()
function applyMapAction(p:Placement){
  const drillId=current.value?.id
  // Capture the drill at click time and send the clicks in order. Switching
  // panels need not interrupt an action. Switching drills must never redirect it.
  const result=mapQueue.then(async()=>{
    if(!drillId||drillId!==current.value?.id||desiredDrillId!==drillId)
      throw new Error('场次已经切换，未提交旧场次的操作。')
    return submitMapAction(p)
  })
  mapQueue=result.then(()=>undefined,()=>undefined)
  return result
}
async function submitMapAction(p:Placement){
  if(!mapEnabled.value||replay.value)throw new Error('请先返回正在推演或暂停的自定义场次。')
  if(busy.value)throw new Error('上一条指令正在提交，请稍后重试。')
  const ok=await requestDrill('/map','POST',p)
  if(!ok)throw new Error(error.value||'操作尚未确认，请核对现场状态。')
  if(p.kind==='elder')return '已放置 '+p.count+' 位老人'
  if(p.kind==='block'||p.kind==='reopen')return '已'+(p.kind==='block'?'封锁':'恢复')+' '+p.edge_ids.length+' 段道路'
  const incidents=mapSimulation.value?.world?.map_incidents
  const last=incidents?.[incidents.length-1]
  return mapTitle(p)+'已发生'+(last?.kind===p.kind?' · '+last.location:'')
}
function openMapTasks(id?:string){
  if(id&&current.value?.tasks.some(t=>t.id===id))void inspectTask(id)
  else toggleDrawer('missions')
}
function locateMapPerson(id:string){
  closeFloatingPanels()
  void nextTick(()=>arena.value?.focusResident(id))
}
let panelGeneration = 0
watch(activePanel, () => { panelGeneration++ }, { flush: 'sync' })
const drawer = computed<DirectorDrawerName>({
  get: () => ['assistant', 'guide', 'comparison', 'branch-evidence'].includes(activePanel.value) ? 'none' : activePanel.value as DirectorDrawerName,
  set: value => { activePanel.value = value },
})
const branchComparison = ref<BranchComparison | null>(null)
const branchForm = ref({ baseline_strategy: 'south_standard', alternative_strategy: 'north_priority' })
const branchOrigin = ref<number | null>(null)
const showParallel = computed({ get: () => activePanel.value === 'comparison', set: value => { if (value) activePanel.value = 'comparison'; else if (activePanel.value === 'comparison') activePanel.value = 'none' } })
const soundEnabled = ref(false), effectsEnabled = ref(true)
const guideOpen = computed({ get: () => activePanel.value === 'guide', set: value => { if (value) activePanel.value = 'guide'; else if (activePanel.value === 'guide') activePanel.value = 'none' } })
const directorMode = ref<'observe' | 'command' | 'replay'>(route.query.mode === 'replay' ? 'replay' : 'observe')
useReveal(()=>[activePanel.value,mapOpen.value,directorMode.value].join('-'),[
  '.director-drawer>.ui-drawer__header,.has-live-map .map-inspector-head,.atlas-replay__heading',
  '.director-training-body,.director-drawer>.drawer-list,.has-live-map .map-summary,.atlas-replay__events',
  '.has-live-map .map-toolbox>.map-main-tool,.atlas-replay__evidence',
],'right')
const journal=computed(()=>eventJournal(displayed.value?.events??[]))
const timelineEvents = computed(() => (displayed.value?.events ?? []).filter(event => event.event_type !== 'command.accepted').sort((a,b)=>a.sequence-b.sequence).slice(-7))
async function openReplay() { closeFloatingPanels(); directorMode.value='replay'; void router.replace({query:{scene:selectedSceneId.value,drill:current.value?.id,mode:'replay'}}); await seekReplay(replay.value?.at_seconds ?? current.value?.elapsed_seconds ?? 0) }
function exitReplay() { directorMode.value='observe'; leaveReplay(); void router.replace({query:{scene:selectedSceneId.value,drill:current.value?.id}}) }
async function forkReplay(at:number,sequence?:number) {
  if(!current.value || busy.value)return
  busy.value=true;error.value=''
  try { const branch=await api.post<Drill>('/drills/'+current.value.id+'/branches',{at_seconds:at,before_sequence:sequence,name:'另一种选择 · '+formatClock(at)}); directorMode.value='command'; forkFromLab(branch) }
  catch(cause){error.value=cause instanceof Error?cause.message:'分支创建失败，请重试。'}finally{busy.value=false}
}
const assistantOpen = computed({ get: () => activePanel.value === 'assistant', set: value => { if (value) activePanel.value = 'assistant'; else if (activePanel.value === 'assistant') activePanel.value = 'none' } })
const replayWorkspace = ref<InstanceType<typeof ReplayWorkspace> | null>(null)
const assistantFocus = ref<AssistantFocusContext | null>(null)
const coachOpen = ref(false)
const assistant = ref<InstanceType<typeof SceneAssistant> | null>(null)
const detailPanelOpen = computed(() => activePanel.value !== 'none')
const coachVisible = computed(() => coachOpen.value && !detailPanelOpen.value && !spatialPreview.value && !spatialPreviewBusy.value)
const endConfirmationOpen = ref(false)
const trainingLab = ref<InstanceType<typeof SpatialTrainingLab> | null>(null)
const routePreview = ref<Array<{id:string;route_points?:Array<{x:number;y:number;height?:number}>}>>([])
const branchEvidence = ref<{at_seconds:number;source_name:string;branch_name:string;notice:string;worlds:{baseline:Simulation;alternative:Simulation};residents:Array<{id:string;label:string;original_status:string;branch_status:string;exposure_delta:number;queue_delta:number}>}|null>(null)
function applyCurrent(value: Drill) {
  if (value.id !== current.value?.id || !isNewerState(value, current.value)) return
  current.value = value
  if (value.status === 'ended') {
    stopLive?.(); stopLive = undefined; socketState.value = 'live'
  }
}
function updateFromLab(value: unknown) { applyCurrent(value as Drill); notifyCommand('指令已受理，行程见执行进度'); clearSpatialPreview() }
function forkFromLab(value: unknown) { const drill=value as Drill; drills.value=[drill,...drills.value]; selectDrill(drill); latestCue.value='已创建历史分支。点击继续训练，再选择另一条路线。' }
async function compareEditable() {
  if (!current.value || busy.value) return
  const drillId = current.value.id, generation = panelGeneration
  busy.value = true
  try {
    const result = await api.request<NonNullable<typeof branchEvidence.value>>(`/drills/${drillId}/branch-comparison`, { headers: headers() })
    if (current.value?.id !== drillId || generation !== panelGeneration) return
    closeFloatingPanels(); branchEvidence.value = result; activePanel.value = 'branch-evidence'
  } catch (cause) { if (current.value?.id === drillId) error.value = cause instanceof Error ? cause.message : '比较失败' }
  finally { busy.value = false }
}
const latestCue = ref('等待导演指令'), socketState = ref<'connecting' | 'live' | 'stale'>('connecting')
const commandNotice = ref('')
let commandNoticeTimer: ReturnType<typeof setTimeout> | undefined
function notifyCommand(message: string, action?: TrainingAction) {
  lastAction.value = action
  latestCue.value = message; commandNotice.value = message
  clearTimeout(commandNoticeTimer)
  commandNoticeTimer = setTimeout(() => { commandNotice.value = '' }, 7000)
}
interface ParticipantInvite { drill_id: string; code: string; name: string; expires_at?: string; lan_addresses?: string[] }
const participantInvite = ref<ParticipantInvite | null>(null)
const responseStaff = computed(() => (displayed.value?.simulation.environment as { response_staff?: ResponseStaff[] } | undefined)?.response_staff ?? [])
async function bindStaff(staffId: string, participantId: string | null) {
  if (!current.value || busy.value) return
  busy.value = true
  try { applyCurrent(await api.post<Drill>(`/drills/${current.value.id}/staff/${encodeURIComponent(staffId)}/binding`, {participant_id:participantId})); notifyCommand('值守责任已更新并写入本场事件记录。') }
  catch (cause) { error.value = cause instanceof Error ? cause.message : '值守责任更新失败。' }
  finally { busy.value = false }
}
const participantOrigin = ref(location.origin)
const arena = ref<InstanceType<typeof DigitalTwinArena> | null>(null)
const patrolEvidence=ref<SurveyProjection|null>(null)
const selectedVehicleId = ref('')
async function openVehicleDispatch(id: string) {
  closeFloatingPanels(); selectedVehicleId.value = id; drawer.value = 'vehicles'
  await nextTick()
  const heading=document.getElementById('vehicle-dispatch-heading')
  heading?.closest('.drawer-list')?.scrollTo({top:0})
  heading?.focus({preventScroll:true})
}
const highContrast = ref(localStorage.getItem('zhiyan_high_contrast') === '1'), cameraEnabled = ref(false)
const replay = ref<{ simulation: Simulation; robot: Robot | null; events: DrillEvent[]; tasks: DrillTask[]; at_seconds: number } | null>(null)
const previewRequest = useDrillPreview<SpatialPreview>(() => current.value?.id ?? '', () => current.value?.status === 'running' && !replay.value)
const spatialPreview = previewRequest.data, spatialPreviewBusy = previewRequest.pending
const replayAt = ref(0), replayPlaying = ref(false), replayLoading = ref(false)
let replayTimer: number | null = null, replayRequest = 0
const displayed = computed(() => current.value ? replay.value ? { ...current.value, ...replay.value, elapsed_seconds: replay.value.at_seconds } : current.value : null)
const surveyInProgress = computed(() => surveyBeforeIgnition(displayed.value?.simulation.patrol))
const unresolved = computed(() => displayed.value?.simulation.residents.filter(p => p.status !== 'evacuated') ?? [])
const uncountedArrivals = computed(()=>displayed.value?.simulation.residents.filter(p=>p.status==='evacuated'&&!p.counted)??[])
function openRollcall(){closeFloatingPanels();drawer.value='rollcall'}
async function confirmRollcall(ids:string[]) {
  await requestDrill('/participant-actions','POST',{role:'居民代表',action:'resident_counted',message:'总控逐人核验到场身份与状态',resident_ids:ids},'清点已记录，评分与智能体进度同步更新。')
}
const activeTaskCount = computed(() => displayed.value?.tasks.filter(task => task.status !== 'completed').length ?? 0)
const verificationTasks = computed(() => displayed.value?.tasks.filter(task => task.verification_ready) ?? [])
const urgentTaskCount = computed(() => displayed.value?.tasks.filter(task => task.status !== 'completed' && !task.overdue && (task.remaining_seconds ?? Number.POSITIVE_INFINITY) <= 30).length ?? 0)
const orderedTasks = computed(() => [...(displayed.value?.tasks ?? [])].sort((a,b)=>{
  const priority=(task:DrillTask)=>task.overdue?0:task.verification_ready?1:(task.remaining_seconds??Number.POSITIVE_INFINITY)<=30?2:task.status==='completed'?4:3
  return priority(a)-priority(b)||(a.remaining_seconds??Number.POSITIVE_INFINITY)-(b.remaining_seconds??Number.POSITIVE_INFINITY)
}))
const visibleTasks=computed(()=>focusedTaskId.value?orderedTasks.value.filter(task=>task.id===focusedTaskId.value):orderedTasks.value)
const drawerTitle = computed(() => ({ none: '现场工具', patrol:'全区巡检', training: current.value?.status === 'ready' ? '训练简报' : '当前训练任务', missions: '处置任务', vehicles: '车辆调度', indoor:'楼内人员与烟气', events: '事件证据', branches: '比较另一种决策', report: '本场复盘', more: '更多现场工具', participant: '手机参演', settings: '场次与显示', rollcall: '集合清点' } satisfies Record<DirectorDrawerName, string>)[drawer.value])

const endDescription = computed(() => {
  const drill = current.value
  if (!drill) return ''
  const incomplete = drill.journey?.completion.blockers.length || (!drill.journey && activeTaskCount.value)
  const warning = incomplete ? '提前结束将保留未完成事项，按当前结果评分。' : '本场将按实际结果评分。'
  return warning + '结束后无法继续本场，可回放或另开一轮。'
})
async function resolveBeforeEnd(action:TrainingAction) {
  if (busy.value) return
  endConfirmationOpen.value = false
  await nextTick()
  await trainingAction(action)
}
async function showExecution(kind:'execution'|'robot'='execution') {
  closeFloatingPanels()
  drawer.value = 'missions'
  await nextTick()
  const target = document.querySelector<HTMLElement>(kind==='robot'?'.robot-mission':'.execution-feedback')
  if (target) {
    target.tabIndex = -1
    target.focus({preventScroll:true})
    target.scrollIntoView({block:'start',behavior:'instant'})
  }
}
function followReceipt() {
  const action = lastAction.value
  commandNotice.value = ''
  if (action) void trainingAction(action)
  else void showExecution()
}
const feedbackLabel = computed(() => lastAction.value?.label ?? '查看执行')
const displayClock = computed(() => formatClock(displayed.value?.elapsed_seconds ?? 0))
function formatClock(value: number): string { return `${String(Math.floor(value / 60)).padStart(2,'0')}:${String(value % 60).padStart(2,'0')}` }
const onlineParticipantCount = computed(() => current.value?.participants.reduce((sum, item) => sum + (item.online_count ?? (item.connected ? 1 : 0)), 0) ?? 0)
function formatPresenceTime(value: string): string {
  const seconds = Math.max(0, Math.round((Date.now() - new Date(value).getTime()) / 1000))
  if (seconds < 15) return '刚刚同步'
  if (seconds < 60) return `${seconds} 秒前`
  return `${Math.floor(seconds / 60)} 分钟前`
}
let stopLive: (() => void) | undefined, directorTimer: number | null = null, parallelTimer: number | null = null, desiredDrillId = ''
const activeCommands = computed(() => current.value?.commands?.filter(c => ['submitted', 'accepted', 'executing', 'queued', 'blocked', 'paused'].includes(c.status)) ?? [])
const blockedCommands = computed(() => activeCommands.value.filter(command => command.status === 'blocked'))
const commandHint = computed(() => busy.value ? '正在提交指令…' : urgentTaskCount.value ? `${urgentTaskCount.value} 项任务即将超时 · 立即处置` : verificationTasks.value.length ? `${verificationTasks.value.length} 项待核验 · 立即提交证据` : blockedCommands.value.length ? `${blockedCommands.value.length} 项受阻 · 查看原因` : activeCommands.value.length ? `${activeCommands.value.length} 项待完成 · 查看进度` : current.value?.commands?.length ? '查看指令结果与证据' : '查看任务与执行进度')
let audioContext: AudioContext | null = null

const publishedScenes = computed(() => scenes.value.filter((scene) => scene.status === 'published'))
const sceneOptions = computed(() => scenes.value.filter(scene=>scene.status==='published'||scene.id===selectedSceneId.value).map(scene => ({ value: scene.id, label: scene.name })))
const drillOptions = computed(() => drills.value.map(drill => ({ value: drill.id, label: drill.name })))
const statusLabel = computed(() => ({ ready: '候场', running: '推演中', paused: '已暂停', ended: '已结束' }[current.value?.status ?? ''] ?? '未连接'))
const canBroadcast = computed(() => ['arrived', 'completed'].includes(current.value?.robot?.state ?? ''))
const participantLink = computed(() => participantInvite.value ? `${participantOrigin.value.replace(/\/$/, '')}/participant/${encodeURIComponent(participantInvite.value.drill_id)}?code=${encodeURIComponent(participantInvite.value.code)}` : '')
const headers = (): HeadersInit => ({ Authorization: `Bearer ${props.accessToken}` })

async function loadScenes(): Promise<void> {
  const generation=++sceneGeneration
  sceneRequest?.abort(); const controller=new AbortController(); sceneRequest=controller
  const timeout=window.setTimeout(()=>controller.abort(new DOMException('场景读取超时','TimeoutError')),15000)
  loading.value = true; error.value = ''
  try {
    const data = await api.get<Scene[]>(`/communities/${props.community.id}/scenes`, { signal:controller.signal })
    if(generation!==sceneGeneration)return
    scenes.value=data
    const requested=typeof route.query.scene==='string'?route.query.scene:undefined
    const first = requested ? scenes.value.find(scene=>scene.id===requested) : publishedScenes.value[0]
    if(requested&&!first)throw new Error('链接中的场景不存在或无访问权限，请返回社区重新选择。')
    if(first) { if(selectedSceneId.value===first.id) void loadDrills(); else selectedSceneId.value=first.id }
  } catch (cause) { if(generation===sceneGeneration)error.value=loadFailure(cause) }
  finally { window.clearTimeout(timeout); if(generation===sceneGeneration)loading.value=false }
}
async function prepareThreeDemo(): Promise<void> { isPreparingDemo.value = true; try { await api.request(`${props.apiBaseUrl}/communities/demo-ready`, { method: 'POST', headers: headers() }); await loadScenes() } catch (cause) { error.value = cause instanceof Error ? cause.message : '三维演练初始化失败。' } finally { isPreparingDemo.value = false } }
async function loadDrills(): Promise<void> {
  if (!selectedSceneId.value) return
  const generation=++indexGeneration, sceneId=selectedSceneId.value
  indexRequest?.abort(); const controller=new AbortController(); indexRequest=controller
  const timeout=window.setTimeout(()=>controller.abort(new DOMException('场次列表读取超时','TimeoutError')),15000)
  indexLoading.value=true; error.value=''
  try {
    const data=await api.get<DrillIndex[]>(`/scenes/${sceneId}/drills?summary=true`, { signal:controller.signal })
    if(generation!==indexGeneration || sceneId!==selectedSceneId.value)return
    drills.value=data
    indexLoading.value=false
    if (route.query.new === '1' && !autoStartAttempted.value) {
      autoStartAttempted.value = true
      await createDrill()
      return
    }
    const requested=route.query.scene===sceneId&&typeof route.query.drill==='string'?route.query.drill:undefined
    const selected=requested?drills.value.find(item=>item.id===requested):drills.value[0]
    if(requested&&!selected)throw new Error('链接中的场次不属于当前场景或已不可访问，请返回演练记录重新选择。')
    if (selected) await loadSelectedDrill(selected.id)
    else {
      current.value = null; desiredDrillId = ''; stopLive?.()
      if (route.query.autostart === '1' && !autoStartAttempted.value) {
        autoStartAttempted.value = true
        await createDrill()
      }
    }
  }
  catch (cause) { if(generation===indexGeneration)error.value=loadFailure(cause) }
  finally { window.clearTimeout(timeout); if(generation===indexGeneration)indexLoading.value=false }
}
async function createDrill(retrain = false): Promise<void> {
  if (busy.value || !selectedSceneId.value) return
  const sceneId = selectedSceneId.value
  const source = current.value
  const name = scenes.value.find(scene=>scene.id===sceneId)?.name ?? '社区消防'
  const parameters = retrain && source ? {
    name: (name.slice(0,135) + ' · 复训 ' + (drills.value.length + 1)),
    training_mode:source.journey?.briefing.mode ?? form.value.training_mode,
    time_scale:source.time_scale, retrain_from_id:source.id,
  } : {...form.value, name:form.value.name.trim() || name.slice(0,140)+' · 新一轮演练'}
  busy.value = true
  error.value = ''
  try {
    const drill = await api.post<Drill>('/scenes/'+sceneId+'/drills',parameters)
    if (sceneId!==selectedSceneId.value) return
    drills.value = [drill, ...drills.value]
    directorMode.value='observe'
    selectDrill(drill)
    if (retrain && source) {
      if (!drill.retraining) {
        try { sessionStorage.setItem('training-baseline:'+drill.id,source.id) } catch { /* Older servers still have a manual picker. */ }
      }
      await nextTick()
      notifyCommand('复训场次已创建，请核对本轮简报和配置。', navigation('overview','查看简报'))
    }
  } catch (cause) {
    if (sceneId===selectedSceneId.value) error.value = cause instanceof Error ? cause.message : '场次创建失败。'
  } finally { busy.value = false }
}
function selectDrill(drill: Drill): void {
  const requestedAt=route.query.drill===drill.id&&typeof route.query.history_at==='string'?Number(route.query.history_at):NaN
  const historyAt=Number.isFinite(requestedAt)?Math.max(0,Math.min(drill.elapsed_seconds,requestedAt)):drill.elapsed_seconds
  closeFloatingPanels(); assistantFocus.value = null; leaveReplay()
  current.value = drill; participantInvite.value = null; branchComparison.value = null
  endConfirmationOpen.value = false
  selectedVehicleId.value = ''
  taskDrafts.value = {}
  coachOpen.value = false
  error.value = ''
  void router.replace({ query: { scene: selectedSceneId.value, drill: drill.id, ...(directorMode.value === 'replay' ? { mode: 'replay',history_at:String(historyAt) } : {}) } })
  if (drill.status === 'ended') { desiredDrillId = drill.id; stopLive?.(); stopLive = undefined; socketState.value = 'live' }
  else connectSocket(drill.id)
  if (directorMode.value === 'replay') void seekReplay(historyAt)
  else if (drill.status==='running'&&mapEnabled.value&&mapSimulation.value?.world?.ignition_mode==='map')openMap()
  else if (drill.journey) drawer.value = 'training'
}
async function loadParticipantInvite(): Promise<void> {
  const drillId = current.value?.id
  participantInvite.value = null
  if (!drillId) return
  try {
    if (current.value?.status === 'ended') return
    const invite = await api.post<ParticipantInvite>(`/drills/${drillId}/participant-invite`)
    if (desiredDrillId !== drillId || current.value?.id !== drillId) return
    participantInvite.value = invite
    if (['127.0.0.1', 'localhost'].includes(location.hostname) && invite.lan_addresses?.[0]) participantOrigin.value = `http://${invite.lan_addresses[0]}:${location.port || '5173'}`
  } catch { if (current.value?.id === drillId) participantInvite.value = null }
}
async function copyParticipantLink(): Promise<void> { if (!participantLink.value) return; try { await navigator.clipboard.writeText(participantLink.value); latestCue.value = '参演链接已复制，可在手机浏览器直接打开' } catch { error.value = '当前浏览器未开放剪贴板权限，请选中上方完整参演链接并手动复制。' } }
function connectSocket(drillId: string): void {
  desiredDrillId = drillId; stopLive?.(); agentFeed.value=null
  stopLive = connectLive<Drill>({
    getUrl: async () => {
      const { ticket } = await api.post<{ ticket: string }>(`/drills/${drillId}/socket-ticket`)
      return api.websocketUrl(`/api/v1/ws/drills/${drillId}?ticket=${encodeURIComponent(ticket)}&agent=1`)
    }, drillId,
    fetchState:()=>api.get<Drill>(`/drills/${drillId}`,{signal:AbortSignal.timeout(15000)}),
    onState: value => { if (desiredDrillId === drillId) applyCurrent(value) },
    onAgentState: value => { if(desiredDrillId===drillId && current.value?.id===drillId)agentFeed.value=value },
    onStatus: state => { socketState.value = state }, onError: message => { error.value = message },
    onRecovered: (count, complete) => { if (desiredDrillId === drillId && count) latestCue.value = complete ? `连接已恢复，补齐 ${count} 条现场事件` : '连接已恢复；历史事件较多，已通过完整快照校准现场' },
  })
}
async function requestDrill(path: string, method: 'POST' | 'PATCH', body?: unknown, successMessage?: string, expectedSequence?: number): Promise<boolean> {
  if (!current.value || busy.value) return false; busy.value = true; error.value = ''
  const drillId = current.value.id
  try {
    const result = await sendCommand<Drill>(api, drillId, path, body, method, expectedSequence)
    if (current.value?.id !== drillId || desiredDrillId !== drillId) return false
    applyCurrent(result)
    if (successMessage) {
      const next = path === '/state' || path === '/participant-actions' || path.startsWith('/tasks/')
        ? navigation('overview','当前任务') : undefined
      notifyCommand(successMessage, next)
    }
    return true
  }
  catch (cause) { if (current.value?.id === drillId && desiredDrillId === drillId) error.value = cause instanceof Error ? cause.message : '现场操作失败。'; return false }
  finally { busy.value = false }
}
async function act(action: 'start' | 'pause' | 'resume' | 'end'): Promise<void> {
  if (action === 'end') {
    if (busy.value || !current.value || !['running','paused'].includes(current.value.status)) return
    error.value = ''
    endConfirmationOpen.value = true
    return
  }
  const custom=mapSimulation.value?.world?.ignition_mode==='map'
  leaveReplay()
  const ok=await requestDrill('/state','PATCH',{action},action==='start' ?
    (custom?'演练已开始，按布置触发事件':current.value?.simulation.environment.indoor
      ?'演练已开始，留意烟感与通道':'巡检车已出发，正在采样') :
    action==='pause'?'已暂停，现场计时已停止':'演练已继续')
  if(ok&&custom&&action==='start')openMap()
}
async function confirmEnd(): Promise<void> {
  if (busy.value || !endConfirmationOpen.value) return
  leaveReplay()
  if (await requestDrill('/state', 'PATCH', { action: 'end' })) {
    endConfirmationOpen.value = false
    commandNotice.value = ''
    await openReplay()
  }
}
async function inject(event_type: 'channel_blocked' | 'hydrant_failure' | 'resident_missing', context: { x?: number; y?: number; target?: string; road_edge_id?: string; hydrant_id?:string } = {}): Promise<void> { await requestDrill('/inject', 'POST', { event_type, ...context }, '扰动已写入现场，路线、人员与评分证据正在同步更新') }
async function robot(command: 'step' | 'broadcast' | 'replan'): Promise<void> { await requestDrill('/robot', 'POST', { command }, command === 'broadcast' ? '广播已执行，楼内居民开始准备并依次下楼' : command === 'replan' ? '机器人已按当前风险路网重新规划路线' : '机器人已推进到下一段路线') }
async function cancelRobotTask(taskId: string): Promise<void> { await requestDrill('/robot', 'POST', { command: 'cancel', task_id: taskId }, '所选任务已取消，机器人位置与后续队列已同步更新') }
async function moveRobot(context: { x: number; y: number; target: string }): Promise<void> { await previewSpatialAction({ kind: 'robot', ...context }) }
function clearSpatialPreview(): void {
  previewRequest.cancel()
  routePreview.value = []
}
async function previewSpatialAction(intent: SpatialIntent): Promise<void> {
  if (!current.value || current.value.status !== 'running' || replay.value) return
  closeFloatingPanels()
  const drillId = current.value.id
  error.value = ''; routePreview.value = []
  try {
    const result = await previewRequest.run(async signal => {
    let value: Omit<SpatialPreview, 'intent'>
    const options = { signal }
    if (intent.kind === 'road') value = await api.get(`/drills/${drillId}/roads/${intent.edgeId}/preview-block`, options)
    else if (intent.kind === 'robot') value = await api.post(`/drills/${drillId}/robot/preview`, { command: 'move', x: intent.x, y: intent.y, target: intent.target }, options)
    else if (intent.kind === 'vehicle') value = await api.post(`/drills/${drillId}/vehicles/preview`, { command: intent.command ?? 'dispatch', vehicle_id: intent.vehicleId, target_node_id: intent.targetNodeId, resident_id: intent.residentId, water_source_id:intent.waterSourceId }, options)
    else value = await api.post(`/drills/${drillId}/residents/preview`, { resident_ids: intent.residentIds, exit: intent.exit, action: intent.action }, options)
    const confirmedIntent = intent.kind === 'vehicle' && intent.command === 'spray' && value.water_source
      ? {...intent, waterSourceId:value.water_source.id} : intent
    return { ...value, intent:confirmedIntent }
    })
    if (!result) return
    if (result.kind === 'residents') routePreview.value = result.residents ?? []
    latestCue.value = result.can_apply ? '预演完成：虚线路线尚未执行，请核对影响后确认' : '预演发现目标不可达，请调整对象或解除封锁'
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '空间操作预演失败。'
  }
}
async function confirmSpatialAction(): Promise<void> {
  const preview = spatialPreview.value
  if (!preview?.can_apply || !current.value || busy.value || replay.value || current.value.status !== 'running') return
  const intent = preview.intent
  let applied = false
  if (intent.kind === 'road') applied = await requestDrill('/inject', 'POST', { event_type: 'channel_blocked', road_edge_id: intent.edgeId }, undefined, preview.expected_sequence)
  else if (intent.kind === 'robot') applied = await requestDrill('/robot', 'POST', { command: 'move', x: intent.x, y: intent.y, target: intent.target }, undefined, preview.expected_sequence)
  else if (intent.kind === 'vehicle') applied = await requestDrill('/vehicles', 'POST', { command: intent.command ?? 'dispatch', vehicle_id: intent.vehicleId, target_node_id: intent.targetNodeId, resident_id: intent.residentId, water_source_id:intent.waterSourceId }, undefined, preview.expected_sequence)
  else applied = await requestDrill('/residents', 'POST', { resident_ids: intent.residentIds, exit: intent.exit, action: intent.action }, undefined, preview.expected_sequence)
  if (applied) {
    if (intent.kind === 'vehicle') {
      clearSpatialPreview()
      await openVehicleDispatch(intent.vehicleId)
      const vehicle = current.value?.simulation.vehicles?.find(v => v.id === intent.vehicleId)
      // The toast records acceptance. Progress and ETA belong to the live panel.
      const service = vehicle?.service
      const target = service?.target_label || service?.resident_label || vehicle?.target_name
      const accepted = [vehicle?.name, (service?.label || '调度') + '已受理', target].filter(Boolean).join(' · ')
      notifyCommand(accepted,
        navigation('execution', '查看回执'))
      return
    }
    notifyCommand(intent.kind === 'road' ? '道路封锁已写入证据，居民与机器人正在按新路网改道' : intent.kind === 'robot' ? '机器人任务已加入队列；执行进度会显示排队、移动或受阻原因' : '居民指令已生效，可查看准备、排队、移动和到达进度')
    clearSpatialPreview()
  } else if (error.value.includes('重新预览')) {
    latestCue.value = '现场在确认前发生变化，正在按最新路网和人员状态重新预演'
    await previewSpatialAction(intent)
    if (spatialPreview.value) spatialPreview.value = {
      ...spatialPreview.value,
      notice: '现场在确认前发生变化，本次指令尚未执行。已更新预演，请核对新路线和风险后再次确认。 ' + spatialPreview.value.notice,
    }
  }
}
async function commandResidents(context: { residentIds: string[]; exit: 'north' | 'south'; action: 'evacuate' | 'priority_assist' }): Promise<void> {
  if ((current.value?.engine_version ?? 1) >= 3) { closeFloatingPanels(); coachOpen.value=true; await nextTick(); await trainingLab.value?.previewCommand(context); return }
  await requestDrill('/residents', 'POST', { resident_ids: context.residentIds, exit: context.exit, action: context.action })
}
async function taskAction(taskId: string, action: TaskActionKind, evidence: string): Promise<void> {
  if (!await requestDrill('/tasks/'+taskId+'/actions', 'POST', { action, evidence })) return
  const task = current.value?.tasks.find(t => t.id === taskId)
  if (!task) return
  const seconds = task.operation?.remaining_seconds
  const next = task.status === 'completed' ? navigation('overview','继续训练任务') : navigation('task','查看任务',taskId)
  const updates:Record<TaskActionKind,string> = {
    accept: '任务已接收，到达目标后回执。',
    arrive: seconds ? '已记录到位，还需处置 '+seconds+' 秒。' : '已记录到位，请核对处置条件。',
    release: '已撤回接收，原记录保留。',
    report: '动作已报告，仍需核验结果。',
    submit: task.completed_on_time === false ? '超时核验已留证，按时分不补计。' : '处置证据已核验。',
  }
  if (action==='submit' || action==='release' || action==='report') rememberTaskDraft(taskId,'')
  notifyCommand(updates[action],next)
}
function taskAssignees(task: DrillTask) { return current.value?.participants.find(item => item.role === task.responsible_role)?.members?.filter(item => item.online) ?? [] }
async function assignTask(taskId: string, participantId: string): Promise<void> { await requestDrill(`/tasks/${taskId}/assign`, 'POST', { participant_id: participantId }, '任务已同步给指定参演成员，等待其在手机端接收') }
function atBroadcastTarget(task: DrillTask): boolean {
  const position = current.value?.robot
  const target = task.target_position
  return !!(canBroadcast.value && position && target && Math.hypot(position.x-target.x,position.y-target.y) <= 3)
}
function locateTask(task: DrillTask): void { closeFloatingPanels(); arena.value?.focusTaskTarget(task) }
async function dispatchTask(task: DrillTask): Promise<void> { if (task.target_position) await moveRobot({ ...task.target_position, target: task.title }) }
async function reopenRoad(id: string): Promise<void> { await requestDrill(`/roads/${id}/reopen`, 'POST', undefined, '道路已恢复通行，人员与机器人从当前位置重新规划') }
async function configureDirector(event: Event): Promise<void> { await requestDrill('/director/config', 'PATCH', { enabled: (event.target as HTMLInputElement).checked }) }
async function seekReplay(at: number): Promise<void> {
  if (!current.value) return
  clearSpatialPreview()
  const request = ++replayRequest, drillId = current.value.id
  replayAt.value = Math.max(0, Math.min(current.value.elapsed_seconds, at)); replayLoading.value = true
  try {
    const value = await api.request<NonNullable<typeof replay.value>>(`${props.apiBaseUrl}/drills/${drillId}/replay?at_seconds=${replayAt.value}`, { headers: headers() })
    if (request === replayRequest && current.value?.id === drillId) replay.value = value
  } catch (cause) {
    if (request === replayRequest) {
      replayAt.value = replay.value?.at_seconds ?? current.value?.elapsed_seconds ?? 0
      error.value = cause instanceof Error ? cause.message : '回放加载失败，请重试'
      replayPlaying.value = false
    }
  }
  finally { if (request === replayRequest) replayLoading.value = false }
}
function leaveReplay(): void { replayRequest++; replay.value = null; replayPlaying.value = false; replayLoading.value = false }
function changeDrill(event: Event): void { const id=(event.target as HTMLSelectElement).value; if(drills.value.some(d=>d.id===id))void loadSelectedDrill(id) }
function onEscape(event: KeyboardEvent): void { if (event.key !== 'Escape' || endConfirmationOpen.value) return; if (detailPanelOpen.value || spatialPreview.value || spatialPreviewBusy.value) closeFloatingPanels(); else if (coachVisible.value) closeCoach() }
async function compareBranches(): Promise<void> {
  if (!current.value || busy.value) return; busy.value = true
  const drillId = current.value.id, generation = panelGeneration
  branchOrigin.value = replay.value?.at_seconds ?? null
  try { const result = await api.request<BranchComparison>(`/drills/${drillId}/branches/compare`, { method: 'POST', headers: { ...headers(), 'Content-Type': 'application/json' }, body: JSON.stringify({ ...branchForm.value, at_seconds: branchOrigin.value }) }); if (current.value?.id !== drillId || generation !== panelGeneration) return; closeFloatingPanels(); branchComparison.value = result; showParallel.value = true }
  catch (cause) { error.value = cause instanceof Error ? cause.message : '平行方案推演失败。' } finally { busy.value = false }
}
let branchRefreshPending = false
async function refreshBranchWorlds(): Promise<void> {
  if (!current.value || !showParallel.value || branchRefreshPending) return
  const drillId = current.value.id, generation = panelGeneration
  branchRefreshPending = true
  try {
    const result = await api.post<BranchComparison>(`/drills/${drillId}/branches/compare`, { ...branchForm.value, at_seconds: branchOrigin.value })
    if (showParallel.value && current.value?.id === drillId && generation === panelGeneration) branchComparison.value = result
  } catch { /* Keep the last valid comparison during transient reconnect. */ }
  finally { branchRefreshPending = false }
}
const exportingReport = ref(false)
async function downloadReport(format: ReportFormat): Promise<void> {
  if (!current.value?.score || exportingReport.value) return
  exportingReport.value = true
  try {
    const drill = current.value
    const blob = await api.reportBlob(`/drills/${drill.id}/report.${format}`, format)
    const url = URL.createObjectURL(blob), anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `${drill.name.replace(/[<>:"/\\|?*]/g, '_')}-复盘报告.${format}`
    anchor.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 30000)
  }
  catch (cause) { error.value = cause instanceof Error ? cause.message : '请先结束演练并生成评分。' }
  finally { exportingReport.value = false }
}
async function submitCommunityNotice(payload:HouseholdNotice){
  if(!current.value||replay.value||busy.value)return
  const message=payload.action==='household_visit'?'到户核查已受理，可定位住户观察值守员行程。':payload.action==='household_visit_cancel'?'结束请求已受理，岗位按实际行程释放。':'分户回执已记录，住户状态与现场同步更新。'
  await requestDrill('/participant-actions','POST',{role:'物业/网格员',...payload},message)
}
function locateCommunityResident(id:string){closeFloatingPanels();arena.value?.focusResident(id)}
async function showVehicle(vehicle: Vehicle): Promise<void> {
  closeFloatingPanels()
  await nextTick()
  if (vehicle.service?.action === 'spray') arena.value?.inspectResponse('vehicle:' + vehicle.id)
  else arena.value?.focusPoint(vehicle.x, vehicle.y)
}
function closeFloatingPanels(): void { mapOpen.value=false;panelGeneration++; focusedTaskId.value=undefined; activePanel.value = 'none'; branchEvidence.value = null; clearSpatialPreview() }
function toggleAssistant(): void { const next = !assistantOpen.value; closeFloatingPanels(); assistantOpen.value = next }
function analyzeSelection(context:AssistantFocusContext){
  openAssistant(context)
  void nextTick(()=>assistant.value?.showChat('请分析'+context.label+'当前的状态和下一步需要核验的事项。'))
}
function openAssistant(context?: AssistantFocusContext | null): void { if (context !== undefined) assistantFocus.value = context; closeFloatingPanels(); assistantOpen.value = true }
function openTraining(): void {
  closeFloatingPanels(); coachOpen.value = false
  focusedHouseholdId.value=undefined; householdBack.value=undefined
  void nextTick(() => document.querySelector('.director-training-body')?.scrollTo({top:0}))
  if (current.value?.journey && !replay.value) drawer.value = 'training'
  else coachOpen.value = true
}
async function askTraining(): Promise<void> {
  if (!current.value || busy.value) return
  const journey = current.value.journey
  openAssistant(null)
  await nextTick()
  assistant.value?.showChat(`当前${journey?.briefing.case_title ?? '训练'}中，${journey?.title ?? '当前任务'}应先处理什么？请结合现场和可核对资料说明。`)
}
async function trainingAction(action: TrainingAction): Promise<void> {
  if (!current.value || replay.value || busy.value) return
  switch (action.kind) {
    case 'households': closeFloatingPanels();drawer.value='training';await nextTick();document.querySelector('.community-operations')?.scrollIntoView({block:'start'});break
    case 'overview': openTraining(); break
    case 'patrol': closeFloatingPanels(); drawer.value = 'patrol'; break
    case 'execution': await showExecution(); break
    case 'robot': await showExecution('robot'); break
    case 'vehicles': await openVehicleDispatch(action.target_id ?? ''); break
    case 'map': openMap(); break
    case 'start': await act('start'); break
    case 'resume': await act('resume'); break
    case 'finish': await act('end'); break
    case 'task': if (action.target_id) await inspectTask(action.target_id); break
    case 'rollcall': openRollcall(); break
    case 'locate': closeFloatingPanels(); if (action.target_id) arena.value?.focusResident(action.target_id); break
    case 'indoor': inspectIndoor(); break
    case 'missions': closeFloatingPanels(); drawer.value = 'missions'; break
    case 'review': await openReplay(); break
    case 'acknowledge': {
      if (current.value.status !== 'running') { notifyCommand('继续演练后可确认响应'); return }
      const role = action.target_id || '应急指挥人员'
      const pending = current.value.journey?.response?.pending
      if (action.target_id && pending && !pending.includes(role)) {
        notifyCommand(role+'已有响应回执')
        return
      }
      await requestDrill('/participant-actions', 'POST', {
        role, action:'acknowledge', message:'总控代办 · '+role+'确认现场警报'
      }, role+'已确认警报')
      break
    }
    case 'plan':
      openAssistant(null)
      await nextTick()
      assistant.value?.showPlan()
      break
  }
}
function updateAssistantContext(context: AssistantSceneContext | null): void { assistantFocus.value = context }
function askAboutCommand(command: CommandReceipt): void { openAssistant({ kind: 'command', id: command.id, label: command.label, type: '指令执行回执', detail: `${command.reason}；当前状态 ${command.status}` }) }
function openReplayAssistant(context?: AssistantFocusContext): void { openAssistant(context ?? { kind: 'replay', label: `历史时刻 ${formatClock(replayAt.value)}`, type: '演练复盘', detail: '当前正在查看的只读历史快照' }) }
function closeAssistant(): void { assistantOpen.value = false; void nextTick(() => document.querySelector<HTMLButtonElement>('[data-director-action="assistant"]')?.focus()) }
async function focusReleasedBuilding(id:string):Promise<void>{
  closeFloatingPanels()
  if(directorMode.value==='replay'||replay.value)exitReplay()
  await nextTick();arena.value?.focusBuilding(id)
}
async function assistantNavigate(action: AssistantAction): Promise<void> {
  if(action.kind==='households'&&action.household_id){
    await openHousehold(action.household_id,'agent');return
  }

  if(action.kind==='knowledge'&&action.document_id){
    closeFloatingPanels()
    await router.push({name:'projects',query:{section:'knowledge',document:action.document_id,...(action.version_id?{version:action.version_id}:{}),...(action.chunk_id?{chunk:action.chunk_id}:{})}})
    return
  }
  if(action.kind==='missions'&&action.task_id){await inspectTask(action.task_id);return}
  if(action.kind==='training'){openTraining();return}
  if(action.kind==='rollcall'){closeFloatingPanels();drawer.value='rollcall';return}
  const historical = directorMode.value === 'replay' || Boolean(replay.value)
  closeFloatingPanels()
  if (action.kind === 'replay' && Number.isFinite(action.at_seconds)) {
    directorMode.value = 'replay'
    void router.replace({query:{scene:selectedSceneId.value,drill:current.value?.id,mode:'replay'}})
    await seekReplay(action.at_seconds!)
    return
  }
  if (historical && ['events', 'report', 'branch', 'focus'].includes(action.kind)) {
    if (directorMode.value !== 'replay') await openReplay()
    await nextTick()
    replayWorkspace.value?.reveal(action.kind as 'events' | 'report' | 'branch' | 'focus', action.resident_id)
    return
  }
  if (historical) { exitReplay(); await nextTick(); latestCue.value = '已返回实时现场，请核对当前状态后再确认操作。' }
  if (action.kind === 'indoor') { inspectIndoor(action.door_id); return }
  if (action.kind === 'focus' && action.object_kind === 'passage' && action.edge_id) {
    closeAssistant()
    await nextTick()
    arena.value?.focusPassage(action.edge_id); return
  }
  if (action.kind === 'focus' && action.object_kind === 'robot' && displayed.value?.robot) {
    closeAssistant()
    arena.value?.focusPoint(displayed.value.robot.x, displayed.value.robot.y); return
  }
  if (action.kind === 'focus' && action.object_kind === 'vehicle') {
    openVehicleDispatch('firetruck-1'); return
  }
  if (action.kind === 'focus' && action.resident_id) {
    closeAssistant()
    arena.value?.focusResident(action.resident_id); return
  }
  if (action.kind === 'report') { await openReplay(); return }
  if (action.kind === 'missions' || action.kind === 'events') { drawer.value = action.kind; return }
  if (['command', 'rollcall', 'branch'].includes(action.kind)) { coachOpen.value = true; await nextTick(); trainingLab.value?.openTab(action.kind as 'command' | 'rollcall' | 'branch'); document.querySelector(trainingLab.value ? '.spatial-lab' : '.training-upgrade')?.scrollIntoView({ block: 'nearest', behavior: 'instant' }) }
}
function toggleDrawer(value: DirectorDrawerName): void { if(value==='report'){void openReplay();return}; const next = drawer.value === value ? 'none' : value; closeFloatingPanels(); drawer.value = next }
function openDock(value: 'missions' | 'events' | 'assistant' | 'report' | 'more' | 'patrol'): void { if (value === 'assistant') toggleAssistant(); else toggleDrawer(value) }
function toggleInvite(): void { toggleDrawer('participant'); if (drawer.value === 'participant' && !participantInvite.value) void loadParticipantInvite() }
async function rotateParticipantInvite(revokeOnly = false): Promise<void> {
  if (!current.value || busy.value) return
  busy.value = true
  try {
    await api.delete(`/drills/${current.value.id}/participant-invite`)
    participantInvite.value = null
    if (!revokeOnly) await loadParticipantInvite()
    latestCue.value = revokeOnly ? '本场全部邀请已撤销，手机实时连接将断开。' : '旧邀请已撤销，请分享新链接。'
  } catch (cause) { error.value = cause instanceof Error ? cause.message : '邀请更新失败，请重试。' }
  finally { busy.value = false }
}
function toggleControls(): void { toggleDrawer('settings') }
function toggleGuide(): void { const next = !guideOpen.value; closeFloatingPanels(); guideOpen.value = next }
function closeGuide(): void { guideOpen.value = false; localStorage.setItem('zhiyan_director_guide_seen', '1') }
function toggleCoach(): void { coachOpen.value = !coachVisible.value; localStorage.setItem('zhiyan_coach_collapsed', coachOpen.value ? '0' : '1'); closeFloatingPanels() }
function closeCoach(): void { coachOpen.value = false; localStorage.setItem('zhiyan_coach_collapsed', '1'); void nextTick(() => document.querySelector<HTMLButtonElement>('.director-actions__coach')?.focus({ preventScroll: true })) }
const cueOwner = Symbol('drill-cue')
const spokenEvents = new Set<number>()
function toggleSound(): void {
  soundEnabled.value = !soundEnabled.value
  if (soundEnabled.value) {
    audioContext ??= new AudioContext()
    playback.enable()
  } else playback.stop(cueOwner)
  latestCue.value = soundEnabled.value ? '声音与语音提示已启用' : '声音提示已关闭'
}
function playCue(event: DrillEvent): void {
  latestCue.value = event.message; if (!soundEnabled.value || !audioContext) return
  const oscillator = audioContext.createOscillator(), gain = audioContext.createGain(); oscillator.type = event.event_type.startsWith('inject.') ? 'sawtooth' : 'sine'; oscillator.frequency.value = event.event_type.startsWith('inject.') ? 620 : 420; gain.gain.setValueAtTime(.0001, audioContext.currentTime); gain.gain.exponentialRampToValueAtTime(.08, audioContext.currentTime + .03); gain.gain.exponentialRampToValueAtTime(.0001, audioContext.currentTime + .48); oscillator.connect(gain).connect(audioContext.destination); oscillator.start(); oscillator.stop(audioContext.currentTime + .5)
  if (event.event_type.startsWith('inject.') || ['hazard.detected','fire.ignited'].includes(event.event_type)) {
    const drillId = current.value?.id
    const valid = () => !!current.value && current.value.id === drillId && soundEnabled.value
      && eligibleAlert(event, current.value, !!replay.value)
    const phrase = alertPhrases[event.event_type as keyof typeof alertPhrases] || event.message
    playback.enqueue({ owner: cueOwner, text: phrase, api, priority: true, drillId, sequence: event.sequence, valid })
  }
}

watch([() => current.value?.elapsed_seconds, () => current.value?.status, () => current.value?.events[0]?.sequence, () => !!replay.value], () => playback.prune())
const cueStatus = computed(() => {
  const state = playback.state.value
  if (state.failedOwner === cueOwner) return '语音未完成，请查看文字告警。'
  if (state.owner !== cueOwner) return ''
  if (state.source === 'device') return '千问不可用，正在使用设备语音。'
  return state.caption ? '正在播报　' + state.caption : '正在准备语音…'
})
watch(selectedSceneId, () => { form.value.name=''; drillGeneration++; drillRequest?.abort(); drillLoading.value=false; desiredDrillId = ''; current.value = null; stopLive?.(); void loadDrills() })
watch(() => current.value?.id, () => {
  commandNotice.value = ''; clearTimeout(commandNoticeTimer)
  playback.clear()
  spokenEvents.clear()
  for (const event of current.value?.events ?? []) spokenEvents.add(event.sequence)
})
watch(() => current.value?.status, status => { if (status !== 'running') clearSpatialPreview(); if(status==='ended'){stopLive?.();stopLive=undefined;socketState.value='live'} })
watch(() => props.accessToken, token => { if (token && current.value && current.value.status!=='ended') connectSocket(current.value.id) })
watch(() => current.value?.events[0]?.sequence, () => {
  const fresh = (current.value?.events ?? []).filter(event => !spokenEvents.has(event.sequence))
  for (const event of fresh) spokenEvents.add(event.sequence)
  const drill = current.value
  if (replay.value || !fresh.length || !drill || drill.status !== 'running') return
  const visible = fresh.filter(e => e.event_type !== 'patrol.sampled' && eligibleAlert(e, drill, false))
  const alerts = visible.filter(event => event.event_type.startsWith('inject.') || ['hazard.detected','fire.ignited'].includes(event.event_type))
  for (const event of alerts.length ? alerts.reverse() : visible.slice(0, 1)) playCue(event)
})
watch(highContrast, value => localStorage.setItem('zhiyan_high_contrast', value ? '1' : '0'))
watch(replayPlaying, playing => { if (replayTimer) window.clearInterval(replayTimer); replayTimer = playing ? window.setInterval(() => { if (replayLoading.value) return; if (replayAt.value >= (current.value?.elapsed_seconds ?? 0)) { replayPlaying.value = false; return }; void seekReplay(replayAt.value + 1) }, 1000) : null })
watch(showParallel, (visible) => { if (parallelTimer) window.clearInterval(parallelTimer); parallelTimer = visible ? window.setInterval(() => void refreshBranchWorlds(), 3000) : null })
onMounted(() => { void loadScenes(); document.addEventListener('keydown', onEscape) })
onBeforeUnmount(() => { sceneGeneration++; indexGeneration++; drillGeneration++; sceneRequest?.abort(); indexRequest?.abort(); drillRequest?.abort(); document.removeEventListener('keydown', onEscape); if (replayTimer) window.clearInterval(replayTimer); replayRequest++ })
onBeforeUnmount(() => { playback.close(); desiredDrillId = ''; stopLive?.(); clearSpatialPreview(); clearTimeout(commandNoticeTimer); if (directorTimer) window.clearInterval(directorTimer); if (parallelTimer) window.clearInterval(parallelTimer); void audioContext?.close() })
</script>

<template>
  <main id="main-content" class="operations-center operations-center--immersive atlas-director" :data-mode="directorMode" data-ui-theme="immersive" :class="{ 'coach-open': coachVisible, 'detail-panel-open': detailPanelOpen, 'drawer-open': drawer !== 'none', 'assistant-open': assistantOpen, 'space-preview-open': spatialPreviewBusy || Boolean(spatialPreview) }" :data-replay="Boolean(replay)">
    <section v-if="loading || indexLoading || drillLoading" class="immersive-loading scene-entry-state" aria-busy="true" aria-live="polite">
      <AppIcon name="building" :size="32" />
      <h1>{{ loading ? '正在读取社区场景' : indexLoading ? '正在读取演练场次' : '正在恢复演练现场' }}</h1>
      <p>{{ drillLoading ? '读取人员位置、道路状态与执行记录。精细模型将在进入后逐步载入。' : '正在读取社区配置与演练记录，请稍候。' }}</p>
      <div><button type="button" @click="cancelSceneLoad">取消等待</button><button type="button" @click="cancelSceneLoad(); emit('back')">返回项目</button></div>
    </section>
    <section v-else-if="error && !current" class="operations-empty operations-empty--immersive scene-entry-state" role="alert">
      <h1>暂时无法打开演练现场</h1><p>{{ error }}</p>
      <div><button class="primary-button" type="button" @click="loadScenes">重新读取现场</button><button type="button" @click="emit('back')">返回项目</button></div>
    </section>
    <section v-else-if="publishedScenes.length === 0 && !current" class="operations-empty operations-empty--immersive"><h1>准备三维演练现场</h1><p>先创建已发布场景，或使用充电棚火灾主案例。</p><button class="primary-button" type="button" :disabled="isPreparingDemo" @click="prepareThreeDemo">{{ isPreparingDemo ? '正在构建…' : '准备主案例' }}</button><button type="button" @click="emit('back')">返回项目</button></section>
    <section v-else-if="!current" class="operations-empty operations-empty--immersive"><span>导演台 · 场次准备</span><h1>新建演练场次</h1><p>先选择已发布场景，再冻结一份可运行的社区与人员配置；从项目页进入时会自动准备第一场。</p><div class="immersive-create"><label><span>运行场景</span><select v-model="selectedSceneId"><option v-for="scene in publishedScenes" :key="scene.id" :value="scene.id">{{ scene.name }}</option></select></label><label><span>场次名称</span><input v-model="form.name" maxlength="160" placeholder="例如：夜间充电棚火灾 · 第一轮" /></label><button class="primary-button" type="button" :disabled="busy" @click="createDrill()">进入三维导演台</button></div></section>
    <template v-else-if="displayed">
      <ReplayWorkspace v-if="directorMode==='replay'" ref="replayWorkspace" :api-base-url="apiBaseUrl" :access-token="accessToken" :drill="current" :displayed="displayed" :at="replayAt" :playing="replayPlaying" :loading="replayLoading" :busy="busy" @back="exitReplay" @seek="seekReplay" @retrain="createDrill(true)" @open-drill="loadSelectedDrill" :can-retrain="publishedScenes.some(scene=>scene.id===current?.scene_id)" @play="replayPlaying=!replayPlaying" @fork="forkReplay" @compare="compareBranches" :exporting="exportingReport" @export="downloadReport" @assistant="openReplayAssistant" @knowledge="id=>assistantNavigate({kind:'knowledge',document_id:id,label:'查看本场经验'})"/>
      <UiToast v-if="directorMode==='replay'&&error" class="atlas-replay-error" :message="error" tone="danger" @dismiss="error=''"/>
      <SceneAssistant @building-focus="focusReleasedBuilding" ref="assistant" :key="current.id" :open="assistantOpen" :api-base-url="apiBaseUrl" :access-token="accessToken" :drill-id="current.id" :drill-name="current.name" :drill-status="current.status" :busy="busy" @state-action="act" :live-seconds="current.elapsed_seconds" :at-seconds="directorMode === 'replay' ? replayAt : replay?.at_seconds ?? null" :focus-context="assistantFocus" :agent-feed="agentFeed" :connection="socketState" @plan-preview="people=>routePreview=people" @close="closeAssistant" @navigate="assistantNavigate" />
      <DirectorTopbar v-show="directorMode!=='replay'" :name="current.name" :subtitle="(current.engine_version ?? 1) >= 2 ? '场景配置已冻结 · 三维现场实时运行' : '历史场次 · 固定主案例模型'"
        :socket-state="socketState" :status-label="statusLabel" :display-clock="displayClock" :drill-status="current.status" :busy="busy"
        :coach-open="drawer==='training'||coachVisible" :map-enabled="mapEnabled" :map-open="mapOpen" :replay="Boolean(replay)"
        @back="emit('back')" @toggle-coach="drawer==='training'?closeFloatingPanels():openTraining()"
        @toggle-map="mapOpen?closeFloatingPanels():openMap()" @action="act" @create="createDrill()" />
      <section v-show="directorMode!=='replay'" class="director-stage" :class="{'has-live-map':mapOpen}">
        <nav class="atlas-director-modes" aria-label="导演台模式"><button :aria-pressed="directorMode==='observe'" @click="directorMode='observe';closeFloatingPanels()"><AppIcon name="eye"/>观察</button><button :aria-pressed="directorMode==='command'" @click="directorMode='command';closeFloatingPanels()"><AppIcon name="command"/>指挥</button><button @click="openReplay"><AppIcon name="history"/>复盘</button></nav>
        <GuidedExercise v-if="coachOpen" v-show="coachVisible" @close="closeCoach" :drill="displayed" :busy="busy" :replay="Boolean(replay)" @indoor="arena?.showIndoor()" @start="act('start')" @resume="act('resume')" @finish="act('end')" @retry="createDrill()" @live="leaveReplay" @tasks="toggleDrawer('missions')" @compare="toggleDrawer('branches')" @dispatch="dispatchTask" @assign="assignTask" @locate="locateTask" @broadcast="robot('broadcast')" @assist="ids => commandResidents({ residentIds: ids, exit: 'north', action: 'priority_assist' })" @evacuate="(ids, exit) => commandResidents({ residentIds: ids, exit, action: 'evacuate' })" @focus="id => arena?.focusResident(id)" @task="taskAction" @block="id => inject('channel_blocked', { road_edge_id: id })" @reopen="reopenRoad" @seek="seekReplay"><SpatialTrainingLab v-if="(current.engine_version ?? 1) >= 3" ref="trainingLab" :drill="displayed" :api-base-url="apiBaseUrl" :access-token="accessToken" :replay="Boolean(replay)" @updated="updateFromLab" @forked="forkFromLab" @select="ids => arena?.selectResidents(ids)" @preview="people => routePreview = people as Resident[]" @focus="id => arena?.focusResident(id)" @compare="compareEditable" /><section v-else class="training-upgrade"><h2>当前场次使用历史模型</h2><p>新建连续空间训练，启用楼内行走、路线预览、集合核验与历史重做；原场次不会删除或改写。</p><button :disabled="busy" @click="createDrill()">新建连续空间训练</button></section></GuidedExercise>
        <MapBoard v-if="mapOpen&&mapSite&&mapSimulation" id="live-placement" ref="mapBoard" v-model:flat="flatMap" :site="mapSite"
          :view="arena?.mapView" :simulation="mapSimulation" :elapsed="current.elapsed_seconds" :status="current.status"
          :task-count="current.tasks.length" :verified="current.tasks.filter(t=>t.status==='completed').length" @action="trainingAction"
          :execute="applyMapAction" @close="closeFloatingPanels" @tasks="openMapTasks" @person="locateMapPerson"/>
<DigitalTwinArena :map-editing="mapOpen" :map-flat="mapOpen&&flatMap" @map-press="(x,y)=>mapBoard?.press(x,y)" @map-fallback="flatMap=true" :building-signals="buildingReleaseSignals(agentFeed,current.id,current.state_version,Boolean(replay)||socketState!=='live')" :key="current.id" ref="arena" :patrol-evidence="patrolEvidence" :route-preview="routePreview" :robot-route-preview="spatialPreview && ['robot', 'vehicle'].includes(spatialPreview.kind) ? spatialPreview.route_points : []" :operation-preview="spatialPreview" :operation-busy="spatialPreviewBusy || Boolean(spatialPreview && busy)" @selection="ids => trainingLab?.selectIds(ids)" @context-selection="updateAssistantContext" @ask-assistant="analyzeSelection" :status="replay ? 'paused' : current.status" :elapsed-seconds="displayed.elapsed_seconds" :robot="displayed.robot" :simulation="displayed.simulation" :events="displayed.events" :interactive="!mapOpen && !replay && current.status === 'running' && !busy" :effects-enabled="effectsEnabled" :camera-enabled="cameraEnabled && !replay && !mapOpen" :high-contrast="highContrast" @inject="inject" @robot-command="robot" @preview-action="previewSpatialAction" @confirm-action="confirmSpatialAction" @cancel-action="clearSpatialPreview" @reopen-road="reopenRoad" @dispatch-vehicle="openVehicleDispatch" @inspect-device="inspectDevice" @inspect-indoor="inspectIndoor" @indoor-focus="value=>{indoorFocus=value;selectedIndoorZone=value.zoneId}" @indoor-zone="inspectIndoorZone" />
        <aside class="director-metrics" aria-label="现场关键态势">
          <div><span>火势指数</span><strong>{{ displayed.simulation.fire.intensity }}</strong></div>
          <div><span>烟气暴露</span><strong>{{ displayed.simulation.summary.smoke_exposed ?? 0 }}<small>人</small></strong></div>
          <template v-if="surveyInProgress && displayed.simulation.patrol">
            <div><span>已巡检</span><strong>{{ Math.round(displayed.simulation.patrol.covered_m2) }}<small>㎡</small></strong></div>
            <button class="locate-unresolved" type="button" @click="openDock('patrol')"><AppIcon name="route"/><span>巡检进度</span></button>
          </template>
          <template v-else>
            <div><span>已疏散</span><strong>{{ displayed.simulation.summary.evacuated }}<small>/{{ displayed.simulation.summary.total }}</small></strong></div>
            <button class="locate-unresolved" type="button" :disabled="!unresolved.length && !uncountedArrivals.length"
              @click="uncountedArrivals.length ? openRollcall() : arena?.focusResident(unresolved.find(p => p.status === 'missing')?.id ?? unresolved[0]!.id)">
              <AppIcon :name="uncountedArrivals.length ? 'rollcall' : unresolved.length ? 'target' : 'check'" />
              <span v-if="uncountedArrivals.length">集合清点<strong>{{ uncountedArrivals.length }} 人待核</strong></span>
              <span v-else-if="unresolved.length">定位未撤离<strong>{{ unresolved.length }} 人</strong></span>
              <span v-else>{{ displayed.simulation.summary.total ? '已完成清点' : '本场无居民' }}</span>
            </button>
          </template>
        </aside>
        <DirectorDock :patrol="Boolean(displayed.simulation.patrol)" :active="assistantOpen ? 'assistant' : drawer" :task-count="activeTaskCount" :verification-count="verificationTasks.length" :urgent-count="urgentTaskCount" :event-count="displayed.events.length" :score="(current.score ?? current.score_preview).total_score" :score-final="Boolean(current.score)" @open="openDock" />
        <div class="director-intelligence" role="status"><strong>{{ replay ? '历史过程只读；拖动底部时间轴查看当时的道路、人员和任务' : current.status === 'ended' ? '本场已结束。查看评分证据，或从底部回放关键过程。' : latestCue }}</strong><small v-if="cueStatus && !replay">{{ cueStatus }}</small></div>
        <KeepAlive :key="current.id" :max="7">
        <UiDrawer v-if="drawer !== 'none'" :key="drawer" :section="drawer" v-slot="{ section: drawer }" class="director-drawer" :initial-focus="drawer==='vehicles'?'#vehicle-dispatch-heading':undefined" :title="drawerTitle" :subtitle="replay ? '历史时刻 ' + displayClock : undefined" @close="closeFloatingPanels">
          <UiToast v-if="error" :message="error" tone="danger" @dismiss="error=''"/>
          <UiToast v-else-if="commandNotice&&!replay" :message="commandNotice" tone="success"
            :action-label="(drawer==='training' && lastAction?.kind==='overview') || (drawer==='missions' && lastAction?.kind==='task') ? '' : feedbackLabel" @action="followReceipt" @dismiss="commandNotice=''"/>
          <button v-if="drawer!=='training' && current.journey && !replay" type="button" class="director-workspace-back" @click="openTraining"><AppIcon name="back" :size="18" />返回当前任务</button>
          <div v-if="drawer==='training'" class="director-training-body">
            <button v-if="focusedHouseholdId" type="button" class="task-list-back" @click="returnFromHousehold">{{householdBack?.kind==='indoor'?'返回楼内现场，继续核对户门':'返回目标计划，查看后续执行'}}</button>
            <TrainingJourneyPanel v-if="current.journey && !replay" :journey="current.journey" :drill="current" :busy="busy" @action="trainingAction" @ask="askTraining" />
            <CommunityOperations :focus-household-id="focusedHouseholdId" v-if="displayed.simulation.community" :key="current.id" :community="displayed.simulation.community" :staff="displayed.simulation.environment.response_staff" :running="!replay && current.status==='running'" :busy="busy" :can-report="!replay" can-locate can-visit @notice="submitCommunityNotice" @locate="locateCommunityResident" @task="inspectTask"/>
          </div>
          <PatrolEvidence v-else-if="drawer==='patrol' && displayed.simulation.patrol" :simulation="displayed.simulation" :drill-id="current.id" :at="displayed.elapsed_seconds" :api-base-url="apiBaseUrl" :access-token="accessToken" :historical="Boolean(replay)" :max-at="current.elapsed_seconds" :final-patrol="current.simulation.patrol"
            :can-resume="!busy&&current.status==='running'&&displayed.elapsed_seconds<displayed.simulation.patrol.deadline_s"
            @resume="requestDrill('/robot','POST',{command:'resume_patrol'},'已恢复自主巡检，后续采样沿新路线执行。')"
            @view="(mode,id)=>arena?.patrolView(mode,id)" @evidence="value=>patrolEvidence=value"
            @seek="value=>{replayPlaying=false;seekReplay(value)}" @focus="(x,y)=>arena?.focusPoint(x,y)"/>
          <AssemblyRollcall v-else-if="drawer==='rollcall'" :people="displayed.simulation.residents"
            :helpers="displayed.simulation.helpers" :busy="busy" :running="!replay&&current.status==='running'"
            :ended="Boolean(replay)||current.status==='ended'" :has-map="mapEnabled" :has-indoor="Boolean(displayed.simulation.environment.indoor)"
            @confirm="confirmRollcall" @action="trainingAction" @focus="id=>{closeFloatingPanels();arena?.focusResident(id)}"/>
          <div v-else-if="drawer==='indoor' && displayed.simulation?.environment.indoor" class="drawer-list">
            <IndoorFirePanel :historical="Boolean(replay)" @household="id=>openHousehold(id,'indoor')" :selected-zone-id="selectedIndoorZone" @zone="inspectIndoorZone" @door-focus="inspectIndoor" @passage="id=>{closeFloatingPanels();arena?.focusPassage(id)}" :tasks="displayed.tasks" @task="inspectTask" :selected-door-id="selectedIndoorDoor" :state="displayed.simulation.environment.indoor" :residents="displayed.simulation.residents" :active-floor="indoorFocus?.buildingId===displayed.simulation.environment.indoor.building_id?indoorFocus.floor:undefined" :readonly="Boolean(replay)||current.status!=='running'" :busy="busy" @door="value=>requestDrill('/indoor/doors','POST',value,'房门状态已更新，烟气与通行同步改变')" @focus="floor=>{selectedIndoorDoor=undefined;selectedIndoorZone=undefined;arena?.focusIndoorFloor(floor)}" @resident="id=>{closeFloatingPanels();arena?.focusResident(id)}" @select="ids=>{closeFloatingPanels();arena?.selectResidents(ids)}"/>
          </div>
          <div v-else-if="drawer === 'vehicles'" class="drawer-list">
            <VehicleDispatchPanel :vehicles="displayed.simulation.vehicles ?? []" :nodes="displayed.simulation.road_network?.nodes ?? []" :candidates="displayed.simulation.transfer_candidates ?? []" :selected-id="selectedVehicleId" :drill-status="current.status" :running="!replay && current.status === 'running'" :busy="busy || spatialPreviewBusy" @preview="previewSpatialAction" @command="(id, command) => requestDrill('/vehicles', 'POST', { vehicle_id: id, command }, '车辆任务已更新，现场位置与执行记录已同步')" @focus="showVehicle" />
            <button class="task-list-back" type="button" @click="toggleDrawer('missions')">查看全部处置任务与指令</button>
          </div>
          <div v-else-if="drawer === 'missions'" class="drawer-list">
            <p role="status">待处置任务 {{activeTaskCount}} 项 · 运行中指令 {{activeCommands.length}} 条 · 待清点 {{uncountedArrivals.length}} 人</p><button v-if="uncountedArrivals.length" type="button" @click="openRollcall">开始集合清点</button>
            <section v-if="verificationTasks.length && !replay && current.status==='running'" class="verification-priority" aria-label="优先核验任务"><h3>先完成核验</h3><p>{{verificationTasks.length}} 项已满足提交条件，证据提交后才计处置完成。</p></section>
<button v-if="focusedTaskId" class="task-list-back" type="button" @click="focusedTaskId=undefined">返回全部处置任务</button>
            <TaskWorkflow v-for="task in visibleTasks" :key="task.id" :id="'focused-task-'+task.id" tabindex="-1" :task="task" :api-base-url="apiBaseUrl" :access-token="accessToken" :drill-id="current.id" :elapsed-seconds="displayed.elapsed_seconds" :guidance-open="focusedTaskId===task.id" :draft="taskDrafts[task.id]" @draft="text=>rememberTaskDraft(task.id,text)"
              @resolve="trainingAction" :indoor="Boolean(displayed.simulation.environment.indoor)" :can-broadcast="atBroadcastTarget(task)" @broadcast="robot('broadcast')" :running="!replay && current.status === 'running'" :readonly="Boolean(replay)" :busy="busy" :assignees="taskAssignees(task)" director @assign="participantId => assignTask(task.id, participantId)" @action="(action, evidence) => taskAction(task.id, action, evidence)" @locate="locateTask(task)" @dispatch="dispatchTask(task)" />
            <button v-if="focusedTaskId && visibleTasks[0]?.status==='completed' && current.journey?.actions[0] && !replay && current.status==='running'" type="button"
              class="task-list-back next-task" @click="trainingAction(current.journey.actions[0])">下一步 · {{current.journey.actions[0].label}} <AppIcon name="arrowRight" :size="17"/></button>
            <button v-if="displayed.simulation?.environment.indoor" type="button" @click="inspectIndoor()">查看楼内人员、烟气与房门</button>
            <ResponseStaffPanel :staff="responseStaff" :participants="current.participants" :busy="busy" :ended="current.status==='ended' || Boolean(replay)" @bind="bindStaff" />
            <button class="task-list-back" type="button" @click="openVehicleDispatch(selectedVehicleId || displayed.simulation.vehicles?.[0]?.id || '')">打开车辆调度与到场处置</button>
            <ExecutionFeedback v-if="!replay" :commands="current.commands ?? []" :score="current.score_preview" :paused="current.status === 'paused'" :ended="current.status==='ended'" :has-map="mapEnabled" @action="trainingAction"
              @focus="id => { closeFloatingPanels(); arena?.focusResident(id) }" @evidence="at => assistantNavigate({kind:'replay',at_seconds:at,label:'回看决定'})" @ask="askAboutCommand" />
            <article v-if="displayed.robot" class="robot-mission"><h3>巡检广播机器人</h3><p>{{ displayed.robot.reason }}</p><p>{{ displayed.robot.route.join(' → ') }}</p>
              <ol class="robot-task-queue"><li v-for="item in displayed.robot.task_queue" :key="item.id"><strong>{{ item.label }}</strong><span>{{ { executing: '移动中', queued: '排队等待', blocked: '无法到达', completed: '已到达', cancelled: '已取消' }[item.status] ?? item.status }}</span><progress :value="item.progress" max="1" :aria-label="item.label + '进度'"></progress><small>{{ item.route_edge_ids.length }} 个道路段 · {{ Math.round(item.progress * 100) }}%</small><button v-if="!replay && ['executing','queued','blocked'].includes(item.status)" type="button" :disabled="busy || current.status !== 'running'" @click="cancelRobotTask(item.id)">取消任务</button></li></ol>
              <div v-if="!replay"><button type="button" :disabled="busy || current.status !== 'running'" @click="robot('replan')">重算风险路径</button><button type="button" :disabled="busy || current.status !== 'running' || !canBroadcast" @click="robot('broadcast')">{{ canBroadcast ? '在此执行广播' : '等待机器人到达' }}</button></div>
            </article>
            <p v-if="!displayed.tasks.length">此时尚无已触发任务。</p>
          </div>
          <ol v-else-if="drawer === 'events'" class="director-event-list"><li v-for="event in journal" :key="event.id"><button type="button" :aria-label="'回放 ' + formatClock(event.elapsed_seconds) + event.message" @click="seekReplay(event.elapsed_seconds)"><time :datetime="`PT${event.elapsed_seconds}S`">{{ formatClock(event.elapsed_seconds) }}</time></button><div><strong>{{ event.message }}</strong><span>{{ event.source }} #{{ event.sequence }} · {{ event.actor }}</span><small v-if="event.payload?.blocked_edge_id">道路：{{ event.payload.blocked_edge_name }}</small><small v-if="event.payload?.impact">预计 30 秒后：拥堵 {{ event.payload.impact.congested_before }}→{{ event.payload.impact.congested_after }}，暴露 {{ event.payload.impact.smoke_exposed_before }}→{{ event.payload.impact.smoke_exposed_after }}</small></div></li></ol>
          <div v-else-if="drawer === 'branches'" class="branch-launcher"><button v-if="current.branch" @click="compareEditable">查看本分支与原训练的实际差异</button><p>从同一历史时刻比较三种既定疏散策略。此功能是规则预测，不是独立可编辑世界。</p><label>方案 A<select v-model="branchForm.baseline_strategy"><option value="south_standard">南门常规疏散</option><option value="north_priority">北门重点优先</option><option value="dual_exit">双出口分流</option></select></label><label>方案 B<select v-model="branchForm.alternative_strategy"><option value="north_priority">北门重点优先</option><option value="dual_exit">双出口分流</option><option value="south_standard">南门常规疏散</option></select></label><button type="button" :disabled="busy || branchForm.baseline_strategy === branchForm.alternative_strategy" @click="compareBranches">查看两种结果</button></div>
          <div v-else-if="drawer === 'report'" class="score-drawer"><ProfessionalReview v-if="current.status==='ended'" :key="current.id" :drill-id="current.id" :api-base-url="apiBaseUrl" :access-token="accessToken" @seek="seekReplay"/><strong>{{ (current.score ?? current.score_preview).total_score }}</strong><span>/ 100 · {{ current.score ? '最终得分' : '当前过程评分' }}</span><p>{{ (current.engine_version ?? 1) >= 2 ? '按疏散结果、人员风险、核验任务与响应时效计分；不按点击次数加分。' : '历史版本评分，保留当时的统计口径。新开一轮使用场景驱动模型。' }}</p><ScoreBasis :score="current.score ?? current.score_preview"/><ol><li v-for="item in (current.score ?? current.score_preview).details" :key="item.name"><div><span>{{ item.name }}</span><b>{{item.max_score===0?'不适用':item.score+'/'+(item.max_score??'—')}}</b></div><progress v-if="item.max_score" :value="item.score" :max="item.max_score" :aria-label="item.name + '得分'"></progress><small>{{ item.evidence }}</small><button v-if="item.at_seconds !== undefined" type="button" @click="seekReplay(item.at_seconds)">回到相关事件</button></li></ol><button type="button" @click="seekReplay(0)">从头回放本场</button><ReportExport label="导出证据报告" :disabled="!current.score" :exporting="exportingReport" @export="downloadReport"/></div>
          <nav v-else-if="drawer === 'more'" class="director-more-menu" aria-label="更多现场工具">
            <button type="button" @click="openTraining"><AppIcon name="tasks" /><span><strong>当前训练任务</strong><small>简报、待办与结束条件</small></span><AppIcon name="arrowRight" /></button>
            <button type="button" @click="toggleCoach"><AppIcon name="route" /><span><strong>空间训练工具</strong><small>选择人员、预览路线与历史重做</small></span><AppIcon name="arrowRight" /></button>
            <button type="button" @click="toggleDrawer('branches')"><AppIcon name="split" /><span><strong>双世界决策对比</strong><small>从同一时刻比较另一种选择</small></span><AppIcon name="arrowRight" /></button>
            <button type="button" @click="toggleInvite"><AppIcon name="phone" /><span><strong>手机参演</strong><small>邀请居民与处置角色实时回执</small></span><AppIcon name="arrowRight" /></button>
            <button type="button" @click="toggleControls"><AppIcon name="settings" /><span><strong>场次与显示</strong><small>自动导演、声音、灯光与镜头</small></span><AppIcon name="arrowRight" /></button>
            <button type="button" @click="toggleGuide"><AppIcon name="help" /><span><strong>操作指引</strong><small>用四步完成一次可复盘处置</small></span><AppIcon name="arrowRight" /></button>
          </nav>
          <div v-else-if="drawer === 'participant' && participantInvite" class="participant-invite participant-invite--embedded">
            <p>让参演人员在同一局域网打开链接，登记后即可接收责任任务并实时回执。</p>
            <strong class="participant-invite__code">{{ participantInvite.code.match(/.{1,8}/g)?.join(' ') }}</strong>
            <p v-if="participantInvite.expires_at">有效期至 {{ new Date(participantInvite.expires_at).toLocaleString('zh-CN') }}；旧版六位加入码已停用。</p>
            <label>电脑访问地址<input v-model="participantOrigin" /></label>
            <input :value="participantLink" readonly aria-label="完整参演链接" />
            <div class="participant-invite__actions"><button type="button" @click="copyParticipantLink">复制参演链接</button><button type="button" @click="emit('participant')">本机预览</button></div>
            <div class="participant-invite__actions"><button type="button" :disabled="busy" @click="rotateParticipantInvite()">更换邀请并撤销旧链接</button><button type="button" :disabled="busy" @click="rotateParticipantInvite(true)">停止邀请</button></div>
            <section class="participant-presence-panel" aria-live="polite">
              <header><div><strong>现场协作</strong><span>设备心跳超过 25 秒自动离线</span></div><b>{{ onlineParticipantCount }} 人在线</b></header>
              <ul class="participant-presence">
                <li v-for="participant in current.participants" :key="participant.role" :data-connected="participant.connected">
                  <div class="participant-presence__role"><i aria-hidden="true"></i><div><strong>{{ participant.role }}</strong><small>{{ participant.status ?? '等待设备上线' }}<template v-if="participant.action_count"> · {{ participant.action_count }} 次有效反馈</template></small></div><b>{{ participant.online_count ?? 0 }}/{{ participant.registered_count ?? 0 }}</b></div>
                  <ul v-if="participant.members?.length" class="participant-presence__members">
                    <li v-for="member in participant.members" :key="member.id"><i :data-online="member.online" aria-hidden="true"></i><span>{{ member.name }}</span><time :datetime="member.last_seen_at">{{ member.online ? '在线' : formatPresenceTime(member.last_seen_at) }}</time></li>
                  </ul>
                </li>
              </ul>
            </section>
          </div>
          <div v-else-if="drawer === 'participant'" class="participant-invite participant-invite--embedded"><p>当前没有可分享的邀请。生成后可复制链接给参演人员。</p><button :disabled="busy || current.status === 'ended'" @click="loadParticipantInvite">生成参演邀请</button></div>
          <div v-else-if="drawer === 'settings'" class="scene-control-popover scene-control-popover--embedded">
          <label>下一轮训练模式<select v-model="form.training_mode"><option value="teaching">教学训练 · 延长处置时限</option><option value="assessment">正式考核 · 场景原定时限</option></select></label><p>仅影响新建场次。教学训练燃气至少300秒、房门420秒、广播360秒、护送600秒；审阅方案期间时钟暂停。</p>
          <UiSelect v-model="selectedSceneId" label="当前场景" :options="sceneOptions" hint="切换场景后载入对应的历史场次" />
          <UiSelect :model-value="current.id" label="历史场次" :options="drillOptions" @change="changeDrill" @update:model-value="() => undefined" />
          <label><span><strong>演练倍速</strong><small>按当前倍速结算后生效，暂停时不会推进时钟</small></span>
            <select aria-label="演练倍速" :value="current.time_scale" :disabled="busy||!!replay||current.status==='ended'" @change="requestDrill('/state','PATCH',{action:'scale',time_scale:Number(($event.target as HTMLSelectElement).value)})">
              <option v-for="rate in [.5,1,1.5,2,3,4]" :key="rate" :value="rate">{{rate}}×</option>
            </select>
          </label>
          <label><span><strong>自动事件导演</strong><small>会写入扰动事件；后台运行，关闭页面仍继续</small></span><input type="checkbox" :checked="current.director_enabled" :disabled="busy || current.status === 'ended'" @change="configureDirector" /></label>
          <label><span><strong>高对比态势</strong><small>提升道路与人员辨识度</small></span><input v-model="highContrast" type="checkbox" /></label>
          <label><span><strong>声音提示</strong></span><input :checked="soundEnabled" type="checkbox" @change="toggleSound" /></label>
          <label><span><strong>火场动态灯光</strong></span><input v-model="effectsEnabled" type="checkbox" /></label>
          <label><span><strong>事件镜头跟随</strong></span><input v-model="cameraEnabled" type="checkbox" /></label>
          <button type="button" @click="toggleGuide">查看操作指引</button>
          </div>
        </UiDrawer>
        </KeepAlive>
        <aside v-if="guideOpen" class="experience-guide" aria-label="三维导演台使用指引"><button type="button" aria-label="关闭使用指引" @click="closeGuide"><AppIcon name="close" /></button><h2>让一次处置真正改变现场</h2><ol><li><AppIcon name="play" /><div><strong>开始并观察巡检</strong><span>机器人接近起火点，连续采样确认后触发任务。</span></div></li><li><AppIcon name="target" /><div><strong>点击对象，执行处置</strong><span>封锁或开放道路，派机器人，选择居民分流；蓝色护送员会前往会合。</span></div></li><li><AppIcon name="phone" /><div><strong>手机完成责任任务</strong><span>接收、回执到位、填写证据；核验通过才改变现场。</span></div></li><li><AppIcon name="award" /><div><strong>用时间轴检查过程</strong><span>拖动底部时间轴回到任何时刻，或从评分定位事件。</span></div></li></ol><button class="experience-guide__start" type="button" @click="closeGuide">进入现场</button></aside>
        <div class="exercise-timeline" :class="{'exercise-timeline--progress':current.journey&&!replay}">
          <DirectorProgress v-if="current.journey&&!replay" :journey="current.journey" :status="current.status" :overview-open="drawer==='training'" :patrol="current.simulation.patrol" :arrived="current.simulation.summary.evacuated" :counted="current.simulation.summary.evacuated-uncountedArrivals.length" :population="current.simulation.summary.total" :pending-tasks="activeTaskCount" :busy="busy" @overview="openTraining" @action="trainingAction" @replay="openReplay"/>
          <template v-else>
          <div class="atlas-timeline-events"><button v-for="event in timelineEvents" :key="event.id" :title="event.message" @click="seekReplay(event.elapsed_seconds)"><i></i><time>{{formatClock(event.elapsed_seconds)}}</time><span>{{event.message}}</span></button></div>
          <button type="button" :disabled="!current.elapsed_seconds || replayLoading" :aria-label="replayPlaying ? '暂停回放' : '播放回放'" @click="replayPlaying ? replayPlaying = false : (seekReplay(replay ? replayAt : 0), replayPlaying = true)"><AppIcon :name="replayPlaying ? 'pause' : 'play'" /></button>
          <label>历史时间轴<input type="range" min="0" :max="current.elapsed_seconds" :value="replay ? replayAt : current.elapsed_seconds" aria-label="回放时刻（秒）" @input="seekReplay(Number(($event.target as HTMLInputElement).value))" /></label>
          <output aria-live="off">{{ replayLoading ? '读取中' : displayClock }}</output>
          <button v-if="replay" type="button" @click="leaveReplay">{{ current.status === 'ended' ? '回到最终结果' : '返回实时现场' }}</button>
          <button v-else class="execution-link" type="button" :title="commandHint" @click="toggleDrawer('missions')"><AppIcon name="tasks" :size="16" /><span>{{ commandHint }}</span></button>
          </template>
        </div>
        <UiToast v-if="drawer==='none'&&error" :message="error" tone="danger" @dismiss="error = ''" />
        <UiToast v-else-if="drawer==='none'&&commandNotice && !replay" :message="commandNotice" tone="success" :action-label="feedbackLabel" @action="followReceipt" @dismiss="commandNotice = ''" />
        <UiConfirmDialog :open="endConfirmationOpen" title="结束本场并生成评分？" :description="endDescription"
          confirm-label="结束并评分" :cancel-label="current.status==='paused'?'返回现场':'继续演练'" :busy="busy" theme="immersive" danger
          @confirm="confirmEnd" @cancel="endConfirmationOpen = false">
          <TrainingOutcome :drill="current" closing/>
          <p v-if="error" class="end-error" role="alert">{{error}}</p>
          <template v-if="current.journey?.completion.blockers.length">
            <h3 class="end-issues">未完成事项</h3>
            <TrainingChecks :completion="current.journey.completion" :busy="busy" @action="resolveBeforeEnd"/>
          </template>
        </UiConfirmDialog>
      </section>
      <section v-if="showParallel && branchComparison" class="parallel-worlds" aria-label="左右双世界三维平行推演"><header><div><h2>同一现场，两种疏散策略</h2><p>向前预测 {{ branchComparison.projection_seconds }} 秒 · 规则仿真</p></div><button type="button" @click="showParallel = false">返回现场</button></header><div class="parallel-worlds__stage"><article v-for="side in (['baseline','alternative'] as const)" :key="side"><DigitalTwinArena :key="current.id + '-' + side" status="running" :elapsed-seconds="branchComparison.at_seconds" :robot="branchComparison.robots[side]" :simulation="branchComparison.worlds[side]" compact :high-contrast="highContrast" :world-label="branchComparison[side].name" /><footer><span>疏散 {{ branchComparison[side].evacuation_seconds === null ? '无法完成' : branchComparison[side].evacuation_seconds + ' 秒' }}</span><span>暴露 {{ branchComparison[side].smoke_exposed }} 人</span><span>不可达 {{ branchComparison[side].unreachable }}</span><strong>{{ branchComparison[side].projected_score }} 分</strong></footer></article></div><div class="parallel-verdict"><strong>{{ branchComparison.recommendation }}</strong><small>{{ branchComparison.disclaimer }}</small></div></section>
      <section v-if="activePanel === 'branch-evidence' && branchEvidence" class="parallel-worlds spatial-comparison" aria-label="历史分支实际结果对比">
        <header><div><h2>同一批居民 · {{ branchEvidence.at_seconds }} 秒</h2><p>{{ branchEvidence.notice }}</p></div><button @click="closeFloatingPanels">返回训练</button></header>
        <div class="parallel-worlds__stage"><article v-for="side in (['baseline','alternative'] as const)" :key="side"><DigitalTwinArena :key="current.id+'actual'+side" status="paused" :elapsed-seconds="branchEvidence.at_seconds" :robot="null" :simulation="branchEvidence.worlds[side]" compact :high-contrast="highContrast" :world-label="side==='baseline'?'原训练':'我的新选择'" /><footer>到集合点 {{branchEvidence.worlds[side].summary.evacuated}} 人 · 烟气暴露 {{branchEvidence.worlds[side].summary.smoke_exposed}} 人</footer></article></div>
        <div class="branch-person-results"><table><caption>逐人比较（新选择减去原训练）</caption><thead><tr><th>居民</th><th>原训练</th><th>新选择</th><th>暴露差值</th><th>排队差值 / 秒</th></tr></thead><tbody><tr v-for="p in branchEvidence.residents" :key="p.id"><td>{{p.label}}</td><td>{{p.original_status}}</td><td>{{p.branch_status}}</td><td>{{p.exposure_delta}}</td><td>{{p.queue_delta}}</td></tr></tbody></table></div>
      </section>
    </template>
  </main>
</template>

<style scoped>
.end-issues{margin:16px 0 8px;font-size:16px}
.ui-dialog .end-error{color:#ffb49f}
.next-task{display:flex;align-items:center;gap:8px;background:#235549!important}
.task-list-back { align-self:start; min-height:44px; padding:10px 14px; color:inherit; background:transparent; border:1px solid #658879; border-radius:6px; font:inherit; cursor:pointer; }
.spatial-comparison{overflow:auto}.branch-person-results{max-height:240px;overflow:auto;background:#102e29;padding:16px}.branch-person-results table{width:100%;font-size:13px;border-collapse:collapse}.branch-person-results th,.branch-person-results td{padding:10px;text-align:left;border-bottom:1px solid #426157}.branch-person-results caption{text-align:left;padding:10px;font-weight:600}
</style>
