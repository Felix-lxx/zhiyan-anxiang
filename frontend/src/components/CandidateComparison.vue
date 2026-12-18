<script setup lang="ts">
import type { AgentCandidate } from '../domain/agent'
defineProps<{ candidates: AgentCandidate[]; selected?: string; disabled: boolean }>()
defineEmits<{choose:[id:string]}>()
function seconds(value?:number|null) {
  if(value==null) return '待核实'
  const t=Math.ceil(value)
  return t<60 ? t+' 秒' : Math.floor(t/60)+' 分 '+t%60+' 秒'
}
</script>
<template>
  <section class="comparison" aria-label="候选方案量化比较">
    <h4>方案对比</h4>
    <div class="compare-scroll" tabindex="0">
      <table>
        <thead><tr><th>同场指标</th><th v-for="item in candidates" :key="item.id" :class="{selected:item.id===selected}">
          <button type="button" :disabled="disabled" :aria-pressed="item.id===selected" @click="$emit('choose',item.id)">{{item.title}}</button>
        </th></tr></thead>
        <tbody>
          <tr><th>校验结果</th><td v-for="p in candidates" :key="p.id" :class="p.can_apply?'ok':'warning'">{{p.can_apply?'可批准':'受阻'}}</td></tr>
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
    <p>以第 {{candidates[0]?.forecast_at}} 秒为起点，向后预演 {{candidates[0]?.forecast_seconds}} 秒。{{candidates[0]?.metrics.timing_basis}} 教学模拟，须人工核对。</p>
    <template v-for="p in candidates" :key="p.id"><p v-if="!p.can_apply" class="warning">{{p.title}} · {{p.reason}}</p></template>
  </section>
</template>
<style scoped>
.comparison{min-width:0;padding:14px 0;border-block:1px solid var(--border-default);font-variant-numeric:tabular-nums}
h4{font-size:17px;margin:0 0 8px}.compare-scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.55}
th,td{padding:7px 6px;text-align:right;border-bottom:1px solid var(--border-default);vertical-align:middle}
th:first-child{font-weight:500;text-align:left;white-space:nowrap;color:var(--text-secondary)}
button{min-height:44px;font-size:14px;padding:5px 8px;line-height:1.4;width:100%;overflow-wrap:anywhere;white-space:normal}
.selected button{box-shadow:inset 0 -3px #18a782}.comparison p{font-size:14px;line-height:1.6;color:var(--text-secondary);margin:10px 0 0}
.ok{color:var(--success,#15946e)}.warning,.comparison .warning{color:var(--warning,#bc7618)}
</style>
