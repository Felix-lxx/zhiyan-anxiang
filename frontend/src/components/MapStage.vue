<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import type { SurveySite } from '../domain/patrol'
import { atObject, areaKind, isRoad, palette, roadSegments, roadStroke,
  type MapHit,type MapKind,type MapView,type Placement,type XY } from '../domain/mapDirector'
import AppIcon from './AppIcon.vue'
import MapSymbol from './MapSymbol.vue'
import ExercisePlan from './ExercisePlan.vue'
import PlanVehicles from './PlanVehicles.vue'
import type { Vehicle } from '../domain/drill'
import type { FireSample, Incident } from '../domain/mapDirector'

export interface MapPin extends MapHit {
  key:string;kind:MapKind;label:string;count?:number;index?:number;time?:string;pending?:boolean;selected?:boolean
}
const props=defineProps<{
  view?:MapView; flat:boolean;site:SurveySite;pins:MapPin[];active:Placement|null
  focus?:Placement|null; closures:string[]; locked?:boolean; live?:boolean
  fires?:FireSample[];incidents?:Incident[]
  vehicles?:Vehicle[]
  residents?:Array<XY & {status:string;indoor_stage?:string;vulnerable:boolean;map_group?:string}>
}>()
const emit=defineEmits<{
  flat:[value:boolean];place:[hit:MapHit,edges:string[]];move:[index:number,hit:MapHit]
  select:[pin:MapPin];hint:[message:string];cancel:[]
}>()
const field=ref<HTMLDivElement|null>(null)
const showLabels=ref(true)
const width=ref(0),height=ref(0),zoom=ref(1),pan=ref({x:0,y:0})
const side=computed(()=>Math.max(1,Math.min(width.value-24,height.value-24))*zoom.value)
const origin=computed(()=>({x:(width.value-side.value)/2+pan.value.x,y:(height.value-side.value)/2+pan.value.y}))
const flatStyle=computed(()=>({width:side.value+'px',height:side.value+'px',left:origin.value.x+'px',top:origin.value.y+'px'}))
const revision=ref(0)
const gardens=computed(()=>{void revision.value;return props.view?.gardens()??[]})
const fallen=computed(()=>new Set((props.live?props.incidents??[]:props.pins.filter(p=>!p.time))
  .filter(e=>e.kind==='collapse'&&!!e.object_id).map(e=>e.object_id!)))
const roads=computed(()=>roadSegments(props.site))
const drawing=computed(()=>!!props.active&&isRoad(props.active))
const stroke=shallowRef<string[]>([]),trail=ref(''),hover=ref(''),finger=ref<XY|null>(null)
const dragPin=ref<MapPin|null>(null)
let observer:ResizeObserver|undefined
let detach:(()=>void)|undefined
function refresh(){revision.value++}
watch(()=>props.view,v=>{detach?.();detach=v?.observe(refresh);refresh()},{immediate:true})
onMounted(()=>{
  if(field.value){
    observer=new ResizeObserver(entries=>{
      const box=entries[0]?.contentRect
      if(box){width.value=box.width;height.value=box.height;refresh()}
    })
    observer.observe(field.value)
  }
})
onBeforeUnmount(()=>{observer?.disconnect();detach?.()})
function project(p:MapHit,h=.1){
  if(!props.flat)return props.view?.project(p,h)??null
  return {x:origin.value.x+p.x*side.value/100,y:origin.value.y+p.y*side.value/100}
}
function local(x:number,y:number){
  const rect=field.value!.getBoundingClientRect()
  return {x:x-rect.left,y:y-rect.top}
}
function pick(x:number,y:number,ground=false):MapHit|null{
  const point=local(x,y)
  if(point.x<0||point.y<0||point.x>width.value||point.y>height.value)return null
  if(!props.flat)return props.view?.pick(x,y,ground,props.active?.kind==='tree_fire')??null
  const hit={x:(point.x-origin.value.x)*100/side.value,y:(point.y-origin.value.y)*100/side.value}
  if(hit.x<0||hit.x>100||hit.y<0||hit.y>100)return null
  if(!ground&&props.active?.kind==='tree_fire'){
    const tree=gardens.value.find(g=>Math.hypot(g.x-hit.x,g.y-hit.y)<Math.min(g.width,g.depth)*.46)
    if(tree)return {x:tree.x,y:tree.y}
  }
  return {...hit,object_id:ground?null:atObject(hit,props.site.objects)?.id}
}
function press(x:number,y:number){
  if(props.locked)return
  if(!props.active){emit('hint','先选右侧工具，再点击地图');return}
  const hit=pick(x,y)
  if(!hit){emit('hint','请点社区范围内，或切到平面精确选点');return}
  emit('place',hit,[])
}
function magnify(scale:number,center?:XY){
  if(!props.flat){props.view?.zoom(1/scale);return}
  const previous=zoom.value
  zoom.value=Math.min(5,Math.max(1,previous*scale))
  const ratio=zoom.value/previous
  const dx=(center?.x??width.value/2)-width.value/2,dy=(center?.y??height.value/2)-height.value/2
  setPan({x:dx+(pan.value.x-dx)*ratio,y:dy+(pan.value.y-dy)*ratio})
}
function setPan(point:XY){
  const limit=(length:number)=>Math.max(0,(side.value-length)/2+16)
  pan.value={x:Math.max(-limit(width.value),Math.min(limit(width.value),point.x)),
    y:Math.max(-limit(height.value),Math.min(limit(height.value),point.y))}
}
function home(){
  pan.value={x:0,y:0};zoom.value=1
  if(!props.flat)props.view?.home()
}
function focusLocation(point:MapHit){
  if(!props.flat){props.view?.focus(point);return}
  zoom.value=3
  setPan({x:(50-point.x)*side.value/100,y:(50-point.y)*side.value/100})
}
function wheel(e:WheelEvent){magnify(e.deltaY<0?1.2:1/1.2,local(e.clientX,e.clientY))}
const markers=computed(()=>{
  void revision.value
  if(!showLabels.value&&!props.flat)return []
  const occupied:Array<XY & {w:number}>=[]
  return props.pins.flatMap(pin=>{
    const anchor=project(pin,pin.kind==='elder'?1.35:pin.kind==='tree_fire'?4.2:.16)
    if(!anchor||anchor.x<0||anchor.x>width.value||anchor.y<0||anchor.y>height.value)return []
    const spot=pin.key===dragPin.value?.key&&finger.value?finger.value:anchor
    const w=pin.time?73:pin.count&&pin.count>1?46:28
    let x=spot.x,y=spot.y
    const sign=spot.x<width.value*.68?1:-1
    // Screen-space leader lines keep icons beside a fire or a group, off the asset.
    for(let i=0;i<24;i++){
      const s=(i%2?-1:1)*sign
      const dx=s*(w/2+(props.flat?11:19)+Math.floor(i/8)*(w+7))
      const dy=[-24,16,-55,49][Math.floor(i/2)%4]!
      x=Math.max(w/2+6,Math.min(width.value-w/2-6,spot.x+dx))
      y=Math.max(16,Math.min(height.value-16,spot.y+dy))
      if(!occupied.some(p=>Math.abs(p.x-x)<(p.w+w)*.5+3&&Math.abs(p.y-y)<28))break
    }
    occupied.push({x,y,w})
    return [{...pin,style:{left:x+'px',top:y+'px','--pin':palette[pin.kind].color},
      tail:{x1:x,y1:y,x2:spot.x,y2:spot.y}}]
  })
})
const labels=computed(()=>{
  void revision.value
  if(!showLabels.value&&!props.flat)return []
  const shown:{x:number;y:number;width:number;name:string;id:string}[]=[]
  const visible=props.site.objects.filter(o=>['building','exit','charging_shed','assembly_point','micro_fire_station'].includes(o.type))
  visible.sort((a,b)=>Number(b.type==='building')-Number(a.type==='building'))
  for(const obj of visible){
    const xy=project({...obj,object_id:obj.id},obj.type==='exit'?5:2.8)
    if(!xy||xy.x<0||xy.y<0||xy.x>width.value||xy.y>height.value)continue
    const name=obj.name.replace(/\s/g,'').replace(/^.*旁(?:集中)?充电棚$/,'充电棚').replace('疏散出口','')
    const w=name.length*13+12
    const occupied=props.pins.some(p=>p.object_id===obj.id)
    const free=(x:number,y:number)=>x>w/2&&x<width.value-w/2&&y>15&&y<height.value-12&&
      !shown.some(l=>Math.abs(l.x-x)<(l.width+w)/2+4&&Math.abs(l.y-y)<26)&&
      !markers.value.some(p=>Math.abs(Number.parseFloat(p.style.left)-x)<w/2+18&&Math.abs(Number.parseFloat(p.style.top)-y)<25)
    const offsets=props.flat?(obj.type==='building'?[0,-25,25]:[22,-22,36,-36]):occupied?[19,35,-68]:[-7,-30,19,35]
    const dy=offsets.find(delta=>free(xy.x,xy.y+delta))
    if(dy!=null)shown.push({id:obj.id,name,x:xy.x,y:xy.y+dy,width:w})
  }
  return shown
})
const streetLines=computed(()=>{
  void revision.value
  const selected=new Set(stroke.value)
  const blocked=new Set(props.closures)
  return roads.value.flatMap(e=>{
    const marked=selected.has(e.id)||e.id===hover.value
    const focus=props.focus?.edge_ids.includes(e.id)
    const closed=blocked.has(e.id)||e.status==='blocked'
    if(!marked&&!focus&&!drawing.value&&(!closed||!props.flat))return []
    const a=project(e.a),b=project(e.b)
    if(!a||!b)return []
    return [{id:e.id,closed,marked,focus,selected:selected.has(e.id),a,b}]
  })
})
const radiusPath=computed(()=>{
  void revision.value
  const p=props.focus
  if(!p||!areaKind(p.kind))return ''
  const points=[]
  for(let i=0;i<=48;i++){
    const a=i*Math.PI/24
    const q=project({x:p.x+p.radius_m*Math.cos(a),y:p.y+p.radius_m*Math.sin(a)})
    if(q)points.push(q.x+','+q.y)
  }
  return points.join(' ')
})
let gesture:{id:number;from:XY;pan:XY;previous:MapHit|null;roads:Set<string>;snap?:XY;moved:boolean}|undefined
function begin(e:PointerEvent,pin?:MapPin){
  if(props.locked||gesture||!e.isPrimary||e.button!==0)return
  const target=e.currentTarget as HTMLElement
  target.setPointerCapture(e.pointerId)
  gesture={id:e.pointerId,from:{x:e.clientX,y:e.clientY},pan:{...pan.value},previous:null,roads:new Set(),moved:false}
  if(pin)dragPin.value=pin
  if(!pin&&drawing.value)paint(e)
}
function paint(e:PointerEvent){
  if(!gesture)return
  const hit=pick(e.clientX,e.clientY,true)
  if(!hit){gesture.previous=null;return}
  const snap=roadStroke(roads.value,gesture.previous??hit,hit,gesture.roads)
  if(snap)gesture.snap??=snap
  gesture.previous=hit
  const {x,y}=local(e.clientX,e.clientY)
  trail.value+=(trail.value?' L':'M')+Math.round(x)+' '+Math.round(y)
  if(stroke.value.length!==gesture.roads.size)stroke.value=[...gesture.roads]
}
function move(e:PointerEvent){
  if(!gesture){
    if(drawing.value){
      const hit=pick(e.clientX,e.clientY,true),ids=new Set<string>()
      if(hit)roadStroke(roads.value,hit,hit,ids)
      hover.value=ids.values().next().value??''
    }
    return
  }
  if(e.pointerId!==gesture.id)return
  const dx=e.clientX-gesture.from.x,dy=e.clientY-gesture.from.y
  if(Math.hypot(dx,dy)>5)gesture.moved=true
  if(dragPin.value){
    if(gesture.moved&&!props.live&&dragPin.value.index!==undefined&&!['block','reopen','burnout'].includes(dragPin.value.kind))
      finger.value=local(e.clientX,e.clientY)
  }else if(drawing.value)paint(e)
  else if(props.flat&&gesture.moved)setPan({x:gesture.pan.x+dx,y:gesture.pan.y+dy})
}
function clear(){
  gesture=undefined;dragPin.value=null;finger.value=null;stroke.value=[];trail.value='';hover.value=''
}
function end(e:PointerEvent){
  const g=gesture
  if(!g||e.pointerId!==g.id)return
  const pin=dragPin.value
  if(pin){
    if(finger.value&&pin.index!==undefined){
      const hit=pick(e.clientX,e.clientY)
      if(hit)emit('move',pin.index,hit)
      else emit('hint','已保留原位，请把标记拖到社区内')
    }else if(!g.moved){
      if(props.live&&props.active&&!pin.pending)emit('place',{x:pin.x,y:pin.y,object_id:pin.object_id},[])
      else emit('select',pin)
    }
  }else if(drawing.value){
    paint(e)
    if(g.roads.size&&g.snap)emit('place',g.snap,[...g.roads])
    else emit('hint','未画到道路，请点亮线或沿着道路划过')
  }else if(!g.moved)press(e.clientX,e.clientY)
  clear()
}
watch(()=>props.active?.kind,clear)
watch(()=>props.flat,()=>{clear();refresh()})
defineExpose({press,home,focus:focusLocation})
</script>
<template>
  <div class="map-strip" role="toolbar" aria-label="地图视图与操作">
    <div class="map-perspective map-float">
      <button :aria-pressed="!flat" @click="emit('flat',false)"><AppIcon name="cube" :size="16"/>三维</button>
      <button :aria-pressed="flat" @click="emit('flat',true)"><AppIcon name="map" :size="16"/>平面</button>
    </div>
    <slot name="legend"/>
    <div class="map-strip-end">
      <slot name="tools"/>
      <div class="map-zoom map-float">
        <button v-if="!flat" class="map-annotations" aria-label="标注" :aria-pressed="showLabels" :title="showLabels?'隐藏地图标注':'显示地图标注'"
          @click="showLabels=!showLabels"><AppIcon name="eye" :size="16"/><span>标注</span></button>
        <button aria-label="放大" title="放大" @click="magnify(1.25)"><AppIcon name="plus"/></button>
        <button aria-label="缩小" title="缩小" @click="magnify(.8)"><AppIcon name="minus"/></button>
        <button aria-label="全景复位" title="全景复位" @click="home"><AppIcon name="target"/></button>
      </div>
    </div>
  </div>
  <div ref="field" class="map-field" :class="{'is-flat':flat,'is-drawing':drawing}">
    <svg v-if="flat" class="map-floor" :style="flatStyle" viewBox="0 0 100 100" aria-hidden="true">
      <ExercisePlan :site="site" :closures="closures" :selected="focus?.object_id" :gardens="gardens" :fires="fires" :fallen="fallen"/>
      <PlanVehicles :vehicles="vehicles"/>
      <circle v-for="(r,i) in residents?.filter(p=>!p.map_group&&(!p.indoor_stage||p.indoor_stage==='outdoor'))" :key="i"
        :cx="r.x" :cy="r.y" :fill="r.status==='evacuated'?'#138369':r.vulnerable?'#ca671f':'#1d4a77'" stroke="#fff" stroke-width=".24" r=".55"/>
    </svg>
    <div v-if="flat||drawing" class="map-capture" :class="{'can-pan':flat&&zoom>1&&!drawing}"
      @pointerdown="begin($event)" @pointermove="move" @pointerleave="hover=''" @pointerup="end" @pointercancel="clear"
      @lostpointercapture="clear" @wheel.prevent="wheel" @contextmenu.prevent="emit('cancel')"></div>
    <svg class="map-ink" aria-hidden="true">
      <polygon v-if="radiusPath" :points="radiusPath" stroke="#ffbf7c" stroke-width="2" fill="#f1853433" stroke-dasharray="6 4"/>
      <g v-for="r in streetLines" :key="r.id" stroke-linecap="round" :class="{'road-lit':r.marked}">
        <line v-if="r.marked||r.focus" :x1="r.a.x" :x2="r.b.x" :y1="r.a.y" :y2="r.b.y" stroke="#fff" stroke-width="5" opacity=".66"/>
        <line :x1="r.a.x" :x2="r.b.x" :y1="r.a.y" :y2="r.b.y"
          :stroke="r.marked?(active?.kind==='reopen'?'#14775f':'#e88324'):r.closed?'#b33c2c':r.focus?'#b86922':flat?'#047e70':'#9fd8c5'"
          :opacity="r.closed||r.marked||r.focus?1:.84" :stroke-width="r.marked?3.5:r.closed||r.focus?2.7:2"
          :stroke-dasharray="r.closed&&!r.marked?'7 5':undefined"/>
      </g>
      <path v-if="trail" :d="trail" fill="none" stroke="#ffe4ac" stroke-width="3" stroke-linecap="round" stroke-dasharray="2 4"/>
      <g v-for="p in markers" :key="p.key">
        <line v-bind="p.tail" stroke="#0a161c" stroke-width="2.6" opacity=".42"/>
        <line v-bind="p.tail" stroke="#f6fbff" stroke-width="1.15"/>
        <circle :cx="p.tail.x2" :cy="p.tail.y2" r="2.5" stroke="#f7faf9" :fill="palette[p.kind].color" stroke-width="1"/>
      </g>
    </svg>
    <span v-for="label in labels" :key="label.id" class="map-tag" :style="{left:label.x+'px',top:label.y+'px'}">{{label.name}}</span>
    <button v-for="p in markers" :key="p.key" class="map-pin" type="button" :data-kind="p.kind"
      :title="p.label" :aria-label="p.label" :class="{'is-focused':p.selected,'is-pending':p.pending,'is-live':live,'is-road':drawing}"
      :style="p.style" @pointerdown.stop="begin($event,p)" @pointermove.stop="move" @pointerup.stop="end"
      @pointercancel="clear" @lostpointercapture="clear" @click.prevent="e=>{if(!e.detail)emit('select',p)}">
      <MapSymbol :kind="p.kind" :size="15"/>
      <b v-if="p.count&&p.count>1">{{p.count}}</b><span v-if="p.time">{{p.time}}</span>
    </button>
    <div v-if="stroke.length" class="map-count">已划中 {{stroke.length}} 段道路 · 松开生效</div>
    <slot/>
  </div>
</template>
