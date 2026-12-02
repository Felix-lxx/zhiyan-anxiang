<script setup lang="ts">
import type {TaskDraftNode, TaskDraftValidation} from '../domain/agent'

const props=defineProps<{report:TaskDraftValidation}>()
const emit=defineEmits<{focus:[node:TaskDraftNode]}>()
function dependencies(ids:string[]){
  return ids.map(id=>props.report.nodes.find(node=>node.id===id)?.label??'前置节点（未展开）').join('、')
}
function canLocate(node:TaskDraftNode){
  return node.resident_ids.length>0||Boolean(node.target_id)||node.kind==='robot.command'
}
</script>

<template>
  <details class="task-draft" :open="!report.valid||undefined" aria-label="任务草案校验">
    <summary>任务草案 · {{report.node_count}} 个节点 · {{report.valid?'校验通过':'需要调整'}}</summary>
    <p class="task-draft__meta">校验版本 {{report.revision}} · 现场事件 {{report.source_sequence}}</p>
    <ul v-if="report.errors.length" class="task-draft__errors" role="alert"><li v-for="(error,index) in report.errors" :key="index"><strong>{{error.code}}</strong><span>{{error.message}}</span></li></ul>
    <p v-if="report.error_count>report.errors.length">另有 {{report.error_count-report.errors.length}} 项错误，请重新生成有效草案。</p>
    <div v-for="resource in report.resources" :key="resource.key" class="task-draft__resource">
      <strong>{{resource.label}} · 当班 {{resource.total}}，现场空闲 {{resource.available}}</strong>
      <p v-if="resource.assignments">计划接应 {{resource.assignments}} 人，最大单批 {{resource.max_batch}} 个岗位<template v-if="resource.minimum_batches">，至少 {{resource.minimum_batches}} 批</template>。实际还需等待通知、会合和岗位释放。</p>
      <p v-else>当前草案未占用护送岗位；人工责任任务仍需参演人员处理。</p>
    </div>
    <ul v-if="report.waits.length" class="task-draft__waits"><li v-for="wait in report.waits" :key="wait">{{wait}}</li></ul>
    <ol class="task-draft__nodes">
      <li v-for="node in report.nodes" :key="node.id"><details>
        <summary>{{node.label}}</summary>
        <p v-if="node.depends_on.length">等待完成：{{dependencies(node.depends_on)}}</p>
        <p v-if="node.release_after.length">等待受理：{{dependencies(node.release_after)}}；受理不代表动作完成。</p>
        <p v-if="node.resources.length">资源：{{node.resources.map(item=>`${item.label} × ${item.units}`).join('、')}}</p>
        <ul v-if="node.conditions.length"><li v-for="condition in node.conditions" :key="condition">{{condition}}</li></ul>
        <p>完成依据：{{node.completion}}</p>
        <button v-if="canLocate(node)" type="button" @click="emit('focus',node)">定位任务目标</button>
      </details></li>
    </ol>
    <p v-if="report.remaining_nodes">另有 {{report.remaining_nodes}} 个节点已参与服务端完整校验，批准后可在执行步骤中查看。</p>
    <p class="task-draft__meta">{{report.notice}} 批准时另核对资源归属，本区不预占岗位。</p>
  </details>
</template>

<style scoped>
.task-draft{padding-block:16px;border-block:1px solid var(--border-default);margin-block:16px;min-width:0;font-size:16px;line-height:1.65;}
.task-draft summary{min-height:44px;box-sizing:border-box;padding-block:10px;cursor:pointer;overflow-wrap:anywhere;}
.task-draft p{margin:8px 0;overflow-wrap:anywhere;}.task-draft__meta{font-size:14px;color:var(--text-secondary);}
.task-draft__resource{margin-block:12px;}.task-draft__resource strong{display:block;}
.task-draft__nodes{list-style:none;padding:0;margin:12px 0;}.task-draft__nodes>li{border-top:1px solid var(--border-default);}
.task-draft__nodes details>p,.task-draft__nodes details>ul{font-size:14px;}
.task-draft__errors{list-style:none;padding:0;}.task-draft__errors strong,.task-draft__errors span{display:block;overflow-wrap:anywhere;}.task-draft__errors strong{font-size:14px;}.task-draft__errors li{margin-bottom:12px;}
.task-draft button{min-height:44px;padding:8px 12px;border:1px solid var(--border-default);border-radius:6px;background:transparent;color:inherit;font:inherit;cursor:pointer;}
.task-draft button:focus-visible,.task-draft summary:focus-visible{outline:2px solid currentColor;outline-offset:3px;}
</style>
