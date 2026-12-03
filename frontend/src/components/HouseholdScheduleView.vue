<script setup lang="ts">
import {ref} from 'vue'
import type {HouseholdSchedule} from '../domain/agent'
defineProps<{schedule:HouseholdSchedule}>()
const emit=defineEmits<{household:[id:string]}>()
const expanded=ref(false)
</script>

<template>
  <section class="household-schedule" aria-label="住户接应顺序">
    <header><h4>住户接应顺序</h4><span>{{schedule.origin==='model_proposed'?'模型提出 · 已经工具校验':schedule.origin==='confirmed_target'?'按已确认的优先住户编排':'按现场规则编排'}}</span></header>
    <p>{{schedule.notice}}</p>
    <ol>
      <li v-for="(item,index) in schedule.actions.slice(0,expanded?schedule.actions.length:4)" :key="item.step_id+item.household_id">
        <span class="household-schedule__position">{{index+1}}</span>
        <button type="button" @click="emit('household',item.household_id)"><strong>{{item.label}}</strong><span>{{item.action==='priority_assist'?'会合护送':'居民分流'}} · {{item.residents}} 人{{item.prioritized?' · 优先接应':''}}</span></button>
        <span class="household-schedule__condition">{{item.notification_ready?'通知条件已满足':'等待收到回执'}}</span>
      </li>
    </ol>
    <button v-if="schedule.actions.length>4" type="button" :aria-expanded="expanded" @click="expanded=!expanded">{{expanded?'收起其他批次':`展开其余 ${schedule.actions.length-4} 个批次`}}</button>
    <p v-if="schedule.remaining">其余 {{schedule.remaining}} 个批次可在任务草案中查看。顺序不表示所有行动必须串行，实际按岗位与依赖执行。</p>
    <p v-else>顺序不表示所有行动必须串行，实际按岗位与依赖执行。点击住户可定位同一户门及通知记录。</p>
  </section>
</template>

<style scoped>
.household-schedule{min-width:0;margin-block:16px;padding-block:16px;border-block:1px solid var(--border-default);font-size:16px;line-height:1.6}
header{display:flex;align-items:baseline;justify-content:space-between;gap:8px;flex-wrap:wrap}h4{margin:0;font-size:18px}header span,p,.household-schedule__condition,button span{font-size:14px;color:var(--text-secondary)}p{margin:10px 0;overflow-wrap:anywhere}
ol{list-style:none;margin:0;padding:0}li{display:grid;grid-template-columns:24px minmax(0,1fr);gap:4px 10px;padding-block:10px;border-top:1px solid var(--border-default)}.household-schedule__position{padding-top:10px;font-variant-numeric:tabular-nums;color:var(--text-secondary)}
.household-schedule li>button{display:block;min-width:0;min-height:44px;border:0;padding:6px 0;text-align:left;background:transparent;color:inherit;cursor:pointer;font:inherit;overflow-wrap:anywhere}.household-schedule button strong,.household-schedule button span{display:block}.household-schedule button:hover{color:var(--accent-primary)}.household-schedule button:focus-visible{outline:2px solid currentColor;outline-offset:3px}.household-schedule__condition{grid-column:2}
</style>
