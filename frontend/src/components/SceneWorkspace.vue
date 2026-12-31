<script setup lang="ts">
import { defaultScene } from '../domain/demoRecords'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { gsap } from 'gsap'
import type { ConfigurationIssue, ConfigurationValidation } from '../domain/validation'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import type { Community, MapObjectSummary, Scene, SceneTemplate } from '../domain/models'
import AppIcon from './AppIcon.vue'
import PopulationProfileEditor from './PopulationProfileEditor.vue'
import {populationIssue,type PopulationProfile} from '../domain/population'
import type {CommunityTraining} from '../domain/community'
import DecisionEditor from './DecisionEditor.vue'
import ScenePublishPanel from './ScenePublishPanel.vue'
import SceneLivePreview from './SceneLivePreview.vue'
import TrainingComparison from './TrainingComparison.vue'
import UiConfirmDialog from './ui/UiConfirmDialog.vue'
import ScenarioCasePicker from './ScenarioCasePicker.vue'
import ScenePlate from './ScenePlate.vue'
import { scenarioArt } from '../domain/scenarioArt'
import PatrolGuide from './PatrolGuide.vue'
import MapPreparation from './MapPreparation.vue'
import MapEditor from './MapEditor.vue'
import WorkshopSlots from './WorkshopSlots.vue'
import PatrolMap from './PatrolMap.vue'
import { surveyMapView,hazardLabels,type PointM,type SurveyProjection,type SurveySite } from '../domain/patrol'
import '../scene-preview.css'
import '../atlas-scene.css'
import { createApiClient } from '../api/client'

interface Preview {
  configuration_validation?: ConfigurationValidation
  fire_level: string; smoke_level: string; risk_level: string; affected_targets: string[]; route_advice: string; explanation: string
  simulation: Record<string, unknown> & { road_network?:import('../domain/drill').Simulation['road_network']; vehicles?:import('../domain/drill').Vehicle[]; patrol?:SurveyProjection;community?:CommunityTraining;summary: { total: number; congested?: number; smoke_exposed?: number }; environment: { indoor?:import('../domain/indoor').IndoorState; east_hydrant: string; south_lane: string; visibility?: number }; world: { parameters: Record<string, unknown>; spatial_network: { stair_width: number } } }
}
type WorkflowStep = 'parameters' | 'preview' | 'decisions' | 'publish'

const props = defineProps<{ apiBaseUrl: string; accessToken: string; community: Community }>()
const emit = defineEmits<{ back: []; openDrill: [sceneId: string, drillId: string] }>()
const api = createApiClient(props.apiBaseUrl, () => props.accessToken)
const route = useRoute(), router = useRouter()
const templates = ref<SceneTemplate[]>([])
const scenes = ref<Scene[]>([])
const chargingSheds = ref<MapObjectSummary[]>([])
const hasHousing = ref(false)
const sceneFireSources = ref<MapObjectSummary[]>([])
const loadingFireSources = ref(false)
const isLoading = ref(true)
const isSaving = ref(false)
const isPreviewing = ref(false)
const previewError = ref('')
const error = ref('')
const notice = ref('')
const selectedTemplateId = ref('')
const selectedSceneId = ref('')
const activeStep = ref<WorkflowStep>('parameters')
const name = ref('')
const parametersDirty = ref(false)
type ExtraPoint={ground_point:{x:number;y:number};hazard_type:string;latent_s:number;detection_deadline_s:number}
const hazardDefaults=()=>({hazard_type:'electrical',hazard_object_id:null as string|null,hazard_floor:1,hazard_room:'east',
  latent_s:0,response_window_s:60,additional_hazards:[] as ExtraPoint[]})
const patrolDefaults = () => ({vehicle_count:1,speed_mps:2,strategy:'coverage',obstacle_profile:'structures',signal_gaps_s:[] as [number,number][],radius_m:12,fov_deg:360,sample_period_s:2,required_hits:3,start_node_id:null as string|null,waypoint_node_ids:[] as string[]})
const parameterForm = ref({ fire_source_type: 'charging_shed', fire_source_object_id: '', fire_floor: 1, fire_room: 'east', room_door_state: 'open', start_time: '20:15', wind_direction: '微风', resident_count: 60, hydrant_status: 'faulty', south_lane_status: 'restricted', stair_width: 1.2, community_profile:'legacy', duty_staff_count:4, simulation_seed:2026, building_release_mode:'shared_corridor', population_profile:null as PopulationProfile|null,
  ...hazardDefaults(),ground_point:null as {x:number;y:number}|null,detection_deadline_s:120,patrol:patrolDefaults(),initial_blocked_edge_ids:[] as string[],allow_missed_detection:false })
const parameterBaseline = ref({ ...parameterForm.value })
const previewMinute = ref(0)
const preparationStep = ref(1)
const validation = ref<ConfigurationValidation | null>(null)
const locationNotice = ref('')
const fieldSteps:Record<string,number>={'population-profile':1,'community-profile':1,'duty-staff-count':1,'simulation-seed':1,'fire-source':2,'fire-floor':2,'fire-room':2,'room-door-state':2,'start-time':2,'wind-direction':2,'resident-count':1,'stair-width':1,'hydrant-status':1,'south-lane-status':1}
async function focusParameter(field:string){
  if(field==='scenario-tasks'){openPreparationStep(3);await nextTick();document.getElementById('scenario-tasks')?.focus();return}
  if(field==='scenario-template'){locationNotice.value=activeScene.value?.capabilities?.notice??'请检查案例支持情况。';preparationStep.value=4;return}
  if(!(field in fieldSteps))return
  preparationStep.value=fieldSteps[field];activeStep.value='parameters'
  await nextTick()
  const input=document.getElementById(field)
  input?.scrollIntoView({block:'center'});input?.focus({preventScroll:true})
  locationNotice.value='已定位待修改项。修改后保存并检查。'
}
function locateIssue(issue:ConfigurationIssue){guardUnsaved(()=>void focusParameter(issue.query.field))}
const validating = ref(false)
let validationRequest=0
async function validateCurrent() {
  if (!activeScene.value || parametersDirty.value || validating.value) return
  validation.value=null
  recheckingPublished.value=activeScene.value.status==='published'
  const id=activeScene.value.id, request=++validationRequest
  validating.value = true; error.value = ''
  try {
    const checked=await api.post<ConfigurationValidation>('/scenes/' + id + '/validate')
    if(request===validationRequest && activeScene.value?.id===id && checked.version_number===activeVersion.value?.version_number)validation.value=checked
  }
  catch(cause) { if(request===validationRequest)error.value = cause instanceof Error ? cause.message : '校验失败，请重试。' }
  finally { if(request===validationRequest)validating.value = false }
}
function openPreparationStep(index: number) {
  if (isSaving.value) return
  if (index > 1 && parametersDirty.value && personnelIssue.value) {
    if (preparationStep.value !== 1) openPreparationStep(1)
    return
  }
  // Tasks and validation both operate on the saved scene version.
  if ((index === 3 || index === 4) && parametersDirty.value) {
    if (saveBlocked.value) {
      if (isPatrol.value && !selectedPatrolPoint.value) openPreparationStep(2)
      return
    }
    void saveParameters(index)
    return
  }
  if (index === 4 && isPatrol.value && previewIsDraft.value) {
    openPreparationStep(2)
    return
  }
  preparationStep.value = index
  activeStep.value = index === 4 ? 'publish' : index === 3 ? 'decisions' : 'parameters'
  if (index === 4 && activeScene.value?.status !== 'published') void validateCurrent()
  if (window.matchMedia('(max-width:800px)').matches) void revealPreparationArea('inspector')
}
const inspectorPanel=ref<HTMLElement|null>(null), previewPanel=ref<HTMLElement|null>(null)
const stepsPanel = ref<HTMLElement | null>(null)
const reduceMotion = () => document.documentElement.dataset.reduceMotion === 'true' ||
  window.matchMedia('(prefers-reduced-motion: reduce)').matches
let stepMotion: gsap.core.Timeline | undefined
watch(preparationStep, async (step, previous) => {
  if (step !== 2) extraIndex.value = -1
  const nav = stepsPanel.value
  // Measure before Vue moves the highlight, even mid-transition on a second click.
  const origin = nav?.querySelector('.atlas-preparation__marker')?.getBoundingClientRect()
  stepMotion?.revert()
  stepMotion = undefined
  if (inspectorPanel.value) inspectorPanel.value.scrollTop = 0
  if (!nav || !origin || reduceMotion()) return
  await nextTick()
  const marker = nav.querySelector<HTMLElement>('.atlas-preparation__marker')
  if (preparationStep.value !== step || !marker?.isConnected || !inspectorPanel.value) return
  const target = marker.getBoundingClientRect()
  stepMotion = gsap.timeline({ onComplete: () => { stepMotion = undefined } })
    .fromTo(marker, { x: origin.left - target.left, y: origin.top - target.top },
      { x: 0, y: 0, duration: .36, ease: 'power3.out', clearProps: 'transform' }, 0)
    .fromTo(inspectorPanel.value, { y: step > previous ? 10 : -10, opacity: .35 },
      { y: 0, opacity: 1, duration: .26, ease: 'power2.out', clearProps: 'transform,opacity' }, 0)
})
onBeforeUnmount(() => stepMotion?.revert())
async function revealPreparationArea(area:'inspector'|'preview'){
  await nextTick()
  const target=area==='inspector'?inspectorPanel.value:previewPanel.value
  target?.focus({preventScroll:true});target?.scrollIntoView({block:'start',behavior:reduceMotion()?'instant':'smooth'})
}
function openMapEditor() { guardUnsaved(() => { void router.push({name:'map', params:{communityId: props.community.id}}) }) }
const preview = ref<Preview | null>(null)
const discardConfirmationOpen = ref(false)
const comparisonSceneId = ref('')
let previewRequest = 0
let previewTimer: number | null = null
let previewController: AbortController | null = null
let pendingDiscardAction: (() => void) | null = null
let resolveLeave: ((value: boolean) => void) | null = null

const activeScene = computed(() => scenes.value.find((scene) => scene.id === selectedSceneId.value) ?? null)
const activeCanRun = computed(() => Boolean(activeScene.value?.capabilities?.can_run))
const isKitchen = computed(() => activeScene.value?.capabilities?.code === 'kitchen_fire')
const isPatrol = computed(() => activeScene.value?.capabilities?.code === 'outdoor_patrol')
const canPlaceHazard = computed(() => isPatrol.value && activeCanRun.value && preparationStep.value === 2 && !isSaving.value)
const patrolMap = ref<SurveySite|null>(null)
const patrol3d = ref(false)
const extraIndex=ref(-1)
const partialPoint=ref<{x?:number;y?:number}>({})
const fullSetup=ref(false)
const onFullscreen=()=>{fullSetup.value=Boolean(previewPanel.value&&document.fullscreenElement===previewPanel.value)}
async function toggleSetupSize(){
  if(fullSetup.value){await document.exitFullscreen();return}
  try{await previewPanel.value?.requestFullscreen()}catch{locationNotice.value='此浏览器当前无法进入全屏，请使用浏览器全屏功能。'}
}
onMounted(()=>document.addEventListener('fullscreenchange',onFullscreen))
onBeforeUnmount(()=>document.removeEventListener('fullscreenchange',onFullscreen))
// Pick a real road segment for the lesson. The backend still runs the same
// visibility, routing and timing checks as a manually configured scenario.
const lesson=computed(()=>{
  const site=patrolMap.value
  if(!canPlaceHazard.value || !site || selectedPatrolPoint.value || isFacility.value)return
  if(parametersDirty.value && JSON.stringify(parameterForm.value.patrol)!==JSON.stringify(parameterBaseline.value.patrol))return
  const starts=[...site.nodes].sort((a,b)=>Number(b.name.includes('北侧路口'))-Number(a.name.includes('北侧路口')))
  for(const start of starts){
    for(const edge of site.edges){
      if(edge.status==='blocked'||edge.width_meters<1.7)continue
      const target=edge.start_node_id===start.id?edge.end_node_id:edge.end_node_id===start.id?edge.start_node_id:null
      const end=site.nodes.find(node=>node.id===target)
      if(!end)continue
      const dx=end.x-start.x,dy=end.y-start.y,d=Math.hypot(dx,dy)
      if(d<10)continue
      const x=Number((start.x+dx*6/d).toFixed(2)),y=Number((start.y+dy*6/d).toFixed(2))
      if(site.objects.some(o=>['building','charging_shed','micro_fire_station'].includes(o.type)&&Math.abs(x-o.x)<=o.width/2&&Math.abs(y-o.y)<=o.depth/2))continue
      return {start,end,point:[x,y] as PointM}
    }
  }
})
function tryLesson(){
  const example=lesson.value
  if(!example||!canPlaceHazard.value)return
  const p=parameterForm.value
  p.patrol={...patrolDefaults(),start_node_id:example.start.id,strategy:'itinerary',waypoint_node_ids:[example.end.id]}
  patrol3d.value=false
  pickPatrolPoint(example.point)
}
const trialSurvey=computed(()=>!previewError.value&&!isPreviewing.value?preview.value?.simulation.patrol:null)
function viewSample(){
  previewMinute.value=Math.min(parameterForm.value.detection_deadline_s,parameterForm.value.latent_s+parameterForm.value.patrol.sample_period_s*(parameterForm.value.patrol.required_hits+1))
  handlePreviewMinuteChange()
  if(window.matchMedia('(max-width:800px)').matches)void revealPreparationArea('preview')
}
function enterPublishedScene(){
  if(parametersDirty.value || activeScene.value?.status!=='published' || validation.value?.passed===false || !activeCanRun.value || isSaving.value || validating.value)return
  void router.push({name:'operations',params:{communityId:props.community.id},query:{scene:activeScene.value.id,new:'1'}})
}
const routeOptions = ref<HTMLDetailsElement>()
function updateStrategy() {
  const settings = parameterForm.value.patrol
  if (settings.strategy==='coverage') settings.waypoint_node_ids=[]
  if (settings.strategy==='itinerary' && routeOptions.value) routeOptions.value.open=true
}
function toggleWaypoint(id:string) {
  const settings = parameterForm.value.patrol
  const ids = settings.waypoint_node_ids
  if (ids.includes(id)) ids.splice(ids.indexOf(id),1)
  else {
    ids.push(id)
    if (settings.strategy==='coverage') settings.strategy='itinerary'
  }
  handleParameterChange()
}
function moveWaypoint(index:number, offset:number) {
  const ids=parameterForm.value.patrol.waypoint_node_ids
  ids.splice(index+offset,0,ids.splice(index,1)[0]!)
  handleParameterChange()
}
const personnelIssue = computed(() => {
  const p = parameterForm.value
  const limit = isKitchen.value && sceneFireSources.value.length ? sourceFloors.value * 8 : 1000
  if (!Number.isInteger(p.resident_count) || p.resident_count < 1 || p.resident_count > limit)
    return `参演居民数须为 1–${limit} 的整数。`
  if (!Number.isFinite(p.stair_width) || p.stair_width < .6 || p.stair_width > 3) return '楼梯净宽须为 0.6–3 米。'
  if (p.community_profile === 'night_shift') {
    if (!Number.isInteger(p.duty_staff_count) || p.duty_staff_count < 1 || p.duty_staff_count > 8) return '值守岗位须为 1–8 的整数。'
    if (!Number.isInteger(p.simulation_seed) || p.simulation_seed < 0 || p.simulation_seed > 2147483647) return '请设置有效的场景种子。'
  }
  return populationIssue(p.population_profile,p.resident_count)
})
const patrolInputIssue=computed(()=>{
  if(!isPatrol.value) return ''
  const p=parameterForm.value, car=p.patrol
  if(personnelIssue.value) return personnelIssue.value
  if (!patrolMap.value) return loadingFireSources.value?'正在读取底图…':'底图读取失败，请重新加载。'
  if(!patrolMap.value.edges.length || (car.vehicle_count<=4 && patrolMap.value.nodes.length<car.vehicle_count)) return '请在社区底图连接道路，并为每辆车保留一个起点。'
  if(isFacility.value ? !facility.value : !p.ground_point) return preparationStep.value===2?setupGuide.value:'请在第 3 步选择隐患位置。'
  if(!isFacility.value && p.ground_point && [p.ground_point.x,p.ground_point.y].some(v=>v<0||v>100)) return 'X、Y 坐标须在 0–100 米内。'
  if(!p.start_time) return '请填写演练开始时间。'
  if(car.strategy==='itinerary'&&!car.waypoint_node_ids.length) return '指定点顺序巡检至少需要勾选 1 个巡检点。'
  if(car.waypoint_node_ids.length>40 || p.initial_blocked_edge_ids.length>64) return '最多选择 40 个巡检点和 64 条封路。'
  const limits:[string,number,number,number,boolean?][]=[
    ['起火倒计时',p.detection_deadline_s,1,600],['潜伏时间',p.latent_s,0,p.detection_deadline_s-1],
    ['处置窗口',p.response_window_s,1,600],['巡检车数量',car.vehicle_count,1,4],
    ['巡检车速',car.speed_mps,.3,5,true],['探测半径',car.radius_m,1,35,true],
    ['探测视场',car.fov_deg,15,360,true],['采样间隔',car.sample_period_s,1,30],
    ['连续有效次数',car.required_hits,1,20]
  ]
  for(const [name,value,min,max,fraction] of limits){
    if(!Number.isFinite(value)||value<min||value>max||(!fraction&&!Number.isInteger(value)))
      return name+'须为 '+min+'–'+max+' 范围内的'+(fraction?'数值':'整数')+'。'
  }
  if(p.additional_hazards.some(h=>!Number.isInteger(h.latent_s)||!Number.isInteger(h.detection_deadline_s)||h.latent_s<0||h.detection_deadline_s>600||h.latent_s>=h.detection_deadline_s))
    return '请检查附加隐患，潜伏时间须短于起火倒计时（1–600 秒）。'
  if(car.signal_gaps_s.some(([a,b])=>!Number.isInteger(a)||!Number.isInteger(b)||a<0||b>600||a>=b))
    return '中断区间须在 0–600 秒内，恢复时间应晚于开始时间。'
  return ''
})
const failedTrial=computed(()=>isPatrol.value&&!isPreviewing.value&&!previewError.value&&!parameterForm.value.allow_missed_detection?
  preview.value?.configuration_validation?.issue_details?.find(item=>item.code==='insufficient_observations')?.message:'')
const saveBlocked=computed(()=>isSaving.value || !validPreviewParameters() ||
  (activeScene.value?.status==='published' && !parametersDirty.value) ||
  (isPatrol.value && (!parametersDirty.value || isPreviewing.value || !!failedTrial.value ||
    (!previewError.value.includes('缺少标准处置任务') && (!!previewError.value || !preview.value)))))
const patrolProgress=computed(()=>{
  const version='V'+(activeVersion.value?.version_number??1)
  if(isSaving.value) return ['正在保存','请等待服务器确认版本。']
  if(error.value) return [parametersDirty.value?'尚未保存':'操作失败',error.value+' 请修正后重试。']
  if(patrolInputIssue.value) return ['待配置',patrolInputIssue.value]
  if(isPreviewing.value) return ['正在试算','正在计算路线和连续采样，请等待结果。']
  if(previewError.value) return ['试算失败',previewError.value.includes('缺少标准处置任务')?'请保存参数或补齐标准处置任务。':previewError.value+' 修改后自动试算，也可点击重试。']
  if(failedTrial.value) return ['识别不足',failedTrial.value]
  if(parametersDirty.value) return ['试算完成','进入处置任务时自动保存。']
  if(validating.value) return ['正在校验',version+' 已保存，正在检查发布条件。']
  if(validation.value&&!validation.value.passed) return ['校验未通过',validation.value.issues[0]]
  if(activeScene.value?.status==='published') return [version+' 已发布','新场次使用此版本。']
  if(preparationStep.value===4 && validation.value?.passed) return ['校验通过',version+' 已保存，确认后可发布当前版本。']
  return [version+' 已保存',preparationStep.value===4?'请校验当前版本。':'']
})
function inputCoordinate(axis:'x'|'y',event:Event){
  const p=parameterForm.value
  const draft={...(p.ground_point??partialPoint.value),[axis]:(event.target as HTMLInputElement).valueAsNumber}
  const {x,y}=draft
  partialPoint.value=draft
  p.ground_point=x!=null&&y!=null&&Number.isFinite(x)&&Number.isFinite(y)?{x,y}:null
  if(!p.ground_point)preview.value=null
  handleParameterChange()
}
const isFacility=computed(()=>['charging_shed','kitchen'].includes(parameterForm.value.hazard_type))
const siteBuildings=computed(()=>patrolMap.value?.objects.filter(o=>o.type==='building')
  .map(({id,name,floors,rooms})=>({id,name,floors,rooms:rooms?.map(r=>({id:r.key,label:r.label}))})).sort((a,b)=>a.name.localeCompare(b.name,'zh-CN',{numeric:true})))
const siteFacilities=computed(()=>patrolMap.value?.objects.filter(o=>parameterForm.value.hazard_type==='kitchen'
  ?o.type==='building'&&o.rooms?.length:o.type==='charging_shed')??[])
const facility=computed(()=>siteFacilities.value.find(o=>o.id===parameterForm.value.hazard_object_id))
const otherPoints=computed<PointM[]>(()=>parameterForm.value.additional_hazards.map(p=>[p.ground_point.x,p.ground_point.y]))
const setupSite=computed(()=>patrolMap.value?surveyMapView(patrolMap.value,parameterForm.value.start_time,parameterForm.value.initial_blocked_edge_ids):null)
const setupWorld=computed(()=>preview.value&&!previewError.value?preview.value.simulation:setupSite.value)
const indoorSetup=computed(()=>parameterForm.value.hazard_type==='kitchen'&&Boolean(facility.value&&preview.value?.simulation.environment.indoor&&!previewError.value))
const setupGuide=computed(()=>extraIndex.value>=0?'点击室外地面设置第 '+(extraIndex.value+2)+' 处隐患。':
  indoorSetup.value?'点击本层厨房选房间。室外巡检只能探测楼门报警面板。':
  isFacility.value?parameterForm.value.hazard_type==='kitchen'?'点击具备户型数据的住宅楼，然后选择楼层与房间。':'点击充电棚，巡检车将检测棚外告警灯。':
  patrol3d.value?'点击地面设置隐患，可在建筑物周围选点。拖动旋转，滚轮缩放。':'点选空地标出隐患，或试用入门示例。树木为示意装饰，不参与遮挡计算。')
function changeHazard(){
  const p=parameterForm.value
  extraIndex.value=-1;p.hazard_object_id=null;p.hazard_floor=1;p.hazard_room='east'
  if(isFacility.value){p.ground_point=null;partialPoint.value={}}
  preview.value=null
  handleParameterChange()
}
function chooseFacility(id:string){
  if(!canPlaceHazard.value)return
  const obj=siteFacilities.value.find(o=>o.id===id)
  if(!obj)return
  const p=parameterForm.value
  p.hazard_object_id=id;p.hazard_floor=Math.min(obj.floors??1,p.hazard_floor)
  p.hazard_room=obj.rooms?.[0]?.key??'east'
  handleParameterChange()
}
function changePatrolRoom(value:{floor:number;room:string}){
  if(!canPlaceHazard.value)return
  parameterForm.value.hazard_floor=value.floor;parameterForm.value.hazard_room=value.room
  handleParameterChange()
}
function removePoint(index:number){
  parameterForm.value.additional_hazards.splice(index,1);extraIndex.value=-1;handleParameterChange()
}
const selectedPatrolPoint = computed<PointM|null>(()=>isFacility.value&&facility.value?[facility.value.x,facility.value.y]:parameterForm.value.ground_point ? [parameterForm.value.ground_point.x,parameterForm.value.ground_point.y] : null)
const sourceFloors = computed(() => sceneFireSources.value.find(source=>source.id===parameterForm.value.fire_source_object_id)?.floors ?? 1)
const sourceRooms = computed(() => sceneFireSources.value.find(source=>source.id===parameterForm.value.fire_source_object_id)?.rooms ?? [])
watch(sourceRooms, rooms => {
  if (rooms.length && !rooms.some(room=>room.id===parameterForm.value.fire_room)) {
    parameterForm.value.fire_room=rooms[0]!.id
    locationNotice.value=`当前房间不在所选楼栋房间表中，已将草稿选为${rooms[0]!.label}；请核对并保存。`
    handleParameterChange()
  }
})
const selectedTemplate = computed(() => templates.value.find(template=>template.id===selectedTemplateId.value))
const templateArt = computed(()=>scenarioArt(selectedTemplate.value?.code))
const canCreateOnMap = computed(() => ['kitchen_fire','outdoor_patrol'].includes(selectedTemplate.value?.code??'') ? hasHousing.value : chargingSheds.value.length > 0)
const activeVersion = computed(() => activeScene.value ? latestVersion(activeScene.value) : null)
const publishedVersion = computed(() => activeScene.value?.status==='published' && !parametersDirty.value)
const recheckingPublished = ref(false)
watch([selectedSceneId,parametersDirty],()=>{ recheckingPublished.value=false })
const validationSummary = computed(() => {
  if (personnelIssue.value) return '人员与出口 · '+personnelIssue.value
  if (parametersDirty.value) return '保存后可校验新参数'
  if (validating.value) return '正在校验当前版本…'
  if (validation.value && !validation.value.passed) return validation.value.issues.length+' 项需处理'
  if (previewError.value) return '预览失败，可重新校验'
  if (publishedVersion.value) return 'V'+activeVersion.value?.version_number+' 校验通过，可创建新场次'
  if (validation.value?.passed) return '当前版本校验通过，可以发布'
  return isPreviewing.value ? '正在读取场景预览…' : '当前版本尚未检查'
})
const classicPatrol=ref(false),composerRevision=ref(0)
const slotReady=ref(''), slotBusy=ref(false), slotError=ref('')
const inSlot=computed(()=>!!activeScene.value&&slotReady.value===activeScene.value.id)
async function enterSlot(choice:Scene|{name:string;blank:boolean},fromList=false){
  if(slotBusy.value)return
  const root='/communities/'+props.community.id+'/workshop-slots'
  slotBusy.value=true;slotError.value=''
  try{
    const scene='id' in choice?await api.post<Scene>(root+'/'+choice.id+'/open',{}):await api.post<Scene>(root,choice)
    scenes.value=[scene,...scenes.value.filter(s=>s.id!==scene.id)]
    slotReady.value=scene.id
    if(fromList){
      showAdvancedMap.value=false
      await router.push({query:{scene:scene.id}})
    }
    selectScene(scene)
  }catch(cause){slotError.value=cause instanceof Error?cause.message:'存档读取失败，请重试。'}
  finally{slotBusy.value=false}
}

const showAdvancedMap=ref(route.query.view==='3d')
function changeMapMode(advanced:boolean){
  guardUnsaved(()=>{
    showAdvancedMap.value=advanced
    void router.replace({query:{...route.query,view:advanced?'3d':undefined,case:'outdoor_patrol',scene:selectedSceneId.value||undefined}})
  })
}
const patrolTemplate=computed(()=>templates.value.find(t=>t.code==='outdoor_patrol'))
const customScenes=computed(()=>scenes.value.filter(s=>s.capabilities?.code==='outdoor_patrol'))
const isComposer=computed(()=>activeScene.value?isPatrol.value&&activeVersion.value?.parameters.fire_source_type==='custom':
  selectedTemplate.value?.code==='outdoor_patrol'&&!classicPatrol.value&&!isLoading.value)
function openComposer(){
  guardUnsaved(()=>{
    selectedTemplateId.value=patrolTemplate.value?.id??''
    slotReady.value='';slotError.value=''
    selectedSceneId.value=''
    showAdvancedMap.value=false;classicPatrol.value=false;composerRevision.value++
    validation.value=null;previewRequest++;previewController?.abort()
    if(previewTimer)window.clearTimeout(previewTimer)
    void router.replace({query:{case:'outdoor_patrol'}})
  })
}
function openClassic(){
  const prior=customScenes.value.find(s=>latestVersion(s)?.parameters.fire_source_type!=='custom')
  if(prior){selectScene(prior);return}
  guardUnsaved(()=>{
    classicPatrol.value=true;selectedTemplateId.value=patrolTemplate.value?.id??''
    selectedSceneId.value='';name.value='自定义巡检'
  })
}
function rememberLayout(scene:Scene){
  scenes.value=[scene,...scenes.value.filter(s=>s.id!==scene.id)]
  selectedSceneId.value=scene.id
}
const selectedSourceName = computed(() => sceneFireSources.value.find(source => source.id === parameterForm.value.fire_source_object_id)?.name ?? '尚未选择合法火点')
const fireSourceSelection = computed(() => preparationStep.value !== 2 || !activeCanRun.value || isKitchen.value || isPatrol.value ? undefined : ({ enabled: !isSaving.value && !loadingFireSources.value,
  selectedId: parameterForm.value.fire_source_object_id, eligibleIds: sceneFireSources.value.map(source => source.id) }))
const comparisonScene = computed(() => scenes.value.find(scene => scene.id === comparisonSceneId.value) ?? null)
const previewIsDraft = computed(() => parametersDirty.value || !activeVersion.value?.parameters[isPatrol.value?(isFacility.value?'hazard_object_id':'ground_point'):'fire_source_object_id'])
const taskTrigger = computed(() => isKitchen.value ? '楼内烟感报警后' : isPatrol.value ? '巡检车发现隐患后' : '巡检车确认充电棚火情后')
const sceneRoads = computed(() => isPatrol.value ? patrolMap.value : preview.value?.simulation.road_network)
const preparationSteps = computed(() => {
  const roads = sceneRoads.value
  const p = parameterForm.value
  const target = isPatrol.value
    ? selectedPatrolPoint.value ? `${1 + otherPoints.value.length} 处隐患` : '待选位置'
    : loadingFireSources.value ? '读取中…' : isKitchen.value ? `${selectedSourceName.value} · ${p.fire_floor} 层` : selectedSourceName.value
  const status = parametersDirty.value ? '待保存' : validating.value ? '校验中…'
    : validation.value?.passed === false ? `${validation.value.issues.length} 项待修改`
    : publishedVersion.value ? `V${activeVersion.value?.version_number} 已发布` : validation.value?.passed ? '校验通过' : '待校验'
  return [
    ['社区底图', roads ? `${roads.edges.length} 段路 · ${roads.nodes.filter(n => n.is_exit).length} 出口` : '楼栋与路网'],
    ['人员与出口', `${p.resident_count || 0} 人 · 南路${p.south_lane_status === 'open' ? '畅通' : p.south_lane_status === 'blocked' ? '阻断' : '受限'}`],
    [isPatrol.value ? '隐患与巡检' : '火源与烟气', target],
    ['处置任务', isPatrol.value ? `${p.patrol.vehicle_count} 辆车 · 隐患核查` : isKitchen.value ? '烟感报警联动' : '巡检确认火情'],
    ['校验与发布', status],
  ]
})
const nextStepBlocked = computed(() => isSaving.value || validating.value ||
  (preparationStep.value === 1 && parametersDirty.value && !!personnelIssue.value) ||
  (preparationStep.value === 2 && (parametersDirty.value ? saveBlocked.value : isPatrol.value && previewIsDraft.value)))
const workflowSteps: Array<{ id: WorkflowStep; label: string; helper: string; icon: string }> = [
  { id: 'parameters', label: '基本参数', helper: '定义火情与资源', icon: 'fire' },
  { id: 'preview', label: '空间预览', helper: '验证风险变化', icon: 'eye' },
  { id: 'decisions', label: '决策任务', helper: '编排处置分支', icon: 'split' },
  { id: 'publish', label: '校验发布', helper: '生成可运行版本', icon: 'check' },
]

function latestVersion(scene: Scene) { return scene.versions[scene.versions.length - 1] ?? null }
function startNewScene(){guardUnsaved(()=>{if(previewTimer)window.clearTimeout(previewTimer);previewTimer=null;selectedSceneId.value='';preview.value=null;previewRequest++;previewController?.abort();validation.value=null;error.value='';notice.value='';previewError.value='';isPreviewing.value=false;void nextTick(()=>document.querySelector<HTMLInputElement>('#scenario-name')?.focus())})}
function guardUnsaved(action: () => void) {
  if (isSaving.value) { notice.value = '正在保存当前版本，请稍候再切换。'; return }
  if (!parametersDirty.value) { action(); return }
  pendingDiscardAction = action
  discardConfirmationOpen.value = true
}
function confirmDiscard() {
  if(previewTimer)window.clearTimeout(previewTimer)
  previewRequest++;previewController?.abort();isPreviewing.value=false;previewError.value=''
  const originalId = selectedSceneId.value
  if (activeScene.value&&!isComposer.value) hydrateParameters(activeScene.value)
  if(isPatrol.value&&!selectedPatrolPoint.value)preview.value=null
  parametersDirty.value = false
  discardConfirmationOpen.value = false
  const action = pendingDiscardAction
  pendingDiscardAction = null
  action?.()
  if (!isComposer.value && activeScene.value && selectedSceneId.value === originalId && (!isPatrol.value || selectedPatrolPoint.value)) void loadPreview(activeScene.value.id, previewIsDraft.value)
  resolveLeave?.(true); resolveLeave = null
}
function cancelDiscard() { discardConfirmationOpen.value = false; pendingDiscardAction = null; resolveLeave?.(false); resolveLeave = null }
onBeforeRouteLeave(() => {
  if (isSaving.value) return false
  if (!parametersDirty.value) return true
  discardConfirmationOpen.value = true
  return new Promise<boolean>(resolve => { resolveLeave = resolve })
})
function hydrateParameters(scene: Scene) {
  const p = latestVersion(scene)?.parameters ?? {}
  parameterForm.value = {
    fire_source_type: isPatrol.value?'outdoor_point':isKitchen.value ? 'kitchen' : 'charging_shed', fire_floor: Number(p.fire_floor ?? 1), fire_room: String(p.fire_room ?? 'east'), room_door_state: String(p.room_door_state ?? 'open'),
    fire_source_object_id: String(p.fire_source_object_id ?? ''), start_time: String(p.start_time ?? (isKitchen.value?'18:30':'20:15')), wind_direction: String(p.wind_direction ?? '微风'), resident_count: Number(p.resident_count ?? (isKitchen.value?8:18)), hydrant_status: String(p.hydrant_status ?? 'available'), south_lane_status: String(p.south_lane_status ?? 'restricted'), stair_width: Number(p.stair_width ?? 1.2), community_profile:String(p.community_profile??'legacy'), duty_staff_count:Number(p.duty_staff_count??4), simulation_seed:Number(p.simulation_seed??2026), building_release_mode:String(p.building_release_mode??'shared_corridor'),
    // This DTO contains scalar fields; copy them without cloning Vue's proxy.
    population_profile:p.population_profile?{...(p.population_profile as PopulationProfile)}:null,
    ...hazardDefaults(),hazard_type:String(p.hazard_type??'electrical'),hazard_object_id:p.hazard_object_id?String(p.hazard_object_id):null,
    hazard_floor:Number(p.hazard_floor??1),hazard_room:String(p.hazard_room??'east'),latent_s:Number(p.latent_s??0),
    response_window_s:Number(p.response_window_s??60),additional_hazards:JSON.parse(JSON.stringify(p.additional_hazards??[])),
    ground_point:p.ground_point?{...p.ground_point as {x:number;y:number}}:null,
    detection_deadline_s:Number(p.detection_deadline_s??120),patrol:{...patrolDefaults(),...JSON.parse(JSON.stringify(p.patrol??{}))},
    initial_blocked_edge_ids:[...(p.initial_blocked_edge_ids as string[]??[])],allow_missed_detection:Boolean(p.allow_missed_detection),
  }
  const car=parameterForm.value.patrol
  if(isPatrol.value && car.waypoint_node_ids.length && car.strategy==='coverage')car.strategy='itinerary'
  parameterBaseline.value = copyParameters()
  previewMinute.value = 0
  patrol3d.value = false;extraIndex.value=-1;partialPoint.value={}
  parametersDirty.value = false
}
function selectScene(scene: Scene, step: WorkflowStep = 'parameters') {
  guardUnsaved(() => {
    if(latestVersion(scene)?.parameters.fire_source_type==='custom'&&slotReady.value!==scene.id){
      selectedTemplateId.value=patrolTemplate.value?.id??''
      classicPatrol.value=false;selectedSceneId.value=''
      void enterSlot(scene)
      return
    }
    if (previewTimer) window.clearTimeout(previewTimer)
    previewController?.abort()
    isPreviewing.value=false; locationNotice.value=''; preview.value = null; previewRequest += 1
    selectedSceneId.value = scene.id
    classicPatrol.value=isPatrol.value&&activeVersion.value?.parameters.fire_source_type!=='custom'
    composerRevision.value++
    activeStep.value = step
    preparationStep.value = step === 'publish' ? 4 : step === 'decisions' ? 3 : isPatrol.value ? 2 : 1
    validation.value = null
    validationRequest++; validating.value=false
    error.value = ''; notice.value = ''; previewError.value = ''
    if(!isComposer.value){
      hydrateParameters(scene)
      void loadFireSources(scene.id)
    }
  })
}
let fireSourcesRequest = 0
async function loadFireSources(sceneId: string) {
  const request = ++fireSourcesRequest
  loadingFireSources.value = true; sceneFireSources.value = []; patrolMap.value=null; previewError.value = ''
  try {
    if(isPatrol.value){
      const site=await api.get<SurveySite>(`/scenes/${sceneId}/patrol-map`)
      if(request!==fireSourcesRequest||selectedSceneId.value!==sceneId)return
      patrolMap.value=site; loadingFireSources.value=false
      if(selectedPatrolPoint.value)await loadPreview(sceneId,previewIsDraft.value)
      return
    }
    const sources = await api.get<MapObjectSummary[]>(`/scenes/${sceneId}/fire-sources`)
    if (request !== fireSourcesRequest || selectedSceneId.value !== sceneId) return
    sceneFireSources.value = sources
    if (!parameterForm.value.fire_source_object_id && sources[0]) {
      parameterForm.value.fire_source_object_id = sources[0].id
      parameterBaseline.value.fire_source_object_id = sources[0].id
    }
    await loadPreview(sceneId, previewIsDraft.value)
  } catch (cause) {
    if (request === fireSourcesRequest && selectedSceneId.value === sceneId) previewError.value = cause instanceof Error ? cause.message : '火点列表读取失败，请重新选择场景。'
  } finally { if (request === fireSourcesRequest) loadingFireSources.value = false }
}
function copyParameters(){
  const value=parameterForm.value
  return JSON.parse(JSON.stringify(value)) as typeof value
}
function pickPatrolPoint(point:PointM){
  if(!canPlaceHazard.value)return
  const p=parameterForm.value
  if(point.some(v=>v<0||v>100||!Number.isFinite(v))){previewError.value='请选择小区底图范围内的地面。';return}
  if(extraIndex.value>=0){
    const item=p.additional_hazards[extraIndex.value]
    const ground_point={x:point[0],y:point[1]}
    if(item)item.ground_point=ground_point
    else if(p.additional_hazards.length<3)p.additional_hazards.push({ground_point,hazard_type:'electrical',latent_s:0,detection_deadline_s:p.detection_deadline_s})
    extraIndex.value=-1
  }else if(isFacility.value){
    const obj=siteFacilities.value.find(o=>Math.abs(o.x-point[0])<=o.width/2&&Math.abs(o.y-point[1])<=o.depth/2)
    if(obj)chooseFacility(obj.id)
    return
  }else p.ground_point={x:point[0],y:point[1]}
  handleParameterChange()
}
function resetPatrolPoint(restore=false){
  partialPoint.value={};extraIndex.value=-1
  parameterForm.value.ground_point=restore && parameterBaseline.value.ground_point?{...parameterBaseline.value.ground_point}:null
  if(!parameterForm.value.ground_point)preview.value=null
  handleParameterChange()
}
function selectFireSource(id: string) {
  if (!fireSourceSelection.value?.enabled || !sceneFireSources.value.some(source => source.id === id)) return
  if (id === parameterForm.value.fire_source_object_id) return
  parameterForm.value.fire_source_object_id = id
  handleParameterChange()
  notice.value = `已选择${selectedSourceName.value}，正在试算。`
}
function undoFireSource() {
  parameterForm.value.fire_source_object_id = parameterBaseline.value.fire_source_object_id
  parameterForm.value.fire_floor = parameterBaseline.value.fire_floor
  parameterForm.value.fire_room = parameterBaseline.value.fire_room
  parameterForm.value.room_door_state = parameterBaseline.value.room_door_state
  handleParameterChange()
  notice.value = '已撤销火点选择，其他参数保持不变。'
}
function toggleComparison(scene: Scene) {
  comparisonSceneId.value = comparisonSceneId.value === scene.id ? '' : scene.id
}

async function load() {
  isLoading.value = true; error.value = ''
  try {
    const [ta, sb, objects] = await Promise.all([
      api.get<SceneTemplate[]>('/scene-templates'), api.get<Scene[]>(`/communities/${props.community.id}/scenes`), api.get<MapObjectSummary[]>(`/communities/${props.community.id}/map-objects`),
    ])
    templates.value = ta; scenes.value = sb; chargingSheds.value = objects.filter((item) => item.object_type === 'charging_shed'); hasHousing.value=objects.some(item=>item.object_type==='building')
    const requestedTemplate=templates.value.find(t=>t.code===route.query.case&&t.capabilities.can_create)
    if(requestedTemplate&&!route.query.scene){selectedTemplateId.value=requestedTemplate.id;selectedSceneId.value='';name.value=requestedTemplate.name;return}
    if (!templates.value.some(t=>t.id===selectedTemplateId.value&&t.capabilities.can_create)) selectedTemplateId.value = templates.value.find(t=>t.capabilities.can_create)?.id??''
    if (!parameterForm.value.fire_source_object_id && chargingSheds.value[0]) parameterForm.value.fire_source_object_id = chargingSheds.value[0].id
    const saved = scenes.value.find(scene => scene.id === route.query.scene) ?? defaultScene(scenes.value)
    if (saved) { selectScene(saved, workflowSteps.some(step => step.id === route.query.step) ? route.query.step as WorkflowStep : 'parameters'); const tab=Number(route.query.preparation); if(route.query.preparation!==undefined&&Number.isInteger(tab)&&tab>=0&&tab<=4)preparationStep.value=tab }
  } catch (caught) { error.value = caught instanceof Error ? caught.message : '场景工作台加载失败。' } finally { isLoading.value = false }
  if(isComposer.value)return
  if(preparationStep.value===4 && activeScene.value?.status!=='published')void validateCurrent()
  if(activeScene.value && typeof route.query.field==='string')await focusParameter(route.query.field)
}
async function createScene() {
  if(!selectedTemplate.value?.capabilities.can_create)return
  error.value = ''; notice.value = ''; isSaving.value = true
  try {
    const scene = await api.post<Scene>(`/communities/${props.community.id}/scenes`, { template_id: selectedTemplateId.value, name: name.value.trim() })
    scenes.value = [scene, ...scenes.value]; name.value = ''; isSaving.value = false; selectScene(scene); notice.value = isPatrol.value?'':'场景草稿已创建，请核对并保存基本参数。'
    await router.replace({query:{scene:scene.id}})
  } catch (caught) { error.value = caught instanceof Error ? caught.message : '场景草稿创建失败。' } finally { isSaving.value = false }
}
async function saveParameters(nextStep?: 3 | 4) {
  if (!activeScene.value || !activeCanRun.value || saveBlocked.value) return
  const previousVersion = activeVersion.value?.version_number ?? 0
  const sceneId = activeScene.value.id
  const savedForm = copyParameters()
  error.value = ''; notice.value = ''; isSaving.value = true
  try {
    const updated = await api.patch<Scene>(`/scenes/${sceneId}/parameters`, savedForm)
    scenes.value = scenes.value.map((scene) => scene.id === updated.id ? updated : scene)
    const createdDraft = (latestVersion(updated)?.version_number ?? 0) > previousVersion
    if (selectedSceneId.value !== sceneId) return
    parameterBaseline.value = savedForm
    parametersDirty.value = JSON.stringify(parameterForm.value) !== JSON.stringify(savedForm)
    notice.value = parametersDirty.value ? '已保存上一版，最新修改尚未保存。' : createdDraft ? '已生成新草稿，原场次不受影响。' : '参数已保存。'
    activeStep.value = 'preview'
    if (parametersDirty.value) return
    validation.value = null
    if (isPatrol.value) notice.value = '场景参数已保存至 V'+activeVersion.value?.version_number+'。'+(createdDraft?'已生成新草稿，已有场次不变。':'')
    isSaving.value = false
    if (nextStep) openPreparationStep(nextStep)
    if (!isPatrol.value || previewError.value) void loadPreview(updated.id, previewIsDraft.value)
  } catch (caught) { error.value = caught instanceof Error ? caught.message : '参数保存失败。' } finally { isSaving.value = false }
}
function validPreviewParameters(): boolean {
  const value = parameterForm.value
  const point=value.ground_point
  const sourceOk=isPatrol.value?value.latent_s<value.detection_deadline_s&&
    (isFacility.value?facility.value:point&&[point.x,point.y].every(v=>Number.isFinite(v)&&v>=0&&v<=100))
    :sceneFireSources.value.some(source=>source.id===value.fire_source_object_id)
  return Boolean(!personnelIssue.value && !patrolInputIssue.value && activeCanRun.value && !loadingFireSources.value && sourceOk && /^([01]\d|2[0-3]):[0-5]\d$/.test(value.start_time))
}
function schedulePreview() {
  if (previewTimer) window.clearTimeout(previewTimer)
  previewRequest++; previewController?.abort()
  if (!activeScene.value || !validPreviewParameters()) {
    previewRequest++; previewController?.abort(); isPreviewing.value = false
    if(isPatrol.value){previewError.value='';preview.value=null;return}
    previewError.value = populationIssue(parameterForm.value.population_profile,parameterForm.value.resident_count) || (activeScene.value ? isKitchen.value?`请检查房间、时间、楼梯宽度及人口；当前示例住宅上限 ${sourceFloors.value*8} 人。`:'请检查起火点、时间、人数和楼梯宽度。' : '')
    return
  }
  isPreviewing.value=true
  previewTimer = window.setTimeout(() => void loadPreview(activeScene.value!.id, true), 360)
}
// Number and time fields emit a second change on blur, just before a save
// click. Only schedule once, after the control has updated its v-model.
function onFormEdit(event:Event){
  const target=event.target
  const changeOnly=target instanceof HTMLSelectElement ||
    (target instanceof HTMLInputElement && ['checkbox','radio'].includes(target.type))
  if((event.type==='change')===changeOnly)handleParameterChange()
}
function handleParameterChange() {
  validationRequest++; validating.value=false
  if(isPatrol.value){notice.value='';error.value='';previewError.value=''}
  if(isKitchen.value)parameterForm.value.fire_floor=Math.max(1,Math.min(sourceFloors.value,parameterForm.value.fire_floor))
  parametersDirty.value = JSON.stringify(parameterForm.value) !== JSON.stringify(parameterBaseline.value)
  validation.value=null
  schedulePreview()
}
watch(()=>parameterForm.value.community_profile,mode=>{if(mode!=='night_shift'&&parameterForm.value.population_profile){parameterForm.value.population_profile=null;handleParameterChange()}})
function selectFireRoom(value:{floor:number;room:string}) { if(isSaving.value || !isKitchen.value)return;parameterForm.value.fire_floor=value.floor;parameterForm.value.fire_room=value.room;handleParameterChange() }
function handlePreviewMinuteChange() {
  if (!activeScene.value) return
  if (previewTimer) window.clearTimeout(previewTimer)
  if(isPatrol.value && !validPreviewParameters())return
  previewRequest++;previewController?.abort();isPreviewing.value=true
  previewTimer = window.setTimeout(() => void loadPreview(activeScene.value!.id, previewIsDraft.value), 180)
}
async function loadPreview(sceneId: string, draft = previewIsDraft.value) {
  const scene=scenes.value.find(item=>item.id===sceneId)
  if(!scene?.capabilities?.can_preview){previewRequest++;previewController?.abort();preview.value=null;isPreviewing.value=false;previewError.value=scene?.capabilities?.notice??'暂时无法读取案例能力，请重新打开场景。';return}
  if(previewTimer)window.clearTimeout(previewTimer)
  const request = ++previewRequest
  previewController?.abort()
  previewController = new AbortController()
  previewError.value = ''; isPreviewing.value = true
  const controller=previewController
  const timeout=window.setTimeout(()=>controller.abort(new DOMException('试算超时','TimeoutError')),45000)
  try {
    const unit = isPatrol.value ? 'at_seconds' : 'minute'
    const path = `/scenes/${sceneId}/preview?${unit}=${previewMinute.value}`+(draft&&isPatrol.value?'&trial=true':'')
    const payload = draft
      ? await api.post<Preview>(path, parameterForm.value, { signal: previewController.signal })
      : await api.get<Preview>(path, { signal: previewController.signal })
    if (request === previewRequest) {
      preview.value = payload
      const checked=payload.configuration_validation
      if(!draft && (preparationStep.value!==4 || activeScene.value?.status==='published') && !parametersDirty.value && !validating.value && checked && checked.version_number===activeVersion.value?.version_number)
        validation.value=checked
    }
  } catch (caught) { if (request === previewRequest && !(caught instanceof DOMException && caught.name === 'AbortError')) previewError.value = caught instanceof Error ? caught.message : '预览生成失败。' } finally { window.clearTimeout(timeout); if (request === previewRequest) isPreviewing.value = false }
}
function handlePublished() {
  if (!activeScene.value) return
  const id = activeScene.value.id
  scenes.value = scenes.value.map((scene) => scene.id === id ? { ...scene, status: 'published' } : scene)
}
async function repairTasks() {
  if(!activeScene.value || isSaving.value)return
  const sceneId=activeScene.value.id
  isSaving.value=true;error.value=''
  try {
    const value=await api.post<Scene>(`/scenes/${sceneId}/repair-tasks`)
    scenes.value=scenes.value.map(s=>s.id===value.id?value:s)
    notice.value='标准任务已补齐，请重新校验并发布。'
    await validateCurrent()
    await loadPreview(sceneId, false)
  }catch(cause){error.value=cause instanceof Error?cause.message:'补齐任务失败，请重试。'}finally{isSaving.value=false}
}
function handleBeforeUnload(event: BeforeUnloadEvent) { if (parametersDirty.value) event.preventDefault() }
watch([selectedSceneId, activeStep, preparationStep], () => {
  if (isLoading.value || slotBusy.value || route.name !== 'scenes') return
  void router.replace({ query: { ...route.query, case: selectedSceneId.value?undefined:isComposer.value?'outdoor_patrol':route.query.case, scene: selectedSceneId.value || undefined, step: selectedSceneId.value ? activeStep.value : undefined, preparation: selectedSceneId.value ? String(preparationStep.value) : undefined } })
})
onBeforeRouteUpdate((to,from)=>{
  if(!isComposer.value || !inSlot.value || (to.query.scene===from.query.scene&&to.query.view===from.query.view))return true
  if(isSaving.value)return false
  if(!parametersDirty.value)return true
  discardConfirmationOpen.value=true
  return new Promise<boolean>(resolve=>{resolveLeave=resolve})
})
watch(()=>[route.query.scene,route.query.case,route.query.view],()=>{
  if(isLoading.value||slotBusy.value||route.name!=='scenes')return
  if(route.query.scene&&route.query.scene!==selectedSceneId.value){
    const match=customScenes.value.find(s=>s.id===route.query.scene)
    if(match&&latestVersion(match)?.parameters.fire_source_type==='custom')selectScene(match)
  }
  if(route.query.case==='outdoor_patrol'&&!route.query.scene&&inSlot.value)openComposer()
  if(inSlot.value)showAdvancedMap.value=route.query.view==='3d'
})
onMounted(() => { window.addEventListener('beforeunload', handleBeforeUnload); void load() })
onBeforeUnmount(() => { fireSourcesRequest++; previewRequest++; window.removeEventListener('beforeunload', handleBeforeUnload); if (previewTimer) window.clearTimeout(previewTimer); previewController?.abort() })
</script>

<template>
  <main id="main-content" class="atlas-preparation" :data-step="isComposer?undefined:preparationStep"
    :data-scene-kind="isComposer?'custom':isPatrol?'patrol':isKitchen?'kitchen':'charging'"
    :class="{'has-map-preparation':isComposer&&inSlot&&showAdvancedMap,'has-workshop':isComposer&&(!inSlot||!showAdvancedMap)}">
    <header class="atlas-preparation__bar"><button title="智演安巷——面向老旧小区消防治理的数字孪生与智能决策平台" @click="router.push('/projects')"><AppIcon name="building" :size="28"/><strong>智演安巷</strong><span>消防治理智能决策平台</span></button><nav><button aria-current="page" @click="isComposer&&inSlot&&openComposer()">{{isComposer&&inSlot?'返回存档':'场景准备'}}</button><button :disabled="!activeCanRun || activeScene?.status !== 'published'" @click="router.push({name:'operations',params:{communityId:community.id},query:{scene:activeScene?.id,autostart:'1'}})">演练推演</button><button @click="router.push({name:'projects',query:{section:'history'}})">过程复盘</button><button @click="openMapEditor">资源管理</button></nav><span>{{community.name.split(' · ')[0]}}</span></header>
    <WorkshopSlots v-if="isComposer&&patrolTemplate&&!inSlot" :api="api" :scenes="customScenes" :community-name="community.name"
      :busy="slotBusy" :issue="slotError" :has-map="hasHousing" @classic="openClassic"
      @create="(name,blank)=>enterSlot({name,blank},true)" @open="scene=>enterSlot(scene,true)"/>
    <template v-else-if="isComposer&&patrolTemplate&&activeScene&&inSlot">
      <KeepAlive>
      <MapEditor v-if="!showAdvancedMap" :key="'workshop-'+composerRevision" embedded
        :api-base-url="apiBaseUrl" :access-token="accessToken" :community="community" :scene="activeScene"
        @dirty="parametersDirty=$event" @saving="isSaving=$event" @saved="rememberLayout" @advanced="changeMapMode(true)"
        @open-drill="(s,d)=>emit('openDrill',s,d)" />
      </KeepAlive>
      <MapPreparation v-if="showAdvancedMap" @workshop="changeMapMode(false)" :key="composerRevision" :api="api" :community-id="community.id"
        :template-id="patrolTemplate.id" :scene="activeScene"
        @dirty="parametersDirty=$event" @saving="isSaving=$event" @saved="rememberLayout"
        @open="(s,d)=>emit('openDrill',s,d)" @map="changeMapMode(false)"/>
    </template>
    <template v-else>
    <header class="atlas-preparation__heading">
      <h1>场景准备</h1>
      <span class="atlas-preparation__breadcrumb" :title="community.name">{{community.name.split(' · ')[0]}} / {{activeScene?.name || '创建场景'}}</span>
      <span v-if="activeScene" class="status-badge" :data-status="parametersDirty?'draft':activeScene.status">
        {{parametersDirty ? '未保存' : activeScene.status==='published'?'V'+activeVersion?.version_number+' 已发布':'草稿'}}
      </span>
      <template v-if="isPatrol||(!activeScene&&selectedTemplate?.code==='outdoor_patrol')">
        <div class="map-toggle"><button title="新建自由布置，保留原巡检场景" @click="openComposer">自由布置</button><button aria-pressed="true">盲巡设置</button></div>
        <PatrolGuide/>
      </template>
      <div v-if="activeScene" class="atlas-preparation__actions">
        <button v-if="!publishedVersion || !activeCanRun" class="secondary-button" :disabled="saveBlocked" @click="saveParameters()">
          <AppIcon name="check" :size="17"/>{{isSaving?'保存中…':'保存草稿'}}
        </button>
        <button v-else class="secondary-button" :disabled="isSaving || validating" @click="validateCurrent">
          <AppIcon name="refresh" :size="17"/>{{validating?'校验中…':'运行校验'}}
        </button>
        <button class="primary-button" :disabled="!activeCanRun || isSaving || validating || ((parametersDirty || isPatrol && previewIsDraft) && saveBlocked)" @click="openPreparationStep(4)">
          <AppIcon name="inspect" :size="17"/>{{parametersDirty?'保存并检查':'发布检查'}}
        </button>
      </div>
    </header>
    <p v-if="error" class="message message--error" role="alert">{{error}}</p><p v-if="notice" class="atlas-preparation__notice" role="status">{{notice}}</p>
    <section v-if="!activeScene" class="atlas-scene-empty">
      <h2>{{isLoading?'正在读取场景…':'创建演练场景'}}</h2>
      <form v-if="!isLoading" class="case-composer" @submit.prevent="createScene">
        <ScenarioCasePicker v-model="selectedTemplateId" :templates="templates"/>
        <div class="case-composer__preview">
          <ScenePlate v-if="templateArt" class="template-photo" :src="templateArt.src" :alt="templateArt.alt"
            :align="templateArt.x" :position="templateArt.y"/>
          <div class="case-composer__form">
            <label for="scenario-name">场景名称
              <input id="scenario-name" v-model="name" required minlength="2" maxlength="120" placeholder="例如：安巷社区消防演练"/>
            </label>
            <p v-if="selectedTemplate?.code==='outdoor_patrol'">创建后点「试用入门示例」，查看巡检车发现隐患的过程。</p>
            <p v-if="!canCreateOnMap">请先在社区底图添加{{selectedTemplate?.code!=='night_charging_shed_fire'?'住宅楼':'充电棚'}}。</p>
            <button class="primary-button" :disabled="isSaving || !selectedTemplate?.capabilities.can_create || !canCreateOnMap">
              <AppIcon name="plus" :size="18"/>{{isSaving?'正在创建…':'创建场景草稿'}}
            </button>
            <div class="case-composer__links">
              <button type="button" class="secondary-button" @click="openMapEditor"><AppIcon name="designMap" :size="17"/>编辑社区底图</button>
              <button v-if="scenes.length" type="button" class="secondary-button" @click="selectScene(scenes[0]!)">返回已有场景</button>
            </div>
          </div>
        </div>
      </form>
    </section>
    <section v-else class="atlas-preparation__workspace">
      <nav ref="stepsPanel" class="atlas-preparation__steps" aria-label="场景配置步骤">
        <button v-for="(step,i) in preparationSteps" :key="step[0]" type="button" class="atlas-preparation__step"
          :aria-current="preparationStep===i?'step':undefined" @click="openPreparationStep(i)">
          <i v-if="preparationStep===i" class="atlas-preparation__marker" aria-hidden="true"></i>
          <b>{{i+1}}</b><span><strong>{{step[0]}}</strong><small :title="step[1]">{{step[1]}}</small></span>
        </button>
        <label>当前场景<select :value="selectedSceneId" @change="selectScene(scenes.find(s=>s.id===($event.target as HTMLSelectElement).value)!)"><option v-for="s in scenes" :key="s.id" :value="s.id">{{s.name}}</option></select></label>
        <button type="button" class="atlas-preparation__new-scene" @click="startNewScene"><AppIcon name="plus" :size="18"/>新建场景</button>
      </nav>
      <div ref="previewPanel" class="atlas-preparation__canvas" :class="{'patrol-designer':isPatrol}" tabindex="-1" aria-label="三维场景预览">
        <template v-if="isPatrol">
          <div class="patrol-setup-controls">
            <strong>{{patrol3d?(canPlaceHazard?'三维选点':'三维预览'):'全区底图'}}</strong>
            <span>{{patrolProgress[0]}}</span>
            <button type="button" @click="patrol3d=!patrol3d">{{patrol3d?'二维图':'三维图'}}</button>
            <button type="button" @click="toggleSetupSize">{{fullSetup?'退出全屏':canPlaceHazard?'全屏选点':'全屏预览'}}</button>
            <button v-if="canPlaceHazard&&indoorSetup" type="button" @click="changeHazard">重选楼栋</button>
            <button v-if="canPlaceHazard&&extraIndex>=0" type="button" @click="extraIndex=-1">取消附加选点</button>
          </div>
          <SceneLivePreview v-if="patrol3d" :simulation="setupWorld" :loading="isPreviewing||loadingFireSources" :error="previewError"
            :at-seconds="previewMinute" :draft="previewIsDraft" :fire-level="previewError?undefined:preview?.fire_level" :smoke-level="previewError?undefined:preview?.smoke_level" :risk-level="previewError?undefined:preview?.risk_level"
            :ground-selection="canPlaceHazard&&(!isFacility||extraIndex>=0)" :facility-ids="canPlaceHazard&&isFacility&&!indoorSetup&&extraIndex<0?siteFacilities.map(o=>o.id):undefined"
            :placement-points="selectedPatrolPoint&&!indoorSetup?[selectedPatrolPoint,...otherPoints]:otherPoints" :setup-guide="canPlaceHazard?setupGuide:undefined"
            :room-selection="canPlaceHazard&&indoorSetup" @fire-room-pick="changePatrolRoom" @fire-source-pick="chooseFacility" @ground-pick="pickPatrolPoint"/>
          <PatrolMap v-else-if="patrolMap" :hint="canPlaceHazard?lesson?.point:undefined" @example="tryLesson" :site="patrolMap" :waypoints="parameterForm.patrol.waypoint_node_ids" :closures="parameterForm.initial_blocked_edge_ids" :survey="previewError||isPreviewing?null:preview?.simulation.patrol" :point="selectedPatrolPoint" :extra-points="otherPoints" :at="previewMinute" :pickable="canPlaceHazard" @pick="pickPatrolPoint"/>
          <div v-if="!patrol3d&&canPlaceHazard" class="patrol-alt-guide" role="status">
            <span v-if="!patrolMap">{{loadingFireSources?'正在读取社区道路…':'请重新加载底图'}}</span>
            <span v-else-if="extraIndex>=0||isFacility">{{setupGuide}}</span>
            <template v-else-if="lesson"><span>点橙圈体验示例，点其他空地自主选址</span><button type="button" @click="tryLesson">试用入门示例</button></template>
            <span v-else-if="!selectedPatrolPoint">点地图空地放置隐患，避开楼栋和车棚。</span>
            <span v-else-if="isPreviewing">正在计算第 {{previewMinute}} 秒的车辆位置和探测范围…</span>
            <span v-else-if="trialSurvey?.detected_s!=null">第 {{trialSurvey.detected_s}} 秒发现隐患 · {{trialSurvey.state==='ignited'?'已超时起火':'演练中需接收核查任务并提交证据'}}</span>
            <span v-else>橙色菱形为隐患，蓝圈为探测范围。点空地可重选位置。</span>
          </div>
        </template>
        <SceneLivePreview v-else :simulation="preview?.simulation ?? null" :loading="isPreviewing || loadingFireSources" :error="previewError" :minute="previewMinute" :draft="previewIsDraft" :fire-level="preview?.fire_level" :smoke-level="preview?.smoke_level" :risk-level="preview?.risk_level" :fire-source-selection="fireSourceSelection" :selected-source-name="selectedSourceName" :room-selection="isKitchen && preparationStep===2 && !isSaving" @fire-source-pick="selectFireSource" @fire-room-pick="selectFireRoom"/>
        <div class="atlas-preparation__preview-time"><AppIcon name="clock" :size="17"/><label for="preview-minute">推演时刻 {{previewMinute}} {{isPatrol?'秒':'分钟'}}</label><input id="preview-minute" v-model.number="previewMinute" type="range" min="0" :max="isPatrol?600:10" @input="handlePreviewMinuteChange"/><button :disabled="isPreviewing || (isPatrol && !!patrolInputIssue)" aria-label="重新计算预览" @click="loadPreview(activeScene.id)"><AppIcon name="refresh" :size="17"/></button></div>
      </div>
      <aside ref="inspectorPanel" class="atlas-preparation__inspector" tabindex="-1" aria-label="当前配置参数">
       <button type="button" class="atlas-preparation__return-preview" @click="revealPreparationArea('preview')"><AppIcon name="eye" :size="18"/>返回三维预览</button>
       <p v-if="locationNotice" class="configuration-location" role="status">{{locationNotice}}</p>
       <section v-if="previewError.includes('缺少标准处置任务')" class="atlas-property-group" role="alert" aria-label="修复场景任务"><h3>需要补齐案例任务</h3><p>该旧场景缺少演练必需的处置任务。补齐后恢复预览，重新校验并发布即可用于新场次；已有演练不受影响。</p><p v-if="parametersDirty">请先保存当前参数，保存时会同时补齐任务。</p><button type="button" class="primary-button" :disabled="isSaving || parametersDirty" @click="repairTasks">{{isSaving?'正在补齐…':'补齐任务并恢复预览'}}</button></section>
       <section v-if="!activeCanRun" class="scenario-unavailable" aria-label="案例支持情况"><h2>{{activeScene.capabilities?.title??'案例能力待确认'}}</h2><p>{{activeScene.capabilities?.notice??'未能读取案例运行能力，请重新进入场景准备。'}}</p><button type="button" class="primary-button" @click="startNewScene">选择可演练案例</button><button type="button" class="secondary-button" @click="router.push({name:'projects',query:{section:'history'}})">查看历史演练</button></section>
       <template v-else-if="preparationStep===0"><h2>社区底图</h2><div class="atlas-property-group"><h3>当前社区</h3><strong>{{community.name}}</strong><p>{{community.address || '尚未填写地址'}}</p><button class="primary-button" @click="openMapEditor">打开地图编辑器</button></div><div class="atlas-property-group"><h3>疏散路网</h3>
         <dl v-if="sceneRoads" class="site-resources">
           <div><dt>道路</dt><dd>{{sceneRoads.edges.length}} 段</dd></div>
           <div><dt>疏散出口</dt><dd>{{sceneRoads.nodes.filter(node=>node.is_exit).length}} 个</dd></div>
           <div v-if="preview?.simulation.vehicles"><dt>应急车辆</dt><dd>{{preview.simulation.vehicles.length}} 辆</dd></div>
         </dl>
         <p v-else>{{isPreviewing?'读取路网…':'保存配置后可预览路网'}}</p><button class="secondary-button" @click="toggleComparison(activeScene)">方案对比</button><TrainingComparison v-if="comparisonScene" :key="comparisonScene.id" :api-base-url="apiBaseUrl" :access-token="accessToken" :scene-id="comparisonScene.id" :scene-name="comparisonScene.name" @close="comparisonSceneId=''" @open-drill="id=>emit('openDrill',activeScene!.id,id)"/></div></template>
       <form v-else-if="preparationStep===1 || preparationStep===2" class="atlas-properties" :inert="isSaving" @submit.prevent="saveParameters()" @input="onFormEdit" @change="onFormEdit"><h2>{{preparationStep===1?'人员与南侧通道':isPatrol?'隐患与巡检':'火源与烟气'}}</h2>
        <section v-if="canPlaceHazard" class="patrol-coach" aria-label="巡检实操教学">
          <template v-if="!selectedPatrolPoint">
            <strong>设置隐患位置</strong>
            <p v-if="lesson">示例从{{lesson.start.name}}驶向{{lesson.end.name}}，前方 6 米设电气故障。</p>
            <p v-else>{{patrolInputIssue || setupGuide}}</p>
            <button v-if="lesson" type="button" @click="tryLesson">填入示例并试算<AppIcon name="arrowRight" :size="16"/></button>
          </template>
          <template v-else-if="parametersDirty">
            <strong>{{failedTrial?'调整路线或探测条件':patrolProgress[0]}}</strong>
            <p v-if="saveBlocked">{{patrolProgress[1]}}</p>
            <template v-else>
              <p v-if="trialSurvey?.detected_s!=null">第 {{trialSurvey.detected_s}} 秒发现隐患。</p>
              <p v-else>每 {{parameterForm.patrol.sample_period_s}} 秒采样，连续命中 {{parameterForm.patrol.required_hits}} 次后发现隐患。</p>
              <button v-if="!previewMinute" type="button" @click="viewSample">查看采样结果<AppIcon name="eye" :size="16"/></button>
              <button v-else type="button" @click="openPreparationStep(4)">保存并检查</button>
            </template>
          </template>
          <template v-else-if="publishedVersion && validation?.passed!==false">
            <strong>巡检路线已发布</strong>
            <button type="button" :disabled="validating" @click="enterPublishedScene">进入演练 · 创建新场次</button>
          </template>
          <template v-else>
            <strong>巡检路线已保存</strong>
            <button type="button" :disabled="validating" @click="openPreparationStep(4)">前往校验</button>
          </template>
        </section>
        <p v-if="isKitchen && preparationStep===1">厨房案例使用一栋住宅的示例户型，每层最多 8 人；当前容量 {{sourceFloors*8}} 人。</p>
        <div v-if="preparationStep===1" class="atlas-property-group preparation-basics">
          <h3>基本信息</h3>
          <div><label for="resident-count">参演居民数 <span>人</span></label><input id="resident-count" v-model.number="parameterForm.resident_count" type="number" min="1" max="1000" required/></div>
          <div><label for="stair-width">楼梯净宽 <span>米</span></label><input id="stair-width" v-model.number="parameterForm.stair_width" type="number" min=".6" max="3" step=".1" required/></div>
          <div><label for="south-lane-status">当前通道状态</label><select id="south-lane-status" v-model="parameterForm.south_lane_status"><option value="open">畅通</option><option value="restricted">受限</option><option value="blocked">阻断</option></select></div>
          <div><label for="hydrant-status">东侧消火栓</label><select id="hydrant-status" v-model="parameterForm.hydrant_status"><option value="available">可用</option><option value="faulty">故障待替代</option></select></div>
        </div>
        <div v-else-if="isPatrol" class="atlas-property-group patrol-form">

          <h3>1 · 标出隐患</h3>
          <label>隐患类型<select id="fire-source" v-model="parameterForm.hazard_type" @change="changeHazard">
            <option v-for="(label,key) in hazardLabels" :key="key" :value="key" :disabled="key==='kitchen'&&parameterForm.additional_hazards.length>0">{{label}}</option>
          </select></label>
          <p v-if="failedTrial" role="status" class="patrol-warning">{{failedTrial}}</p>
          <label class="patrol-agree"><input v-model="parameterForm.allow_missed_detection" type="checkbox"/>允许将不可观测点位用于漏检训练</label>
          <template v-if="isFacility">
            <label>告警设施<select required :value="parameterForm.hazard_object_id??''" @change="chooseFacility(($event.target as HTMLSelectElement).value)">
              <option disabled value="">在图中或列表中选择</option>
              <option v-for="o in siteFacilities" :key="o.id" :value="o.id">{{o.name}}</option>
            </select></label>
            <template v-if="parameterForm.hazard_type==='kitchen'&&facility">
              <label>隐患楼层<select v-model.number="parameterForm.hazard_floor"><option v-for="i in facility.floors??1" :key="i" :value="i">{{i}} 层</option></select></label>
              <label>室内房间<select v-model="parameterForm.hazard_room"><option v-for="room in facility.rooms" :key="room.key" :value="room.key">{{room.label}}</option></select></label>
              <p>单户分区烟气模型。巡检车通过楼门信号定位楼栋，不能透墙识别室内房间。</p>
            </template>
          </template>
          <template v-else>
          <div class="patrol-coordinate">
            <label v-for="axis in (['x','y'] as const)" :key="axis">{{axis.toUpperCase()}} 坐标（米）
              <input type="number" min="0" max="100" step="any" required :value="parameterForm.ground_point?.[axis]??partialPoint[axis]??''"
                @input.stop="inputCoordinate(axis,$event)" />
            </label>
          </div>
          <div class="patrol-coordinate-actions">
            <button type="button" @click="resetPatrolPoint()">清除点位</button>
            <button type="button" :disabled="!parameterBaseline.ground_point" @click="resetPatrolPoint(true)">还原已保存点位</button>
          </div>
          </template>
          <label>潜伏时间（秒）<input v-model.number="parameterForm.latent_s" type="number" min="0" :max="parameterForm.detection_deadline_s-1" required/></label>
          <label>起火倒计时（秒）<input v-model.number="parameterForm.detection_deadline_s" type="number" min="1" max="600" required/></label>
          <label>发现后处置窗口（秒）<input v-model.number="parameterForm.response_window_s" type="number" min="1" max="600" required/></label>
          <p>开始演练后计时。发现隐患后须在处置时限内核验。</p>
          <details v-if="parameterForm.hazard_type!=='kitchen'">
            <summary>其他室外隐患 · {{parameterForm.additional_hazards.length}} / 3</summary>
            <fieldset v-for="(h,i) in parameterForm.additional_hazards" :key="i" class="patrol-extra">
              <legend>隐患 {{i+2}} · {{h.ground_point.x}}, {{h.ground_point.y}} m</legend>
              <h3>1 · 标出隐患</h3>
          <label>隐患类型<select v-model="h.hazard_type"><option v-for="key in ['electrical','battery','debris']" :key="key" :value="key">{{hazardLabels[key]}}</option></select></label>
              <label>潜伏秒数<input v-model.number="h.latent_s" type="number" min="0" :max="h.detection_deadline_s-1" required/></label>
              <label>起火秒数<input v-model.number="h.detection_deadline_s" type="number" min="1" max="600" required/></label>
              <button type="button" @click="extraIndex=i">重选位置</button>
              <button type="button" @click="removePoint(i)">移除</button>
            </fieldset>
            <button type="button" class="secondary-button" :disabled="!selectedPatrolPoint||parameterForm.additional_hazards.length>=3" @click="extraIndex=parameterForm.additional_hazards.length">点选附加隐患</button>
          </details>
          <h3>2 · 规划路线</h3>
          <label>巡检策略<select v-model="parameterForm.patrol.strategy" @change="updateStrategy"><option value="coverage">路网覆盖</option><option value="loop">循环巡检</option><option value="itinerary">指定点顺序巡检</option></select></label>
          <p>{{parameterForm.patrol.strategy==='coverage'?'遍历可达道路。勾选巡检点会切换为顺序巡检。':parameterForm.patrol.strategy==='loop'?'回到起点后重复巡检。未选点时循环覆盖路网。':'至少勾选一个路口，按顺序沿最短可行路径访问。切回覆盖将清空选点。'}}</p>
          <label>巡检车起点<select v-model="parameterForm.patrol.start_node_id"><option :value="null">微型消防站邻近路口</option><option v-for="node in patrolMap?.nodes??[]" :key="node.id" :value="node.id">{{node.name}}</option></select></label>
          <details ref="routeOptions"><summary>自定义巡检点与初始封路</summary>
            <p>按勾选顺序访问，可调整先后。切到二维图查看编号。封路后会绕行或跳过不可达点。</p>
            <ol class="patrol-order">
              <li v-for="(id,i) in parameterForm.patrol.waypoint_node_ids" :key="id">
                <span>{{i+1}}. {{patrolMap?.nodes.find(n=>n.id===id)?.name || '失效路口'}}</span>
                <button type="button" :disabled="!i" @click="moveWaypoint(i,-1)">上移</button>
                <button type="button" :disabled="i===parameterForm.patrol.waypoint_node_ids.length-1" @click="moveWaypoint(i,1)">下移</button>
                <button type="button" @click="toggleWaypoint(id)">移除</button>
              </li>
            </ol>
            <strong>巡检点 · {{parameterForm.patrol.waypoint_node_ids.length}}</strong>
            <label v-for="node in patrolMap?.nodes??[]" :key="node.id"><input type="checkbox" :checked="parameterForm.patrol.waypoint_node_ids.includes(node.id)" @change.stop="toggleWaypoint(node.id)"/>{{node.name}}</label>
            <strong>初始封路 · {{parameterForm.initial_blocked_edge_ids.length}}</strong>
            <label v-for="edge in patrolMap?.edges??[]" :key="edge.id"><input v-model="parameterForm.initial_blocked_edge_ids" type="checkbox" :value="edge.id"/>封禁 {{edge.name}}{{edge.status==='blocked'?'（底图已封闭）':''}}</label>
          </details>
          <h3>3 · 调整探测条件</h3>
          <p>先用默认值试算。车速越快，两次采样间行驶越远。若连续命中不足，可降低车速、缩短间隔或扩大探测半径。</p>
          <label>巡检车数量<input v-model.number="parameterForm.patrol.vehicle_count" type="number" min="1" max="4" required/></label>
          <label>巡检车速（米/秒）<input v-model.number="parameterForm.patrol.speed_mps" type="number" min=".3" max="5" step="any" required/></label>
          <label>遮挡条件<select v-model="parameterForm.patrol.obstacle_profile"><option value="structures">建筑与固定设施</option><option value="structures_and_vehicles">固定设施及其他巡检车</option></select></label>
          <label>探测半径（米）<input v-model.number="parameterForm.patrol.radius_m" type="number" min="1" max="35" step="any" required/></label>
          <label>探测视场（度）<input v-model.number="parameterForm.patrol.fov_deg" type="number" min="15" max="360" step="any" required/></label>
          <label>采样间隔（演练秒）<input v-model.number="parameterForm.patrol.sample_period_s" type="number" min="1" max="30" required/></label>
          <label>连续有效次数<input v-model.number="parameterForm.patrol.required_hits" type="number" min="1" max="20" required/></label>
          <label>演练开始时间<input id="start-time" v-model="parameterForm.start_time" type="time" required/></label>
          <label>风向与风力<select id="wind-direction" v-model="parameterForm.wind_direction"><option>微风</option><option>东北微风</option><option>北风</option><option>东风</option></select></label>
          <details><summary>信号中断区间 · {{parameterForm.patrol.signal_gaps_s.length}}</summary>
            <fieldset v-for="(gap,i) in parameterForm.patrol.signal_gaps_s" :key="i" class="patrol-extra">
              <label>开始秒<input v-model.number="gap[0]" type="number" min="0" :max="gap[1]-1" required/></label>
              <label>恢复秒<input v-model.number="gap[1]" type="number" :min="gap[0]+1" max="600" required/></label>
              <button type="button" @click="parameterForm.patrol.signal_gaps_s.splice(i,1);handleParameterChange()">移除区间</button>
            </fieldset>
            <button type="button" class="secondary-button" :disabled="parameterForm.patrol.signal_gaps_s.length>=20" @click="parameterForm.patrol.signal_gaps_s.push([0,5]);handleParameterChange()">添加中断区间</button>
          </details>

        </div>
        <div v-else class="atlas-property-group">
          <h3>起火位置</h3>
          <label for="fire-source">{{isKitchen?'起火住宅楼':'充电棚对象'}}</label>
          <select id="fire-source" v-model="parameterForm.fire_source_object_id" :disabled="isSaving || loadingFireSources" aria-describedby="fire-source-help" required>
            <option v-if="!sceneFireSources.some(source=>source.id===parameterForm.fire_source_object_id)" :value="parameterForm.fire_source_object_id" disabled>{{loadingFireSources?'正在读取火点…':'请选择合法火点'}}</option>
            <option v-for="shed in sceneFireSources" :key="shed.id" :value="shed.id">{{shed.name}}</option>
          </select>
          <p id="fire-source-help">{{isKitchen?'选择楼层和厨房后，预览自动切到室内。':'也可点选预览中高亮的充电棚。'}}</p>
          <template v-if="isKitchen">
            <label for="fire-floor">起火楼层</label><select id="fire-floor" v-model.number="parameterForm.fire_floor"><option v-for="floor in sourceFloors" :key="floor" :value="floor">{{floor}} 层</option></select>
            <label for="fire-room">起火厨房</label><select id="fire-room" v-model="parameterForm.fire_room"><option v-for="room in sourceRooms" :key="room.id" :value="room.id">{{room.label}} · 每层容量 {{room.capacity}} 人</option></select>
            <label for="room-door-state">起火房门初始状态</label><select id="room-door-state" v-model="parameterForm.room_door_state"><option value="open">打开 · 人员可通行、烟气交换较快</option><option value="closed">关闭 · 阻断通行、减少烟气交换</option></select>
            <p>关闭房门会影响房内人员撤离，演练中可在「楼内烟气与门控」查看本层人员并调整房门。</p>
          </template>
          <button type="button" class="secondary-button fire-source-undo" :disabled="isSaving || (parameterForm.fire_source_object_id===parameterBaseline.fire_source_object_id && parameterForm.fire_floor===parameterBaseline.fire_floor && parameterForm.fire_room===parameterBaseline.fire_room && parameterForm.room_door_state===parameterBaseline.room_door_state)" @click="undoFireSource"><AppIcon name="refresh" :size="17"/>撤销火点选择</button>
          <div v-if="!loadingFireSources && !sceneFireSources.length"><p role="alert">没有读取到合法{{isKitchen?'住宅楼':'充电棚'}}。可重新读取；若底图缺项，请在地图编辑器补齐。</p><button type="button" class="secondary-button fire-source-undo" @click="loadFireSources(activeScene.id)">重新读取火点</button></div>
          <label for="start-time">起火时间</label><input id="start-time" v-model="parameterForm.start_time" type="time" required/>
          <label for="wind-direction">风向与风力</label><select id="wind-direction" v-model="parameterForm.wind_direction"><option>微风</option><option>东北微风</option><option>北风</option><option>东风</option></select>
        </div>
        <section v-if="preparationStep===1" class="atlas-property-group community-preparation"><h3>社区夜班训练</h3><label for="community-profile">居民与通知规则</label><select id="community-profile" v-model="parameterForm.community_profile"><option value="legacy">沿用当前基础规则</option><option value="night_shift">夜班画像 · 分户通知与有限人手</option></select><template v-if="parameterForm.community_profile==='night_shift'"><p>生成匿名训练住户，包含行动受限、需直接联系与熟睡居民。广播只记录覆盖，收到通知需要现场回执。</p><PopulationProfileEditor :optional-room="isPatrol" :buildings="isKitchen?sceneFireSources:isPatrol?siteBuildings:undefined" :model-value="parameterForm.population_profile" :total="parameterForm.resident_count" :disabled="isSaving" :overlap-count="!isPreviewing&&!previewError?preview?.simulation?.community?.population?.overlap_count:undefined" @update:model-value="value=>{parameterForm.population_profile=value;handleParameterChange()}"/><label for="duty-staff-count">当班值守岗位</label><input id="duty-staff-count" v-model.number="parameterForm.duty_staff_count" type="number" min="1" max="8" required/><label for="simulation-seed">场景种子</label><input id="simulation-seed" v-model.number="parameterForm.simulation_seed" type="number" min="0" max="2147483647" required/><label for="building-release-mode">分批放行方式</label><select id="building-release-mode" v-model="parameterForm.building_release_mode"><option value="shared_corridor">按实时通道条件放行</option><option value="assembly_serial">等待前栋全员到场</option></select><p>用于新场次的压制后分批方案。通道条件模式核对通知、喷水、车辆、负载及接应岗位，再决定是否放行。</p><small>相同人数、空间和种子生成相同画像。修改后保存并新建场次，不改变正在运行的训练。</small></template></section><div class="atlas-property-group"><h3>{{isPatrol?'4 · 试算与保存':'关联与影响'}}</h3>
          <p v-if="isPatrol" class="trial-state"><strong>{{patrolProgress[0]}}</strong> {{patrolProgress[1]}}</p>
          <template v-if="!isPatrol || (preview && !previewError && !isPreviewing && !failedTrial)"><p>{{previewError ? '预览失败，请修复参数后重新计算；暂不显示旧的路径建议。' : preview?.route_advice || '正在计算通道与人员影响…'}}</p><dl><div><dt>风险等级</dt><dd>{{previewError ? '待重新计算' : preview?.risk_level || '—'}}</dd></div><div><dt>烟气等级</dt><dd>{{previewError ? '待重新计算' : preview?.smoke_level || '—'}}</dd></div></dl><small>{{preview?.explanation}}</small></template></div><button class="primary-button" :disabled="saveBlocked">{{isSaving?'保存中…':'保存场景参数'}}</button>
       </form>
       <template v-else-if="preparationStep===3"><h2>处置任务</h2><p>{{taskTrigger}}触发{{isPatrol?'核查':'处置'}}任务。</p><button id="scenario-tasks" class="secondary-button" type="button" :disabled="isSaving || parametersDirty" @click="repairTasks">{{isSaving?'正在补齐…':'补齐案例标准处置任务'}}</button><DecisionEditor :trigger-condition="taskTrigger" :api-base-url="apiBaseUrl" :access-token="accessToken" :key="activeScene.id+'-'+activeVersion?.version_number" :scene-id="activeScene.id" @close="openPreparationStep(1)"/></template>
       <ScenePublishPanel v-else :patrol="isPatrol" :validation="validation" :validating="validating" @validate="validateCurrent" :api-base-url="apiBaseUrl" :access-token="accessToken" :key="activeScene.id+'-'+activeVersion?.version_number" :scene-id="activeScene.id" :scene-status="activeScene.status" :version-number="activeVersion?.version_number ?? 0" @published="handlePublished" @locate="locateIssue">
         <template #summary>
           <dl class="release-summary">
             <div v-if="isPatrol"><dt>巡检配置</dt><dd>{{parameterForm.patrol.vehicle_count}} 辆车 · {{1+parameterForm.additional_hazards.length}} 处隐患</dd></div>
             <div v-else><dt>起火位置</dt><dd>{{loadingFireSources?'读取中…':selectedSourceName}}<template v-if="isKitchen"> · {{parameterForm.fire_floor}} 层{{sourceRooms.find(room=>room.id===parameterForm.fire_room)?.label}}</template></dd></div>
             <div><dt>{{isPatrol?'巡检开始':'起火时间'}}</dt><dd>{{parameterForm.start_time}} · {{parameterForm.wind_direction}}</dd></div>
             <div><dt>参演居民</dt><dd>{{parameterForm.resident_count}} 人</dd></div>
             <div v-if="preview?.simulation.road_network && !previewError"><dt>疏散出口</dt><dd>{{preview.simulation.road_network.nodes.filter(n=>n.is_exit).length}} 个</dd></div>
             <div v-if="preview?.simulation.vehicles && !previewError"><dt>应急车辆</dt><dd>{{preview.simulation.vehicles.length}} 辆</dd></div>
           </dl>
         </template>
         <template #enter>
           <button v-if="publishedVersion && activeCanRun && validation?.passed!==false" type="button" class="primary-button" :disabled="validating || isSaving" @click="enterPublishedScene">
             进入演练 · 创建新场次<AppIcon name="arrowRight" :size="18"/>
           </button>
         </template>
       </ScenePublishPanel>
      </aside>
    </section>
    <footer v-if="activeScene && activeCanRun" class="atlas-preparation__validation" :class="{'patrol-progress':isPatrol}">
      <div class="preparation-feedback" role="status">
        <template v-if="isPatrol">
          <strong>{{patrolProgress[0]}}</strong><p v-if="patrolProgress[1]">{{patrolProgress[1]}}</p>
        </template>
        <template v-else>
          <AppIcon :name="!previewError && (validation?.passed ?? publishedVersion)?'check':'inspect'" :size="21"/>
          <strong>场景校验</strong><span>{{validationSummary}}</span>
          <p v-if="validation?.issues[0] && preparationStep!==4">{{validation.issues[0]}}</p>
        </template>
      </div>
      <button v-if="isPatrol && !patrolMap && !loadingFireSources" type="button" @click="loadFireSources(activeScene.id)">重新加载底图</button>
      <button v-else-if="isPatrol && previewError && !patrolInputIssue && !isPreviewing" type="button" @click="loadPreview(activeScene.id)">重试试算</button>
      <button v-else-if="isPatrol && publishedVersion && !previewIsDraft && preparationStep!==4 && validation?.passed!==false" type="button" :disabled="validating || isSaving" @click="enterPublishedScene">创建演练场次</button>
      <button v-else-if="isPatrol && preparationStep<3 && !previewIsDraft" type="button" :disabled="validating || isSaving" @click="openPreparationStep(4)">前往校验与发布</button>
      <button v-else-if="!isPatrol && publishedVersion && previewError" type="button" :disabled="isPreviewing" @click="loadPreview(activeScene.id,false)">重试预览<AppIcon name="refresh" :size="17"/></button>
      <button v-else-if="!isPatrol && preparationStep!==4 && !publishedVersion && !parametersDirty" type="button" :disabled="validating || isSaving" @click="validateCurrent">{{validating?'校验中…':'运行校验'}}<AppIcon name="inspect" :size="17"/></button>
      <nav class="preparation-navigation" aria-label="步骤导航">
        <button v-if="preparationStep>0" type="button" :disabled="isSaving" @click="openPreparationStep(preparationStep-1)">
          <AppIcon name="back" :size="17"/>上一步
        </button>
        <button v-if="preparationStep<4" class="preparation-next" type="button" :disabled="nextStepBlocked" @click="openPreparationStep(preparationStep+1)">
          {{isSaving?'保存中…':preparationStep===2 && parametersDirty?'保存并继续':'下一步'}} · {{preparationSteps[preparationStep+1][0]}}<AppIcon name="arrowRight" :size="17"/>
        </button>
      </nav>
    </footer>
    <ul v-if="preparationStep!==4 && validation && !validation.passed" class="configuration-issues"><li v-for="issue in validation.issue_details" :key="issue.key"><span>{{issue.message}}</span><button type="button" @click="locateIssue(issue)">定位修改<AppIcon name="arrowRight" :size="18"/></button></li></ul>
    </template>
    <UiConfirmDialog :open="discardConfirmationOpen" title="放弃未保存参数" :description="isComposer?'继续离开将丢弃本次未保存的布置。':'当前三维试算尚未写入场景版本。继续离开将丢弃这些参数修改。'" confirm-label="放弃修改" danger @cancel="cancelDiscard" @confirm="confirmDiscard"/>
  </main>
</template>
<style scoped>
.atlas-preparation__heading .status-badge{border-radius:4px;padding:4px 9px;white-space:nowrap;background:#eae7df;color:#605841;font-size:14px}
.atlas-preparation__heading .status-badge[data-status="published"]{color:var(--action-primary);background:#dfefe6}
.atlas-preparation__breadcrumb{overflow-wrap:anywhere}
@media(min-width:1181px) {
  .atlas-preparation:not(.has-map-preparation) .atlas-preparation__workspace{padding:0 0 16px}
  .atlas-preparation__heading{padding-inline:var(--workspace-edge)}
  .atlas-preparation__validation{margin:0 var(--workspace-edge) 14px}
  .atlas-preparation__inspector:has(.publish-panel){padding-top:0}
}
.release-summary{display:grid;gap:10px;margin:16px 0 0}
.release-summary>div{display:flex;align-items:baseline;justify-content:space-between;gap:12px}
.release-summary dt{color:var(--text-secondary);white-space:nowrap}
.release-summary dd{margin:0;text-align:right;font-weight:600;overflow-wrap:anywhere}
.atlas-preparation__step>span{min-width:0}
.atlas-preparation__step small{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.atlas-preparation__validation{min-width:0;flex-wrap:wrap;padding-block:8px}
.preparation-feedback,.preparation-navigation{display:flex;align-items:center;gap:12px;min-width:0;flex-wrap:wrap}
.preparation-feedback{flex:1 1 260px}
.preparation-feedback span{color:var(--action-primary)}
.preparation-feedback p{min-width:140px;overflow-wrap:anywhere}
.preparation-navigation{margin-inline-start:auto;justify-content:flex-end}
.atlas-preparation__validation button{min-height:44px;color:var(--action-primary);font:inherit;font-weight:600}
.atlas-preparation__validation .preparation-next{background:var(--action-primary);color:white;border-radius:var(--radius-sm);padding-inline:16px}
.atlas-preparation__validation button:disabled{cursor:default;opacity:.55}
@media(max-width:640px){
  .atlas-preparation__validation{margin-inline:12px;padding-inline:12px}
  .preparation-navigation{gap:6px}
  .atlas-preparation__validation .preparation-next{padding-inline:10px}
}
.patrol-progress{margin-block:10px;min-height:60px}
.patrol-progress p,.atlas-property-group.patrol-form :is(p,label),.atlas-property-group p.trial-state{font-size:14px;line-height:1.6;color:#435951}
.patrol-progress strong{color:#175c48}
.patrol-progress button,.patrol-order button{min-height:44px;color:#13604e;font-size:15px;font-weight:600}
.patrol-order{list-style:none;padding:0}
.patrol-order li{display:flex;align-items:center;border-bottom:1px solid var(--atlas-line);font-size:14px}
.patrol-order span{flex:1;overflow-wrap:anywhere}
.patrol-order button{border:0;background:none;padding:0 6px}
.patrol-form summary{cursor:pointer;padding:12px 0;font-weight:600}
.patrol-form details{border-block:1px solid var(--atlas-line)}
.patrol-form details>label{justify-content:flex-start}
.atlas-property-group.patrol-form{margin-top:10px;padding-top:0}
.atlas-preparation__heading{flex-wrap:wrap}
.atlas-preparation__heading>div{margin-left:0}
.atlas-preparation__heading .status-badge{margin-right:auto}
@media(max-width:800px){.atlas-preparation__heading{gap:8px}.atlas-preparation__heading button{padding:0 10px}.atlas-preparation__heading>div{width:100%}.atlas-preparation__heading>div button{flex:1}}

.patrol-setup-controls{display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:8px 14px;background:#112e2b}
.patrol-setup-controls button,.patrol-extra button{font:inherit;padding:6px 10px;background:transparent;border:1px solid #76948e;color:inherit;border-radius:6px;cursor:pointer}
.patrol-setup-controls button{color:#d6f5eb}
.patrol-setup-controls>span{margin-right:auto;font-size:14px;color:#f5ca89}
.patrol-setup-controls strong{color:#e5faf4}
.patrol-designer:fullscreen{height:100dvh!important;width:100vw!important;box-sizing:border-box;border-radius:0}
.patrol-designer .patrol-map{flex:1;max-height:none;min-height:0}
.patrol-designer .patrol-alt-guide{margin:0;padding:8px 14px;color:#cee8e2}
.patrol-designer .atlas-preparation__preview-time{padding:5px 14px;min-height:40px}
.atlas-property-group.patrol-form>label:not(.patrol-agree),.patrol-extra label{display:grid;grid-template-columns:minmax(90px,1fr) minmax(128px,1.14fr);gap:8px;align-items:center;margin:10px 0;line-height:1.4}
.patrol-form label :is(select,input:not([type=checkbox])){min-width:0;max-width:100%;width:100%;height:40px;box-sizing:border-box;padding-inline:8px}
.patrol-form .patrol-coordinate,.patrol-form .patrol-coordinate-actions{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px}
.patrol-coordinate label{display:grid;gap:5px;margin:4px 0}
.patrol-coordinate-actions button{border:0;background:none;text-decoration:underline;text-underline-offset:4px;padding:7px 0;color:#176257}
.patrol-coordinate-actions button:disabled{opacity:.55}
.patrol-form .patrol-agree,.patrol-form details label:has(input[type=checkbox]){display:flex;gap:8px;align-items:center;justify-content:flex-start}
.patrol-form .patrol-warning{color:#874013;border-left:3px solid #ae6624;padding:8px 10px;background:#fff3dd}
.patrol-form details{padding:10px 0;border-block:1px solid var(--border-default);margin:12px 0}
.patrol-form summary{cursor:pointer;font-weight:600}
.patrol-form h3{margin-top:20px}
@media (max-height:820px) and (min-width:1000px){
  .patrol-setup-controls{padding-block:4px}
  .patrol-setup-controls button{padding:4px 10px}
  .patrol-designer .atlas-preparation__preview-time{min-height:34px;padding-block:2px}
}
.patrol-extra{min-width:0;margin:10px 0;border:1px solid var(--border-default);padding:10px;display:grid;gap:6px}
.atlas-property-group details>label{margin-block:8px;display:flex;gap:8px;align-items:center}
.atlas-property-group input[type=checkbox]{flex:0 0 18px;width:18px;height:18px}

.atlas-preparation__new-scene{display:flex;align-items:center;justify-content:center;gap:8px;min-height:44px;font-size:16px;border:1px solid var(--border-default);border-radius:var(--radius-sm)}
.atlas-preparation__steps>.atlas-preparation__new-scene::after{display:none}.scenario-unavailable{min-width:0}.scenario-unavailable p{font-size:16px}.scenario-unavailable button{width:100%;min-height:44px;margin-block:8px;white-space:normal}
.atlas-preparation .atlas-scene-empty {
  overflow:auto; min-height:0; max-width:1320px; margin:0 auto 18px; padding:clamp(8px,2vw,28px) var(--workspace-edge);
}
.atlas-scene-empty h2 { font:700 clamp(24px,2.2vw,34px)/1.3 var(--atlas-display); margin:0 0 18px; }
.atlas-scene-empty .case-composer { display:grid; align-items:start; grid-template-columns:minmax(0,1.02fr) minmax(0,1fr); gap:clamp(18px,2.3vw,36px); }
.case-composer__preview { overflow:hidden; border-radius:14px; border:1px solid #c8d4cb; background:#fffdf8; }
.template-photo { height:clamp(185px,32dvh,336px); background:#122f23; }
.case-composer__form { display:grid; gap:14px; padding:clamp(16px,1.7vw,28px); }
.case-composer__form label { font-weight:600; font-size:var(--ui-label-size); }
.case-composer__form label input { min-width:0; font-weight:400; width:100%; background:#fff; font-size:var(--ui-body-size); border-radius:8px; min-height:46px; }
.case-composer__form p { margin:0; font-size:var(--ui-meta-size); color:var(--text-secondary); line-height:1.65; }
.case-composer__form button { display:flex; align-items:center; justify-content:center; gap:8px; min-height:46px; padding:9px; border-radius:8px; font-size:var(--ui-label-size); }
.case-composer__links { display:flex; flex-wrap:wrap; gap:10px; }
.case-composer__links button { flex:1 0 auto; }
@media(max-width:820px) {
  .atlas-scene-empty .case-composer { grid-template-columns:1fr; }
  .case-composer__links button { font-size:14px; }
  .template-photo { height:clamp(145px,34vw,255px); }
}
.configuration-location{padding:12px;border:1px solid var(--border-default);color:var(--text-secondary);font-size:16px;line-height:1.6}.configuration-issues{padding:16px 28px;list-style:none;margin:0}.configuration-issues li{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;padding:12px 0;border-bottom:1px solid var(--border-default);font-size:16px}.configuration-issues button{display:flex;align-items:center;gap:8px;min-height:44px;padding:8px 12px;font:inherit;color:var(--text-primary);background:var(--surface-panel);border:1px solid var(--border-default);border-radius:var(--radius-sm)}
.patrol-coach{margin:16px 0;padding:16px;background:#e1eee6;border-radius:10px;color:#163e33}
.patrol-coach strong{display:block;font-size:17px}
.patrol-coach p{font-size:15px;line-height:1.65;margin:6px 0;color:#36584c}
.patrol-coach button,.patrol-alt-guide button{display:inline-flex;align-items:center;justify-content:center;gap:8px;border:0;background:#145647;color:white;font:inherit;font-weight:600;border-radius:6px;padding:8px 12px;min-height:44px}
.patrol-coach button{margin-top:6px}
.patrol-designer .patrol-alt-guide{display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:6px 14px;background:#ecf2e8;color:#163e33;font-size:15px;line-height:1.45}
.patrol-designer .patrol-map{background-color:#e5eee4;background-image:radial-gradient(#bccfc3 1px,transparent 1px);background-size:16px 16px;border-radius:0}
.patrol-designer .atlas-preparation__preview-time{font-size:14px;min-height:44px}
.patrol-setup-controls button{min-height:40px}
@media(max-width:650px){.patrol-designer.atlas-preparation__canvas{height:540px}.patrol-designer .patrol-alt-guide{font-size:14px}.patrol-setup-controls{gap:6px;padding:6px}.patrol-setup-controls button{padding:5px 8px;font-size:14px}}
</style>
