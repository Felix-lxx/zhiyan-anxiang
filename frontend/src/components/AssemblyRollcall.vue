<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Resident, EscortProgress } from '../domain/drill'
import type { TrainingAction } from '../domain/training'
import { navigation, personProgress } from '../domain/trainingStatus'
import AppIcon from './AppIcon.vue'

const props = defineProps<{
  people: Resident[]; helpers?: EscortProgress[]; busy: boolean; running: boolean
  ended?: boolean; hasMap?: boolean; hasIndoor?: boolean
}>()
defineEmits<{ confirm:[ids:string[]]; focus:[id:string]; action:[action:TrainingAction] }>()
const selected = ref<string[]>([])
const arrived = computed(() => props.people.filter(p => p.status === 'evacuated' && !p.counted))
const helpers = computed(() => new Map(props.helpers?.filter(h=>h.resident_id && h.purpose!=='household_visit' && !['completed','cancelled'].includes(h.state)).map(h=>[h.resident_id,h])))
const notArrived = computed(() => props.people.filter(p => p.status !== 'evacuated').map(person => {
  const helper = helpers.value.get(person.id)
  const blocked = person.route_reachable === false || helper?.state === 'blocked'
  const missing = person.status === 'missing'
  const priority = person.vulnerable && !helper && !person.assisted
  const fire = person.fire_avoidance==='waiting' || helper?.fire_avoidance==='waiting'
  return { person, blocked, priority, missing, fire, detail:personProgress(person,helper),
    rank:missing ? 0 : blocked ? 1 : priority ? 2 : person.vulnerable ? 3 : 4 }
}).sort((a,b) => a.rank - b.rank))
const needEscort = computed(() => notArrived.value.filter(row => row.priority).length)
const blocked = computed(() => notArrived.value.filter(row => row.blocked).length)
const fireBlocked = computed(() => notArrived.value.some(row => row.fire))
const roadBlocked = computed(() => notArrived.value.some(row => row.blocked && !row.fire))
const counted = computed(() => props.people.length - arrived.value.length - notArrived.value.length)
watch(arrived, rows => {
  const valid = new Set(rows.map(p => p.id))
  selected.value = selected.value.filter(id => valid.has(id))
})
</script>
<template>
  <section class="assembly-rollcall">
    <h3>核对实际到场名单</h3>
    <p>到场 {{people.length-notArrived.length}} / {{people.length}} 人 · 已清点 {{counted}} 人 · 待核验 {{arrived.length}} 人</p>
    <p v-if="ended">本场已结束 · 只读</p>
    <p v-else-if="!running">继续演练后可提交清点。</p>
    <template v-if="arrived.length">
      <p v-if="!ended">逐人核对身份和状态后勾选。</p>
      <div v-for="person in arrived" :key="person.id" class="rollcall-row">
        <label><input v-model="selected" type="checkbox" :value="person.id" :disabled="busy||!running"/>
          <span>{{person.label}}{{person.vulnerable?' · 重点人员':''}}</span>
        </label>
        <button type="button" :aria-label="'定位'+person.label" @click="$emit('focus',person.id)"><AppIcon name="target" :size="16"/>定位</button>
      </div>
      <button v-if="!ended" class="rollcall-submit" type="button" :disabled="busy||!running||!selected.length" @click="$emit('confirm',[...selected])">确认已核验的 {{selected.length}} 人</button>
    </template>
    <p v-else-if="notArrived.length">{{counted?'到场人员已核对':'尚无人到场'}}</p>
    <p v-else-if="!people.length">本场暂无需要清点的居民。</p>
    <p v-else class="rollcall-done"><AppIcon name="shieldCheck"/>全员已到场并完成清点</p>
    <template v-if="notArrived.length">
      <h4>尚未到场 {{notArrived.length}} 人</h4>
      <p v-if="blocked || needEscort" class="rollcall-warning">路线受阻 {{blocked}} 人 · 待安排接应 {{needEscort}} 人</p>
      <div v-if="!ended && (blocked || needEscort)" class="rollcall-options">
        <button type="button" @click="$emit('action',navigation('plan','安排分流与重点护送'))">安排分流与重点护送</button>
        <button v-if="fireBlocked" type="button" @click="$emit('action',hasIndoor?navigation('indoor','查看楼内火情'):navigation('vehicles','查看消防车'))">{{hasIndoor?'查看楼内火情':'查看消防车'}}</button>
        <button v-if="roadBlocked && hasMap" type="button" @click="$emit('action',navigation('map','核对封路'))">核对封路</button>
        <button v-if="roadBlocked && hasIndoor && !fireBlocked" type="button" @click="$emit('action',navigation('indoor','核对楼内通道'))">核对楼内通道</button>
      </div>
      <button v-for="row in notArrived" :key="row.person.id" :data-alert="row.missing||row.blocked" type="button"
        class="rollcall-person" @click="$emit('focus',row.person.id)">
        <span><strong>{{row.person.label}}{{row.person.vulnerable?' · 重点人员':''}}</strong><small>{{row.detail}}</small></span>
        <AppIcon name="target" :size="16"/>定位
      </button>
    </template>
    <button v-if="!ended && !notArrived.length && !arrived.length" type="button" @click="$emit('action',navigation('overview','核对剩余任务'))">核对剩余任务<AppIcon name="arrowRight" :size="18"/></button>
  </section>
</template>
<style scoped>
.assembly-rollcall{display:flex;flex-direction:column;gap:12px;font-size:16px;line-height:1.6;min-width:0;min-height:0;padding:16px 20px 20px;overflow:auto;overscroll-behavior:contain;scrollbar-gutter:stable}
.assembly-rollcall>*{flex:none}
.assembly-rollcall :is(h3,h4,p){margin:0}
.assembly-rollcall h4{padding-top:8px}
.rollcall-row,.assembly-rollcall label,.rollcall-done{display:flex;align-items:center;gap:12px}
.rollcall-row{padding-block:5px;border-bottom:1px solid var(--border-default)}
.assembly-rollcall label,.assembly-rollcall button span{min-width:0;flex:1;overflow-wrap:anywhere;text-align:left}
.assembly-rollcall label{min-height:44px}
.assembly-rollcall input{width:22px;height:22px;accent-color:var(--action-focus);flex-shrink:0}
.assembly-rollcall button{display:flex;align-items:center;justify-content:center;gap:7px;min-height:44px;padding:9px 12px;font:inherit;color:inherit;background:var(--surface-raised);border:1px solid var(--border-default);border-radius:7px;white-space:normal;cursor:pointer}
.assembly-rollcall button:disabled{opacity:.65;cursor:default}
.assembly-rollcall button small{display:block;color:var(--text-secondary);font-size:14px;line-height:1.6}
.assembly-rollcall [data-alert=true] small,.rollcall-warning{color:#ffcb91}
.rollcall-options{display:flex;flex-wrap:wrap;gap:8px}
.rollcall-done{color:#a3e5cc}
.assembly-rollcall .rollcall-submit:enabled{background:#bcebd8;color:#103a30;font-weight:600}
</style>
