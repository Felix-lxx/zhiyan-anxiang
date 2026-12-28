<script setup lang="ts">
import SiteIllustration from './SiteIllustration.vue'
import { computed } from 'vue'
import type { PointM, SurveySite, SurveyProjection, SurveyVehicle } from '../domain/patrol'

const props = defineProps<{site:SurveySite;hint?:PointM;closures?:string[];waypoints?:string[];survey?:SurveyProjection|null;point?:PointM|null;extraPoints?:PointM[];pickable?:boolean;at?:number}>()
const emit = defineEmits<{pick:[point:PointM];example:[]}>()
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
    <SiteIllustration :site="site" :closures="closures"/>
    <path v-if="cells" :d="cells" fill="#14a089" fill-opacity=".3"/>
    <g v-for="item in site.objects" :key="item.id">
      <title>{{item.name}}</title>
      <circle v-if="item.type==='fire_hydrant'" :cx="item.x" :cy="item.y" r="1.1" stroke="white" stroke-width=".36" fill="#d64630"/>
      <text v-if="['building','charging_shed','micro_fire_station','exit'].includes(item.type)"
        :x="item.x" :y="item.type==='exit'?item.y+(item.y<50?-3:5):item.y+item.depth/2+3.6"
        font-size="2.9" font-weight="700" text-anchor="middle" stroke="#f6f7e9" stroke-width=".9" paint-order="stroke" fill="#21423f">{{item.type==='charging_shed'?'充电棚':item.name.replace('疏散出口','')}}</text>
    </g>
    <g v-if="hint && !point" @click.stop="emit('example')" :transform="`translate(${hint[0]} ${hint[1]})`">
      <circle r="4.3" fill="#f87c30" fill-opacity=".24" stroke="#d14a1e" stroke-dasharray="1 .55" stroke-width=".45"/>
      <circle r="1.25" fill="#d14a1e" stroke="white" stroke-width=".45"/>
      <path :d="hint[1]<22?'M0 4.3V12':'M0 -4.3V-12'" stroke="#b9431c" stroke-width=".4"/>
      <g :transform="`translate(0 ${hint[1]<22?14:-14})`"><rect x="-10.8" y="-3" width="21.6" height="6" fill="#a93818" rx="2.8"/>
        <text y="1.05" text-anchor="middle" font-size="3" fill="white" font-weight="700">试试这里</text>
      </g>
    </g>
    <g v-for="{car,now,sample,ray,zone,done,next} in trajectories" :key="car.robot_id">
      <polyline :points="next" fill="none" stroke="#fffcd2" stroke-width="1.35" stroke-dasharray="1.3 1.2"/>
      <polyline :points="done" fill="none" stroke="#005c52" stroke-width="1.1"/>
      <g v-if="survey?.sensor_active!==false">
        <polygon :points="zone" fill="#3e82b5" fill-opacity=".2" stroke="#3477b2" stroke-width=".44"/>
        <polygon v-if="car.visible_polygon_xy_m" :points="car.visible_polygon_xy_m.join(' ')" fill="#45dc95" fill-opacity=".21" stroke="#09845b" stroke-width=".32"/>
      </g>
      <g v-if="sample">
        <circle :cx="sample.sensor_xy_m[0]" :cy="sample.sensor_xy_m[1]" r=".86" fill="none" stroke="#c1ecff" stroke-width=".37"/>
        <line v-if="ray" :x1="sample.sensor_xy_m[0]" :y1="sample.sensor_xy_m[1]" :x2="ray[0]" :y2="ray[1]"
          :stroke="sample.first_intersection_xy_m?'#bbc1ca':(sample.consecutive_hits??0)>=sample.required_hits?'#ff6654':'#ffdf66'" stroke-width=".7"/>
      </g>
      <path :transform="`translate(${now.join(' ')}) rotate(${car.heading_deg})`" d="M-1.65,-1.3 L1.65,0 L-1.65,1.3Z" fill="#e5fffa" stroke="#1f665a" stroke-width=".4"/>
      <text :x="now[0]" :y="now[1]+(now[1]>93?-3:5)" fill="white" font-size="3.35" text-anchor="middle" stroke="#193d37" stroke-width=".68" paint-order="stroke">{{car.robot_id}}</text>
    </g>
    <g v-for="(id,i) in waypoints" :key="id">
      <g v-if="points.has(id)" :transform="`translate(${points.get(id)!.x} ${points.get(id)!.y})`">
        <circle r="2.3" fill="#fbda92" stroke="#162b2a" stroke-width=".35"/>
        <text text-anchor="middle" y="1" font-size="3" font-weight="700">{{i+1}}</text>
      </g>
    </g>
    <path v-for="(target,index) in targets" :key="index" :transform="`translate(${target.join(' ')})`" d="M0,-2.25L2.25,0L0,2.25L-2.25,0Z" fill="#ffdf97"
      :stroke="survey?.hazards?.some(h=>h.target_xy_m===target&&['detected','ignited'].includes(h.state))?'#ab2016':'#c54e1f'" stroke-width=".62"/>
  </svg>
</template>

<style scoped>
.patrol-map{display:block;width:100%;max-height:58vh;min-height:220px;background:#dce9de;border-radius:5px}
.patrol-map--pick{cursor:crosshair;touch-action:manipulation}
</style>
