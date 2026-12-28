<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { createApiClient } from '../api/client'
import AppIcon from './AppIcon.vue'
import UiButton from './ui/UiButton.vue'

interface DrillRecord {
  id: string
  name: string
  ended_at: string | null
  elapsed_seconds: number
  score: number
  score_details: Array<{ name: string; score: number; max_score: number; evidence: string }>
  recommendations: string[]
  summary: { total: number | null; evacuated: number | null; counted: number | null; smoke_exposed: number | null; missing: number | null; congested: number | null }
  tasks: { completed: number; total: number }
  evidence_count: number
  ending?: {fire_intensity:number|null; timely:number|null; survey_only:boolean}
}
interface Comparison {
  comparability?: { status: 'matched' | 'different' | 'unverified'; differences: string[]; notice: string; can_rank?: boolean; end_differences?: string[] }
  baseline: DrillRecord
  candidate: DrillRecord
  delta: { score: number; elapsed_seconds: number; evacuated: number | null; smoke_exposed: number | null; missing: number | null; congested: number | null; tasks_completed: number; counted?:number|null; timely?:number|null; fire_intensity?:number|null }
  verdict: string
  improvements: string[]
  regressions: string[]
  disclaimer: string
}
interface ComparisonResponse { runs: DrillRecord[]; comparison: Comparison | null }

const props = defineProps<{ apiBaseUrl: string; accessToken: string; sceneId: string; sceneName: string; currentId?: string; previousId?: string }>()
const emit = defineEmits<{ close: []; openDrill: [drillId: string] }>()
const api = createApiClient(props.apiBaseUrl, () => props.accessToken)
const runs = ref<DrillRecord[]>([])
const baselineId = ref('')
const candidateId = ref('')
const comparison = ref<Comparison | null>(null)
const loading = ref(false)
const comparing = ref(false)
const error = ref('')
let requestGeneration = 0

const baseline = computed(() => runs.value.find(run => run.id === baselineId.value) ?? null)
const candidate = computed(() => runs.value.find(run => run.id === candidateId.value) ?? null)
const canCompare = computed(() => Boolean(baselineId.value && candidateId.value && baselineId.value !== candidateId.value))
const comparable = computed(() => comparison.value?.comparability?.can_rank === true)
const metrics = computed(() => comparison.value ? [
  { key: 'score', label: '综合评分', baseline: comparison.value.baseline.score, candidate: comparison.value.candidate.score, delta: comparison.value.delta.score, unit: '分', positive: 'higher' },
  { key: 'elapsed_seconds', label: comparable.value ? '处置用时' : '演练时长', baseline: comparison.value.baseline.elapsed_seconds, candidate: comparison.value.candidate.elapsed_seconds, delta: comparison.value.delta.elapsed_seconds, unit: '秒', positive: 'lower' },
  { key: 'evacuated', label: '到达集合点', baseline: comparison.value.baseline.summary.evacuated, candidate: comparison.value.candidate.summary.evacuated, delta: comparison.value.delta.evacuated, unit: '人', positive: 'higher' },
  { key: 'counted', label: '集合清点', baseline: comparison.value.baseline.summary.counted, candidate: comparison.value.candidate.summary.counted, delta: comparison.value.delta.counted, unit: '人', positive: 'higher' },
  { key: 'smoke_exposed', label: '烟气暴露', baseline: comparison.value.baseline.summary.smoke_exposed, candidate: comparison.value.candidate.summary.smoke_exposed, delta: comparison.value.delta.smoke_exposed, unit: '人', positive: 'lower' },
  { key: 'missing', label: '失联人员', baseline: comparison.value.baseline.summary.missing, candidate: comparison.value.candidate.summary.missing, delta: comparison.value.delta.missing, unit: '人', positive: 'lower' },
  { key: 'congested', label: '拥堵人员', baseline: comparison.value.baseline.summary.congested, candidate: comparison.value.candidate.summary.congested, delta: comparison.value.delta.congested, unit: '人', positive: 'lower' },
  { key: 'tasks_completed', label: '完成任务', baseline: comparison.value.baseline.tasks.completed, candidate: comparison.value.candidate.tasks.completed, delta: comparison.value.delta.tasks_completed, unit: '项', positive: 'higher' },
  { key: 'timely', label: '按时核验', baseline: comparison.value.baseline.ending?.timely, candidate: comparison.value.candidate.ending?.timely, delta: comparison.value.delta.timely, unit: '项', positive: 'higher' },
  { key: 'fire_intensity', label: '结束火势指数', baseline: comparison.value.baseline.ending?.fire_intensity, candidate: comparison.value.candidate.ending?.fire_intensity, delta: comparison.value.delta.fire_intensity, unit: '', positive: 'lower' },
].filter(metric => metric.baseline != null && metric.candidate != null && metric.delta != null &&
  !(comparison.value?.baseline.ending?.survey_only && comparison.value?.candidate.ending?.survey_only && ['evacuated','counted'].includes(metric.key))) as Array<{ key: string; label: string; baseline: number; candidate: number; delta: number; unit: string; positive: string }> : [])

function formatDate(value: string | null): string {
  if (!value) return '结束时间未记录'
  return new Intl.DateTimeFormat('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).format(new Date(value))
}
function deltaText(delta: number, unit: string): string { return `${delta > 0 ? '+' : ''}${delta}${unit}` }
function deltaTone(metric: { delta: number; positive: string }): string {
  if (!comparable.value) return 'neutral'
  if (!metric.delta) return 'neutral'
  return (metric.delta > 0) === (metric.positive === 'higher') ? 'better' : 'worse'
}
function swapRuns(): void {
  invalidateComparison()
  const previous = baselineId.value
  baselineId.value = candidateId.value
  candidateId.value = previous
}
function invalidateComparison(): void {
  ++requestGeneration
  comparison.value = null
  comparing.value = false
  error.value = ''
}
async function loadRuns(): Promise<void> {
  const generation = ++requestGeneration
  loading.value = true; error.value = ''; comparison.value = null
  try {
    const params = new URLSearchParams()
    if (props.currentId) params.set('candidate_id',props.currentId)
    if (props.previousId && props.previousId!==props.currentId) params.set('baseline_id',props.previousId)
    const payload = await api.get<ComparisonResponse>(`/scenes/${encodeURIComponent(props.sceneId)}/outcome-comparison${params.size?'?'+params:''}`)
    if (generation !== requestGeneration) return
    runs.value = payload.runs
    const index = payload.runs.findIndex(run => run.id === props.currentId)
    const selected = index >= 0 ? index : 0
    candidateId.value = payload.runs[selected]?.id ?? ''
    const previous = payload.runs.find(run => run.id === props.previousId && run.id !== candidateId.value)
    baselineId.value = previous?.id ?? payload.runs[selected+1]?.id ?? payload.runs.find(run => run.id !== candidateId.value)?.id ?? ''
    loading.value = false
    if (payload.comparison && payload.comparison.candidate.id===candidateId.value && payload.comparison.baseline.id===baselineId.value)
      comparison.value=payload.comparison
    else if (canCompare.value) await loadComparison()
  } catch (cause) {
    if (generation === requestGeneration) error.value = cause instanceof Error ? cause.message : '训练记录读取失败。'
  } finally { if (generation === requestGeneration) loading.value = false }
}
async function loadComparison(): Promise<void> {
  if (!canCompare.value) { comparison.value = null; return }
  const generation = ++requestGeneration
  comparing.value = true; error.value = ''; comparison.value = null
  try {
    const query = new URLSearchParams({ baseline_id: baselineId.value, candidate_id: candidateId.value })
    const payload = await api.get<ComparisonResponse>(`/scenes/${encodeURIComponent(props.sceneId)}/outcome-comparison?${query}`)
    if (generation === requestGeneration) { runs.value = payload.runs; comparison.value = payload.comparison }
  } catch (cause) {
    if (generation === requestGeneration) { comparison.value = null; error.value = cause instanceof Error ? cause.message : '训练对比失败。' }
  } finally { if (generation === requestGeneration) comparing.value = false }
}

watch([() => props.sceneId, () => props.currentId, () => props.previousId], () => void loadRuns(), { immediate: true })
</script>

<template>
  <section class="comparison-sheet" :class="{'comparison-sheet--replay':currentId}" aria-labelledby="comparison-title">
    <header class="comparison-heading">
      <div><h2 id="comparison-title">训练成效对比</h2><p>{{ sceneName }} · 只比较已经结束并生成评分证据的训练。</p></div>
      <button class="comparison-close" type="button" aria-label="关闭训练对比" @click="emit('close')"><AppIcon name="close" :size="18" /></button>
    </header>

    <p v-if="error" class="comparison-message" role="alert">{{ error }} <button type="button" @click="loadRuns">重新读取</button></p>
    <p v-if="!loading && !error && currentId && !runs.some(run=>run.id===currentId)" class="comparison-message">本场不在可比较记录中，请先核对下方所选场次。</p>
    <div v-if="loading" class="comparison-state" aria-live="polite"><span></span><p>正在读取训练证据…</p></div>
    <div v-else-if="error && !runs.length"></div>
    <div v-else-if="runs.length < 2" class="comparison-empty">
      <AppIcon name="compare" :size="28" /><div><h3>需要两次已结束训练</h3><p>完成一次基线训练，再调整路线或调度策略完成复演，这里会核对冻结条件并展示结果差值。</p></div>
    </div>
    <template v-else>
      <form class="comparison-picker" @submit.prevent="loadComparison">
        <label><span>基线训练</span><select v-model="baselineId" @change="invalidateComparison"><option v-for="run in runs" :key="run.id" :value="run.id" :disabled="run.id === candidateId">{{ run.name }} · {{ formatDate(run.ended_at) }}</option></select><small v-if="baseline">{{ baseline.evidence_count }} 条事件证据 · {{ baseline.score }} 分</small></label>
        <button class="swap-button" type="button" aria-label="交换基线与复演训练" @click="swapRuns"><AppIcon name="swap" :size="19" /></button>
        <label><span>复演训练</span><select v-model="candidateId" @change="invalidateComparison"><option v-for="run in runs" :key="run.id" :value="run.id" :disabled="run.id === baselineId">{{ run.name }} · {{ formatDate(run.ended_at) }}</option></select><small v-if="candidate">{{ candidate.evidence_count }} 条事件证据 · {{ candidate.score }} 分</small></label>
        <UiButton type="submit" variant="primary" :loading="comparing" :disabled="!canCompare">生成对比</UiButton>
      </form>

      <div v-if="comparison" class="comparison-result" aria-live="polite">
        <section class="comparison-basis" aria-label="对比条件核对">
          <h3>{{ comparison.comparability?.status==='matched'?'冻结条件一致':comparison.comparability?.status==='different'?'冻结条件存在差异':'同条件尚未确认' }}</h3>
          <p>{{ comparison.comparability?.notice ?? '当前记录未提供完整条件核对，请勿把结果差值直接解释为方案收益。' }}</p>
          <ul v-if="comparison.comparability?.differences.length || comparison.comparability?.end_differences?.length">
            <li v-for="difference in [...(comparison.comparability?.differences??[]),...(comparison.comparability?.end_differences??[])]" :key="difference">{{difference}}</li>
          </ul>
        </section>
        <div class="comparison-verdict"><AppIcon :name="!comparable||comparison.regressions.length ? 'inspect' : 'check'" :size="22" /><div><strong>{{ comparison.verdict }}</strong></div></div>
        <div class="comparison-table-wrap">
          <table>
            <caption>变化量 = 复演 − 基线</caption>
            <thead><tr><th scope="col">指标</th><th scope="col">基线</th><th scope="col">复演</th><th scope="col">变化</th></tr></thead>
            <tbody><tr v-for="metric in metrics" :key="metric.key"><th scope="row">{{ metric.label }}</th><td>{{ metric.baseline }}{{ metric.unit }}</td><td>{{ metric.candidate }}{{ metric.unit }}</td><td><span class="delta" :data-tone="deltaTone(metric)">{{ deltaText(metric.delta, metric.unit) }}</span></td></tr></tbody>
          </table>
        </div>
        <div v-if="comparable" class="comparison-findings">
          <section><h3>形成改善</h3><ul v-if="comparison.improvements.length"><li v-for="item in comparison.improvements" :key="item"><AppIcon name="check" :size="15" />{{ item }}</li></ul><p v-else>无改善项</p></section>
          <section><h3>需要复盘</h3><ul v-if="comparison.regressions.length"><li v-for="item in comparison.regressions" :key="item"><AppIcon name="inspect" :size="15" />{{ item }}</li></ul><p v-else>无退步项</p></section>
        </div>
        <div class="comparison-actions"><p>{{ comparison.disclaimer }}</p><div><UiButton variant="ghost" @click="emit('openDrill', comparison.baseline.id)">打开基线回放</UiButton><UiButton variant="secondary" @click="emit('openDrill', comparison.candidate.id)"><AppIcon name="play" :size="16" />打开复演回放</UiButton></div></div>
      </div>
    </template>
  </section>
</template>

<style scoped>
.comparison-sheet{margin-top:2rem;border-top:1px solid var(--border-default,#aeb8b5);background:var(--surface-panel,#faf9f4);color:var(--text-primary,#1e2928)}
.comparison-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:1.5rem;padding:1.25rem 0 1rem}.comparison-heading h2{margin:0;font-size:1.35rem;letter-spacing:-.015em}.comparison-heading p{margin:.4rem 0 0;color:var(--text-secondary,#65736f);font-size:14px}.comparison-close,.swap-button{display:grid;place-items:center;min-width:44px;min-height:44px;border:1px solid var(--border-default,#aeb8b5);border-radius:8px;background:transparent;color:inherit}.comparison-close:hover,.swap-button:hover{background:var(--surface-subtle,#e8ece5)}
.comparison-message{margin:0 0 1rem;border:1px solid #d6a18f;border-radius:8px;background:#fbede7;color:#7f2f1d;padding:.75rem}.comparison-message button{border:0;background:transparent;color:inherit;font-weight:700;text-decoration:underline;text-underline-offset:3px}.comparison-state,.comparison-empty{display:flex;align-items:center;gap:1rem;min-height:9rem;border-top:1px solid #d3dad6;border-bottom:1px solid #d3dad6;color:#53635f}.comparison-state span{width:1rem;height:1rem;border:2px solid #aeb8b5;border-top-color:#173f3e;border-radius:50%;animation:spin .8s linear infinite}.comparison-empty h3,.comparison-empty p{margin:0}.comparison-empty p{max-width:58ch;margin-top:.4rem;color:#71807d;font-size:14px;line-height:1.6}
.comparison-picker{display:grid;grid-template-columns:minmax(0,1fr) 44px minmax(0,1fr) auto;align-items:end;gap:.8rem;border-top:1px solid #d3dad6;border-bottom:1px solid #d3dad6;padding:1rem 0}.comparison-picker label{display:grid;gap:.35rem;min-width:0}.comparison-picker label>span{font-size:14px;font-weight:750}.comparison-picker select{width:100%;min-height:44px;border:1px solid #aeb8b5;border-radius:8px;background:#fff;color:#1e2928;padding:0 .7rem}.comparison-picker small{color:#71807d;font-size:14px}.swap-button{align-self:center;margin-top:.2rem}.comparison-picker :deep(.ui-button){min-width:7.5rem;margin-bottom:1.1rem}
.comparison-result{padding-top:1rem}.comparison-verdict{display:flex;align-items:flex-start;gap:.8rem;background:#e8ece5;padding:1rem}.comparison-verdict strong{display:block;font-size:16px}.comparison-verdict p{margin:.3rem 0 0;color:#65736f;font-size:14px}.comparison-table-wrap{overflow-x:auto;border-bottom:1px solid #d3dad6}.comparison-table-wrap table{width:100%;table-layout:fixed;border-collapse:collapse;font-variant-numeric:tabular-nums}.comparison-table-wrap th,.comparison-table-wrap td{border-bottom:1px solid #dfe4e1;padding:.72rem;text-align:right;font-size:16px}.comparison-table-wrap th:first-child{text-align:left}.comparison-table-wrap thead th{color:#71807d;font-size:14px;font-weight:650}.comparison-table-wrap tbody th{color:#34423f;font-weight:650}.delta{display:inline-flex;min-width:3.8rem;justify-content:center;border-radius:999px;padding:.18rem .45rem;font-weight:750}.delta[data-tone="better"]{background:#e1f1e8;color:#14543f}.delta[data-tone="worse"]{background:#f8e5df;color:#8a351f}.delta[data-tone="neutral"]{background:#eceeea;color:#687570}
.comparison-findings{display:grid;grid-template-columns:1fr 1fr;gap:2rem;padding:1.1rem 0}.comparison-findings section+section{border-left:1px solid #d3dad6;padding-left:2rem}.comparison-findings h3{margin:0;font-size:18px}.comparison-findings ul{display:grid;gap:.45rem;margin:.7rem 0 0;padding:0;list-style:none}.comparison-findings li{display:flex;align-items:center;gap:.45rem;color:#465652;font-size:14px}.comparison-findings p{margin:.7rem 0 0;color:#71807d;font-size:14px}.comparison-actions{display:flex;align-items:center;justify-content:space-between;gap:1.5rem;border-top:1px solid #d3dad6;padding:1rem 0}.comparison-actions>p{max-width:62ch;margin:0;color:#71807d;font-size:14px;line-height:1.55}.comparison-actions>div{display:flex;gap:.6rem;flex:0 0 auto}.comparison-actions :deep(.ui-button){gap:.4rem}
@keyframes spin{to{transform:rotate(360deg)}}
@media(max-width:860px){.comparison-picker{grid-template-columns:1fr 44px 1fr}.comparison-picker :deep(.ui-button){grid-column:1/-1;width:100%;margin:0}.comparison-actions{align-items:flex-start;flex-direction:column}.comparison-actions>div{width:100%;flex-wrap:wrap}}
@media(max-width:620px){.comparison-picker{grid-template-columns:1fr}.swap-button{justify-self:center;transform:rotate(90deg)}.comparison-findings{grid-template-columns:1fr;gap:1rem}.comparison-findings section+section{border-top:1px solid #d3dad6;border-left:0;padding-top:1rem;padding-left:0}.comparison-actions>div{display:grid;width:100%}.comparison-heading p{max-width:34ch}.comparison-picker select{font-size:1rem}}
@media(prefers-reduced-motion:reduce){.comparison-state span{animation:none}}
/* Results remain readable at phone widths, without shrinking numerical text. */
.comparison-sheet { font-size:16px; line-height:1.65; }
.comparison-sheet { container: outcome-comparison / inline-size; }
.comparison-picker { grid-template-columns:minmax(0,1fr); }
.swap-button { justify-self:center; }
.comparison-picker :deep(.ui-button) { margin-bottom:0; width:100%; }
.comparison-actions { align-items:stretch; flex-direction:column; }
.comparison-actions>div { display:grid; }
.comparison-findings { grid-template-columns:minmax(0,1fr); gap:16px; }
.comparison-findings section+section { border-left:0; padding-left:0; border-top:1px solid var(--border-default,#aeb8b5); padding-top:16px; }
@container outcome-comparison (min-width:680px) {
 .comparison-picker { grid-template-columns:minmax(0,1fr) 44px minmax(0,1fr) auto; }
 .comparison-picker :deep(.ui-button) { width:auto; }
 .comparison-actions { flex-direction:row; align-items:center; }
 .comparison-actions>div { display:flex; }
 .comparison-findings { grid-template-columns:repeat(2,minmax(0,1fr)); }
}
.comparison-picker select { font:inherit; min-width:0; max-width:100%; }
.comparison-table-wrap th:first-child { width:34%; }
.comparison-table-wrap th,.comparison-table-wrap td { overflow-wrap:anywhere; padding:12px 6px; }
.comparison-table-wrap caption { padding:12px 0; text-align:left; font-size:14px; color:var(--text-secondary,#53635f); }
.comparison-basis { padding:16px 0; border-bottom:1px solid var(--border-default,#aeb8b5); }
.comparison-basis h3 { margin:0; font-size:18px; }
.comparison-basis p { margin:8px 0; overflow-wrap:anywhere; }
.comparison-basis ul { display:flex; flex-wrap:wrap; gap:8px 24px; margin:8px 0; padding-left:20px; font-size:14px; }
.comparison-findings li { align-items:flex-start; overflow-wrap:anywhere; }
.comparison-findings li :deep(svg) { flex-shrink:0; margin-top:5px; }
.comparison-actions>div { flex-wrap:wrap; }
@media(max-width:620px) {
 .comparison-picker { grid-template-columns:minmax(0,1fr); }
 .swap-button { justify-self:center; }
 .comparison-picker :deep(.ui-button) { margin-bottom:0; width:100%; }
 .comparison-actions { align-items:stretch; flex-direction:column; }
 .comparison-actions>div { display:grid; }
 .comparison-table-wrap th,.comparison-table-wrap td { padding:12px 3px; }
}
.comparison-sheet--replay{margin-top:12px;border-top:1px solid #4b6b5f;min-width:0;overflow-wrap:anywhere}
.comparison-sheet--replay .comparison-heading{gap:6px}
.comparison-sheet--replay .comparison-heading h2{font-size:18px}
.comparison-sheet--replay .comparison-heading p,.comparison-sheet--replay .comparison-empty p,.comparison-sheet--replay .comparison-actions p,.comparison-sheet--replay .comparison-picker small{color:#bcd8cd}
.comparison-sheet--replay :is(.comparison-close,.comparison-empty,.comparison-state,.comparison-verdict,.comparison-picker select,.swap-button,.comparison-table-wrap th){color:#e3f3ea;background:#153e35;border-color:#497569}
.comparison-sheet--replay :is(.comparison-verdict p,.comparison-verdict strong,.comparison-picker label,.comparison-table-wrap td,.comparison-findings h3,.comparison-findings li){color:#d4e8e1}
.comparison-sheet--replay .comparison-picker{gap:8px;min-width:0}
.comparison-sheet--replay .comparison-picker label{min-width:0}
.comparison-sheet--replay .comparison-table-wrap table{min-width:0;table-layout:fixed}
.comparison-sheet--replay .comparison-table-wrap :is(th,td){padding:10px 3px;font-size:14px;overflow-wrap:anywhere;white-space:normal}
.comparison-sheet--replay .delta[data-tone]{min-width:0;padding:2px 5px;color:#d4e7df;border-radius:4px;background:transparent;font-variant-numeric:tabular-nums}
.comparison-sheet--replay .delta[data-tone=better]{color:#a5ebd0;background:#194839}
.comparison-sheet--replay .delta[data-tone=worse]{color:#ffca91;background:#483120}
.comparison-sheet--replay .comparison-table-wrap :is(th,td){border-color:#37594f}
</style>
