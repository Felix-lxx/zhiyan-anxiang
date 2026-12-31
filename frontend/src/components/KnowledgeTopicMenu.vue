<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'
import AppIcon from './AppIcon.vue'

const props = defineProps<{ topics: Record<string, number>; names: string[]; selected: string; icons: Record<string, string> }>()
const emit = defineEmits<{ select: [topic: string] }>()
const trigger = ref<HTMLButtonElement>(), panel = ref<HTMLDivElement>()
const menuId = useId(), expanded = ref(false), columns = ref(1)
const labels = computed(() => ['', ...props.names])
const wideFirst = computed(() => columns.value > 1 && labels.value.length % columns.value === 1)
const total = computed(() => Object.values(props.topics).reduce((sum, count) => sum + count, 0))
const count = (key:string) => key ? props.topics[key] ?? 0 : total.value
let observer: ResizeObserver | undefined

async function layout() {
  const menu = panel.value
  if (!expanded.value || !menu || !trigger.value) return
  const width = trigger.value.clientWidth
  const rowHeight = width < 500 ? 48 : 54
  const gap = 8, padding = 2 * gap + 2
  // Keep the selected topic and search input in view on landscape phones.
  const viewport = window.visualViewport?.height ?? innerHeight
  const space = Math.max(rowHeight + padding, Math.min(viewport - 172, viewport * .55))
  const capacity = Math.max(1, Math.floor((space - padding + gap) / (rowHeight + gap)))
  const large = document.documentElement.dataset.readingSize === 'large'
  const minCell = width < 500 ? (large ? 164 : 136) : 200
  const fit = (available:number) => Math.max(1, Math.floor((available - padding + gap) / (minCell + gap)))
  let cols = Math.min(fit(width), labels.value.length)
  if (Math.ceil(labels.value.length / cols) > capacity) cols = Math.min(cols,fit(width - 17))
  columns.value = cols
  Object.assign(menu.style, {
    maxHeight: (capacity * (rowHeight + gap) - gap + padding)+'px',
    gridTemplateColumns: 'repeat('+cols+', minmax(0, 1fr))', gridAutoRows: rowHeight+'px',
  })
  await nextTick()
  if (expanded.value) menu.scrollIntoView({block:'nearest'})
}
function focusAt(index:number) {
  const options = panel.value?.querySelectorAll<HTMLButtonElement>('[role=option]')
  const target = options?.[Math.max(0,Math.min(index,labels.value.length-1))]
  target?.focus({preventScroll:true})
  target?.scrollIntoView({block:'nearest'})
}
function cleanup() {
  observer?.disconnect()
  window.removeEventListener('resize',layout)
  window.visualViewport?.removeEventListener('resize',layout)
  document.removeEventListener('pointerdown', dismiss)
  document.removeEventListener('focusin', dismiss)
}
function dismiss(event:Event) {
  const node = event.target as Node
  if (!trigger.value?.contains(node) && !panel.value?.contains(node)) close(false)
}
async function open() {
  if (expanded.value) return
  expanded.value = true
  await nextTick()
  if (!expanded.value || !trigger.value) return
  observer = new ResizeObserver(layout)
  observer.observe(trigger.value)
  window.addEventListener('resize',layout)
  window.visualViewport?.addEventListener('resize',layout)
  document.addEventListener('pointerdown', dismiss)
  document.addEventListener('focusin', dismiss)
  await layout()
  if (expanded.value) focusAt(labels.value.indexOf(props.selected))
}
function close(restoreFocus = true) {
  expanded.value = false
  cleanup()
  if (restoreFocus) trigger.value?.focus({preventScroll:true})
}
function select(key:string) {
  close()
  emit('select',key)
}
function move(event:KeyboardEvent, index:number) {
  if (event.key === 'Escape') {
    event.preventDefault()
    close()
    return
  }
  const targets:Record<string,number> = {
    ArrowLeft:index-1, ArrowRight:index+1, ArrowUp:index-columns.value,
    ArrowDown:wideFirst.value && index === 0 ? 1 : index+columns.value,
    Home:0, End:labels.value.length-1,
  }
  const target = targets[event.key]
  if (target !== undefined) {
    event.preventDefault()
    focusAt(target)
  }
  if (event.key === 'Tab') close()
}
watch(labels, () => { if (expanded.value) void nextTick(layout) })
onBeforeUnmount(cleanup)
</script>
<template>
  <button ref="trigger" class="topic-trigger" type="button" aria-haspopup="listbox" :aria-controls="menuId"
    :aria-expanded="expanded" @click="expanded ? close() : open()" @keydown.down.prevent="open">
    <AppIcon :name="icons[selected] ?? 'book'"/>
    <strong>{{selected || '全部主题'}}</strong>
    <small>{{count(selected)}} 篇</small><AppIcon class="caret" name="chevron" :size="18"/>
  </button>
  <div v-show="expanded" :id="menuId" ref="panel" role="listbox" aria-label="选择资料主题" class="wiki-topics">
    <button v-for="(key,i) in labels" :key="key" type="button" role="option" :aria-selected="selected===key"
      :class="{wide:!key && wideFirst}" tabindex="-1"
      @keydown="move($event,i)" @click="select(key)">
      <AppIcon :name="icons[key]??'book'" :size="18"/><strong>{{key || '全部主题'}}</strong><small>{{count(key)}} 篇</small>
    </button>
  </div>
</template>
<style scoped>
.knowledge-center .topic-trigger { width:100%; justify-content:flex-start; min-height:50px; background:#fffefa; padding:10px 14px; gap:12px; }
.topic-trigger small,.wiki-topics small { margin-left:auto; white-space:nowrap; }
.topic-trigger[aria-expanded=true] .caret { transform:rotate(180deg); }
.wiki-topics { display:grid; width:100%; box-sizing:border-box; margin:8px 0 0; padding:8px; gap:8px; overflow:auto;
  border:1px solid #c7d8ce; background:#f4f7f2; border-radius:10px; scroll-margin-block:16px;
  overscroll-behavior:contain; container-type:inline-size; scroll-padding:8px; }
.wiki-topics button { width:100%; min-width:0; justify-content:flex-start; gap:8px; padding:8px 12px; background:#fafbf6; }
.wiki-topics button.wide { grid-column:1/-1; }
.wiki-topics button[aria-selected=true] { background:#dfede4; border-color:#4e856c; }
.wiki-topics svg,.topic-trigger svg { color:#34765f; flex:none; }
@container (max-width: 480px) {
  .wiki-topics button { padding:6px 8px; gap:4px; }
  .wiki-topics svg { display:none; }
  .wiki-topics strong { font-size:15px; }
}
</style>
