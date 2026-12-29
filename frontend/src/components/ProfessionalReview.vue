<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { createApiClient } from '../api/client'
import AppIcon from './AppIcon.vue'

type Fact = { label: string; values: Record<string, number> }
type Finding = { title: string; analysis: string; evidence: string[]; check: string }
type Review = {
  status: 'idle' | 'unconfigured' | 'pending' | 'running' | 'ready' | 'failed'
  enabled: boolean
  revision: number
  model?: string
  source_sequence?: number
  failure?: string
  facts?: Record<string, Fact>
  trace?: Record<string, string>
  review?: { title: string; lead: string; findings: Finding[]; decision: string; limits: string }
}
const props = defineProps<{ apiBaseUrl: string; accessToken: string; drillId: string }>()
const emit = defineEmits<{ pending: [busy: boolean]; seek: [at: number] }>()
const api = createApiClient(props.apiBaseUrl, () => props.accessToken)
const result = ref<Review>()
const writing = ref(false)
const problem = ref(false)
const dialog = ref<HTMLDialogElement>()
const selected = ref<{ item: number; key: string }>()
const fact = computed(() => selected.value && result.value?.facts?.[selected.value.key])
const review = computed(() => result.value?.status === 'ready' ? result.value.review : undefined)
const pending = computed(() => writing.value || ['pending', 'running'].includes(result.value?.status ?? ''))
const label = computed(() => {
  if (problem.value) return '读取失败，请刷新状态。'
  if (writing.value) return '正在提交本场数据…'
  switch (result.value?.status) {
    case 'ready': return review.value?.title
    case 'idle': return '本场尚未分析。可用深度模型复核冻结记录。'
    case 'unconfigured': return '未配置深度模型。仍可导出本场数据与图表。'
    case 'pending': return '已排队，等待深度模型分析。'
    case 'running': return '正在核对本场轨迹、事件和统计证据…'
    case 'failed': return result.value.failure === 'verification'
      ? '回答未通过数据或格式核验，本版未发布。' : '模型未返回完整结论。评分和事件记录已保存，可重试分析。'
    default: return '正在读取本场分析…'
  }
})
const revision = computed(() => {
  const item = result.value
  return item?.revision ? [`第 ${item.revision} 版`, item.model, `截至事件 #${item.source_sequence}`].filter(Boolean).join(' · ') : ''
})
const retryLabel = computed(() => result.value?.status === 'idle' ? '开始分析' :
  result.value?.status === 'failed' ? '重试分析' : '重新分析')
const jumpAt = computed(() => {
  const values = fact.value?.values
  if (!values) return
  for (const key of ['核算时刻秒', '首次秒', '接上秒', '抵达秒', '批准时刻秒', '清点完成秒', '原派单秒', '调派秒']) {
    const n = values[key]
    if (typeof n === 'number' && n >= 0) return Math.ceil(n)
  }
})

let timer: number | undefined
let controller: AbortController | undefined
function cancel() {
  window.clearTimeout(timer)
  controller?.abort()
}

async function load(start = false) {
  cancel()
  const token = new AbortController()
  controller = token
  problem.value = false
  writing.value = start
  const path = '/drills/' + encodeURIComponent(props.drillId) + '/professional-review'
  try {
    const next = await api.request<Review>(path, {
      signal: token.signal, method: start ? 'POST' : 'GET', cache: 'no-store',
    })
    if (token.signal.aborted) return
    result.value = next
    if (next.status === 'pending' || next.status === 'running') {
      timer = window.setTimeout(() => void load(), 2200)
    }
  } catch {
    if (!token.signal.aborted) problem.value = true
  } finally {
    if (!token.signal.aborted) writing.value = false
  }
}

function startReview() {
  if (pending.value || !result.value?.enabled) return
  dialog.value?.close()
  selected.value = undefined
  void load(true)
}

function toggleFact(item: number, key: string) {
  const old = selected.value
  selected.value = old?.item === item && old.key === key ? undefined : { item, key }
}

function replay() {
  if (jumpAt.value === undefined) return
  dialog.value?.close()
  emit('seek', jumpAt.value)
}

watch(pending, value => emit('pending', value), { immediate: true })
watch(() => [props.drillId, props.accessToken], () => {
  result.value = undefined
  selected.value = undefined
  dialog.value?.close()
  void load()
}, { immediate: true })
onBeforeUnmount(() => {
  cancel()
  emit('pending', false)
})
</script>

<template>
  <div class="professional-review" :aria-busy="pending">
    <div class="pr-head">
      <span><AppIcon name="brain"/>AI 专业结论</span>
      <small v-if="result?.revision">第 {{ result.revision }} 版</small>
    </div>
    <p role="status">{{ label }}</p>
    <small v-if="pending">完成后自动更新。现在导出仅含已冻结的演练数据。</small>
    <small v-else-if="review">{{ result?.model }} · 依据本场记录生成，请核对原始证据。</small>
    <div v-if="!pending || problem" class="pr-actions">
      <button v-if="problem" type="button" @click="load()">刷新状态</button>
      <template v-else>
        <button v-if="review" type="button" class="pr-primary" @click="dialog?.showModal()">阅读结论</button>
        <button v-if="result?.enabled" type="button" @click="startReview">{{ retryLabel }}</button>
      </template>
    </div>
    <dialog ref="dialog" aria-label="AI 专业结论" class="pr-dialog" @close="selected=undefined">
      <template v-if="review">
        <header class="pr-top">
          <div><strong>AI 专业结论</strong><small>{{ revision }}</small></div>
          <button type="button" autofocus @click="dialog?.close()">关闭</button>
        </header>
        <div class="pr-content">
          <h2>{{ review.title }}</h2>
          <p class="pr-lead">{{ review.lead }}</p>
          <article v-for="(item,idx) in review.findings" :key="idx">
            <h3>{{ item.title }}</h3>
            <p>{{ item.analysis }}</p>
            <div class="pr-evidence" aria-label="查看引用证据">
              <span>查看依据</span>
              <button v-for="key in item.evidence" :key="key" type="button"
                :aria-expanded="selected?.item===idx && selected?.key===key"
                :title="result?.facts?.[key]?.label" @click="toggleFact(idx,key)">{{ key }}</button>
            </div>
            <div v-if="selected?.item===idx && fact" class="pr-fact">
              <strong>{{ fact.label }}</strong>
              <small v-if="result?.trace?.[selected.key]">对应回放 · {{ result.trace[selected.key] }}</small>
              <dl><div v-for="(value,key) in fact.values" :key="key"><dt>{{ key }}</dt><dd>{{ value }}</dd></div></dl>
              <button v-if="jumpAt!==undefined" type="button" @click="replay">回看第 {{ jumpAt }} 秒</button>
            </div>
            <p class="pr-check"><b>复验</b>{{ item.check }}</p>
          </article>
          <h3>下一轮取舍</h3>
          <p>{{ review.decision }}</p>
          <p class="pr-note"><b>适用边界</b>{{ review.limits }}</p>
          <small>本页为教学推演分析。重新分析会调用已配置的深度模型，导出文件记录当次版本。</small>
        </div>
      </template>
    </dialog>
  </div>
</template>

<style scoped>
.professional-review { color:#e2f4eb; background:#0d3128; border:1px solid #366652; padding:14px; border-radius:10px; margin:12px 0; grid-column:1/-1; min-width:0; }
.pr-head,.pr-head span,.pr-top,.pr-actions,.pr-evidence { display:flex; align-items:center; flex-wrap:wrap; gap:8px; }
.pr-head,.pr-top { justify-content:space-between; }
.pr-head span { color:#9fe6c5; font-weight:700; }
.pr-head svg { width:19px; }
.professional-review p { margin:9px 0; color:#effbf6; line-height:1.7; overflow-wrap:anywhere; font-size:15px; }
.professional-review small { display:block; font-size:13px; line-height:1.55; color:#bad4c9; overflow-wrap:anywhere; }
.professional-review button { min-height:36px; color:#dff9ee; background:#143c31; border:1px solid #50806e; padding:6px 13px; border-radius:7px; font-size:14px; cursor:pointer; }
.professional-review button:hover,.professional-review button[aria-expanded=true] { background:#1e5e49; border-color:#a6e6cd; }
.professional-review button.pr-primary { color:#083026; background:#a0e9c8; font-weight:650; }
.pr-actions:not(:empty) { margin-top:12px; }
.pr-dialog { position:fixed; color:#eef9f3; background:#0b261f; border:1px solid #4b7867; width:min(780px,94vw); max-height:88dvh; overflow:auto; overscroll-behavior:contain; padding:0; margin:auto; border-radius:14px; box-shadow:0 25px 100px #00100da8; text-align:left; }
.pr-dialog::backdrop { background:#010e0bcb; }
.pr-top { position:sticky; top:0; background:#103329; padding:15px clamp(18px,4vw,36px); border-bottom:1px solid #366452; z-index:2; }
.pr-top div { min-width:0; flex:1; }
.pr-top strong { color:#9be5c3; display:block; margin-bottom:2px; }
.pr-content { padding:22px clamp(18px,4vw,36px) 30px; }
.pr-content h2 { margin:0 0 16px; color:white; font-size:clamp(21px,3vw,26px); line-height:1.5; }
.pr-content h3 { color:#a7e7cc; font-size:18px; line-height:1.55; margin:16px 0 8px; }
.pr-content p { font-size:16px; line-height:1.85; }
.pr-content article { border-bottom:1px solid #315649; padding:6px 0 12px; }
.pr-content .pr-lead { border-left:3px solid #6ccfa7; padding-left:16px; color:#daeae4; }
.pr-content .pr-check,.pr-content .pr-note { color:#c6dbd2; font-size:15px; }
.pr-content b { margin-right:10px; color:#9fe6c5; }
.pr-evidence { color:#b3d4c5; font-size:14px; margin:12px 0; }
.pr-evidence button { font-variant-numeric:tabular-nums; padding:4px 11px; }
.pr-fact { background:#12392f; border-radius:6px; padding:14px; }
.pr-fact strong { color:#d5f4e8; font-size:15px; line-height:1.6; font-weight:600; }
.pr-fact dl { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); margin:8px 0; font-size:14px; gap:0 20px; }
.pr-fact dl div { display:flex; justify-content:space-between; gap:12px; padding:7px 0; border-bottom:1px solid #2d5748; }
.pr-fact dt,.pr-fact dd { margin:0; color:#cae7da; }
.pr-fact dd { color:#fff; font-weight:600; font-variant-numeric:tabular-nums; }
</style>
