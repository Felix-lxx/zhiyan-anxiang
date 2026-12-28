<script setup lang="ts">
import type { MapKind } from '../domain/mapDirector'

withDefaults(defineProps<{kind:MapKind|'incidents';size?:number}>(),{size:18})
// Filled silhouettes keep small field annotations legible on dark or light maps.
const paths:Record<MapKind|'incidents',string>={
  fire:'M12 1c.5 5.1-4.4 6-5.7 10.2A8.2 8.2 0 0 1 5 7.9C.1 15.5 4.6 22 10.7 22.8c-2-1.9-2-4.6-.6-6.6l2.3-3.2c.2 2.9 4.2 4.6 2.2 9.4 6.4-2.2 8.3-8.9 4.3-14.8-.1 1.7-.8 3.2-1.6 3.7C17.3 6.9 15.7 3.3 12 1Z',
  elder:'M16 1a2.4 2.4 0 1 0 0 4.8A2.4 2.4 0 1 0 16 1M8.4 6l3.6-.3 2.3 2 1.3 2.8 3.6 1.2-.7 2.1-4.8-1.6-1.8-2.7-1.1 4.1 3.1 3.1.3 6.3h-2.6l-.5-5.2-2.3-1.9-1.6 3.3L3.7 23l-1.9-1.7 3.3-4.1 1.7-5L8 8.7 6.3 10l-1.2 3.6-2.1-.8L4.7 8ZM18.8 12H21v11h-1.6v-9.5h-.6Z',
  block:'M2 5h20v10H2Zm2 2v5.7L8.1 7Zm7 0-4.2 6H10l4.2-6Zm6 0-4.2 6H16l4-5.7V7ZM4 16h3v5H4Zm13 0h3v5h-3Z',
  reopen:'M2 6h10v3H2zm0 9h10v3H2zm9-4h6.2l-3.7-3.7L15.6 5l7 7-7 7-2.1-2.3 3.7-3.7H11Z',
  explosion:'M10 1l4 7 7-4-3 7 5 4-7 1v6l-5-5-8 4 4-7-6-4 8-.2Z M11 8l-.2 3.6-3 .3 2.7 1.6-1.6 3 3.1-1.8 2.4 2.4-.2-2.8 3.7-.6-2.8-1.9 1.1-2.8-2.9 1.6Z',
  burnout:'M13.6 1 3 14h7L8.4 23 21 9h-8Z',
  collapse:'M3 3h11l-3 6 2 5-3 7H3Zm2 3v3h3V6Zm0 6v3h3v-3ZM16 6l7 3-5 13-6-1 3-7-2-4Zm.8 3.2-1 2.4 2.5 1 1-2.4Z',
  tree_fire:'M9 1 2 11h3L1 17h6v5h3v-5H8l3.9-6.1L10 11l2-4ZM17 6c.1 4-3 5.1-3.7 8l-.8-2.3C9.3 17 12.9 21.7 16 22c-.8-1.5-.7-2.8.8-5.3.3 1.5 2.1 2.7 1.3 5 5.2-2 5.4-7.2 2.5-10.7l-.6 2c0-3-1-5-3-7Z',
  stampede:'M12 3a3.1 3.1 0 1 0 .1 6.2A3.1 3.1 0 0 0 12 3M4 5a2.4 2.4 0 1 0 .1 4.8A2.4 2.4 0 1 0 4 5M20 5a2.4 2.4 0 1 0 .1 4.8A2.4 2.4 0 1 0 20 5M7 20v-5a5 4.3 0 0 1 10 0v5ZM1 18v-4c0-2.4 3.4-4 5.9-2.3Q5 13 5 15v3ZM23 18h-4v-3q0-2-1.9-3.3C20 10 23 11.6 23 14Z',
  incidents:'M12 2 23 21H1ZM11 8v7h2V8Zm0 8.5v2h2v-2Z',
}
</script>
<template>
  <svg class="map-symbol" :width="size" :height="size" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path :d="paths[kind]" fill-rule="evenodd"/>
  </svg>
</template>
