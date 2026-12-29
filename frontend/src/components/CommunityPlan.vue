<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import type { Simulation } from '../domain/drill'
import type { SiteApproach } from '../domain/patrol'
import PlanVehicles from './PlanVehicles.vue'
const props = defineProps<{ simulation: Simulation; target?: { x:number; y:number }; route?: Array<{x:number;y:number}> }>()
const world = computed(() => (props.simulation as Simulation & { world?: { objects: Array<{id:string;name:string;type:string;x:number;y:number;width:number;depth:number}>;fire_origin?: {x:number;y:number} } }).world)
const points = computed(() => props.route?.map(p=>`${p.x},${p.y}`).join(' ') || '')
const sites=computed(()=>world.value?.objects.filter(o=>o.type==='building'||o.type==='charging_shed')??[])
const exits=computed(()=>props.simulation.road_network?.nodes.filter(n=>n.is_exit)??[])
const passages = computed(() => {
  const simulation = props.simulation as Simulation & { spatial_network?: { edges?: SiteApproach[] } }
  const roads = new Set(simulation.road_network?.edges.map(edge => edge.id))
  return simulation.spatial_network?.edges?.filter(edge =>
    !roads.has(edge.id) && (edge.kind === 'outdoor' || edge.kind === 'assembly'))
})
const map=ref<SVGSVGElement>(),labelSize=ref(5)
let observer:ResizeObserver|undefined
onMounted(()=>{
  observer=new ResizeObserver(()=>{
    const box=map.value?.getBoundingClientRect()
    if(box?.width&&box.height)labelSize.value=14*100/Math.min(box.width,box.height)
  })
  if(map.value)observer.observe(map.value)
})
onBeforeUnmount(()=>observer?.disconnect())
</script>
<template>
 <figure class="community-plan" aria-label="当前场景平面图与任务位置">
  <svg ref="map" viewBox="0 0 100 100" role="img" aria-label="编号对应右侧楼栋和出口，橙色圆环为任务目标">
    <rect width="100" height="100" fill="#172c29" />
    <line v-for="edge in passages" :key="edge.id" :x1="edge.start.x" :y1="edge.start.y" :x2="edge.end.x" :y2="edge.end.y" :stroke-width="edge.width_meters" stroke="#354d46" stroke-linecap="round" />
    <g v-for="edge in simulation.road_network?.edges" :key="edge.id"><line :x1="edge.start.x" :y1="edge.start.y" :x2="edge.end.x" :y2="edge.end.y" :stroke="edge.status==='blocked'?'#bd542e':edge.status==='restricted'?'#937839':'#506761'" :stroke-width="edge.width_meters" stroke-linecap="round" /></g>
    <g v-for="o in sites" :key="o.id"><title>{{o.name}}</title><rect :x="o.x-o.width/2" :y="o.y-o.depth/2" :width="Math.max(3,o.width)" :height="Math.max(3,o.depth)" rx=".4" fill="#687872" stroke="#90a295" stroke-width=".3"/></g>
    <circle v-if="world?.fire_origin" :cx="world.fire_origin.x" :cy="world.fire_origin.y" :r="Math.min(18,simulation.fire.smoke_radius*.6)" fill="#d65f2845" stroke="#d97442" stroke-width=".4" />
    <g v-for="(n,index) in exits" :key="n.id"><title>{{n.name}}</title><circle :cx="n.x" :cy="n.y" r="1.4" fill="#69dfa4"/><text :x="Math.max(labelSize,Math.min(100-labelSize,n.x))" :y="Math.max(labelSize,Math.min(100-labelSize,n.y-2))" fill="#c6ffe1" stroke="#172c29" :stroke-width="labelSize*.12" paint-order="stroke" text-anchor="middle" :font-size="labelSize">E{{index+1}}</text></g>
    <polyline v-if="points" :points="points" fill="none" stroke="#72efac" stroke-width="1.2" stroke-dasharray="2 1.5" stroke-linecap="round"/>
    <PlanVehicles :vehicles="simulation.vehicles"/>
    <g v-if="target"><title>当前任务目标</title><circle :cx="target.x" :cy="target.y" r="2.2" fill="#ec9565" stroke="#fff0d5" stroke-width=".8"/></g>
    <g v-for="p in simulation.residents" :key="p.id"><circle :cx="p.x" :cy="p.y" r=".35" :fill="p.status==='evacuated'?'#70d7a8':p.vulnerable?'#eccb76':'#c5d7d0'" /></g>
    <text v-for="(o,index) in sites" :key="'label-'+o.id" :x="o.x" :y="o.y" dy=".35em" text-anchor="middle" fill="#fff6de" stroke="#172c29" :stroke-width="labelSize*.15" paint-order="stroke" font-weight="600" :font-size="labelSize">{{index+1}}</text>
  </svg>
  <figcaption>
    <strong>位置图例</strong>
    <ol><li v-for="(o,index) in sites" :key="o.id"><b>{{index+1}}</b><span>{{o.name}}</span></li><li v-for="(n,index) in exits" :key="n.id"><b>E{{index+1}}</b><span>{{n.name}}</span></li></ol>
    <p v-if="target" class="community-plan__target">橙色圆环：任务目标</p>
    <p>黄色人员：重点接应<br/>绿色人员：已到集合点</p>
    <p>橙色道路：受限<br/>红色道路：封锁</p>
  </figcaption>
 </figure>
</template>
<style scoped>
.community-plan{display:grid;grid-template-columns:minmax(0,1fr) minmax(108px,28%);width:100%;height:100%;min-height:220px;min-width:0;margin:0;background:#172c29;color:#edf3e9;box-sizing:border-box;overflow:hidden}
svg{display:block;width:100%;height:100%;min-width:0;min-height:0}
figcaption{min-width:0;min-height:0;overflow:auto;padding:12px 10px;border-left:1px solid #527366;font-size:14px;line-height:1.65;scrollbar-color:#7b9b8c #172c29}
figcaption strong{font-size:14px}ol{list-style:none;margin:10px 0;padding:0;display:grid;gap:8px}li{display:grid;grid-template-columns:24px minmax(0,1fr);gap:6px;align-items:start}li b{font-size:14px;font-variant-numeric:tabular-nums;color:#c6ffe1}li span,p{overflow-wrap:anywhere}p{margin:12px 0 0;font-size:14px;color:#c4d7cb}.community-plan__target{color:#ffc59f}
</style>
