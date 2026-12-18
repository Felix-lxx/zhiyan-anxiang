<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { createApiClient } from '../api/client'
import type { Simulation } from '../domain/drill'
import { surveyLabels, type SurveyProjection, type SurveySite } from '../domain/patrol'
import PatrolMap from './PatrolMap.vue'

const props = defineProps<{simulation:Simulation;drillId:string;apiBaseUrl:string;accessToken:string;at:number;historical?:boolean}>()
const emit = defineEmits<{seek:[at:number];focus:[x:number,y:number]}>()
const api=createApiClient(props.apiBaseUrl,()=>props.accessToken)
const instructor=ref(false), privateEvidence=ref<SurveyProjection|null>(null), failure=ref('')
const survey=computed(()=>privateEvidence.value??props.simulation.patrol)
const site=computed<SurveySite|null>(()=>{
  const roads=props.simulation.road_network
  if(!roads||!props.simulation.patrol?.objects||!survey.value)return null
  function nodeAt(point:{x:number;y:number}){return roads?.nodes.find(node=>node.x===point.x&&node.y===point.y)?.id??''}
  return {bounds_m:survey.value.bounds_m,objects:props.simulation.patrol.objects,nodes:roads.nodes,
    edges:roads.edges.map(edge=>({...edge,start_node_id:edge.start_node_id??nodeAt(edge.start),end_node_id:edge.end_node_id??nodeAt(edge.end)}))}
})
const sample=computed(()=>survey.value?.last_sample)
const coverage=computed(()=>survey.value?.eligible_m2?`${(survey.value.covered_m2/survey.value.eligible_m2*100).toFixed(1)}%`:'—')
const reasons:Record<string,string>={hit:'本次命中',occluded:'被遮挡',out_of_range:'超出量程',out_of_view:'超出视场',signal_missing:'信号缺失'}
let controller:AbortController|undefined
async function readEvidence(){
  controller?.abort();failure.value=''
  if(!instructor.value){privateEvidence.value=null;return}
  const request=new AbortController();controller=request
  try{
    const path=`/drills/${props.drillId}/patrol/evidence`+(props.historical?`?at_seconds=${props.at}`:'')
    const report=await api.get<SurveyProjection>(path,{signal:request.signal})
    if(!request.signal.aborted)privateEvidence.value=report
  }catch(cause){if(!request.signal.aborted){privateEvidence.value=null;failure.value=cause instanceof Error?cause.message:'巡检证据读取失败。'}}
}
watch(instructor,()=>void readEvidence())
watch(()=>props.drillId,()=>{instructor.value=false;privateEvidence.value=null;controller?.abort()})
watch(()=>[props.historical,props.historical?props.at:props.simulation.patrol?.last_sample?.sequence],()=>{
  if(props.historical)privateEvidence.value=null
  if(instructor.value)void readEvidence()
})
onBeforeUnmount(()=>controller?.abort())
</script>

<template>
  <section v-if="survey&&site" class="survey-panel" aria-label="全区巡检证据">
    <h3>全区巡检</h3>
    <p>{{surveyLabels[survey.state]}} · 截止 {{survey.deadline_s}} 秒<span v-if="['ready','surveying'].includes(survey.state)"> · 剩余 {{Math.max(0,survey.deadline_s-at)}} 秒</span></p>
    <PatrolMap :site="site" :survey="survey" :at="at"/>
    <p>累计覆盖 {{survey.covered_m2}} / {{survey.eligible_m2??'—'}} 平方米 · {{coverage}} · 路线版本 {{survey.route_revision}}</p>
    <p>实线为已行驶路线，虚线为后续路线。青色面积来自服务端最近一次采样。</p>
    <label class="survey-panel__consent"><input v-model="instructor" type="checkbox"/>显示教员对照证据</label>
    <p v-if="instructor&&survey.state==='surveying'">教员对照 · 尚未被车确认</p>
    <p v-if="failure" role="alert">{{failure}}</p>
    <p v-if="sample">第 {{sample.at}} 秒 · 事件 #{{sample.sequence}}<template v-if="sample.reason"> · {{reasons[sample.reason]??sample.reason}} · {{sample.distance_m?.toFixed(2)}} 米 · 连续 {{sample.consecutive_hits}}/{{sample.required_hits}}</template></p>
    <p v-if="sample?.first_blocker_id">首个遮挡物 {{site.objects.find(o=>o.id===sample?.first_blocker_id)?.name??sample.first_blocker_id}}</p>
    <div class="survey-panel__actions"><button type="button" v-if="survey.target_xy_m" @click="emit('focus',...survey.target_xy_m)">定位隐患</button>
      <button type="button" v-if="survey.detected_s!==null" @click="emit('seek',Math.max(0,survey.detected_s-10))">回看发现前 10 秒</button>
      <button type="button" v-if="survey.ignited_s!==null" @click="emit('seek',survey.ignited_s)">回看超时起火</button></div>
    <label v-if="instructor&&survey.samples.length">逐次采样
      <select :value="sample?.at" @change="emit('seek',Number(($event.target as HTMLSelectElement).value))"><option v-for="item in survey.samples" :key="item.sequence" :value="item.at">第 {{item.at}} 秒 · #{{item.sequence}} · {{reasons[item.reason??'']}}</option></select>
    </label>
  </section>
</template>

<style scoped>
.survey-panel{display:grid;gap:8px;padding:12px;min-width:0;font-size:14px;line-height:1.55}.survey-panel h3,.survey-panel p{margin:0}.survey-panel__consent{display:flex;align-items:center;gap:9px;min-height:44px}.survey-panel__consent input{width:20px;height:20px}.survey-panel__actions{display:flex;gap:8px;flex-wrap:wrap}.survey-panel select{max-width:100%;min-height:44px}
</style>
