<script setup lang="ts">
import type { AgentPlanningReport } from '../domain/agent'
defineProps<{report:AgentPlanningReport;approved?:boolean}>()
const emit=defineEmits<{target:[target:{kind:'household'|'task';id:string;label:string}];citation:[id:string]}>()
</script>
<template>
  <section class="planning-evidence" aria-label="知识与工具规划记录">
    <h4>{{approved?'批准前规划依据':'本次规划依据'}}</h4>
    <p>{{report.objective_label}} · {{report.mode==='deep_comparison'?'深度模型比较已校验指标':report.mode==='local_model'?'本地千问比较已校验候选':report.mode==='model_tools'?'模型已调用只读工具核对':'领域工具约束规划'}}</p>
    <p v-if="report.model_receipt" class="planning-evidence__meta">{{report.model_receipt.model}} · {{(report.model_receipt.elapsed_ms/1000).toFixed(1)}} 秒</p>
    <p v-if="approved && report.explanation">{{report.explanation}}</p>
    <p v-else-if="report.mode!=='deterministic' || !report.simulation_reason || !report.recommended_candidate_id">{{report.notice}}</p>
    <p v-if="report.knowledge_assessment?.experience_count">{{report.knowledge_assessment.notice}}</p>
    <p v-if="report.citations?.length" class="planning-evidence__meta">参考 {{report.citations.map(id=>'['+id+']').join('、')}}，原文见本计划参考资料。</p>
    <details v-if="report.knowledge_searches?.length" class="planning-evidence__searches" open>
      <summary>责任依据检索 · {{report.knowledge_searches.length}} 次</summary>
      <ol>
        <li v-for="search in report.knowledge_searches" :key="search.retrieval_id">
          <button type="button" class="planning-evidence__target" @click="emit('target',search.target)">{{search.target.kind==='household'?'定位住户':'打开任务'}} · {{search.target.label}}</button>
          <p>{{search.query}}</p>
          <p class="planning-evidence__meta">现场 {{search.at_seconds}} 秒 · {{search.method==='hybrid'?'混合检索':'关键词检索'}} · {{new Date(search.retrieved_at).toLocaleString('zh-CN')}}</p>
          <div v-if="search.citation_ids.length" class="planning-evidence__citations">
            <button v-for="id in search.citation_ids" :key="id" type="button" @click="emit('citation',id)">查看原文 [{{id}}]</button>
          </div>
          <p v-else class="planning-evidence__empty">未找到可引用的资料。</p>
          <p class="planning-evidence__meta">{{search.notice}}</p>
        </li>
      </ol>
      <p class="planning-evidence__meta">核对原文和现场条件后，由责任岗位提交回执。</p>
    </details>
    <details><summary>查看工具记录 · 事件 {{report.event_sequence}}</summary>
      <p v-if="report.ranking_method" class="planning-evidence__meta">{{report.ranking_method}}</p>
      <ol><li v-for="(item,index) in report.trace" :key="index"><strong>{{item.label}}</strong><span>{{item.status==='rejected'?'校验未通过，已要求修订':'已完成'}}{{item.round?` · 第 ${item.round} 轮`:''}}</span><p>{{item.summary}}</p></li></ol>
      <p class="planning-evidence__meta">现场变化后请重新比较。</p>
      <ul v-if="report.checks.some(check=>!check.valid)"><li v-for="check in report.checks.filter(item=>!item.valid)" :key="check.candidate_id">{{check.candidate_id}}：{{check.blockers.join('；')||'未满足执行条件'}}</li></ul>
    </details>
  </section>
</template>
<style scoped>
.planning-evidence{padding-block:16px;margin-block:16px;border-block:1px solid var(--border-default);font-size:16px;line-height:1.7;min-width:0;}
.planning-evidence h4{margin:0 0 8px;font-size:18px;}.planning-evidence p{margin:6px 0;overflow-wrap:anywhere;}
.planning-evidence summary{cursor:pointer;min-height:44px;padding-block:8px;box-sizing:border-box;}
.planning-evidence ol{padding:0;list-style:none;}.planning-evidence li{padding-block:10px;border-bottom:1px solid var(--border-default);}
.planning-evidence li>strong,.planning-evidence li>span{display:block;}.planning-evidence__meta,.planning-evidence li>span{color:var(--text-secondary);font-size:14px;}
.planning-evidence button{min-height:44px;max-width:100%;padding:8px 12px;border:1px solid var(--border-default);border-radius:8px;background:transparent;color:inherit;font:inherit;text-align:left;white-space:normal;overflow-wrap:anywhere;cursor:pointer;}
.planning-evidence button:hover{background:var(--bg-subtle,rgba(127,160,146,.12));}.planning-evidence button:focus-visible{outline:2px solid currentColor;outline-offset:3px;}
.planning-evidence__target{width:100%;}.planning-evidence__citations{display:flex;flex-wrap:wrap;gap:8px;}.planning-evidence__empty{border-left:3px solid var(--accent-primary,currentColor);padding-left:12px;}
</style>
