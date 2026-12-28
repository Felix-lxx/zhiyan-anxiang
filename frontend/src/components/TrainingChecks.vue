<script setup lang="ts">
import type { TrainingAction, TrainingJourney } from '../domain/training'
import AppIcon from './AppIcon.vue'

defineProps<{ completion: TrainingJourney['completion']; readonly?: boolean; busy?: boolean }>()
defineEmits<{ action: [action:TrainingAction] }>()
</script>

<template>
  <ul v-if="completion.checks?.length" class="training-checks">
    <li v-for="check in completion.checks" :key="check.id">
      <span>{{ check.label }}</span>
      <button v-if="!readonly" type="button" :disabled="busy" @click="$emit('action', check)">
        {{ check.detail }}<AppIcon name="arrowRight" :size="16"/>
      </button>
    </li>
  </ul>
  <ul v-else-if="completion.blockers.length" class="training-checks">
    <li v-for="blocker in completion.blockers" :key="blocker">{{ blocker }}</li>
  </ul>
  <p v-else class="training-checked"><AppIcon name="check" :size="18"/>本场训练要求已核对</p>
</template>

<style scoped>
.training-checks{padding:0;margin:0;list-style:none;color:var(--text-primary);font-size:16px;line-height:1.55}
.training-checks li{display:flex;flex-wrap:wrap;align-items:center;gap:2px 12px;min-height:46px;padding:4px 0;border-bottom:1px solid var(--border-default);overflow-wrap:anywhere}
.training-checks li:first-child{border-top:1px solid var(--border-default)}
.training-checks li span{flex:1 1 138px;min-width:0}
.training-checks li button{margin-left:auto;display:flex;align-items:center;justify-content:flex-end;gap:6px;background:none;min-height:44px;border:none;font:inherit;font-size:14px;color:#a4e9cf;padding:0 2px;max-width:100%;cursor:pointer}
.training-checks li button:hover{text-decoration:underline}
.training-checks li button svg{flex:none}
.training-checked{display:flex;align-items:center;gap:8px;color:#a4e9cf}
</style>
