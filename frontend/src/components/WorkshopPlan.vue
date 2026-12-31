<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import type { ApiClient } from '../api/client'
import { fireKind, roadSegments, type Placement } from '../domain/mapDirector'
import type { SurveySite } from '../domain/patrol'
import AppIcon from './AppIcon.vue'
import MapSymbol from './MapSymbol.vue'

const props = defineProps<{ api:ApiClient; sceneId:string; placements:Placement[] }>()
const host = ref<HTMLElement>()
const site = shallowRef<SurveySite>()
const roads = computed(() => site.value ? roadSegments(site.value) : [])
const closed = computed(() => new Set(props.placements.filter(p => p.kind==='block' || p.kind==='burnout').flatMap(p => p.edge_ids)))
const markers = computed(() => props.placements.filter(p => !p.edge_ids.length))
const lots = computed(() => site.value?.objects.filter(o => ['building','charging_shed','micro_fire_station'].includes(o.type)) ?? [])
const empty = computed(() => site.value && !site.value.objects.length && !site.value.nodes.length && !markers.value.length)
const unavailable = ref(false)
const request = new AbortController()
let observer:IntersectionObserver | undefined

async function load() {
  observer?.disconnect()
  try {
    site.value = await props.api.get<SurveySite>('/scenes/'+props.sceneId+'/patrol-map', { signal:request.signal })
  } catch {
    // A thumbnail failure should never disable its archive.
    if (!request.signal.aborted) unavailable.value = true
  }
}
onMounted(() => {
  if (!host.value || !('IntersectionObserver' in window)) { void load(); return }
  observer = new IntersectionObserver(entries => {
    if (entries.some(entry => entry.isIntersecting)) void load()
  }, {rootMargin:'100px'})
  observer.observe(host.value)
})
onBeforeUnmount(() => { observer?.disconnect(); request.abort() })
</script>

<template>
  <span ref="host" class="slot-plan" aria-hidden="true">
    <AppIcon v-if="unavailable || empty" :name="empty?'pencil':'designMap'" :size="30"/>
    <svg v-else class="plan-drawing" viewBox="-8 -8 116 116" fill="none" stroke-linejoin="round">
      <g stroke-linecap="round">
        <line v-for="r in roads" :key="r.id" :x1="r.a.x" :y1="r.a.y" :x2="r.b.x" :y2="r.b.y"
          :stroke="closed.has(r.id)||r.status==='blocked'?'#c56c4b':'#84a197'" :stroke-width="Math.max(4,r.width_meters)"/>
        <line v-for="r in roads" :key="'dash-'+r.id" :x1="r.a.x" :y1="r.a.y" :x2="r.b.x" :y2="r.b.y"
          stroke="#faf8eb" stroke-dasharray="3 3" stroke-width=".95"/>
      </g>
      <g v-for="o in lots" :key="o.id" :transform="'translate('+(o.x-o.width/2)+' '+(o.y-o.depth/2)+')'">
        <rect x="1.8" y="2.5" :width="o.width" :height="o.depth" fill="#244a3e" opacity=".17"/>
        <rect :width="o.width" :height="o.depth" rx="1" stroke="#44695e" stroke-width="1.1" :fill="o.type==='building'?'#f8f6ea':'#c8d7c6'"/>
        <path v-if="o.type==='building'" :d="'M0 0L'+o.width/2+' '+o.depth/2+'L'+o.width+' 0M0 '+o.depth+'L'+o.width/2+' '+o.depth/2+'L'+o.width+' '+o.depth" stroke="#99afa2" stroke-width=".75"/>
      </g>
      <circle v-for="n in site?.nodes.filter(n=>n.is_exit)" :key="n.id" :cx="n.x" :cy="n.y" r="3.2" fill="#137858" stroke="#fff"/>
      <g v-for="(p,index) in markers" :key="index" :transform="'translate('+p.x+' '+p.y+')'">
        <circle r="7.1" :fill="fireKind(p.kind)?'#c95831':p.kind==='elder'?'#367699':'#886239'" stroke="white" stroke-width="1.2"/>
        <g transform="translate(-5 -5)" color="white"><MapSymbol :kind="p.kind" :size="10"/></g>
      </g>
    </svg>
  </span>
</template>

<style scoped>
.slot-plan {
  display:grid; place-items:center; width:100%; height:100%; min-height:0; color:#638073;
  border-radius:8px; overflow:hidden; border:1px solid #7a9b8d40; background-color:#dde8dc;
  background-image:linear-gradient(#446f5a0d 1px,transparent),linear-gradient(90deg,#446f5a0d 1px,transparent);
  background-size:12px 12px;
}
.plan-drawing { display:block; width:100%; height:100%; min-height:0; }
</style>
