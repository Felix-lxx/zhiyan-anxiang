<script setup lang="ts">
import { computed } from 'vue'
import type { AgentCandidate, AgentPlanningReport } from '../domain/agent'
const props=defineProps<{ candidates: AgentCandidate[]; selected?: string; disabled: boolean; planning?:AgentPlanningReport|null }>()
const recommendation=computed(()=>props.candidates.find(item=>item.can_apply && item.id===props.planning?.recommended_candidate_id))
const basis=computed(()=>{
  const p=props.planning
  if (!p || !recommendation.value) return ''
  if (p.mode==='deterministic') return p.simulation_reason || p.ranking_method
  return p.explanation
})
defineEmits<{choose:[id:string]}>()
function seconds(value?:number|null) {
  if(value==null) return '待核实'
  const t=Math.ceil(value)
  return t<60 ? t+' 秒' : Math.floor(t/60)+' 分 '+t%60+' 秒'
}
</script>
<template>
  <section class="comparison" aria-label="候选方案量化比较">
    <h4>方案对比 <small v-if="planning">{{ planning.objective_label }}</small></h4>
    <div v-if="recommendation" class="recommendation">
      <strong>推荐 · {{recommendation.title}}</strong>
      <p v-if="basis">{{basis}}</p>
    </div>
    <div class="compare-scroll" tabindex="0">
      <table>
        <thead><tr><th>同场指标</th><th v-for="item in candidates" :key="item.id" :class="{selected:item.id===selected}">
          <button type="button" :disabled="disabled" :aria-pressed="item.id===selected" @click="$emit('choose',item.id)">{{item.title}}</button>
        </th></tr></thead>
        <tbody>
          <tr><th>校验结果</th><td v-for="p in candidates" :key="p.id" :class="p.can_apply?'ok':'warning'">{{p.can_apply?'可批准':'受阻'}}</td></tr>
          <tr><th>预演分</th><td v-for="p in candidates" :key="p.id">{{p.can_apply?p.metrics.score+' 分':'—'}}</td></tr>
          <tr><th>暴露人数</th><td v-for="p in candidates" :key="p.id">{{p.can_apply?p.metrics.exposed+' 人':'—'}}</td></tr>
          <tr><th>估算疏散耗时</th><td v-for="p in candidates" :key="p.id">{{p.can_apply?seconds(p.metrics.estimated_duration_s):'—'}}</td></tr>
          <tr><th>末次接应估时</th><td v-for="p in candidates" :key="p.id">{{p.assist_resource?.required?seconds(p.metrics.estimated_last_meeting_s):'无接应任务'}}</td></tr>
          <tr><th>接应岗位占用</th><td v-for="p in candidates" :key="p.id">{{p.metrics.escort_post_seconds!=null?p.metrics.escort_post_seconds+' 人秒':'待核实'}}</td></tr>
          <tr><th>车辆任务</th><td v-for="p in candidates" :key="p.id">{{[p.vehicle_support?'消防车':'',p.robot_support?'巡检车':''].filter(Boolean).join('、') || '无'}}</td></tr>
          <tr><th>预演到场</th><td v-for="p in candidates" :key="p.id">{{p.metrics.arrived}} / {{p.assignments.length}} 人</td></tr>
          <tr><th>模型累计暴露</th><td v-for="p in candidates" :key="p.id">{{p.metrics.cumulative_exposure??'—'}}</td></tr>
          <tr><th>累计排队</th><td v-for="p in candidates" :key="p.id">{{p.metrics.queue_seconds}} 人秒</td></tr>
        </tbody>
      </table>
    </div>
    <p>第 {{candidates[0]?.forecast_at}} 秒起预演 {{candidates[0]?.forecast_seconds}} 秒，最终得分以复盘为准。</p>
    <details v-if="candidates[0]?.metrics.timing_basis"><summary>估算依据</summary><p>{{candidates[0].metrics.timing_basis}}</p></details>
    <template v-for="p in candidates" :key="p.id"><p v-if="!p.can_apply" class="warning">{{p.title}} · {{p.reason}}</p></template>
  </section>
</template>
<style scoped>
.recommendation {padding:10px 12px;border-left:3px solid #89c9ad;background:#1b443a;color:#e9faf0;overflow-wrap:anywhere}
.comparison .recommendation p{margin:4px 0 0;color:#d8ede5;font-size:15px;text-wrap:pretty;line-break:strict}
h4 small{font-size:14px;color:var(--text-secondary);font-weight:400;margin-left:6px}
summary{cursor:pointer;padding:10px 0;color:var(--text-secondary);font-size:14px}
.comparison{min-width:0;padding:14px 0;border-block:1px solid var(--border-default);font-variant-numeric:tabular-nums}
h4{font-size:17px;margin:0 0 8px}.compare-scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.55}
th,td{padding:7px 6px;text-align:right;border-bottom:1px solid var(--border-default);vertical-align:middle}
th:first-child{font-weight:500;text-align:left;white-space:nowrap;color:var(--text-secondary)}
button{min-height:44px;font-size:14px;padding:5px 8px;line-height:1.4;width:100%;overflow-wrap:anywhere;white-space:normal}
.selected button{box-shadow:inset 0 -3px #18a782}.comparison p{font-size:14px;line-height:1.6;color:var(--text-secondary);margin:10px 0 0}
.ok{color:var(--success,#15946e)}.scene-assistant .comparison .ok{color:#83e8bd}.warning,.comparison .warning{color:var(--warning,#bc7618)}
</style>
