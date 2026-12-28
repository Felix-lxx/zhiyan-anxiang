<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import type { ApiClient } from '../api/client'
import { sendCommand } from '../api/commands'
import type { Scene } from '../domain/models'
import { address, areaKind, fireKind, newLayout, previewPeople, roomOrigin, title, type Incident, type Layout } from '../domain/mapDirector'
import { surveyMapView, type SurveySite } from '../domain/patrol'
import AppIcon from './AppIcon.vue'
import DigitalTwinArena from './DigitalTwinArena.vue'
import MapBoard from './MapBoard.vue'

const props=defineProps<{
  api:ApiClient;communityId:string;templateId:string;scenes:Scene[];scene:Scene|null
}>()
const emit=defineEmits<{
  dirty:[value:boolean];saving:[value:boolean];saved:[value:Scene];open:[sceneId:string,drillId:string]
  switch:[id:string];classic:[];fresh:[];map:[]
}>()
type MapSite=SurveySite & {community_version_id:string}
const site=shallowRef<MapSite>()
const getLayout=(scene:Scene|null)=>({...newLayout(),...scene?.versions[scene.versions.length-1]?.parameters}) as Layout
const layout=shallowRef<Layout>(getLayout(props.scene))
const original=ref(JSON.stringify(layout.value))
const originalName=props.scene?.name??'自定义演练 '+String(props.scenes.length+1).padStart(2,'0')
const name=ref(originalName)
const dirty=computed(()=>JSON.stringify(layout.value)!==original.value||(!props.scene&&name.value!==originalName))
const board=ref<InstanceType<typeof MapBoard>|null>(null)
const arena=ref<InstanceType<typeof DigitalTwinArena>|null>(null)
const flat=ref(false),loading=ref(false),saving=ref(false),issue=ref(''),result=ref('')
const opening=computed(()=>layout.value.placements.filter(p=>!p.at_s))
const closureIds=computed(()=>[...new Set(opening.value.flatMap(p=>p.kind==='block'||p.kind==='burnout'?p.edge_ids:[]))].sort().join(','))
const survey=computed(()=>site.value?surveyMapView(site.value,layout.value.start_time,closureIds.value.split(',')):null)
const ground=computed(()=>{
  const view=survey.value
  if(!view||!site.value)return null
  // A local preview of opening conditions. Scheduled incidents stay dormant.
  const events=opening.value.filter(p=>!['block','elder','reopen'].includes(p.kind)).map((p,i)=>({
    ...p,id:['preview',i,p.kind,p.object_id,p.x,p.y,p.break_type].join('-'),
    title:title(p),location:address(p,site.value!),origin:roomOrigin(p,site.value!),affected_ids:[],
    radius_m:areaKind(p.kind)?p.radius_m:0,task_id:'',resolved:false,
  } satisfies Incident))
  const sources=events.flatMap(e=>fireKind(e.kind)?[{hazard_id:e.id,origin:e.origin,
    intensity:e.intensity,smoke_radius:7,heat_seconds:.4,
    burn_radius:e.kind==='explosion'?2.2:1.08,flame_radius:e.kind==='explosion'?2.2:1.08}]:[])
  const interrupted=events.some(e=>e.kind==='burnout'&&e.break_type==='power')
  const people=previewPeople(opening.value,site.value)
  return {...view,preview_passages:site.value.walkways,residents:people,world:{...view.world,ignition_mode:'map',map_incidents:events,
    parameters:{...view.world.parameters,wind_direction:layout.value.wind_direction}},
    fire:{...view.fire,sources,intensity:sources[0]?.intensity??0},
    environment:{...view.environment,power_interrupted:interrupted}} as unknown as InstanceType<typeof DigitalTwinArena>['$props']['simulation']
})
const night=computed(()=>{const h=Number(layout.value.start_time.split(':')[0]);return h<6||h>=18})
const missing=computed(()=>site.value&&!site.value.objects.some(o=>o.type==='building')?'请先在社区底图中添加住宅楼。':
  site.value&&(!site.value.nodes.some(n=>n.is_exit)||!site.value.edges.length)?'请先在社区底图中设置道路和出口。':'')
watch(dirty,v=>emit('dirty',v),{flush:'sync'})
watch(layout,()=>{issue.value='';result.value=''})
async function load(){
  loading.value=true;issue.value=''
  try{
    const path=props.scene?'/scenes/'+props.scene.id:'/communities/'+props.communityId
    site.value=await props.api.get<MapSite>(path+'/exercise-map')
  }catch(error){issue.value=error instanceof Error?error.message:'底图读取失败，请重试。'}
  finally{loading.value=false}
}
function switchScene(e:Event){
  const input=e.target as HTMLSelectElement
  const id=input.value
  input.value=props.scene?.id??''
  if(id&&id!==props.scene?.id)emit('switch',id)
}
async function persist(start=false){
  if(saving.value||!site.value||missing.value)return
  if(!props.scene&&name.value.trim().length<2){issue.value='请给本次布置起一个至少两个字的名称。';return}
  const total=layout.value.placements.reduce((n,p)=>n+(p.kind==='elder'?p.count:0),layout.value.resident_count)
  if(total>1000){issue.value='当前共有 '+total+' 人，请将居民和老人合计调至 1000 人以内。';return}
  let scene=props.scene
  try{
    saving.value=true;emit('saving',true);issue.value='';result.value=''
    if(!scene){
      scene=await props.api.post<Scene>('/communities/'+props.communityId+'/scenes',{
        name:name.value.trim(),template_id:props.templateId,layout:layout.value,community_version_id:site.value.community_version_id,
      })
    }else if(dirty.value){
      scene=await props.api.patch<Scene>('/scenes/'+scene.id+'/parameters',layout.value)
    }
    original.value=JSON.stringify(layout.value)
    emit('saved',scene);emit('dirty',false)
    if(!start){result.value='已保存';return}
    if(scene.status!=='published'){
      await props.api.post('/scenes/'+scene.id+'/publish',{})
      scene={...scene,status:'published'}
      emit('saved',scene)
    }
    const drill=await props.api.post<{id:string}>('/scenes/'+scene.id+'/drills',{name:scene.name+' · 自定义演练'})
    try{await sendCommand(props.api,drill.id,'/state',{action:'start'},'PATCH')}
    catch{
      // A network timeout may have raced the start receipt. Reopen this exact
      // drill so the director can see its state without creating a duplicate.
    }
    emit('saving',false)
    emit('open',scene.id,drill.id)
  }catch(error){issue.value=error instanceof Error?error.message:'保存未完成，当前布置已保留。'}
  finally{saving.value=false;emit('saving',false)}
}
onMounted(load)
</script>
<template>
  <header class="map-prep-head">
    <div class="map-prep-title">
      <h1>自定义巡检</h1>
      <div class="map-toggle">
        <button aria-pressed="true">自由布置</button>
        <button :disabled="saving" @click="emit('classic')">盲巡设置</button>
      </div>
      <input v-if="!scene" v-model="name" :disabled="saving" aria-label="场景名称" maxlength="120" placeholder="给这场演练起名"/>
      <select v-if="scenes.length" aria-label="切换场景" :value="scene?.id??''" :disabled="saving" @change="switchScene">
        <option v-if="!scene" value="">已有布置</option>
        <option v-for="item in scenes" :key="item.id" :value="item.id">{{item.name}}</option>
      </select>
      <button v-if="scene" class="map-new" :disabled="saving" @click="emit('fresh')"><AppIcon name="plus" :size="16"/>新建</button>
      <span class="map-save-state" role="status">{{saving?'正在保存…':dirty?'未保存':result||(scene?.status==='published'?'已发布':scene?'已保存':'')}}</span>
    </div>
    <div class="map-prep-actions">
      <button :disabled="saving||!site||!!missing||(!dirty&&!!scene)" @click="persist(false)"><AppIcon name="check" :size="17"/>保存草稿</button>
      <button class="map-start" :disabled="saving||!site||!!missing" @click="persist(true)"><AppIcon name="play" :size="18"/>开始演练</button>
    </div>
  </header>
  <section class="map-preparation" aria-label="自定义演练地图">
    <div v-if="loading" class="map-load" role="status">正在读取社区底图…</div>
    <div v-else-if="!site||missing" class="map-load">
      <span role="alert">{{issue||missing}}</span>
      <button v-if="issue" @click="load">重试</button>
      <button @click="emit('map')">编辑社区底图</button>
    </div>
    <template v-else>
      <DigitalTwinArena :key="String(night)" ref="arena" compact map-editing effects-enabled :map-flat="flat"
        status="paused" :elapsed-seconds="0" :robot="null" :simulation="ground" :interactive="false"
        @map-press="(x,y)=>board?.press(x,y)" @map-fallback="flat=true"/>
      <MapBoard ref="board" v-model:flat="flat" :site="site" :view="arena?.mapView" :layout="layout"
        :locked="saving" @change="layout=$event"/>
      <div v-if="issue" class="map-save-error" role="alert">{{issue}}<button aria-label="关闭提示" @click="issue=''"><AppIcon name="close"/></button></div>
    </template>
  </section>
</template>
