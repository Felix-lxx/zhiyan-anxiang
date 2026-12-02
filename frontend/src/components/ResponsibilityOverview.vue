<script setup lang="ts">
import type {ResponsibilityIssue, ResponsibilityView} from '../domain/agent'

defineProps<{value:ResponsibilityView}>()
const emit=defineEmits<{select:[issue:ResponsibilityIssue]}>()
</script>

<template>
  <section class="responsibility-overview" aria-label="当前责任缺口">
    <div class="responsibility-overview__heading"><h4>当前责任缺口</h4><span>岗位可用 {{value.counts.staff_available}} / {{value.counts.staff_total}}</span></div>
    <p v-if="value.scope_label" class="responsibility-overview__scope">{{value.scope_label}}</p>
    <dl>
      <div><dt>住户未确认</dt><dd>{{value.counts.unconfirmed}} <span>户</span></dd></div>
      <div><dt>待接应</dt><dd>{{value.counts.assistance}} <span>人</span></dd></div>
      <div><dt>未完成任务</dt><dd>{{value.counts.pending_tasks}} <span>项</span></dd></div>
    </dl>
    <p v-if="value.counts.direct_contact">其中 {{value.counts.direct_contact}} 户需直接联系，广播覆盖不能代替收到。</p>
    <p v-if="value.counts.blocked">{{value.counts.blocked}} 名人员或其路线待核查。</p>
    <ul v-if="value.issues.length">
      <li v-for="issue in value.issues.slice(0,3)" :key="issue.id"><button type="button" @click="emit('select',issue)"><strong>{{issue.label}}</strong><span>{{issue.reason}}</span></button></li>
    </ul>
    <details v-if="value.issues.length>3"><summary>其他待办 · {{value.issues.length-3+value.remaining_issues}}</summary><ul><li v-for="issue in value.issues.slice(3)" :key="issue.id"><button type="button" @click="emit('select',issue)"><strong>{{issue.label}}</strong><span>{{issue.reason}}</span></button></li></ul><p v-if="value.remaining_issues">另有 {{value.remaining_issues}} 项，请在住户和任务页面查看完整名单。</p></details>
    <p v-if="!value.issues.length">当前未发现上述责任缺口，仍需核对任务条件与结束检查。</p>
  </section>
</template>

<style scoped>
.responsibility-overview{padding-block:16px;border-block:1px solid var(--border-default);min-width:0;font-size:16px;line-height:1.6;}
.responsibility-overview__heading{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap;}
.responsibility-overview__scope{font-size:14px;color:var(--text-secondary);}
h4,p,dl{margin:0 0 12px;}h4{font-size:18px;}.responsibility-overview__heading>span{font-size:14px;color:var(--text-secondary);}
dl{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;}dt,dd span{font-size:14px;color:var(--text-secondary);}dd{margin:2px 0 0;font-size:22px;font-variant-numeric:tabular-nums;}
ul{padding:0;margin:0;list-style:none;}li+li{border-top:1px solid var(--border-default);}
.responsibility-overview li>button{display:block;width:100%;padding:12px 0;min-height:44px;text-align:left;border:0;background:transparent;color:inherit;cursor:pointer;font:inherit;overflow-wrap:anywhere;}
button:hover{color:var(--accent-primary,var(--text-primary));}button:focus-visible{outline:2px solid currentColor;outline-offset:3px;}button strong,button span{display:block;}button span{font-size:14px;color:var(--text-secondary);margin-top:4px;}
summary{padding-block:10px;min-height:44px;box-sizing:border-box;cursor:pointer;font-size:14px;}
</style>
