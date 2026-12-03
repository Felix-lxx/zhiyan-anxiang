<script setup lang="ts">
import {ref} from 'vue'
import type {ReleaseScheduleAssessment} from '../domain/agent'
import AppIcon from './AppIcon.vue'

defineProps<{assessment:ReleaseScheduleAssessment}>()
const emit=defineEmits<{building:[id:string];resident:[id:string]}>()
const expanded=ref(false)
const clock=(at:number)=>`${String(Math.floor(at/60)).padStart(2,'0')}:${String(Math.floor(at%60)).padStart(2,'0')}`
const labels={arrived:'预演内已到场',moving:'已放行 · 继续行进',waiting:'放行条件待满足'}
</script>

<template>
  <section class="release-schedule" aria-label="各批次预演结果">
    <h4>{{assessment.kind==='bounded_simulation'?'各批次预演结果':'批次时序估算'}}</h4>
    <p>{{assessment.estimated_completion_at!=null?`预演末批 ${clock(assessment.estimated_completion_at)} 到场`:'尚未覆盖全批到场，不能视为最终疏散耗时'}}。</p>
    <ol>
      <li v-for="wave in assessment.waves.slice(0,expanded?assessment.waves.length:2)" :key="wave.wave">
        <header><strong>第 {{wave.wave}} 批 · {{wave.building_name||wave.building_id||'本批人员'}}</strong><span v-if="wave.state">{{labels[wave.state]}}</span></header>
        <dl><div><dt>预计放行</dt><dd>{{wave.release_at==null?'尚未全部放行':clock(wave.release_at)}}</dd></div><div><dt>预计到场</dt><dd>{{wave.arrival_at==null?'观察窗口内未完成':clock(wave.arrival_at)}}</dd></div></dl>
        <p v-if="wave.residents!=null">{{wave.released}} / {{wave.residents}} 人放行 · {{wave.arrived}} 人到场</p>
        <p v-if="wave.reason">{{wave.reason}}</p>
        <nav aria-label="定位本批现场"><button v-if="wave.building_id" type="button" @click="emit('building',wave.building_id)"><AppIcon name="target" :size="17"/>定位楼栋</button><button v-if="wave.resident_id" type="button" @click="emit('resident',wave.resident_id)">查看本批人员</button></nav>
      </li>
    </ol>
    <button v-if="assessment.waves.length>2" type="button" :aria-expanded="expanded" @click="expanded=!expanded">{{expanded?'收起后续批次':`查看其余 ${assessment.waves.length-2} 批`}}</button>
    <p v-if="assessment.remaining_waves">另有 {{assessment.remaining_waves}} 批，详见任务草案。</p>
    <p class="release-schedule__scope">{{assessment.notice}}</p>
    <p v-for="risk in assessment.deadline_risks" :key="risk.task_id" class="release-schedule__risk">时限风险：{{risk.title}} 截止 {{clock(risk.deadline_at)}}，预演至 {{clock(risk.estimated_ready_at)}} 才具备核验条件；尚未计入人工提交耗时。</p>
  </section>
</template>

<style scoped>
.release-schedule{min-width:0;margin-block:16px;line-height:1.6;font-size:16px;overflow-wrap:anywhere}
h4{margin:0 0 8px;font-size:18px}p{margin:8px 0}ol{list-style:none;margin:0;padding:0}li{border-block-start:1px solid var(--border-default);padding-block:14px}
header{display:flex;align-items:baseline;justify-content:space-between;gap:8px;flex-wrap:wrap}header span,dt,.release-schedule__scope{font-size:14px;color:var(--text-secondary)}
dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:10px 0}dd{margin:2px 0 0;font-variant-numeric:tabular-nums;font-size:16px}nav{display:flex;flex-wrap:wrap;gap:8px}
.release-schedule button{min-height:44px;max-width:100%;font-size:14px;white-space:normal}.release-schedule button:focus-visible{outline:2px solid var(--accent-primary);outline-offset:3px}.release-schedule__risk{color:var(--status-warning,var(--text-primary));font-size:14px}
</style>
