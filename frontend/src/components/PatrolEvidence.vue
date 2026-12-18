<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { createApiClient } from '../api/client'
import type { Simulation } from '../domain/drill'
import { attachEvidence, observationAt, reasonLabels, surveyLabels, hazardLabels, type InstructorEvidence,
  type SurveyProjection, type SurveySite, type SurveyVehicle } from '../domain/patrol'
import PatrolMap from './PatrolMap.vue'

const props=defineProps<{
  simulation:Simulation;drillId:string;apiBaseUrl:string;accessToken:string;at:number;historical?:boolean
  maxAt:number;canResume?:boolean;finalPatrol?:SurveyProjection
}>()
const emit=defineEmits<{
  seek:[at:number];focus:[x:number,y:number];view:[mode:'director'|'overview'|'robot',car:string]
  evidence:[survey:SurveyProjection|null];resume:[]
}>()
const api=createApiClient(props.apiBaseUrl,()=>props.accessToken)
const instructor=ref(false),report=shallowRef<InstructorEvidence|null>(null),failure=ref('')
const carId=ref('R-01'),hazardId=ref('')
const verified=computed(()=>instructor.value?attachEvidence(props.simulation.patrol,report.value,props.drillId,props.at,hazardId.value):null)
const survey=computed(()=>verified.value??props.simulation.patrol)
const site=computed<SurveySite|null>(()=>{
  const roads=props.simulation.road_network
  if(!roads||!props.simulation.patrol?.objects||!survey.value)return null
  function nodeAt(point:{x:number;y:number}){return roads?.nodes.find(node=>node.x===point.x&&node.y===point.y)?.id??''}
  return {bounds_m:survey.value.bounds_m,objects:props.simulation.patrol.objects,nodes:roads.nodes,
    edges:roads.edges.map(edge=>({...edge,start_node_id:edge.start_node_id??nodeAt(edge.start),end_node_id:edge.end_node_id??nodeAt(edge.end)}))}
})
const fleet=computed<SurveyVehicle[]>(()=>survey.value?.vehicles??(survey.value?[{...survey.value,robot_id:'R-01'}]:[]))
const car=computed(()=>fleet.value.find(item=>item.robot_id===carId.value)??fleet.value[0])
const sample=computed(()=>car.value?.last_sample)
const coverage=computed(()=>survey.value?.eligible_m2?(survey.value.covered_m2/survey.value.eligible_m2*100).toFixed(1)+'%':'—')
const hazard=computed(()=>survey.value?.hazards?.find(h=>h.id===hazardId.value)??survey.value?.hazards?.find(h=>h.state===survey.value?.state)??survey.value)
const deadline=computed(()=>hazard.value?.response_due_s??hazard.value?.deadline_s??0)
const incident=computed(()=>props.finalPatrol?.hazards?.find(h=>h.id===hazardId.value)??props.finalPatrol??hazard.value)
const interval=computed(()=>survey.value?.sample_period_s??1)
const nextSample=computed(()=>((sample.value?.at??-interval.value)+interval.value))
const previousSample=computed(()=>Math.floor((props.at-1)/interval.value)*interval.value)
const samples=computed(()=>verified.value?.samples.filter(s=>!s.robot_id||s.robot_id===carId.value).map(s=>observationAt(s,hazardId.value))??[])
const reasons=computed(()=>{
  const counts=new Map<string,number>()
  for(const item of samples.value){
    if(!item.reason||item.counting===false)continue
    counts.set(item.reason,(counts.get(item.reason)??0)+1)
  }
  return [...counts.entries()].sort((a,b)=>b[1]-a[1])
})
const latestHit=computed(()=>samples.value.filter(s=>s.hit&&s.counting!==false).slice(-1)[0]?.at)
let controller:AbortController|undefined
async function readEvidence(){
  controller?.abort()
  failure.value=''
  if(!instructor.value){report.value=null;return}
  const request=new AbortController()
  controller=request
  try{
    const path='/drills/'+props.drillId+'/patrol/evidence?at_seconds='+props.at
    const result=await api.get<InstructorEvidence>(path,{signal:request.signal})
    if(!request.signal.aborted)report.value=result
  }catch(cause){
    if(!request.signal.aborted){report.value=null;failure.value=cause instanceof Error?cause.message:'巡检证据读取失败。'}
  }
}
function mode(privateView:boolean){
  instructor.value=privateView
  emit('view','director',carId.value)
}
watch(verified,value=>emit('evidence',value),{flush:'sync'})
watch(()=>props.drillId,()=>{instructor.value=false;report.value=null;controller?.abort();carId.value='R-01';hazardId.value=''})
watch([instructor,()=>props.at,()=>props.simulation.patrol?.last_sample?.sequence,()=>props.simulation.patrol?.state,
  ()=>props.simulation.patrol?.route_revision],()=>void readEvidence())
onBeforeUnmount(()=>{controller?.abort();emit('evidence',null)})
</script>

<template>
  <section v-if="survey&&site&&car&&hazard" class="survey-panel" aria-label="全区巡检证据">
    <div class="survey-status"><strong>{{surveyLabels[hazard.state]}}</strong>
      <span v-if="['ready','surveying','detected'].includes(hazard.state)">{{hazard.state==='detected'?'待核验':'距起火'}} {{Math.max(0,deadline-at)}} s</span>
      <span v-else>发现时限 {{hazard.deadline_s}} s</span>
    </div>
    <nav aria-label="巡检视角">
      <button :aria-pressed="!instructor" @click="mode(false)">正常演练</button>
      <button :aria-pressed="instructor" @click="mode(true)">导演视角</button>
      <button @click="emit('view','robot',carId)">跟车</button>
      <button @click="emit('view','overview',carId)">鸟瞰</button>
    </nav>
    <p v-if="instructor" class="survey-private">教员对照 · {{verified?'显示隐患真值，导航不读取目标':'正在核对当前采样…'}}</p>
    <p v-if="failure" role="alert">{{failure}}</p>
    <div v-if="fleet.length>1||Number(survey.hazards?.length)>1" class="survey-select">
      <label v-if="fleet.length>1">车辆 <select v-model="carId"><option v-for="v in fleet" :key="v.robot_id">{{v.robot_id}}</option></select></label>
      <label v-if="survey.hazards&&survey.hazards.length>1">隐患 <select v-model="hazardId">
        <option value="">优先事件</option>
        <option v-for="(h,i) in survey.hazards" :key="h.id" :value="h.id">{{i+1}} · {{h.type?hazardLabels[h.type]:surveyLabels[h.state]}}</option>
      </select></label>
    </div>
    <div class="survey-grid">
      <div><small>{{car.robot_id}} · {{car.automatic===false?'人工任务':'自主巡检'}}</small><b>{{car.speed_mps?.toFixed(1)??'—'}} m/s</b></div>
      <div><small>实时坐标 / 米</small><b>{{car.sensor_xy_m.map(v=>v.toFixed(1)).join(', ')}}</b></div>
      <div><small>识别进度</small><b>{{sample?.counting===false?'已截止':(sample?.consecutive_hits??0)+' / '+(survey.required_hits??sample?.required_hits??'—')}}</b></div>
      <div><small>全队累计覆盖</small><b>{{survey.covered_m2}} m²</b></div>
      <div><small>剩余可巡区域</small><b>{{survey.blind_m2??(survey.eligible_m2!==null?survey.eligible_m2-survey.covered_m2:'—')}} m²</b></div>
      <div><small>去重覆盖率</small><b>{{coverage}}</b></div>
    </div>
    <p>量程 {{survey.radius_m??sample?.radius_m??'—'}} m · {{survey.fov_deg??sample?.fov_deg??'—'}}° · 路线 v{{car.route_revision}} · 每 {{interval}} 秒采样</p>
    <p v-if="car.route_notice" role="status">{{car.route_notice}}</p>
    <button v-if="car.robot_id==='R-01'&&car.automatic===false&&canResume&&!historical" @click="emit('resume')">结束人工任务，恢复自主巡检</button>
    <PatrolMap :site="site" :survey="survey" :at="at"/>
    <div class="survey-legend"><span>理论</span><span>有效</span><span>遮挡</span><span>识别</span><span>确认</span></div>
    <p class="survey-hint">实线为已走路线，虚线为后续路线。圆环标记采样点，射线固定在采样时的位置。</p>
    <template v-if="sample">
      <strong>第 {{sample.at}} 秒 · 采样 #{{sample.sequence}} <span v-if="sample.reason">· {{reasonLabels[sample.reason]??sample.reason}}</span></strong>
      <p>采样坐标 {{sample.sensor_xy_m.map(v=>v.toFixed(2)).join(', ')}} m · 航向 {{sample.heading_deg.toFixed(1)}}°<template v-if="sample.distance_m!=null"> · 距离 {{sample.distance_m.toFixed(2)}} m</template></p>
      <p v-if="sample.first_blocker_id">首个遮挡物 {{site.objects.find(o=>o.id===sample?.first_blocker_id)?.name??sample.first_blocker_id}} <span v-if="sample.first_intersection_xy_m">· 交点 {{sample.first_intersection_xy_m.map(v=>v.toFixed(2)).join(', ')}}</span></p>
    </template>
    <p v-if="hazard.accuracy">{{hazard.accuracy}}</p>
    <p v-if="reasons.length">本车判定期 · {{reasons.map(([key,count])=>(reasonLabels[key]??key)+' '+count+' 次').join('，')}}</p>
    <div class="survey-actions">
      <button v-if="hazard.target_xy_m" @click="emit('focus',...hazard.target_xy_m)">定位隐患</button>
      <button v-if="incident?.detected_s!=null" @click="emit('seek',incident.detected_s)">回放发现瞬间</button>
      <button v-if="incident?.ignited_s!=null" @click="emit('seek',incident.ignited_s)">回放超时起火</button>
      <button v-if="latestHit!=null" @click="emit('seek',latestHit)">最后一次命中</button>
    </div>
    <div class="survey-select">
      <button :disabled="previousSample<0" @click="emit('seek',previousSample)">上次采样</button>
      <label v-if="samples.length"><select aria-label="逐次采样" :value="sample?.at" @change="emit('seek',Number(($event.target as HTMLSelectElement).value))"><option v-for="item in samples" :key="item.sequence" :value="item.at">{{item.at}} s · {{reasonLabels[item.reason??'']}} {{item.counting!==false?item.consecutive_hits:''}}</option></select></label>
      <button :disabled="nextSample>Math.min(maxAt,survey.deadline_s)" @click="emit('seek',nextSample)">下次采样</button>
    </div>
  </section>
</template>

<style scoped>
.survey-panel{display:grid;gap:10px;min-width:0;padding:8px 4px 22px;font-size:14px;line-height:1.5;font-variant-numeric:tabular-nums}
.survey-panel p{margin:0;overflow-wrap:anywhere}
.survey-status,.survey-panel nav,.survey-actions,.survey-select,.survey-legend{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.survey-status,.survey-legend,.survey-select{justify-content:space-between}
.survey-status strong{font-size:18px}
.survey-status span,.survey-private{color:#ffcf86}
.survey-panel button,.survey-panel select{font:inherit;min-height:36px;border:1px solid #507774;border-radius:7px;padding:5px 9px;color:inherit;background:#163331;cursor:pointer}
.survey-panel button:is(:hover,[aria-pressed=true]){color:#e4fff9;background:#23594d;border-color:#73c1ae}
.survey-panel button:disabled{opacity:.46;cursor:default}
.survey-panel nav button{flex:1 0 auto}
.survey-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px 6px;padding:12px 8px;background:#4889811c;border:1px solid #5c827951;border-radius:9px}
.survey-grid div{display:grid;gap:2px}
.survey-grid small,.survey-hint{font-size:13px;color:#acc8c3}
.survey-grid b{font-size:15px}
.survey-panel :deep(.patrol-map){height:clamp(190px,30vh,308px);min-height:0}
.survey-legend span:before{content:'';display:inline-block;border-radius:50%;width:9px;height:9px;margin-right:4px;background:#75aeff}
.survey-legend span:nth-child(2):before{background:#5fdd9e}
.survey-legend span:nth-child(3):before{background:#9ba3ae}
.survey-legend span:nth-child(4):before{background:#ffdf66}
.survey-legend span:nth-child(5):before{background:#ff6455}
</style>
