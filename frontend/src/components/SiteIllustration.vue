<script setup lang="ts">
import { computed, useId } from 'vue'
import type { SurveySite } from '../domain/patrol'

const props=defineProps<{site:SurveySite; selected?:string|null; closures?:string[]; grid?:boolean}>()
const uid=useId()
const nodes=computed(()=>new Map(props.site.nodes.map(n=>[n.id,n])))
const roads=computed(()=>props.site.edges.flatMap(edge=>{
  const a=nodes.value.get(edge.start_node_id), b=nodes.value.get(edge.end_node_id)
  if(!a||!b)return []
  const status=props.closures?.includes(edge.id)?'blocked':edge.status
  return [{a,b,id:edge.id,width:edge.width_meters,status,path:'M'+a.x+' '+a.y+'L'+b.x+' '+b.y}]
}))
const buildings=computed(()=>props.site.objects.filter(o=>['building','charging_shed','micro_fire_station'].includes(o.type)))
// Decorative planting is deterministic, stays off roads and never enters the simulation.
const grove=computed(()=>{
  let seed=723
  function random(){seed=seed*16807%2147483647;return seed/2147483647}
  const trees=[]
  for(let i=0;i<40;i++){
    const cx=4+random()*92,cy=4+random()*92
    for(let j=0;j<5;j++){
      const x=cx+random()*9-4.5,y=cy+random()*8-4,r=.8+random()*1.5
      if(x<r+1||y<r+1||x>99-r||y>99-r||x>87&&y<14||x<23&&y>89)continue
      if(props.site.objects.some(o=>Math.abs(x-o.x)<o.width/2+r+1&&Math.abs(y-o.y)<o.depth/2+r+1))continue
      if(roads.value.some(({a,b,width})=>{
        const dx=b.x-a.x,dy=b.y-a.y
        const t=Math.min(1,Math.max(0,((x-a.x)*dx+(y-a.y)*dy)/(dx*dx+dy*dy||1)))
        return Math.hypot(x-a.x-t*dx,y-a.y-t*dy)<width/2+r+1
      }))continue
      trees.push({x,y,r,tone:random()>.52?'#7aab85':'#98b878'})
    }
  }
  return trees.sort((a,b)=>a.y-b.y)
})
</script>
<template>
  <g class="illustration" pointer-events="none">
    <defs>
      <pattern :id="uid+'-grid'" width="10" height="10" patternUnits="userSpaceOnUse">
        <path d="M0 10V0H10" stroke="#486b5a" stroke-opacity=".23" stroke-width=".22" fill="none"/>
      </pattern>
      <linearGradient :id="uid+'-grass'" x2=".9" y2="1">
        <stop stop-color="#e6ecd5"/><stop offset="1" stop-color="#c9dfc7"/>
      </linearGradient>
      <pattern :id="uid+'-lawn'" width="4.5" height="5" patternUnits="userSpaceOnUse">
        <path d="M1 1l.3.4.4-.6M3.4 3.7l.1-.5" stroke="#69996d" stroke-width=".14" opacity=".26" fill="none"/>
      </pattern>
      <g :id="uid+'-tree'">
        <ellipse cx=".28" cy=".44" rx="1.06" ry=".91" fill="#2e6048" opacity=".16"/>
        <circle r="1" fill="currentColor"/><circle cx="-.2" cy="-.26" r=".73" fill="#f0f9bd" opacity=".28"/>
        <path d="M-.78-.1Q-.6-.8.1-.77" stroke="#f5ffce" stroke-opacity=".55" stroke-width=".1" fill="none"/>
      </g>
    </defs>
    <rect width="100" height="100" :fill="'url(#'+uid+'-grass)'" rx="2"/>
    <rect width="100" height="100" :fill="'url(#'+uid+'-lawn)'" rx="2"/>
    <rect x=".6" y=".6" width="98.8" height="98.8" rx="1.6" fill="none" stroke="#548470" stroke-width=".35"/>
    <rect v-if="grid" width="100" height="100" :fill="'url(#'+uid+'-grid)'"/>
    <use v-for="(tree,i) in grove" :key="i" :href="'#'+uid+'-tree'" :color="tree.tone" :transform="`translate(${tree.x} ${tree.y}) scale(${tree.r})`"/>
    <g fill="none" stroke-linecap="round">
      <path v-for="e in roads" :key="'curb'+e.id" :d="e.path" stroke="#93a995" :stroke-width="e.width+1.8"/>
      <path v-for="e in roads" :key="'border'+e.id" :d="e.path" stroke="#faf7e9" :stroke-width="e.width+1.35"/>
      <path v-for="e in roads" :key="e.id" :d="e.path" :stroke="e.status==='blocked'?'#bf5441':e.status==='restricted'?'#cf9142':'#849499'" :stroke-width="e.width"/>
      <path v-for="e in roads" :key="'line'+e.id" :d="e.path" stroke="#fffbeb" stroke-width=".24" stroke-dasharray="1.25 1.05"/>
    </g>
    <g v-for="n in site.nodes" :key="n.id">
      <circle :cx="n.x" :cy="n.y" :r="n.is_exit?1.95:.66" :fill="n.is_exit?'#057c61':'#f9fbef'" stroke="#426a63" stroke-width=".23"/>
      <path v-if="n.is_exit" :transform="`translate(${n.x} ${n.y}) rotate(${n.y<50?0:180})`" d="M0 1.1V-1M-1 0L0-1L1 0" stroke="white" stroke-width=".44" fill="none"/>
    </g>
    <g v-for="item in buildings" :key="item.id" :transform="`translate(${item.x-item.width/2} ${item.y-item.depth/2}) scale(${item.width/10} ${item.depth/10})`">
      <rect x="-1" y="-1" width="12" height="12" rx=".8" fill="#eee8d6" :stroke="selected===item.id?'#06785a':'#b6bba7'" :stroke-width="selected===item.id?.55:.13"/>
      <rect x=".65" y="1.15" width="10.1" height="9.8" rx=".55" fill="#183d3c" opacity=".22"/>
      <rect width="10" height="10" fill="#eed0a7" stroke="#876c50" stroke-width=".2" rx=".32"/>
      <g v-if="item.type==='building'">
        <rect v-for="x in [1,2.6,6.4,8]" :key="x" :x="x" y="8.28" width="1" height="1.16" rx=".1" fill="#446472" stroke="#fffbef" stroke-width=".17"/>
        <rect x="4.35" y="8.1" width="1.3" height="1.9" fill="#3a5053"/>
      </g>
      <g :fill="item.type==='building'?'#527787':item.type==='charging_shed'?'#cb8030':'#b85145'">
        <rect width="10" height="8" rx=".26" stroke="#fff" stroke-width=".26"/>
        <path d="M0 0H10L7.7 3.7H2.3Z" fill="#fff" opacity=".29"/>
        <path d="M10 0L7.7 3.7L10 8Z" fill="#173d4a" opacity=".4"/>
        <path d="M0 0L2.3 3.7L0 8Z" fill="#fff" opacity=".13"/>
        <path d="M0 0L2.3 3.7H7.7L10 0M0 8L2.3 3.7M7.7 3.7L10 8" fill="none" stroke="#e3ece1" stroke-width=".17"/>
        <path v-for="x in [2,3,4,5,6,7,8]" :key="x" :d="'M'+x+' 4.55v3.2'" stroke="#fff" stroke-opacity=".17" stroke-width=".15"/>
        <rect x="2.4" y="1.1" width="1.3" height="1.6" fill="#435766" stroke="#f6e9cd" stroke-width=".25"/>
      </g>
    </g>
    <g transform="translate(93 7)" fill="#1b514a">
      <circle r="4.35" fill="#fffdf5" stroke="#9fb4a7" stroke-width=".2"/>
      <text y="-1.05" text-anchor="middle" font-size="2.5" font-weight="700">北</text>
      <path d="M0-.6L-1.8 3 0 2Z"/><path d="M0-.6L1.8 3 0 2Z" fill="#d27444"/>
    </g>
    <g transform="translate(4 95)" fill="#26473d">
      <path d="M0-1V0H10V-1M5 0V-.7" fill="none" stroke="#26473d" stroke-width=".35"/>
      <text x="5" y="-1.65" text-anchor="middle" font-size="2.65" font-weight="600">10 米</text>
    </g>
  </g>
</template>
