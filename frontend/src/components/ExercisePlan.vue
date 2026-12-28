<script setup lang="ts">
import {computed,useId} from 'vue'
import type {SurveySite} from '../domain/patrol'
import {roadSegments,type FireSample,type XY} from '../domain/mapDirector'

const props=defineProps<{
  site:SurveySite;selected?:string|null;gardens:ReadonlyArray<XY & {width:number;depth:number}>
  fires?:FireSample[];fallen:Set<string>;closures:string[]
}>()
const uid='plan-'+useId().replace(/[^a-zA-Z0-9]/g,'')
const roads=computed(()=>roadSegments(props.site))
const footprints=computed(()=>props.site.objects.filter(o=>['building','charging_shed','micro_fire_station'].includes(o.type)))
const symbols=computed(()=>props.site.objects.filter(o=>['exit','fire_hydrant','assembly_point'].includes(o.type)))
const coordinates=(p:XY)=>'translate('+p.x+' '+p.y+')'
const treeContours=computed(()=>props.gardens.map((t,i)=>{
  const pts=Array.from({length:22},(_,j)=>{
    const a=Math.PI*2*j/22
    const r=.37+.044*Math.sin(j*4.15+i)+.038*Math.sin(j*7.12-i*2)
    return [t.x+Math.cos(a)*t.width*r,t.y+Math.sin(a)*t.depth*r].join(',')
  })
  return {...t,points:pts.join(' ')}
}))
</script>
<template>
  <g class="exercise-plan">
    <defs>
      <pattern :id="uid+'grid'" width="10" height="10" patternUnits="userSpaceOnUse">
        <path d="M10 0H0V10" fill="none" stroke="#9fada5" stroke-width=".09"/>
        <path d="M4.7 5h.6M5 4.7v.6" fill="none" stroke="#93a198" stroke-width=".075"/>
      </pattern>
      <pattern :id="uid+'damage'" width="1.1" height="1.1" patternUnits="userSpaceOnUse" patternTransform="rotate(37)">
        <rect width="1.1" height="1.1" fill="#e7d8cf"/><path d="M0 0V1.1" stroke="#864534" stroke-width=".34"/>
      </pattern>
    </defs>
    <rect width="100" height="100" fill="#e2e8e0"/>
    <rect width="100" height="100" :fill="'url(#'+uid+'grid)'"/>
    <rect x=".48" y=".48" width="99.04" height="99.04" stroke-width=".16" fill="none" stroke="#627770"/>
    <path v-for="i in 9" :key="i" :transform="'translate('+(i*10)+' 0)'"
      d="M0 .48V1.07M0 99.52V98.93" fill="none" stroke="#405952" stroke-width=".15"/>
    <g v-for="(t,i) in treeContours" :key="i">
      <polygon :points="t.points" fill="#c7d8c8" stroke="#92aa99" stroke-width=".12"/>
      <circle :cx="t.x" :cy="t.y" r=".19" fill="#7c9781"/>
    </g>
    <line v-for="edge in site.walkways" :key="edge.id" :x1="edge.start.x" :x2="edge.end.x" :y1="edge.start.y" :y2="edge.end.y"
      stroke="#c7ccc7" :stroke-width="edge.width_meters"/>
    <g v-for="(paint,i) in ['#92a19e','#fafaf6','#bbc4c4']" :key="paint"
      fill="none" stroke-linecap="round" :stroke="paint">
      <line v-for="r in roads" :key="r.id" :x1="r.a.x" :y1="r.a.y" :x2="r.b.x" :y2="r.b.y"
        :stroke-width="r.width_meters+[.98,.73,0][i]!"/>
    </g>
    <g v-for="r in roads" :key="r.id">
      <line :x1="r.a.x" :y1="r.a.y" :x2="r.b.x" :y2="r.b.y" stroke-width=".18" stroke-dasharray="1.1 .73"
        :stroke="r.status==='restricted'?'#ac6c24':'#ffffff'"/>
      <line v-if="closures.includes(r.id)" :x1="r.a.x" :y1="r.a.y" :x2="r.b.x" :y2="r.b.y"
        :stroke-width="r.width_meters" stroke="#ad3a2a" opacity=".24"/>
    </g>
    <g v-for="o in footprints" :key="o.id" :transform="coordinates(o)" stroke-linejoin="miter">
      <rect :x="-o.width/2+.46" :y="-o.depth/2+.46" :width="o.width" :height="o.depth" fill="#263e38" opacity=".18"/>
      <rect :x="-o.width/2" :y="-o.depth/2" :width="o.width" :height="o.depth"
        :stroke="selected===o.id?'#c85017':'#344b4b'" :stroke-width="selected===o.id?.41:.21"
        :fill="fallen.has(o.id)?'url(#'+uid+'damage)':o.type==='building'?'#f9faf7':'#c1d6d0'"/>
      <rect :x="-o.width/2+.46" :y="-o.depth/2+.46" :width="o.width-.92" :height="o.depth-.92"
        fill="none" stroke="#849a95" stroke-width=".13"/>
      <g v-if="o.type==='building'&&!fallen.has(o.id)">
        <rect :x="-.96" :y="o.depth/2-.68" width="1.92" height=".9" fill="#63867d" stroke="#405851" stroke-width=".12"/>
        <path :transform="'translate(0 '+(o.depth/2+.24)+')'" d="M-1 .25h2M-1 .54h2M-1 .83h2" stroke="#657b73" stroke-width=".12"/>
      </g>
    </g>
    <g v-for="o in symbols" :key="o.id" :transform="coordinates(o)">
      <g v-if="o.type==='fire_hydrant'">
        <rect x="-.81" y="-.81" width="1.62" height="1.62" fill="#fff" stroke="#924035" stroke-width=".16"/>
        <path d="M-.33-.51V.51M.33-.51V.51M-.33 0h.66" fill="none" stroke="#924035" stroke-width=".24"/>
      </g>
      <g v-else-if="o.type==='assembly_point'">
        <rect :x="-o.width/2" :y="-o.depth/2" :width="o.width" :height="o.depth" fill="#cae0d4" stroke="#45836e" stroke-width=".2" stroke-dasharray=".65 .25"/>
        <path d="M-1.66-1l1.09.64m1.1 0L1.66-1m0 2L.53.36m-1.1 0L-1.66 1" fill="none" stroke="#266454" stroke-width=".26"/>
      </g>
      <g v-else :transform="o.y<50?'rotate(0)':'rotate(180)'">
        <rect x="-1.47" y="-1.47" width="2.94" height="2.94" fill="#25654f"/>
        <path d="M0 .93V-.83M-.78-.1 0-.95.78-.1" fill="none" stroke="#fff" stroke-width=".32"/>
      </g>
    </g>
    <g v-for="source in fires" :key="source.hazard_id">
      <circle v-if="source.burn_center&&source.burn_radius" :cx="source.burn_center[0]" :cy="source.burn_center[1]"
        :r="source.burn_radius" fill="#523d3152" stroke="#805d4f" stroke-width=".16"/>
      <circle v-if="source.burn_center&&source.flame_radius" :cx="source.burn_center[0]" :cy="source.burn_center[1]"
        :r="source.flame_radius" fill="#d45c2f70" stroke="#ab4524" stroke-width=".25"/>
    </g>
    <g fill="#324e46" font-size="1.65" font-weight="600">
      <g transform="translate(94,5)">
        <text text-anchor="middle" y="-.9">北</text>
        <path d="M0 0 1.1 4 0 3.38-1.1 4Z" stroke="#324e46" stroke-width=".13"/>
        <path d="M0 .44V3.28L.88 3.8Z" fill="#f3f6f1"/>
      </g>
      <g transform="translate(3,96)">
        <rect x="-.8" y="-2.4" width="12.3" height="3.5" fill="#e2e8e0" opacity=".9"/>
        <text y="-.5">0</text><text x="10" y="-.5" text-anchor="end">10 m</text>
        <path d="M0 0H10V.52H0Z" fill="#fff" stroke="#324e46" stroke-width=".18"/>
        <path d="M0 0H5V.52H0Z"/>
      </g>
    </g>
  </g>
</template>
