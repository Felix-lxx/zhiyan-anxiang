<script setup lang="ts">
defineProps<{kind:'fire'|'elder'|'block'|'reopen'}>()
</script>

<template>
  <svg class="map-tool-icon" viewBox="0 0 40 40" width="34" height="34" aria-hidden="true"
    fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round">
    <g v-if="kind==='fire'">
      <path fill="currentColor" fill-opacity=".11" d="M20 3c2.7 8.8-10.3 10.9-6 19-3.8-1.6-4.6-6.2-4.6-6.2C2 28 11.6 36 19.8 36 31 36 37 24.2 29.3 14c.2 3.5-1 5.4-2.4 6.2C29 13 25.5 6.5 20 3Z"/>
      <path d="M17 35c-5-5 2.7-8.4 3.5-13.8 5.4 5.8 6 10.6 1.9 14.3" fill="currentColor" fill-opacity=".36"/>
    </g>
    <g v-else-if="kind==='elder'">
      <circle cx="22" cy="7.5" r="4" fill="currentColor" fill-opacity=".16"/>
      <path d="M8 35.5h3.3l5.5-12 5.6 4.7 1 7.3H27m-10.2-12L19 15l3.8 5.8 6.2.7M9.3 23l2-6.8 4.3-2.2c1.7-.9 3.3-.4 4.3 1.1M28 21v-1a2.5 2.5 0 0 1 5 0v15.5"/>
      <path d="M13 23h3.8L19 15l-3 .3Z" fill="currentColor" fill-opacity=".2" stroke="none"/>
    </g>
    <g v-else-if="kind==='block'">
      <rect x="3.5" y="12" width="33" height="12" rx="2" fill="currentColor" fill-opacity=".12"/>
      <path d="M9 12V7.5h4V12m14 0V7.5h4V12M10 24l-2 9m22-9 2 9M4 33h9m14 0h9"/>
      <path d="m5 23 7-11h4L9 23zm10 0 7-11h4l-7 11zm10 0 7-11h4l-7 11z" fill="currentColor" stroke="none"/>
    </g>
    <g v-else>
      <path d="M10 6 4.5 34M30 6l5.5 28M20 34v-6m0-6V6m-7 7 7-7 7 7"/>
      <path d="m9 34 5-27h12l5 27" stroke="none" fill="currentColor" fill-opacity=".1"/>
    </g>
  </svg>
</template>
