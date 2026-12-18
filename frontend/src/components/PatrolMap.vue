<script setup lang="ts">
import { computed } from 'vue'
import type { PointM, SurveySite, SurveyProjection, SurveyVehicle } from '../domain/patrol'

const props = defineProps<{site:SurveySite;survey?:SurveyProjection|null;point?:PointM|null;extraPoints?:PointM[];pickable?:boolean;at?:number}>()
const emit = defineEmits<{pick:[point:PointM]}>()
const points = computed(()=>new Map(props.site.nodes.map(node=>[node.id,node])))
const targets=computed(()=>props.point?[props.point,...(props.extraPoints??[])]:props.survey?.hazards?.flatMap(h=>h.target_xy_m?[h.target_xy_m]:[])??(props.survey?.target_xy_m?[props.survey.target_xy_m]:[]))
const trajectories=computed(()=>{
  const survey=props.survey
  const fleet:SurveyVehicle[]=survey?.vehicles??(survey?[{...survey,robot_id:'R-01'}]:[])
  const at=props.at??0
  return fleet.map(car=>{
    const frames=car.route,now=car.sensor_xy_m
    const sample=car.last_sample
    const ray=sample?.first_intersection_xy_m??(sample?.reason==='hit'?sample.target_xy_m:null)
    const radius=survey?.radius_m??sample?.radius_m??0, fov=survey?.fov_deg??sample?.fov_deg??360
    const arc=Array.from({length:65},(_,i)=>{
      const angle=(car.heading_deg+fov*(i/64-.5))*Math.PI/180
      return [now[0]+radius*Math.cos(angle),now[1]+radius*Math.sin(angle)]
    })
    return {car,now,sample,ray,zone:[now,...arc].join(' '),
      done:[...frames.filter(frame=>frame.at<=at).map(frame=>frame.xy),now].join(' '),
      next:[now,...frames.filter(frame=>frame.at>at).map(frame=>frame.xy)].join(' ')}
  })
})
const cells = computed(()=>{
  const width=props.site.bounds_m[0]
  const segments:Array<{x:number;y:number;length:number}>=[]
  for(const [start,count] of props.survey?.coverage??[]){
    for(let startIndex=start,remaining=count;remaining>0;){
      const x=startIndex%width,length=Math.min(remaining,width-x)
      segments.push({x,y:Math.floor(startIndex/width),length});startIndex+=length;remaining-=length
    }
  }
  return segments.map(({x,y,length})=>`M${x},${y}h${length}v1h-${length}Z`).join('')
})
function select(event:MouseEvent){
  if(!props.pickable)return
  const svg=event.currentTarget as SVGSVGElement, matrix=svg.getScreenCTM()
  if(!matrix)return
  const point=new DOMPoint(event.clientX,event.clientY).matrixTransform(matrix.inverse())
  if(point.x<0||point.y<0||point.x>props.site.bounds_m[0]||point.y>props.site.bounds_m[1])return
  emit('pick',[Number(point.x.toFixed(2)),Number(point.y.toFixed(2))])
}
</script>

<template>
  <svg class="patrol-map" :class="{'patrol-map--pick':pickable}" :viewBox="`-2 -2 ${site.bounds_m[0]+4} ${site.bounds_m[1]+4}`"
    role="img" :aria-label="pickable?'点击地图选择室外隐患位置':'巡检全区路线与采样覆盖'" @click="select">
    <rect :width="site.bounds_m[0]" :height="site.bounds_m[1]" fill="#1c3534" rx="1"/>
    <path v-if="cells" :d="cells" fill="#5fb6a6" fill-opacity=".16"/>
    <g v-for="road in site.edges" :key="road.id"><line v-if="points.get(road.start_node_id)&&points.get(road.end_node_id)"
      :x1="points.get(road.start_node_id)!.x" :y1="points.get(road.start_node_id)!.y"
      :x2="points.get(road.end_node_id)!.x" :y2="points.get(road.end_node_id)!.y" stroke-linecap="round"
      :stroke="road.status==='blocked'?'#b15848':road.status==='restricted'?'#9a8456':'#63807d'" :stroke-width="Math.max(1,road.width_meters)"/></g>
    <g v-for="item in site.objects.filter(o=>['building','charging_shed','micro_fire_station','exit'].includes(o.type))" :key="item.id">
      <rect v-if="item.type!=='exit'" :x="item.x-item.width/2" :y="item.y-item.depth/2" :width="item.width" :height="item.depth" rx=".45" fill="#3b4d4a" stroke="#86938a" stroke-width=".25"/>
      <text :x="item.x" :y="item.y+.75" font-size="2.45" text-anchor="middle" fill="#edf1dc">{{item.name.replace('疏散出口','')}}</text>
    </g>
    <g v-for="{car,now,sample,ray,zone,done,next} in trajectories" :key="car.robot_id">
      <polyline :points="next" fill="none" stroke="#9ce3c6" stroke-width=".6" stroke-dasharray="1.3 1.2"/>
      <polyline :points="done" fill="none" stroke="#71ddb9" stroke-width=".9"/>
      <g v-if="survey?.sensor_active!==false">
        <polygon :points="zone" fill="#718aa9" fill-opacity=".18" stroke="#87b8ff" stroke-width=".44"/>
        <polygon v-if="car.visible_polygon_xy_m" :points="car.visible_polygon_xy_m.join(' ')" fill="#45dc95" fill-opacity=".21" stroke="#67e7b4" stroke-width=".32"/>
      </g>
      <g v-if="sample">
        <circle :cx="sample.sensor_xy_m[0]" :cy="sample.sensor_xy_m[1]" r=".86" fill="none" stroke="#c1ecff" stroke-width=".37"/>
        <line v-if="ray" :x1="sample.sensor_xy_m[0]" :y1="sample.sensor_xy_m[1]" :x2="ray[0]" :y2="ray[1]"
          :stroke="sample.first_intersection_xy_m?'#bbc1ca':(sample.consecutive_hits??0)>=sample.required_hits?'#ff6654':'#ffdf66'" stroke-width=".7"/>
      </g>
      <path :transform="`translate(${now.join(' ')}) rotate(${car.heading_deg})`" d="M-1.65,-1.3 L1.65,0 L-1.65,1.3Z" fill="#e5fffa" stroke="#1f665a" stroke-width=".4"/>
      <text :x="now[0]" :y="now[1]-2.7" fill="white" font-size="3.35" text-anchor="middle" stroke="#193d37" stroke-width=".68" paint-order="stroke">{{car.robot_id}}</text>
    </g>
    <path v-for="(target,index) in targets" :key="index" :transform="`translate(${target.join(' ')})`" d="M0,-2L2,0L0,2L-2,0Z" fill="none"
      :stroke="survey?.hazards?.some(h=>h.target_xy_m===target&&['detected','ignited'].includes(h.state))?'#ff644c':'#f7bf71'" stroke-width=".62"/>
  </svg>
</template>

<style scoped>
.patrol-map{display:block;width:100%;max-height:58vh;min-height:220px;background:#142b2a;border-radius:5px}
.patrol-map--pick{cursor:crosshair;touch-action:manipulation}
</style>
