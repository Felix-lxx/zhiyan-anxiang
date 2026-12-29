<script setup lang="ts">
import type { Vehicle } from '../domain/drill'

defineProps<{ vehicles?: Vehicle[] }>()

// Both plans are in metres, with positive Y down. The 3D yaw is about +Y
// with a -Z forward axis, so its sign reverses on an SVG plan.
function pose(vehicle: Vehicle) {
  const degrees = -(vehicle.heading_radians ?? 0) * 180 / Math.PI
  return `translate(${vehicle.x} ${vehicle.y}) rotate(${degrees})`
}
</script>

<template>
  <g v-for="vehicle in vehicles" :key="vehicle.id" :transform="pose(vehicle)" class="plan-vehicle" pointer-events="none">
    <title>{{ vehicle.name }} · {{ vehicle.reason }}</title>
    <template v-if="vehicle.kind === 'firetruck'">
      <rect x="-1.225" y="-3.1" width="2.45" height="6.2" rx=".34" fill="#b73322" stroke="#fff7de" stroke-width=".15"/>
      <path d="M-.94-2.58H.94L.76-1.85H-.76Z" fill="#153840"/>
      <path d="M-.86-1.25H.86M-.54-.56V2.62M.54-.56V2.62M-.54.1H.54M-.54.94H.54M-.54 1.78H.54" stroke="#ffebc0" stroke-width=".2"/>
    </template>
    <template v-else>
      <rect x="-1.15" y="-2.6" width="2.3" height="5.2" rx=".42" fill="#fffdf4" stroke="#34565b" stroke-width=".15"/>
      <path d="M-.87-2.1H.87L.72-1.36H-.72Z" fill="#164654"/>
      <path d="M-.81.57H.81M0-.24V1.38" stroke="#bf3529" stroke-width=".52"/>
    </template>
  </g>
</template>
