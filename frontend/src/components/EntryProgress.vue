<script lang="ts">
export const entryTimeoutMs = 10_000
const phases = {
  session: { text: '恢复登录状态', from: 8, to: 65 },
  login: { text: '验证账号', from: 8, to: 65 },
  profile: { text: '读取个人设置', from: 65, to: 90 },
  opening: { text: '进入工作台', from: 90, to: 98 },
  community: { text: '读取社区项目', from: 10, to: 96 },
  invite: { text: '验证加入码', from: 10, to: 96 },
}
export type EntryPhase = keyof typeof phases
</script>

<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
const props = defineProps<{ phase: EntryPhase }>()
const current = computed(() => phases[props.phase])
const start = performance.now()
const now = ref(start)
const phaseStart = ref(start)
watch(() => props.phase, () => { phaseStart.value = now.value = performance.now() })
const timer = window.setInterval(() => { now.value = performance.now() }, 150)
onUnmounted(() => window.clearInterval(timer))

// Only a completed request advances to the next stage. Interpolate within its bounds.
const progress = computed(() => {
  const { from, to } = current.value
  return Math.round(from + (to - from) * (1 - Math.exp(-(now.value - phaseStart.value) / 1150)))
})
const timing = computed(() => {
  const elapsed = Math.floor((now.value - start) / 1000)
  const estimate = Math.min(3 - elapsed, props.phase === 'profile' || props.phase === 'opening' ? 1 : 3)
  if (estimate > 0) return `预计还需 ${estimate} 秒`
  if (props.phase === 'profile' || props.phase === 'opening') return `已等待 ${elapsed} 秒`
  const remaining = Math.ceil((phaseStart.value + entryTimeoutMs - now.value) / 1000)
  return remaining > 0 ? `已等 ${elapsed} 秒，${remaining} 秒后超时` : '连接超时'
})
</script>

<template>
  <span class="entry-progress">
    <span class="entry-progress__labels"><span role="status">{{ current.text }}</span><span>{{ timing }}</span></span>
    <span class="entry-progress__track" role="progressbar" :aria-label="current.text" :aria-valuenow="progress"
          aria-valuemin="0" aria-valuemax="100"><span :style="{ width: progress + '%' }" /></span>
  </span>
</template>

<style scoped>
.entry-progress { display:grid; width:100%; gap:11px; font-size:15px; font-weight:500; line-height:1.4; text-align:left; }
.entry-progress__labels { display:flex; flex-wrap:wrap; justify-content:space-between; gap:4px 12px; }
.entry-progress__labels>span:last-child { font-variant-numeric:tabular-nums; opacity:.86; }
.entry-progress__track { display:block; height:6px; overflow:hidden; background:color-mix(in srgb, currentColor 15%, transparent); border-radius:5px; }
.entry-progress__track>span { display:block; height:100%; border-radius:inherit; background:currentColor; transition:width .25s ease-out; }
@media (prefers-reduced-motion:reduce) { .entry-progress__track>span { transition:none; } }
</style>
