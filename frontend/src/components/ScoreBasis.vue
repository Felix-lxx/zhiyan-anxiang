<script setup lang="ts">
import {computed} from 'vue'
import type {Score} from '../domain/drill'
const props=defineProps<{score:Score}>()
const maximum=computed(()=>props.score.details.reduce((sum,row)=>sum+(row.max_score??0),0))
const missing=computed(()=>props.score.details.some(row=>row.evidence_status==='missing'))
</script>
<template>
  <div class="score-basis" role="status">
    <p v-if="maximum>0&&maximum!==100">适用项原始满分 {{maximum}}，总分按适用项归一至100分；无对象的项目不赠分。</p>
    <p v-if="missing">部分任务证据尚不完整，需要补核。当前分值为已证实结果下界，不能据缺记录认定未行动。</p>
    <p>时限采用演练时钟。比较场次时请核对训练模式、倍率与评分版本。</p>
  </div>
</template>
<style scoped>
.score-basis{font-size:14px;line-height:1.6;overflow-wrap:anywhere}
.score-basis p{margin-block:8px}
</style>
