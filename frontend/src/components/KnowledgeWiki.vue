<script setup lang="ts">
import { computed, ref } from 'vue'
import type { KnowledgeVersion, WikiLinks, WikiPage } from '../domain/knowledge'
import AppIcon from './AppIcon.vue'

const props = defineProps<{ wiki: WikiLinks | null; versions: KnowledgeVersion[]; current: KnowledgeVersion }>()
const emit = defineEmits<{ navigate: [page: WikiPage] }>()
const comparison = ref(props.versions.find(v => v.id !== props.current.id)?.id)
const changes = computed(() => {
  const before = props.versions.find(v => v.id === comparison.value)?.chunks ?? []
  const after = props.current.chunks ?? []
  const oldHashes = new Set(before.map(chunk => chunk.content_hash))
  const newHashes = new Set(after.map(chunk => chunk.content_hash))
  return [
    { label:'原版独有', items:before.filter(c => !newHashes.has(c.content_hash)) },
    { label:'当前版独有', items:after.filter(c => !oldHashes.has(c.content_hash)) },
  ]
})
const sections = computed(() => [
  {label:'关联页面', pages:props.wiki?.links ?? []},
  {label:'反向链接', pages:props.wiki?.backlinks ?? []},
])
</script>
<template>
  <nav v-if="wiki" class="wiki-links" aria-label="Wiki 链接">
    <div v-for="section in sections" :key="section.label">
      <h3>{{section.label}} · {{section.pages.length}}</h3>
      <button v-for="target in section.pages" :key="target.id" type="button" @click="emit('navigate',target)">
        <AppIcon name="arrowRight" :size="16"/>{{target.title}}
      </button>
      <small v-if="!section.pages.length">当前范围内暂无页面</small>
    </div>
    <p v-if="wiki.unresolved.length">无法唯一定位，请检查标题、范围与发布状态。{{wiki.unresolved.join('、')}}</p>
  </nav>
  <details v-if="versions.length > 1">
    <summary>比较版本 · 按片段核对正文变化</summary>
    <label>将当前 V{{current.number}} 与以下版本比较
      <select v-model="comparison">
        <option v-for="item in versions.filter(v => v.id !== current.id)" :key="item.id" :value="item.id">V{{item.number}}</option>
      </select>
    </label>
    <div v-for="change in changes" :key="change.label">
      <h3>{{change.label}} · {{change.items.length}} 段</h3>
      <p v-for="item in change.items" :key="item.id">{{item.content}}</p>
    </div>
  </details>
</template>
<style scoped>
.wiki-links { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr)); gap:12px 24px; margin-top:24px; border-top:1px solid #c9d5ca; padding-top:16px; }
.wiki-links h3 { margin:4px 0 8px; }
.wiki-links button { border:0; border-bottom:1px solid #dde5dc; background:none; border-radius:0; padding:8px 0; width:100%; text-align:left; justify-content:start; line-height:1.5; overflow-wrap:anywhere; }
.wiki-links button svg { flex:none; }
.wiki-links>p { grid-column:1/-1; }
details label { margin-top:12px; }
details p { white-space:pre-wrap; padding-left:14px; border-left:3px solid #91af9f; }
</style>
