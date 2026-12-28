<script setup lang="ts">
import { createApiClient } from '../api/client'
import type { ConfigurationValidation, ConfigurationIssue } from '../domain/validation'

import { computed, ref } from 'vue'
import AppIcon from './AppIcon.vue'

const props = defineProps<{ apiBaseUrl: string; accessToken: string; sceneId: string; sceneStatus: string; versionNumber: number; patrol:boolean; validation:ConfigurationValidation|null; validating:boolean }>()
const api = createApiClient(props.apiBaseUrl, () => props.accessToken)
const emit = defineEmits<{ published: []; validate: []; locate:[issue:ConfigurationIssue] }>()
const feedback = ref('')
const feedbackKind = ref<'success' | 'warning' | 'error'>('success')
const issues = computed(()=>props.validation?.issues ?? [])
const issueDetails = computed(()=>props.validation?.issue_details ?? [])
const publishing=ref(false)
const busyAction=computed(()=>props.validating?'validate':publishing.value?'publish':'')
const validated=computed(()=>props.validation?.passed===true && !issues.value.length)
const published=computed(()=>props.sceneStatus==='published')
const failed=computed(()=>props.validation?.passed===false)
const state=computed(()=>props.validating?'校验中':failed.value?'待修正':published.value?'已发布':validated.value?'可发布':'待校验')
const canPublish=computed(()=>validated.value && !busyAction.value && !published.value)
function validateScene(){
  feedback.value=''
  emit('validate')
}

async function publishScene() {
  if (!canPublish.value) return
  publishing.value=true; feedback.value = ''
  try {
    const payload = await api.post<Record<string,unknown>>(`/scenes/${props.sceneId}/publish`)
    feedback.value = typeof payload.message === 'string' ? payload.message : '场景已发布。'
    feedbackKind.value = 'success'; emit('published')
  } catch (caught) {
    feedback.value = caught instanceof Error ? caught.message : '场景发布失败。'
    feedbackKind.value = 'error'
  } finally { publishing.value=false }
}
</script>

<template>
  <section class="publish-panel" aria-labelledby="publish-title">
    <div class="publish-intro">
      <h2 id="publish-title">校验与发布</h2>
      <p v-if="failed">修正下方问题，保存后重新校验。</p>
      <p v-else-if="published">修改参数会生成新草稿，已有场次仍使用原版本。</p>
      <p v-else>发布后可用此版本创建演练场次。</p>
    </div>
    <div class="release-card">
      <div class="release-card__header">
        <strong>场景版本 V{{ versionNumber }}</strong>
        <span class="release-status" :data-state="failed ? 'failed' : published ? 'published' : validated ? 'ready' : 'pending'" role="status">{{state}}</span>
      </div>
      <slot name="summary"/>
      <div class="validation-list" aria-label="发布条件">
        <div :data-ok="!failed && (validated || published)">
          <AppIcon :name="failed ? 'inspect' : validated || published ? 'check' : 'clock'" :size="17" />
          <span>{{patrol?'隐患、路网、探测与任务配置':'火源、时间、风向与居民规模'}}</span>
        </div>
        <div :data-ok="published"><AppIcon :name="published ? 'check' : 'lock'" :size="17" /><span>版本冻结与运行授权</span></div>
      </div>
      <div v-if="!published" class="publish-actions">
        <button class="secondary-button icon-button" type="button" :disabled="!!busyAction" @click="validateScene">
          <AppIcon name="inspect" :size="18" />{{ busyAction === 'validate' ? '校验中…' : '运行完整性校验' }}
        </button>
        <button class="primary-button icon-button" type="button" :disabled="!canPublish" @click="publishScene">
          <AppIcon name="lock" :size="18" />{{ busyAction === 'publish' ? '发布中…' : '发布当前版本' }}
        </button>
      </div>
      <div v-else-if="!failed" class="publish-actions"><slot name="enter"/></div>
      <div v-if="feedback" class="publish-feedback" :data-kind="feedbackKind" :role="feedbackKind === 'error' ? 'alert' : 'status'"><AppIcon :name="feedbackKind === 'error' ? 'help' : feedbackKind === 'warning' ? 'clock' : 'check'" :size="18" /><div><strong>{{ feedbackKind === 'error' ? '操作失败' : feedbackKind === 'warning' ? '需要补充' : '操作完成' }}</strong><p>{{ feedback }}</p></div></div>
      <ul v-if="issues.length" class="issue-list"><li v-for="(issue,index) in issues" :key="issue"><span>{{ issue }}</span><button v-if="issueDetails[index]" type="button" @click="emit('locate',issueDetails[index])">定位修改<AppIcon name="arrowRight" :size="16"/></button></li></ul>
    </div>
  </section>
</template>

<style scoped>
.publish-panel{display:grid;gap:var(--workspace-gap);padding-block:16px}
.publish-intro{align-self:start;border-top:2px solid var(--action-primary);padding-block:12px 16px}
.publish-intro h2{margin:0;color:var(--text-primary)}
.publish-intro p{margin:8px 0 0;color:var(--text-secondary);line-height:1.6}
.release-card{border:1px solid var(--border-default);border-radius:6px;background:var(--surface-panel);padding:16px}
.atlas-preparation__inspector .release-card .release-card__header{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px}
.release-card__header strong{font-size:18px;color:var(--text-primary)}
.release-status{font-size:14px;font-weight:600;padding:3px 10px;color:var(--text-secondary);border-radius:4px;background:#edece5}
.release-status:is([data-state="ready"],[data-state="published"]){background:#e4f4ec;color:#14543f}
.release-status[data-state="failed"]{background:#fbede4;color:#8a351f}
.validation-list{display:grid;gap:9px;margin-top:18px;padding-top:14px;border-top:1px solid var(--border-default)}
.validation-list>div{display:flex;align-items:center;gap:9px;color:var(--text-secondary);line-height:1.6}
.validation-list>div[data-ok="true"]{color:var(--action-primary)}
.publish-actions{display:flex;gap:10px;margin-top:18px;flex-direction:column}
.publish-actions :is(button),.publish-actions :slotted(button){display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;margin:0;width:100%}
.publish-feedback{display:flex;gap:10px;margin-top:16px;background:#e8f4ed;color:#14543f;padding:12px}
.publish-feedback[data-kind="error"]{background:#fdeae4;color:#7d2e1b}
.publish-feedback strong,.publish-feedback p{display:block;margin:0;font-size:14px;line-height:1.6}
.issue-list{margin:12px 0 0;padding-left:18px;color:#7d2e1b}
.issue-list li{margin-block:8px;font-size:16px;line-height:1.6;overflow-wrap:anywhere}.issue-list button{display:inline-flex;align-items:center;gap:8px;min-height:44px;margin:8px 0;padding:8px 12px;font:inherit;color:var(--text-primary);background:var(--surface-panel);border:1px solid var(--border-default);border-radius:var(--radius-sm)}
</style>
