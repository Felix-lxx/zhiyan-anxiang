<script setup lang="ts">
import { computed } from 'vue'
import type { Drill } from '../domain/drill'
import { nextStepForTraining, statusOfTraining } from '../domain/trainingStatus'
import AppIcon from './AppIcon.vue'
import TrainingChecks from './TrainingChecks.vue'

const props = defineProps<{ drill: Drill; closing?: boolean }>()
const outcome = computed(() => statusOfTraining(props.drill))
const nextRound = computed(() => nextStepForTraining(props.drill))
</script>

<template>
  <section class="training-outcome" :class="{closing}" aria-label="目标完成与剩余火情">
    <h3 v-if="!closing">{{drill.status==='ended'?'训练结果与剩余风险':'实时进展与风险'}}</h3>
    <dl>
      <div v-for="item in outcome.rows" :key="item.label" :data-attention="item.attention">
        <dt><AppIcon :name="item.icon" :size="18"/>{{item.label}}</dt><dd>{{item.value}}</dd>
      </div>
    </dl>
    <p v-if="outcome.active" class="training-outcome__warning"><AppIcon name="alert" :size="17"/>{{drill.simulation.environment.indoor?'楼内仍有火情，断气与门控单独核验。':'仍有火情，评分不代表灭火完成。'}}</p>
    <p v-if="outcome.overdue || outcome.late"><span v-if="outcome.overdue">{{outcome.overdue}} 项超时待核验。</span><span v-if="outcome.late">{{outcome.late}} 项已超时核验。</span>超时核验不补按时分。</p>
    <p v-if="outcome.noFireDrill">本场依据巡检与人工核验记录评分，得分不能代替全区覆盖率。</p>
    <template v-if="!closing && drill.status==='ended'">
      <details v-if="drill.journey?.completion.blockers.length">
        <summary>遗留事项 · {{drill.journey.completion.blockers.length}} 类</summary>
        <TrainingChecks :completion="drill.journey.completion" readonly />
      </details>
      <div class="training-outcome__next"><h4>下一轮优先调整</h4><p>{{nextRound}}</p></div>
    </template>
  </section>
</template>

<style scoped>
.training-outcome{min-width:0;margin:0 0 16px;padding:0 0 16px;border-bottom:1px solid var(--border-default);line-height:1.55;overflow-wrap:anywhere}
.training-outcome.closing{margin:14px 0 6px;padding:0;border:0}
.training-outcome h3{margin:0 0 12px;font-size:18px}
.training-outcome dl{margin:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1px;border:1px solid var(--border-default);border-radius:8px;background:var(--border-default);overflow:hidden}
.training-outcome dl>div{display:grid;align-content:start;gap:3px;padding:10px 12px;background:#10352f}
.training-outcome dt{display:flex;align-items:center;gap:6px;font-size:14px;color:#b7d7cc}
.training-outcome dd{margin:0;font-size:16px;font-weight:600;font-variant-numeric:tabular-nums;color:#deeee8}
.training-outcome [data-attention=true] dd,.training-outcome .training-outcome__warning{color:#ffca91}
.training-outcome__next{padding-left:12px;border-left:3px solid #76bba2;margin-top:14px}
.training-outcome h4{font-size:16px;margin:0}
.training-outcome p{margin:8px 0 0;line-height:1.6;font-size:14px}
.training-outcome__next p{margin:4px 0 0;font-size:16px}
.training-outcome__warning{display:flex;align-items:center;gap:8px}
.training-outcome__warning svg{flex:none}
.training-outcome summary{min-height:44px;align-content:center;cursor:pointer;font-size:16px}
.training-outcome:not(.closing) { container-type:inline-size; }
.training-outcome dd { text-wrap:balance; }
@container (max-width:296px) {
  .training-outcome dl { grid-template-columns:minmax(0,1fr); }
  .training-outcome dl>div {
    grid-template-columns:auto minmax(0,1fr); align-items:center;
    justify-content:space-between; gap:7px; padding:8px;
  }
  .training-outcome dt { white-space:nowrap; }
  .training-outcome dd { font-size:14px; text-align:right; }
}
@media(max-width:420px){.training-outcome dl>div{padding:8px}}
</style>
