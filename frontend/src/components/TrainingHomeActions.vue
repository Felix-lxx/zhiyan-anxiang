<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { createApiClient } from '../api/client'
import type { TrainingJourney } from '../domain/training'
import type { DrillIndex } from '../domain/drill'
import AppIcon from './AppIcon.vue'

const props = defineProps<{
  apiBaseUrl: string; accessToken: string
  unfinished: DrillIndex | null; review: DrillIndex | null; loading: boolean; busy: boolean
}>()
const emit = defineEmits<{ resume: []; prepare: []; review: [] }>()
const api = createApiClient(props.apiBaseUrl, () => props.accessToken)
const journey = ref<TrainingJourney | null>(null)
const reading = ref(false), error = ref(''), retry = ref(0)
function duration(seconds:number) {
  const days = Math.floor(seconds / 86400)
  const h = Math.floor(seconds / 3600) % 24
  const mm = String(Math.floor(seconds / 60) % 60).padStart(2,'0')
  const ss = String(seconds % 60).padStart(2,'0')
  const hours = days ? days + ' 天 ' + String(h).padStart(2,'0') + ':' : h ? h + ':' : ''
  return hours + mm + ':' + ss
}
const reviewHasDeductions = computed(() => {
  const score=props.review?.score
  return Boolean(score&&(score.total_score<100||score.details?.some(item=>item.max_score!==undefined&&item.score<item.max_score)))
})
watch([() => props.unfinished?.id, () => retry.value], async ([id], _, onCleanup) => {
  journey.value = null; error.value = ''; reading.value = false
  if (!id) return
  const controller = new AbortController()
  let active = true
  onCleanup(() => { active = false; controller.abort() })
  reading.value = true
  try {
    const value = await api.get<TrainingJourney | null>(`/drills/${id}/journey`, { signal: controller.signal })
    if (active) journey.value = value
  } catch (cause) {
    if (active) error.value = cause instanceof Error ? cause.message : '进度暂时无法读取'
  } finally { if (active) reading.value = false }
}, { immediate: true })
</script>

<template>
  <section class="training-home" :class="{ 'has-session': unfinished, 'has-briefing': journey && unfinished }" aria-label="训练工作安排">
    <div class="training-home__current">
      <div>
        <h2>{{ unfinished?.name || (loading ? '读取场次…' : '选择演练场景') }}</h2>
        <p v-if="unfinished" class="training-home__status">
          {{unfinished.status==='ready'?'候场':unfinished.status==='paused'?'已暂停':'进行中'}}
          · {{unfinished.resident_count??journey?.briefing.population??'—'}} 人
          <template v-if="reading"> · 读取进度…</template>
          <template v-else-if="journey"> · <time :datetime="'PT'+journey.as_of_seconds+'S'"><span class="ui-visually-hidden">进度读取至</span>{{duration(journey.as_of_seconds)}}</time></template>
        </p>
        <p v-if="error" class="training-home__error" role="status">未读取到进度 <button type="button" @click="retry++">重试</button></p>
      </div>
      <div v-if="journey && unfinished" class="training-home__target">
        <strong>{{journey.title}}</strong><p v-if="journey.summary">{{journey.summary}}</p>
      </div>
    </div>
    <div class="training-home__next">
      <button v-if="unfinished" class="training-home__primary" type="button" :disabled="busy || loading"
        :aria-label="unfinished.status==='ready'?'核对简报并进入':'进入现场 · 查看当前任务'" :title="journey?.summary" @click="emit('resume')">
        {{unfinished.status==='ready'?'核对简报':'继续训练'}}<AppIcon name="arrowRight"/>
      </button>
      <button v-else class="training-home__primary" type="button" :disabled="busy || loading" @click="emit('prepare')">准备新训练<AppIcon name="arrowRight" /></button>
      <button v-if="unfinished" type="button" :disabled="busy || loading" @click="emit('prepare')"><AppIcon name="tasks"/>准备新训练</button>
      <button type="button" :disabled="busy || loading || !review" :title="review ? review.name + (reviewHasDeductions?' · 查看失分项':'') : '还没有完成的演练'" @click="emit('review')">
        <AppIcon name="history"/>上次复盘<strong v-if="review?.score">{{review.score.total_score}} 分</strong>
      </button>
    </div>
  </section>
</template>

<style scoped>
.training-home{
  display:grid;align-items:center;gap:var(--workspace-gap);margin:0 0 18px;
  padding:16px 0 18px;border-bottom:1px solid var(--border-default)
}
.training-home__current,.training-home__next{display:grid;gap:var(--workspace-gap);align-items:center;min-width:0}
.training-home.has-briefing .training-home__current{grid-template-columns:repeat(2,minmax(0,1fr))}
.training-home__current>div{min-width:0;text-wrap:pretty}
.training-home h2{font-size:20px;line-height:1.45;margin:0;overflow-wrap:anywhere;text-wrap:balance}
.training-home p{font-size:16px;line-height:1.55;margin:4px 0 0;color:var(--text-secondary)}
.training-home__target{padding-inline-start:var(--workspace-gap);border-inline-start:1px solid var(--border-default);font-size:18px;overflow-wrap:anywhere}
.training-home__target strong{line-height:1.5}
.training-home__status time{white-space:nowrap;font-variant-numeric:tabular-nums}
.training-home button{
  display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:10px 12px;min-height:46px;
  background:transparent;border:1px solid var(--border-default);color:var(--text-primary);
  border-radius:6px;font:inherit;cursor:pointer;white-space:nowrap
}
.training-home button:disabled{opacity:.6;cursor:default}
.training-home button:not(:disabled):hover{border-color:var(--action-primary);background:var(--color-brand-100)}
.training-home .training-home__primary{background:var(--action-primary);color:white;border-color:transparent}
.training-home .training-home__primary:not(:disabled):hover{background:var(--color-brand-900,#103832)}
.training-home__next{grid-template-columns:repeat(2,1fr);gap:clamp(8px,.8vw,16px)}
.training-home.has-session .training-home__next{grid-template-columns:1fr 1fr 1.2fr}
.training-home__next strong{color:var(--action-primary);font-variant-numeric:tabular-nums}
.training-home p.training-home__error{color:var(--status-danger)}
.training-home__error button{margin-left:8px;border:none;text-decoration:underline}
@media(min-width:1101px) and (max-height:860px){
  .training-home{padding:12px 0 14px;margin-bottom:14px}
}
@media(min-width:901px) and (max-width:1279px){
  .atlas-home .training-home .training-home__current,.atlas-home .training-home .training-home__next{grid-column:1/-1}
  .atlas-home .training-home:not(.has-briefing) .training-home__current{grid-column:1/6}
  .atlas-home .training-home:not(.has-briefing) .training-home__next{grid-column:6/-1}
}
@media(max-width:1440px){
  .training-home button{padding-inline:8px;gap:6px}
  .training-home__next button:last-child:has(strong) svg{display:none}
}
@media(max-width:900px){
  .training-home{gap:12px}
  .training-home h2{font-size:18px}
}
@media(max-width:690px){
  .training-home.has-briefing .training-home__current{grid-template-columns:minmax(0,1fr);gap:10px}
  .training-home__target{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 12px;border:0;padding:0}
  .training-home__target>p{margin:0}
  .training-home.has-session .training-home__next{grid-template-columns:1fr 1.15fr}
  .training-home.has-session .training-home__primary{grid-column:1/-1}
}
@media(max-width:375px){
  .training-home__next button:not(.training-home__primary) svg{display:none}
  .training-home__next button{padding-inline:4px}
}
</style>
