<script setup lang="ts">
import { ref } from 'vue'
import type { ReportFormat } from '../api/client'

defineProps<{ label: string; disabled?: boolean; exporting?: boolean }>()
const emit = defineEmits<{ export: [format: ReportFormat] }>()
const format = ref<ReportFormat>('pdf')
</script>

<template>
  <div class="report-export" role="group" :aria-label="label" :aria-busy="exporting">
    <select v-model="format" aria-label="导出格式" :disabled="disabled || exporting">
      <option value="pdf">PDF</option>
      <option value="docx">Word (.docx)</option>
      <option value="md">Markdown</option>
      <option value="html">HTML</option>
      <option value="json">JSON</option>
    </select>
    <button type="button" :disabled="disabled || exporting" @click="emit('export', format)">
      {{ exporting ? '正在生成…' : label }}
    </button>
  </div>
</template>

<style scoped>
.report-export { display: inline-flex; align-items: stretch; flex-wrap: wrap; gap: 6px; }
.report-export select {
  font: inherit;
  color: inherit;
  padding: 5px 8px;
  min-height: 36px;
  border: 1px solid currentColor;
  border-color: color-mix(in srgb, currentColor 36%, transparent);
  border-radius: 5px;
  background: transparent;
}
.report-export option { color: #17332d; background: #fff; }
.report-export button { white-space: nowrap; }
</style>
