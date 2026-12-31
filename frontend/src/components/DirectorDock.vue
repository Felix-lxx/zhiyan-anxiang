<script setup lang="ts">
import UiIconButton from './ui/UiIconButton.vue'

const props = defineProps<{
  active: string
  taskCount: number
  verificationCount?: number
  urgentCount?: number
  eventCount: number
  score: number
  scoreFinal?: boolean
  patrol?: boolean
}>()

const emit = defineEmits<{ open: [value: 'missions' | 'events' | 'assistant' | 'report' | 'more' | 'patrol'] }>()
</script>

<template>
  <nav class="director-rail" aria-label="导演功能">
    <UiIconButton label="打开处置任务" icon="tasks" data-director-action="missions" :pressed="props.active==='missions'"
      :aria-description="`待处置 ${props.taskCount} 项，其中待核验 ${props.verificationCount??0} 项`"
      :title="props.verificationCount?'动作已满足，等待提交核验证据':props.urgentCount?'任务即将超时':'处置任务'" @click="emit('open', 'missions')">
      <span>{{props.verificationCount?'待核验':props.urgentCount?'即将超时':'任务'}}</span>
      <b v-if="props.taskCount" :class="{'is-urgent':props.urgentCount}">{{ props.verificationCount || props.urgentCount || props.taskCount }}</b>
    </UiIconButton>
    <UiIconButton label="打开事件证据" icon="pulse" :pressed="props.active==='events'" :aria-description="`共 ${props.eventCount} 条事件`" @click="emit('open','events')"><span>事件</span></UiIconButton>
    <UiIconButton v-if="props.patrol" label="打开全区巡检" icon="route" :pressed="props.active==='patrol'" @click="emit('open','patrol')"><span>巡检</span></UiIconButton>
    <UiIconButton label="打开安巷指挥助手" icon="compass" data-director-action="assistant" :pressed="props.active==='assistant'" @click="emit('open','assistant')"><span>指挥助手</span></UiIconButton>
    <UiIconButton label="打开复盘评分" icon="award" data-director-action="report" :title="props.scoreFinal?'查看最终得分与证据':'查看当前过程评分依据，非最终得分'"
      :pressed="props.active==='report'" @click="emit('open','report')"><span>{{props.scoreFinal?'最终评分':'评分依据'}}</span><em v-if="props.scoreFinal">{{ props.score }}</em></UiIconButton>
    <UiIconButton label="打开更多工具" icon="more" :pressed="['more','branches','participant','settings'].includes(props.active)" @click="emit('open','more')"><span>更多</span></UiIconButton>
  </nav>
</template>
