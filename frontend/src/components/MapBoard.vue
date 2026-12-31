<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import type { SurveySite } from '../domain/patrol'
import { address, areaKind, canEnter, canStand, clock, fireKind, incidents, isRoad, makePlacement,
  newLayout, palette, roadSegments, roundM, title, type DirectorSimulation, type Layout, type MapHit,
  type MapKind, type MapView, type Placement } from '../domain/mapDirector'
import MapStage, { type MapPin } from './MapStage.vue'
import AppIcon from './AppIcon.vue'
import MapToolIcon from './MapToolIcon.vue'
import type { TrainingAction } from '../domain/training'
import { navigation } from '../domain/trainingStatus'
import '../map-board.css'
import { useReveal } from '../composables/workspaceMotion'

const props=defineProps<{
  verified?:number;taskCount?:number;view?:MapView;site:SurveySite;layout?:Layout;locked?:boolean;flat:boolean;simulation?:DirectorSimulation
  elapsed?:number;execute?:(item:Placement)=>Promise<string>;status?:string
}>()
const emit=defineEmits<{
  action:[item:TrainingAction];change:[layout:Layout];'update:flat':[value:boolean];close:[];tasks:[id?:string];person:[id:string]
}>()
const stage=ref<InstanceType<typeof MapStage>|null>(null)
const live=computed(()=>!!props.simulation)
const layout=computed(()=>props.layout??newLayout())
const items=computed(()=>layout.value.placements)
const selected=ref(-1),moving=ref(false),menu=ref(false),settings=ref(false)
const selectedItem=computed(()=>items.value[selected.value])
const tool=ref<Placement|null>(props.simulation?null:makePlacement('fire'))
const confirm=ref<Placement|null>(null)
const current=computed(()=>confirm.value??selectedItem.value??tool.value)
useReveal(()=>settings.value?'settings':current.value?.kind,['.map-board .map-edit h3','.map-board .map-edit>label,.map-board .map-presets'])
const building=computed(()=>props.site.objects.find(o=>o.id===current.value?.object_id&&o.type==='building'))
const stageAction=computed(()=>moving.value?selectedItem.value??null:tool.value)
const extraTool=computed(()=>tool.value&&incidents.some(k=>tool.value?.kind===k)?tool.value:null)
const pending=shallowRef<Array<{key:string;item:Placement}>>([])
const serverError=ref('')
let serial=0,closed=false
const past=shallowRef<Layout[]>([]), future=shallowRef<Layout[]>([])
const notice=ref(''),wheelArea=ref<HTMLDivElement|null>(null)
const mobileDetails=ref(false)
let timer=0
function hint(message:string){
  window.clearTimeout(timer)
  notice.value=message
  timer=window.setTimeout(()=>notice.value='',2700)
}
const line=computed(()=>{
  if(moving.value)return '点击新位置，移动选中的标记'
  if(confirm.value)return '选好楼层和房间，确认后立即生效'
  if(!tool.value)return live.value?'选工具，点地图追加事件':'选工具布置，点标记可编辑或拖动'
  switch(tool.value.kind){
    case 'elder':return '点空地放老人，点住宅可选楼层和房间'
    case 'fire':return '点空地、设施或住宅起火，可连续点多处'
    case 'block':return '点一段路，或按住划过多段路来封锁'
    case 'reopen':return '点红色路段或沿路划过，恢复通行'
    case 'explosion':return '点击爆点，范围内人员待救，邻近路段封锁'
    case 'collapse':return '点选住宅楼，模拟坍塌和周边道路受阻'
    case 'stampede':return '点击室外人群，范围内居民等待救助'
    case 'tree_fire':return '点击树冠或空地，在该处模拟树木着火'
    case 'burnout':return tool.value.break_type==='power'?'点击断点，模拟现场断电':'点选或划过要烧断的道路'
  }
})
const summary=computed(()=>{
  const sim=props.simulation
  const counted=sim?.residents.filter(p=>p.status==='evacuated'&&p.counted).length??0
  const population=sim?.summary.total??layout.value.resident_count+items.value.reduce((s,p)=>s+(p.kind==='elder'?p.count:0),0)
  const fires=sim?sim.fire.sources?.filter(f=>f.intensity>0).length??(sim.fire.intensity?1:0):items.value.filter(p=>fireKind(p.kind)).length
  return {population,fires,counted}
})
const closures=computed(()=>{
  const ids=new Set(props.site.edges.filter(e=>e.status==='blocked').map(e=>e.id))
  for(const item of [...items.value,...pending.value.map(p=>p.item)]){
    if(item.at_s)continue
    if(item.kind==='block'||item.kind==='burnout')item.edge_ids.forEach(id=>ids.add(id))
    if(item.kind==='reopen')item.edge_ids.forEach(id=>ids.delete(id))
  }
  return [...ids]
})
const schedules=computed(()=>props.simulation?.world?.map_schedule?.filter(s=>s.placement.at_s>(props.elapsed??0))??[])
const activeIncidents=computed(()=>[...(props.simulation?.world?.map_incidents??[])].reverse().filter(e=>!e.resolved))
const elderGroups=computed(()=>{
  const groups=new Map<string,{pin:MapPin;id:string;desc:string}>()
  for(const r of props.simulation?.residents??[]){
    if(!r.map_group||r.status==='evacuated')continue
    const existing=groups.get(r.map_group)
    if(existing){existing.pin.count=(existing.pin.count??1)+1;continue}
    const indoor=r.indoor_stage&&r.indoor_stage!=='outdoor'
    const obj=indoor?props.site.objects.find(o=>o.id===r.building_id):null
    const label=r.label+' · '+r.age+' 岁'
    groups.set(r.map_group,{pin:{key:r.map_group,kind:'elder',label,x:r.x,y:r.y,object_id:obj?.id,count:1},
      id:r.id,desc:(obj?obj.name+' '+Math.ceil(r.current_floor??1)+' 层':'室外')+(r.needs_escort?' · 需陪同':' · 可自主撤离')})
  }
  return [...groups.values()]
})
function pin(p:Placement,i:number):MapPin {
  return {...p,key:'point-'+i,index:i,selected:selected.value===i,label:title(p)+' · '+address(p,props.site),
    time:p.at_s?clock(p.at_s):'',count:p.kind==='elder'?p.count:1}
}
const pins=computed<MapPin[]>(()=>{
  if(!live.value)return items.value.map(pin)
  const currentPins:MapPin[]=[
    ...activeIncidents.value.map(e=>({...e,key:e.id,label:e.title+' · '+e.location})),
    ...elderGroups.value.map(e=>e.pin),
  ]
  for(const {key,item} of pending.value)currentPins.push({...item,key,label:title(item)+' · 同步中',pending:true})
  const p=confirm.value
  if(p)currentPins.push({...p,key:'awaiting',label:title(p),pending:true})
  return currentPins
})
function resetSelection(){
  selected.value=-1;confirm.value=null;moving.value=false;settings.value=false;menu.value=false
  serverError.value='';mobileDetails.value=false
}
function choose(kind:MapKind){
  const previous=tool.value
  resetSelection()
  tool.value=previous?.kind===kind?previous:makePlacement(kind)
  notice.value=''
  mobileDetails.value=kind==='elder'||kind==='burnout'
  if(wheelArea.value)wheelArea.value.scrollTop=0
}
function cancel(){
  if(menu.value){menu.value=false;return}
  if(confirm.value||moving.value||settings.value){resetSelection();return}
  resetSelection();tool.value=null
}
function history(next:Layout){
  if(live.value||props.locked||JSON.stringify(next)===JSON.stringify(layout.value))return
  const total=next.placements.reduce((sum,p)=>sum+(p.kind==='elder'?p.count:0),next.resident_count)
  if(total>1000){hint('本场最多 1000 人，请减少普通居民或老人人数');return}
  past.value=[...past.value.slice(-79),layout.value];future.value=[]
  emit('change',next)
}
function travel(back:boolean){
  if(props.locked)return
  const from=back?past:future,to=back?future:past
  const step=from.value[from.value.length-1]
  if(!step)return
  to.value=[...to.value,layout.value];from.value=from.value.slice(0,-1)
  resetSelection();emit('change',step)
  hint(back?'已撤销':'已重做')
}
function select(index:number){
  const p=items.value[index]
  if(!p)return
  resetSelection();selected.value=index
  tool.value={...p,object_id:null,room_key:null,floor:1,edge_ids:[],x:0,y:0}
  mobileDetails.value=true
  if(wheelArea.value)wheelArea.value.scrollTop=0
}
function selectPin(p:MapPin){
  if(p.index!==undefined){select(p.index);return}
  const incident=activeIncidents.value.find(e=>e.id===p.key)
  if(incident)emit('tasks',incident.task_id)
  const elder=elderGroups.value.find(e=>e.pin.key===p.key)
  if(elder)emit('person',elder.id)
}
function setItems(placements:Placement[]){history({...layout.value,placements})}
function remove(index:number){
  resetSelection();setItems(items.value.filter((_,i)=>i!==index));hint('已移除，可撤销')
}
function update(change:Partial<Placement>){
  if(!current.value||props.locked)return
  const p={...current.value,...change}
  if(confirm.value){confirm.value=p;return}
  if(selectedItem.value){
    setItems(items.value.map((o,i)=>i===selected.value?p:o))
    // Keep the next paint independent from this building's address.
    if(tool.value&&change.floor===undefined&&change.room_key===undefined&&change.at_s===undefined)
      tool.value={...tool.value,...change}
  }else tool.value=p
}
function input(e:Event){return (e.target as HTMLInputElement).value}
function numberIn(e:Event,min:number,max:number){
  const val=Math.min(max,Math.max(min,Math.round(Number(input(e))||0)))
  ;(e.target as HTMLInputElement).value=String(val)
  return val
}
function config(change:Partial<Layout>){history({...layout.value,...change})}
function locate(p:Placement,hit:MapHit,edges:string[]){
  const obj=props.site.objects.find(o=>o.id===hit.object_id)
  if(p.kind==='collapse'&&obj?.type!=='building'){hint('请选择一栋住宅楼');return}
  if((p.kind==='tree_fire'||p.kind==='stampede')&&obj?.type==='building'){hint('这个位置是'+obj.name+'，请点室外');return}
  const outdoor=['tree_fire','stampede'].includes(p.kind)||(p.kind==='elder'&&obj?.type!=='building')
  const target=isRoad(p)||outdoor?undefined:obj
  const same=p.object_id===(target?.id??null)
  const fireType:Placement['fire_type']=target?.type==='building'?'electrical':target?.type==='charging_shed'?'charging':'debris'
  if(p.kind==='elder'&&!target&&!canStand(roundM(hit.x),roundM(hit.y),props.site.objects)){
    hint('位置紧贴楼体，请点楼选择楼层，或向外移一点')
    return
  }
  return {...p,...(p.kind==='fire'&&!same&&p.fire_type?{fire_type:fireType}:{}),x:roundM(target?.x??hit.x),y:roundM(target?.y??hit.y),object_id:target?.id??null,
    floor:target?.type==='building'?Math.min(20,target.floors??1,canEnter(p)?hit.floor??p.floor:p.floor):1,
    room_key:same?p.room_key:null,edge_ids:edges}
}
function move(index:number,hit:MapHit,edges:string[]=[]){
  const old=items.value[index]
  if(!old||props.locked)return
  const updated=locate(old,hit,edges)
  if(!updated)return
  setItems(items.value.map((p,i)=>i===index?updated:p))
  moving.value=false;selected.value=index;hint('位置已更新')
}
async function send(p:Placement){
  if(!props.execute||props.locked)return
  if(!pending.value.length)serverError.value=''
  const key='sending-'+(++serial)
  const item={...p,edge_ids:[...p.edge_ids]}
  pending.value=[...pending.value,{key,item}]
  if(confirm.value===p){confirm.value=null;mobileDetails.value=false}
  try{
    const result=await props.execute(item)
    if(!closed)hint(result)
  }catch(error){
    if(!closed)serverError.value=title(p)+' · '+(error instanceof Error?error.message:'操作未成功，请重试')
  }finally{pending.value=pending.value.filter(action=>action.key!==key)}
}
function place(hit:MapHit,edges:string[]){
  if(props.locked){hint('正在更新现场，请稍候');return}
  if(menu.value){menu.value=false;return}
  if(moving.value){move(selected.value,hit,edges);return}
  if(!tool.value)return
  const p=locate(tool.value,hit,edges)
  if(!p)return
  if(isRoad(p)&&!p.edge_ids.length)return
  if(p.edge_ids.length>128){hint('一次最多选择 128 段道路，请分两次划线');return}
  if(p.kind==='block'){
    p.edge_ids=p.edge_ids.filter(id=>!closures.value.includes(id))
    if(!p.edge_ids.length){hint(live.value?'该路段已封锁，选「复通」可解除':'该路段已封锁，选标记可删除');return}
  }
  if(p.kind==='reopen'){
    p.edge_ids=p.edge_ids.filter(id=>closures.value.includes(id)||props.site.edges.some(e=>e.id===id&&e.status==='restricted'))
    if(!p.edge_ids.length){hint('该路段已畅通，请选红色封路段');return}
  }
  const added=pending.value.reduce((sum,{item})=>sum+(item.kind==='elder'?item.count:0),0)
  if(p.kind==='elder'&&summary.value.population+added+p.count>1000){hint('本场人数上限为 1000，请减少人数');return}
  resetSelection();notice.value=''
  if(live.value){
    if(p.object_id&&canEnter(p)&&props.site.objects.find(o=>o.id===p.object_id)?.type==='building'){
      confirm.value=p;mobileDetails.value=true
    }else void send(p)
    return
  }
  if(items.value.length>=100){hint('最多可布置 100 项，请先移除不需要的标记');return}
  selected.value=items.value.length
  setItems([...items.value,p])
  if(wheelArea.value)wheelArea.value.scrollTop=0
  mobileDetails.value=Boolean(p.object_id&&canEnter(p))
  if(tool.value.at_s)tool.value={...tool.value,at_s:0}
}
function switchFlat(flat:boolean){
  if(!flat&&!props.view?.available()){hint('三维渲染暂不可用，可在平面继续布置');return}
  emit('update:flat',flat)
}
function keyboard(e:KeyboardEvent){
  if(e.defaultPrevented||(e.target as HTMLElement)?.closest('input,select,textarea,[contenteditable],dialog,[role="dialog"]')||
    document.querySelector('dialog[open],[role="dialog"][aria-modal="true"]'))return
  if(e.key==='Escape'){e.preventDefault();cancel()}
  if(!live.value&&(e.ctrlKey||e.metaKey)&&['z','y'].includes(e.key.toLowerCase())){
    e.preventDefault();travel(e.key.toLowerCase()==='z'&&!e.shiftKey)
  }
  if(!live.value&&e.key==='Delete'&&selectedItem.value){e.preventDefault();remove(selected.value)}
}
onMounted(()=>document.addEventListener('keydown',keyboard))
onBeforeUnmount(()=>{closed=true;document.removeEventListener('keydown',keyboard);window.clearTimeout(timer)})
function press(x:number,y:number){stage.value?.press(x,y)}
function fallback(){emit('update:flat',true);hint('已切换到平面，可继续布置')}
function detailTop(){void nextTick(()=>wheelArea.value?.scrollTo({top:0}))}
function toggleSettings(){const show=!settings.value;resetSelection();settings.value=show;mobileDetails.value=show;detailTop()}
function focusAt(p:MapHit){
  mobileDetails.value=false
  stage.value?.focus(p)
}
const blockedRoads=computed(()=>live.value?roadSegments(props.site).filter(e=>e.status==='blocked'):[])
const editActive=computed(()=>selectedItem.value||confirm.value)
defineExpose({press,fallback})
</script>
<template>
  <div class="map-board" :class="{'on-air':live,'is-locked':locked,'details-open':mobileDetails}">
    <MapStage ref="stage" :view="view" :flat="flat" :site="site" :pins="pins" :active="stageAction"
      :focus="editActive" :closures="closures" :locked="locked" :live="live" :residents="simulation?.residents" :vehicles="simulation?.vehicles"
      :fires="simulation?.fire.sources" :incidents="simulation?.world?.map_incidents"
      @flat="switchFlat" @place="place" @move="move" @select="selectPin" @hint="hint" @cancel="cancel">
      <template #tools>
        <div v-if="!live" class="map-float map-history">
          <button title="撤销 Ctrl+Z" aria-label="撤销" :disabled="!past.length||locked" @click="travel(true)"><AppIcon name="undo"/></button>
          <button title="重做 Ctrl+Y" aria-label="重做" :disabled="!future.length||locked" @click="travel(false)"><AppIcon name="redo"/></button>
        </div>
        <div v-else class="map-live-observe map-float">
          <button @click="emit('close')"><AppIcon name="eye" :size="17"/>返回观察</button>
          <button @click="emit('tasks')"><AppIcon name="tasks" :size="17"/>处置任务</button>
        </div>
      </template>
      <template #legend>
        <div v-if="!moving" class="map-legend">
          <AppIcon name="move" :size="15"/>{{stageAction&&isRoad(stageAction)?'按住划线 · 滚轮缩放':flat?'滚轮缩放 · 放大后拖动平移':'拖动旋转 · 右键平移 · 滚轮缩放'}}
        </div>
      </template>
      <div v-if="notice||pending.length" class="map-notice" role="status">{{pending.length?'正在同步 '+pending.length+' 项布置…':notice}}</div>
    </MapStage>
    <aside class="map-inspector" :aria-label="live?'现场布置':'自由布置'">
      <header class="map-inspector-head">
        <strong><AppIcon name="designMap" :size="21"/>{{live?'现场布置':'自由布置'}}</strong>
        <button v-if="!live" class="map-settings" :aria-pressed="settings" @click="toggleSettings"><AppIcon name="settings" :size="16"/>演练设置</button>
        <span v-else class="map-clock" :data-paused="status==='paused'">{{status==='paused'?'已暂停':'推演中'}} · {{clock(elapsed??0)}}</span>
        <button class="map-collapse" :aria-expanded="mobileDetails" aria-label="展开或收起详情" @click="mobileDetails=!mobileDetails">
          <AppIcon name="chevron" :size="18"/>
        </button>
      </header>
      <div class="map-summary">
        <span>参演 <b>{{summary.population}}</b>人</span>
        <span :title="live?'仅统计现场仍在燃烧的火点':'含开场及定时触发的火点'">{{live?'在燃':'预设火点'}} <b>{{summary.fires}}</b>处</span>
        <span>封路 <b>{{closures.length}}</b>段</span>
      </div>
      <div class="map-toolbox" :class="{'has-reopen':live}">
        <button v-for="k in (['fire','elder','block'] as const)" :key="k" :data-tool="k" :aria-pressed="tool?.kind===k&&!menu"
          class="map-main-tool" @click="choose(k)">
          <MapToolIcon :kind="k"/>
          <span>{{palette[k].name}}</span>
        </button>
        <button v-if="live" class="map-main-tool" data-tool="reopen" :aria-pressed="tool?.kind==='reopen'&&!menu" @click="choose('reopen')"><MapToolIcon kind="reopen"/>复通</button>
        <button class="map-incidents" data-tool="incidents" :aria-expanded="menu" :aria-pressed="!!extraTool||menu"
          @click="menu=!menu;settings=false">
          <AppIcon :name="extraTool?palette[extraTool.kind].icon:'alert'" :size="18"/>{{extraTool?palette[extraTool.kind].name:'突发事件'}}<AppIcon name="chevron" :size="15"/>
        </button>
        <div v-if="menu" class="map-event-menu">
          <button v-for="k in incidents" :key="k" :data-tool="k" :aria-pressed="extraTool?.kind===k" @click="choose(k)">
            <AppIcon :name="palette[k].icon" :size="19"/>{{palette[k].name}}
          </button>
        </div>
      </div>
      <div class="map-guidance">
        <AppIcon name="target" :size="17"/><span>{{line}}</span>
        <button v-if="tool" aria-label="收起工具" title="退出绘制 Esc" @click="cancel"><AppIcon name="close" :size="16"/></button>
      </div>
      <div v-if="serverError" role="alert" class="map-warning">{{serverError}}</div>
      <div ref="wheelArea" class="map-scroll">
        <section v-if="settings" class="map-edit map-config">
          <h3>演练设置<button aria-label="关闭演练设置" @click="toggleSettings"><AppIcon name="close" :size="17"/></button></h3>
          <label>开始时刻<input type="time" :value="layout.start_time" @change="e=>input(e)?config({start_time:input(e)}):(e.target as HTMLInputElement).value=layout.start_time"/></label>
          <label>风向<select :value="layout.wind_direction" @change="config({wind_direction:input($event)})">
            <option v-for="direction in ['微风','北风','东北风','东风','东南风','南风','西南风','西风','西北风']" :key="direction">{{direction}}</option>
          </select></label>
          <label>普通居民（人）<input type="number" min="0" max="1000" :value="layout.resident_count" @change="config({resident_count:numberIn($event,0,1000)})"/></label>
          <label>值班人员（人）<input type="number" min="1" max="8" :value="layout.duty_staff_count" @change="config({duty_staff_count:numberIn($event,1,8)})"/></label>
          <label class="map-check"><input type="checkbox" :checked="layout.auto_evacuate" @change="config({auto_evacuate:!layout.auto_evacuate})"/>警报后自动疏散、接应老人</label>
          <p>在地图上放置的老人单独计入总人数。</p>
        </section>
        <section v-else-if="current" class="map-edit">
          <h3>
            <span>{{editActive?title(current):current.kind==='elder'?'人员设置':palette[current.kind].name+'设置'}}</span>
            <template v-if="selectedItem">
              <button title="近看布置位置" @click="focusAt(selectedItem)"><AppIcon name="target" :size="15"/>定位</button>
              <button :aria-pressed="moving" @click="moving=!moving;mobileDetails=false"><AppIcon name="move" :size="15"/>{{moving?'取消':isRoad(current)?'重画':'移动'}}</button>
              <button class="map-delete" @click="remove(selected)"><AppIcon name="bin" :size="15"/>删除</button>
            </template>
            <button v-else-if="confirm" @click="cancel">取消</button>
          </h3>
          <div v-if="editActive" class="map-address">{{address(current,site)}}</div>
          <template v-if="building&&canEnter(current)">
            <label>楼层<select :value="current.floor" @change="update({floor:Number(input($event))})"><option v-for="i in Math.min(20,building.floors??1)" :key="i" :value="i">{{i}} 层</option></select></label>
            <label>房间<select :value="current.room_key??''" @change="update({room_key:input($event)||null})">
              <option value="">走廊</option><option v-for="room in building.rooms" :key="room.key" :value="room.key">{{room.label}}</option>
            </select></label>
          </template>
          <template v-if="current.kind==='elder'">
            <div class="map-pair">
              <label>人数<input type="number" min="1" max="20" :value="current.count" @change="update({count:numberIn($event,1,20)})"/></label>
              <label>年龄<input type="number" min="60" max="120" :value="current.age" @change="update({age:numberIn($event,60,120)})"/></label>
            </div>
            <label class="map-check"><input type="checkbox" :checked="current.needs_escort" @change="update({needs_escort:!current.needs_escort})"/>需要陪同撤离</label>
          </template>
          <div v-if="current.kind==='burnout'&&!editActive" class="map-toggle">
            <button :aria-pressed="current.break_type==='road'" @click="update({break_type:'road'})">道路烧断</button>
            <button :aria-pressed="current.break_type==='power'" @click="update({break_type:'power'})">线路烧断</button>
          </div>
          <label v-if="areaKind(current.kind)">影响半径（米）<input type="number" min="1" max="35" :value="current.radius_m" @change="update({radius_m:numberIn($event,1,35)})"/></label>
          <label v-if="fireKind(current.kind)">初始火势<input type="range" min="5" max="100" :value="current.intensity" @change="update({intensity:numberIn($event,5,100)})"/><output>{{current.intensity}}</output></label>
          <template v-if="!live&&!['block','elder'].includes(current.kind)">
            <label>开演后（秒）<input type="number" min="0" max="3600" :value="current.at_s" @change="update({at_s:numberIn($event,0,3600)})"/></label>
            <div class="map-presets"><button v-for="s in [0,30,60,120]" :key="s" :aria-pressed="current.at_s===s" @click="update({at_s:s})">{{s?clock(s):'开场'}}</button></div>
          </template>
          <p v-if="current.kind==='block'||current.kind==='reopen'">{{live?'选复通后，点红色路段即可恢复。':'封锁整段道路，人车会重新选路。点标记可重画、删除。'}}</p>
          <button v-if="confirm" class="map-confirm" @click="send(confirm)">确认{{title(confirm)}}</button>
        </section>
        <section v-if="!live" class="map-list">
          <h3>已布置 <b>{{items.length}}</b></h3>
          <p v-if="!items.length">可在开演后继续添加事件</p>
          <button v-for="{p,i} in items.map((p,i)=>({p,i})).reverse()" :key="i" :aria-pressed="selected===i" @click="select(i)">
            <i class="map-entry-icon" :data-symbol="p.kind"><AppIcon :name="palette[p.kind].icon"/></i>
            <span><b>{{title(p)}}</b><small>{{address(p,site)}}</small></span><time :class="{'is-timed':p.at_s}">{{p.at_s?clock(p.at_s):'开场'}}</time>
          </button>
        </section>
        <section v-else class="map-list">
          <h3>现场动态 <button @click="emit('tasks')">处置任务<AppIcon name="arrowRight" :size="15"/></button></h3>
          <p v-if="!activeIncidents.length&&!elderGroups.length&&!blockedRoads.length">暂无待处置事件</p>
          <div v-for="e in activeIncidents" :key="e.id" class="map-incident-row">
            <button @click="focusAt(e)" :title="'定位至'+e.location">
              <i class="map-entry-icon" :data-symbol="e.kind"><AppIcon :name="palette[e.kind].icon"/></i>
              <span><b>{{e.title}}{{areaKind(e.kind)?' · 影响 '+e.affected_ids.length+' 人':''}}</b><small>{{e.location}}</small></span>
              <time>{{clock(e.at_s)}}</time>
            </button>
            <button class="map-to-task" :aria-label="'查看'+e.title+'处置任务'" title="查看处置任务" @click="emit('tasks',e.task_id)"><AppIcon name="tasks" :size="16"/></button>
          </div>
          <button v-for="g in elderGroups" :key="g.id" @click="emit('person',g.id)">
            <i class="map-entry-icon" data-symbol="elder"><AppIcon name="elder"/></i><span><b>{{g.pin.label}}{{(g.pin.count??0)>1?' 等 '+g.pin.count+' 人':''}}</b><small>{{g.desc}}</small></span>
          </button>
          <button v-for="r in blockedRoads" :key="r.id" :disabled="!closures.includes(r.id)" @click="send({...makePlacement('reopen'),edge_ids:[r.id],x:roundM((r.a.x+r.b.x)/2),y:roundM((r.a.y+r.b.y)/2)})">
            <i class="map-entry-icon" data-symbol="block"><AppIcon name="block"/></i><span><b>{{r.name}}</b></span><time>复通</time>
          </button>
          <template v-if="schedules.length"><h3>即将发生</h3>
            <div v-for="s in schedules" :key="s.id" class="map-scheduled">
              <i class="map-entry-icon" :data-symbol="s.placement.kind"><AppIcon :name="palette[s.placement.kind].icon"/></i>
              <span><b>{{title(s.placement)}}</b><small>{{address(s.placement,site)}}</small></span><time class="is-timed">{{clock(s.placement.at_s)}}</time>
            </div>
          </template>
        </section>
        <footer class="map-readiness" v-if="!settings && !current">
          <template v-if="live && simulation">
            <button @click="emit('action',navigation('rollcall','集合清点'))">
              <AppIcon name="rollcall" :size="19"/><span>已到场 {{simulation.summary.evacuated}} / {{summary.population}} 人</span>
              <b>{{simulation.summary.evacuated-summary.counted}} 人待清点</b><AppIcon name="arrowRight" :size="16"/>
            </button>
            <button v-if="taskCount!=null" @click="emit('tasks')">
              <AppIcon name="tasks" :size="19"/><span>责任任务</span><b>已核验 {{verified}} / {{taskCount}} 项</b><AppIcon name="arrowRight" :size="16"/>
            </button>
          </template>
          <button v-else-if="!live" @click="toggleSettings">
            <AppIcon name="clock" :size="18"/><span>{{layout.start_time}} · 值守 {{layout.duty_staff_count}} 人</span>
            <b>{{layout.auto_evacuate?'自动疏散':'手动疏散'}}</b><AppIcon name="settings" :size="16"/>
          </button>
        </footer>
      </div>
    </aside>
  </div>
</template>
