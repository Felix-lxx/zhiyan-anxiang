<script setup lang="ts">
import { createApiClient } from '../api/client'
import {readAssistantStream} from '../api/assistant-stream'
import AgentPlanWorkspace from './AgentPlanWorkspace.vue'
import SpeechInput from './SpeechInput.vue'
import SpeechPlayback from './SpeechPlayback.vue'
import KnowledgeApplicability from './KnowledgeApplicability.vue'
import KnowledgeMatch from './KnowledgeMatch.vue'
import type { AgentAssignment, AgentLiveState } from '../domain/agent'
import { questionCompletion } from '../domain/question-completion'

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import '../assistant.css'
export type AssistantAction = { kind: 'training' | 'missions' | 'events' | 'report' | 'command' | 'rollcall' | 'branch' | 'focus' | 'plan' | 'replay' | 'indoor' | 'knowledge' | 'households'; label: string; resident_id?: string; household_id?:string; door_id?:string; edge_id?:string; object_kind?:'robot'|'vehicle'|'passage'; at_seconds?:number;plan_id?:string;document_id?:string;version_id?:string;chunk_id?:string;task_id?:string }
export interface AssistantFocusContext { kind: 'resident' | 'road' | 'robot' | 'object' | 'command' | 'score' | 'replay'; id?: string; label: string; type?: string; detail?: string; x?: number; y?: number }
interface Reply {
  knowledge?: import('../domain/knowledge').KnowledgeResult
  mode: 'offline' | 'model'; model: string | null; answer: string; notice: string
  answer_mode?: 'standard' | 'deep'; requested_model?: string | null; upstream_model?: string | null
  context: { at_seconds: number; historical: boolean; selection: AssistantFocusContext | null }
  sources: Array<{ id: string; title: string; detail: string; source_url?:string; publisher?:string; version?:number; anchor?:string; category?:string;document_id?:string;version_id?:string;chunk_id?:string;match?:import('../domain/knowledge').KnowledgeMatch;applicability?:import('../domain/knowledge').KnowledgeApplicability }>; actions: AssistantAction[]
}
interface Message { role: 'user' | 'assistant'; content: string; reply?: Reply }
interface ConversationPage { generation:number; next_before:number|null; items:Array<{sequence:number;question:string;reply:Reply}> }
const props = defineProps<{ apiBaseUrl: string; accessToken: string; drillId: string; drillName: string; open: boolean; atSeconds: number | null; liveSeconds: number; drillStatus?: string; busy?: boolean; focusContext?: AssistantFocusContext | null; agentFeed?:AgentLiveState|null;connection?:'connecting'|'live'|'stale' }>()
const api = createApiClient(props.apiBaseUrl, () => props.accessToken)
const emit = defineEmits<{ close: []; buildingFocus:[id:string]; navigate: [action: AssistantAction]; planPreview: [people: AgentAssignment[]]; stateAction: [action: 'pause'|'resume'|'end'] }>()
const activeView = ref<'chat' | 'plan'>('chat')
function showPlan() { activeView.value = 'plan' }
function showChat(draft = '') {
  activeView.value = 'chat'
  if (!question.value.trim()) question.value = draft.slice(0, 2000)
  void nextTick(() => input.value?.focus({ preventScroll: true }))
}
defineExpose({ showPlan, showChat })
let keepPlanPreview = false
function previewPlan(people: AgentAssignment[]) {
  emit('planPreview', people)
  if (people.length && mobile.value) { keepPlanPreview = true; previousFocus = null; emit('close') }
}
function showSettings() { activeView.value = 'chat'; void toggleHelp('settings') }
const messages = ref<Message[]>([]), question = ref(''), error = ref(''), pending = ref(false)
const pendingText=ref(''), pendingStage=ref('正在连接助手')
let streamScrollFrame=0
function followStream(){
  const view=log.value
  if(!view||streamScrollFrame||view.scrollHeight-view.scrollTop-view.clientHeight>80)return
  streamScrollFrame=requestAnimationFrame(async()=>{streamScrollFrame=0;await nextTick();if(pending.value)log.value?.scrollTo({top:log.value.scrollHeight,behavior:'instant'})})
}
const historyLoading=ref(false),historyError=ref(''),historyReady=ref(false),nextHistoryPage=ref<number|null>(null)
const conversationGeneration=ref(0)
let historyController:AbortController|null=null
let retryRequest:{key:string;body:Record<string,unknown>}|null=null
async function loadConversation(earlier=false) {
  if(pending.value||historyLoading.value)return
  const drillId=props.drillId
  historyLoading.value=true;historyError.value=''
  const request=new AbortController();historyController=request
  const timeout=window.setTimeout(()=>request.abort(),10000)
  try {
    const cursor=earlier&&nextHistoryPage.value!==null?`&before=${nextHistoryPage.value}`:''
    const page=await api.get<ConversationPage>(`/drills/${drillId}/assistant/conversation?limit=20${cursor}`,{signal:request.signal})
    if(historyController!==request||props.drillId!==drillId)return
    if(earlier&&page.generation!==conversationGeneration.value)throw new Error('对话已在其他页面清空，请重新读取已保存对话。')
    const restored=page.items.flatMap(item=>[{role:'user' as const,content:item.question},{role:'assistant' as const,content:item.reply.answer,reply:item.reply}])
    messages.value=earlier?[...restored,...messages.value]:restored
    conversationGeneration.value=page.generation;nextHistoryPage.value=page.next_before;historyReady.value=true
    lastQuestion.value=[...messages.value].reverse().find(item=>item.role==='user')?.content??''
    if(!earlier){retryRequest=null;await scrollLog()}
  }catch(cause){if(historyController===request){historyError.value=cause instanceof Error&&cause.name!=='AbortError'?cause.message:'读取对话超时，请重试。';if(!earlier)historyReady.value=false}}
  finally{window.clearTimeout(timeout);if(historyController===request){historyLoading.value=false;historyController=null}}
}
const voiceBusy=ref(false)
const goalDraft=ref<{id:number;text:string}|null>(null)
const planFocus=ref<{id:string;request:number}|null>(null)
const canDraftGoal=computed(()=>/疏散|撤离|分流|护送/.test(question.value)&&question.value.length<=2000)
function draftGoal(text=question.value){
  const value=text.trim()
  if(pending.value||voiceBusy.value||props.atSeconds!==null||!/疏散|撤离|分流|护送/.test(value))return
  goalDraft.value={id:Date.now(),text:value.slice(0,2000)};activeView.value='plan'
}
function appendTranscript(text: string) {
  question.value = question.value.trim() ? question.value.trimEnd() + '\n' + text : text
  if (question.value.length > 2000) error.value = '提问超过 2000 字，请编辑缩短后再发送。'
  void nextTick(() => input.value?.focus({ preventScroll: true }))
}
type AnswerMode = 'standard' | 'deep'
const provider = ref<{ configured: boolean; model: string | null; models?: Partial<Record<AnswerMode, string>>; streaming?:boolean } | null>(null)
const statusError = ref(''), useModel = ref(false), log = ref<HTMLElement | null>(null), input = ref<HTMLTextAreaElement | null>(null)
const modePreference = ref<AnswerMode | ''>('')
const availableModels = computed(() => provider.value?.models ?? { standard: provider.value?.model ?? undefined })
const answerModeFor = (content: string): AnswerMode => {
  if (modePreference.value && availableModels.value[modePreference.value]) return modePreference.value
  const professional = props.atSeconds !== null || ['road','score','replay'].includes(props.focusContext?.kind ?? '')
    || /方案|推演|封路|拥堵|高层|老人|护送|复盘|整改|疏散策略|对比|评分/.test(content)
  return availableModels.value.deep && (professional || !availableModels.value.standard) ? 'deep' : 'standard'
}
const currentAnswerMode = computed(() => answerModeFor(question.value))
const embeddingAvailable=ref(false),embeddingLocal=ref(false),useSemantic=ref(false),knowledgeStatusError=ref('')
const panel = ref<HTMLElement | null>(null), confirmClear = ref(false), questionsOpen = ref(false)
const settingsOpen = ref(false)
// A mobile sheet owns focus; desktop remains a non-modal scene companion.
const inertSiblings = new Map<HTMLElement, boolean>()
let previousFocus: HTMLElement | null = null
function syncModalBackground() {
  for (const [element, wasInert] of inertSiblings) element.inert = wasInert
  inertSiblings.clear()
  if (!props.open || !mobile.value || !panel.value) return
  for (const sibling of panel.value.parentElement?.children ?? []) {
    if (sibling instanceof HTMLElement && sibling !== panel.value) {
      inertSiblings.set(sibling, sibling.inert)
      sibling.inert = true
    }
  }
}
const mobile = ref(window.matchMedia('(max-width: 760px)').matches)
const lastQuestion = ref(''), configurationLoading = ref(false)
const lastReply = computed(() => [...messages.value].reverse().find(m => m.reply)?.reply)
const focusKey = (value?: AssistantFocusContext | null) => value ? ['robot','score','replay'].includes(value.kind)?value.kind:`${value.kind}:${value.id ?? value.label}` : ''
const focusChanged = computed(() => Boolean(lastReply.value && focusKey(lastReply.value.context.selection) !== focusKey(props.focusContext)))
const contextChanged = computed(() => lastReply.value && (lastReply.value.context.historical !== (props.atSeconds !== null) || focusChanged.value || (props.atSeconds !== null ? lastReply.value.context.at_seconds !== props.atSeconds : props.liveSeconds - lastReply.value.context.at_seconds >= 15)))
const viewportStyle = ref<Record<string, string>>({})
const compact = ref(false)
const media = window.matchMedia('(max-width: 760px)')
function updateViewport() {
  mobile.value = media.matches
  const viewport = window.visualViewport
  compact.value = mobile.value && (viewport?.height ?? innerHeight) < 560
  const topbar = panel.value?.parentElement?.querySelector('.director-topbar')?.getBoundingClientRect().bottom ?? 0
  const top = props.atSeconds === null ? Math.max(8, topbar + 8) : 8
  viewportStyle.value = mobile.value && viewport ? { top: `${viewport.offsetTop + top}px`, height: `${Math.max(160, viewport.height - top - 8)}px`, bottom: 'auto' } : {}
}
const suggestions = computed(() => {
  const focus = props.focusContext
  const contextual = focus?.kind === 'resident' ? [`为什么${focus.label}还没有到集合点？`, `如何调整${focus.label}的疏散路线？`]
    : focus?.kind === 'road' ? [`${focus.label}会影响哪些人员和任务？`, `这条道路封锁后应该如何改道？`]
    : focus?.kind === 'robot' ? ['机器人为什么停在这里？', '机器人下一项任务是什么？']
    : focus?.kind === 'command' ? ['这条指令为什么没有及时完成？', '这条指令下一步应该怎么处理？']
    : focus?.kind === 'score' ? ['这一项为什么扣分？', '怎样从相关事件前重新训练？']
    : focus?.kind === 'replay' ? ['这个历史时刻发生了什么？', '从这里换一种决策会有什么区别？'] : []
  return [...contextual, '现在下一步应该做什么？', '谁还没有到集合点？', '机器人为什么没动？', '道路拥堵应该怎么处理？', '如何从关键决定前重做？'].slice(0, 5)
})
const dismissedCompletion = ref('')
const composing = ref(false)
const completionKey = computed(() => JSON.stringify([props.drillId, props.atSeconds, focusKey(props.focusContext), messages.value.length, lastQuestion.value, question.value]))
const completion = computed(() => {
  if (!props.open || activeView.value !== 'chat' || pending.value || voiceBusy.value || composing.value || historyLoading.value || !historyReady.value || error.value || dismissedCompletion.value === completionKey.value) return null
  return questionCompletion({
    draft: question.value,
    previousQuestions: messages.value.filter(message => message.role === 'user').map(message => message.content),
    focusQuestions: props.focusContext ? suggestions.value.slice(0, 2) : [],
    actionKinds: focusChanged.value || contextChanged.value ? [] : lastReply.value?.actions.map(action => action.kind) ?? [],
    defaults: suggestions.value,
  })
})
function acceptCompletion() {
  const proposed = completion.value
  if (!proposed) return
  question.value = proposed.question
  dismissedCompletion.value = completionKey.value
  void nextTick(() => {
    input.value?.focus({ preventScroll: true })
    input.value?.setSelectionRange(question.value.length, question.value.length)
  })
}
function refreshContext(): void { void send(focusChanged.value ? suggestions.value[0] : lastQuestion.value) }
let controller: AbortController | null = null, statusController: AbortController | null = null, generation = 0
function clock(value: number) { return `${String(Math.floor(value / 60)).padStart(2, '0')}:${String(value % 60).padStart(2, '0')}` }
async function loadStatus() {
  statusError.value = ''; configurationLoading.value = true; statusController?.abort(); const request = new AbortController(); statusController = request
  const timeout = window.setTimeout(() => request.abort(), 8000)
  try {
    const [model,knowledge]=await Promise.allSettled([
      api.get<NonNullable<typeof provider.value>>('/assistant/status',{signal:request.signal}),
      api.get<{embedding_configured:boolean;embedding_provider?:string}>('/knowledge/status',{signal:request.signal}),
    ])
    if(statusController!==request)return
    embeddingAvailable.value=knowledge.status==='fulfilled'&&knowledge.value.embedding_configured
    embeddingLocal.value=knowledge.status==='fulfilled'&&knowledge.value.embedding_provider==='local'
    knowledgeStatusError.value=knowledge.status==='rejected'?'知识检索配置暂不可读，关键词检索仍可使用。':''
    if(!embeddingAvailable.value)useSemantic.value=false
    if(model.status==='rejected')throw model.reason
    provider.value=model.value;if(!model.value.configured)useModel.value=false
  } catch (cause) { if (statusController === request) { provider.value = null; useModel.value = false; statusError.value = cause instanceof Error && cause.name !== 'AbortError' && !(cause instanceof TypeError) ? cause.message : '暂时无法读取模型配置，请重新检查或使用离线解读。' } }
  finally { window.clearTimeout(timeout); if (statusController === request) configurationLoading.value = false }
}
async function scrollLog() { await nextTick(); log.value?.scrollTo({ top: log.value.scrollHeight, behavior: 'instant' }) }
async function toggleHelp(kind: 'settings' | 'questions') {
  confirmClear.value = false
  if (kind === 'settings') { settingsOpen.value = !settingsOpen.value; questionsOpen.value = false }
  else { questionsOpen.value = !questionsOpen.value; settingsOpen.value = false }
  await nextTick()
  const target = log.value?.querySelector<HTMLElement>(kind === 'settings' ? '.scene-assistant__settings' : '.scene-assistant__questions')
  if (target) target.scrollIntoView({ block: 'start', behavior: 'instant' })
}
async function toggleClear() { confirmClear.value = !confirmClear.value; settingsOpen.value = false; await nextTick(); log.value?.querySelector('.scene-assistant__confirm')?.scrollIntoView({ block: 'nearest' }) }
async function revealReply() { await nextTick(); const node = log.value?.querySelector<HTMLElement>('.scene-assistant__message:last-of-type'); if (node && log.value) log.value.scrollTop += node.getBoundingClientRect().top - log.value.getBoundingClientRect().top - 12 }
function fragments(message: Message) { return message.content.split(/(\[[SK]\d+\])/g).map(text => ({ text, source: message.reply?.sources.some(s => `[${s.id}]` === text) ? text.slice(1, -1) : null })) }
async function revealSource(event: MouseEvent, id: string) {
  const section = (event.currentTarget as HTMLElement).closest('.scene-assistant__message')
  const source = section?.querySelector<HTMLElement>(`[data-source="${id}"]`)
  const details = source?.closest<HTMLDetailsElement>('.scene-assistant__sources')
  if (!details || !source) return
  details.open = true
  await nextTick()
  source.scrollIntoView({ block: 'nearest', behavior: 'instant' })
  source.focus({ preventScroll: true })
}
function trapFocus(event: KeyboardEvent) { if (event.defaultPrevented || !mobile.value || event.key !== 'Tab') return; const targets = [...(panel.value?.querySelectorAll<HTMLElement>('button:not(:disabled), textarea, input, select, summary, [tabindex="0"]') ?? [])].filter(e => e.getClientRects().length > 0); const first = targets[0], last = targets[targets.length - 1]; if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus() } else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus() } }
function cancel() { generation++; controller?.abort(); controller = null; pending.value = false;pendingText.value='';cancelAnimationFrame(streamScrollFrame);streamScrollFrame=0 }
async function clear() {
  if(historyLoading.value||!historyReady.value)return
  cancel();historyLoading.value=true;historyError.value=''
  const drillId=props.drillId
  try {
    const page=await api.delete<ConversationPage>(`/drills/${drillId}/assistant/conversation?generation=${conversationGeneration.value}`)
    if(props.drillId!==drillId)return
    conversationGeneration.value=page.generation;messages.value=[];nextHistoryPage.value=null;retryRequest=null
    question.value='';error.value='';confirmClear.value=false;lastQuestion.value='';void nextTick(()=>input.value?.focus())
  }catch(cause){if(props.drillId===drillId)historyError.value=cause instanceof Error?cause.message:'清空失败，已保存记录仍保留。'}
  finally{if(props.drillId===drillId)historyLoading.value=false}
}
async function send(text = question.value) {
  const content = text.trim(); if (!content || pending.value || voiceBusy.value || configurationLoading.value || historyLoading.value || !historyReady.value || content.length > 2000) return
  const requestUsesModel = useModel.value && !!provider.value?.configured
  const answerMode = answerModeFor(content)
  error.value = ''; pending.value = true; question.value = ''; lastQuestion.value = content; questionsOpen.value = false; settingsOpen.value = false; confirmClear.value = false; if (mobile.value) input.value?.blur()
  if (messages.value[messages.value.length - 1]?.role === 'user') messages.value.pop()
  const history = messages.value.slice(-12).map(m => ({ role: m.role, content: m.content.slice(0, 2000) }))
  const requestKey=JSON.stringify([content,props.atSeconds,requestUsesModel,answerMode,useSemantic.value,props.focusContext,conversationGeneration.value])
  if(retryRequest?.key!==requestKey)retryRequest={key:requestKey,body:{message:content,history,at_seconds:props.atSeconds,use_model:requestUsesModel,answer_mode:answerMode,semantic_retrieval:useSemantic.value&&embeddingAvailable.value,selection_context:props.focusContext??null,request_id:crypto.randomUUID(),conversation_generation:conversationGeneration.value}}
  const requestBody=retryRequest.body
  messages.value.push({ role: 'user', content }); await scrollLog()
  const request = ++generation; const requestController = new AbortController(); controller = requestController
  const timeout = window.setTimeout(() => requestController.abort(), 100_000)
  try {
    pendingText.value='';pendingStage.value='正在连接助手'
    let reply:Reply|undefined
    if(provider.value?.streaming){
      const response=await api.postStream(`/drills/${props.drillId}/assistant/stream`,requestBody,{signal:requestController.signal})
      await readAssistantStream(response,({event,data})=>{
        if(request!==generation)return
        if(event==='stage'&&typeof data.label==='string'){
          pendingStage.value=data.label
        }else if(event==='delta'&&typeof data.text==='string'){
          if(pendingText.value.length+data.text.length>8000)throw new Error('生成内容过长，请缩短问题。')
          pendingText.value+=data.text
          followStream()
        }
        else if(event==='reset')pendingText.value=''
        else if(event==='done'){
          if(typeof data.answer!=='string'||!data.context||!Array.isArray(data.sources)||!Array.isArray(data.actions))throw new Error('最终回答格式不完整，请重新读取对话。')
          reply=data as unknown as Reply
        }
      },requestController.signal)
      if(!reply)throw new Error('本次回答未取得最终回执，请重试或重新读取对话。')
    }else reply=await api.post<Reply>(`/drills/${props.drillId}/assistant/chat`, requestBody, { signal: requestController.signal })
    if (request !== generation) return
    messages.value.push({ role: 'assistant', content: reply.answer, reply });retryRequest=null; pending.value=false;pendingText.value='';await revealReply()
  } catch (cause) {
    if (request === generation) { question.value = content; error.value = cause instanceof DOMException && cause.name === 'AbortError' ? '等待已超时，请重试或切换离线解读。' : cause instanceof TypeError ? '暂时无法连接助手服务，请检查后端后重试。' : cause instanceof Error ? cause.message : '发送失败，请重试。' }
  } finally { window.clearTimeout(timeout); if (request === generation) { pending.value = false;pendingText.value='';controller = null; if (!mobile.value && props.open) void nextTick(() => input.value?.focus({ preventScroll: true })) } }
}
function stop() { const last = messages.value[messages.value.length - 1]; cancel(); if (last?.role === 'user') question.value = last.content; error.value = '已停止接收，未完成文字不作为回答保存。若最终回答已经提交，可重新读取对话确认。' }
function onKey(event: KeyboardEvent) {
  if (event.isComposing || composing.value || event.keyCode === 229) {
    if (event.key === 'Escape') event.stopPropagation()
    return
  }
  const field = input.value
  if (completion.value && event.key === 'Escape') {
    event.preventDefault()
    event.stopPropagation()
    dismissedCompletion.value = completionKey.value
    return
  }
  if (completion.value && event.key === 'Tab' && !event.shiftKey && !event.altKey && !event.ctrlKey && !event.metaKey
    && field?.selectionStart === question.value.length && field.selectionEnd === question.value.length) {
    event.preventDefault()
    acceptCompletion()
    return
  }
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    void send()
  }
}
watch(question, () => { dismissedCompletion.value = '' }, { flush: 'sync' })
function actionLabel(action: AssistantAction) {
  if (props.atSeconds === null) return action.label
  if (action.kind === 'branch') return '定位历史分支入口（需确认）'
  if (['command', 'rollcall', 'missions'].includes(action.kind)) return '返回实时现场 · ' + action.label
  return action.label
}
function navigate(action: AssistantAction, goalText?:string) {
  if (action.kind === 'plan') {
    if(action.plan_id)planFocus.value={id:action.plan_id,request:(planFocus.value?.request||0)+1}
    else draftGoal(goalText||lastQuestion.value)
    activeView.value='plan'; return
  }
  // The destination owns focus; only an ordinary close restores the opener.
  previousFocus = null
  emit('navigate', action)
}
watch(() => props.drillId, () => { useModel.value=false;modePreference.value='';useSemantic.value=false;cancel();historyController?.abort();historyController=null;historyLoading.value=false;historyReady.value=false;messages.value=[];retryRequest=null;question.value='';void loadConversation() })
watch(() => props.open, open => {
  confirmClear.value = false
  if (open) { if(!messages.value.length && !props.focusContext && props.atSeconds===null)activeView.value='plan'; previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null; updateViewport(); void nextTick(() => { if(activeView.value==='chat')input.value?.focus({ preventScroll: true }) }); if (!pending.value) void loadStatus() }
  else void nextTick(() => { if (previousFocus?.isConnected && !previousFocus.closest('[inert]') && previousFocus.getClientRects().length) previousFocus.focus({ preventScroll: true }) })
  if (!open) { if (!keepPlanPreview) emit('planPreview', []); keepPlanPreview = false }
})
watch([() => props.open, mobile], syncModalBackground, { flush: 'post' })
watch(error, async value => { if (value && props.open) { await nextTick(); log.value?.querySelector('.scene-assistant__error')?.scrollIntoView({ block: 'nearest' }) } })
watch(() => props.atSeconds, () => { if (pending.value) stop() })
onMounted(() => { void loadStatus();void loadConversation(); updateViewport(); syncModalBackground(); media.addEventListener('change', updateViewport); window.visualViewport?.addEventListener('resize', updateViewport); window.visualViewport?.addEventListener('scroll', updateViewport) })
onBeforeUnmount(() => { for (const [element, wasInert] of inertSiblings) element.inert = wasInert; inertSiblings.clear(); cancel();historyController?.abort();historyController=null; statusController?.abort(); statusController = null; media.removeEventListener('change', updateViewport); window.visualViewport?.removeEventListener('resize', updateViewport); window.visualViewport?.removeEventListener('scroll', updateViewport) })
</script>

<template>
  <aside v-show="open" ref="panel" class="scene-assistant" :class="{ 'is-compact': compact }" :style="viewportStyle" :role="mobile ? 'dialog' : undefined" :aria-modal="mobile ? true : undefined" aria-label="场景 AI 助手" @keydown="trapFocus" @keydown.esc.stop="confirmClear ? confirmClear = false : emit('close')">
    <div class="scene-assistant__top"><header class="scene-assistant__header"><div class="scene-assistant__identity"><AppIcon name="brain" :size="25" /><div><h2>安巷指挥助手</h2><p>{{ atSeconds === null ? '实时现场' : '历史 ' + clock(atSeconds) }} · {{ activeView === 'plan' ? (configurationLoading ? '目标计划 · 检查能力中' : provider?.configured ? '目标计划 · 模型已配置' : '目标计划 · 离线规划') : useModel && provider?.configured ? '模型问答' : '离线解读' }}</p></div></div><div><button type="button" aria-label="模型设置" title="模型设置" :aria-expanded="settingsOpen" aria-controls="scene-assistant-settings" @click="showSettings"><AppIcon name="settings" :size="18" /></button><button type="button" :disabled="!messages.length" aria-label="清空本场对话" title="清空本场对话" @click="toggleClear"><AppIcon name="refresh" :size="18" /></button><button type="button" aria-label="关闭 AI 助手" @click="emit('close')"><AppIcon name="close" /></button></div></header><nav class="scene-assistant__views" aria-label="助手工作视图"><button type="button" :aria-pressed="activeView==='chat'" @click="activeView='chat';emit('planPreview',[])"><AppIcon name="brain" :size="18" />场景对话</button><button type="button" :aria-pressed="activeView==='plan'" @click="activeView='plan'"><AppIcon name="route" :size="18" />目标计划</button></nav></div>
    <button v-if="atSeconds===null" type="button" class="director-workspace-back" @click="emit('navigate',{kind:'training',label:'返回当前任务'})"><AppIcon name="back" :size="18" />返回当前任务</button>
    <div v-if="mobile && atSeconds===null && ['running','paused'].includes(drillStatus??'')" class="scene-assistant__run-controls">
      <span>{{clock(liveSeconds)}} · {{drillStatus==='paused'?'已暂停':'进行中'}}</span>
      <button type="button" :disabled="busy" @click="emit('stateAction',drillStatus==='paused'?'resume':'pause')">{{drillStatus==='paused'?'继续演练':'暂停演练'}}</button>
      <button type="button" :disabled="busy" @click="emit('stateAction','end')">结束评分</button>
    </div>
    <div v-show="activeView==='chat'" ref="log" class="scene-assistant__log" aria-label="场景上下文与对话">
    <div class="scene-assistant__context"><AppIcon name="compass" :size="17" /><div><strong>{{ drillName }}</strong><span>{{ atSeconds === null ? '每次提问读取本场最新快照' : '正在解读历史时刻 ' + clock(atSeconds) }}</span></div><span class="scene-assistant__mode">{{ useModel && provider?.configured ? '模型问答' : '离线解读' }}</span></div>
    <details v-if="focusContext" :key="focusKey(focusContext)" class="scene-assistant__focus"><summary><AppIcon name="target" :size="17" /><span>当前关注<strong>{{ focusContext.label }}</strong></span><AppIcon name="chevron" :size="16" /></summary><p>{{ focusContext.detail || focusContext.type || '本轮提问将结合此对象的现场状态。' }}</p></details>
    <section class="scene-assistant__connection" aria-label="模型连接与授权">
      <div class="scene-assistant__connection-heading">
        <label v-if="provider?.configured" class="scene-assistant__consent"><input v-model="useModel" type="checkbox" :disabled="pending || configurationLoading" aria-describedby="scene-assistant-consent-note" />启用大模型问答</label>
        <span v-else>{{ configurationLoading ? '正在检查模型配置…' : statusError ? '模型配置读取失败' : '当前使用离线解读' }}</span>
        <button type="button" :aria-expanded="settingsOpen" aria-controls="scene-assistant-settings" @click="toggleHelp('settings')">模型设置<AppIcon name="chevron" :size="14" /></button>
      </div>
      <label v-if="provider?.configured" class="ui-field">
        <span class="ui-field__label">回答模式</span>
        <select v-model="modePreference" :disabled="pending || configurationLoading">
          <option value="">自动 · {{ currentAnswerMode === 'deep' ? '深度' : '普通' }}</option>
          <option value="standard" :disabled="!availableModels.standard">普通</option>
          <option value="deep" :disabled="!availableModels.deep">深度</option>
        </select>
      </label>
      <p v-if="provider?.configured" id="scene-assistant-consent-note">{{ useModel ? '已授权向模型发送本场摘要、当前对象、问题、最近对话及本次检索的资料片段。' : '勾选后将本场摘要、当前对象、问题、最近对话及本次检索的资料片段发送给模型。' }}</p>
      <p v-if="statusError && !settingsOpen" class="scene-assistant__connection-hint">{{ statusError }}</p>
      <label v-if="embeddingAvailable" class="scene-assistant__consent"><input v-model="useSemantic" type="checkbox" :disabled="pending||configurationLoading"/>{{embeddingLocal?'启用本地中文语义检索，问题不发送到外部向量服务':'授权语义检索，将本次问题发送至已配置的 Embedding 服务'}}</label>
      <p v-else>知识检索：关键词{{knowledgeStatusError?' · 配置暂不可读':' · 语义服务未配置'}}。</p>
    </section>
    <div class="scene-assistant__history"><span role="status">{{historyLoading?'正在读取或更新对话…':pending?'本次问答完成后保存':historyReady?'对话已按本场与当前账号保存':'尚未读取已保存对话'}}</span><button type="button" :disabled="pending||historyLoading" @click="loadConversation()">重新读取对话</button><p v-if="historyError" role="alert">{{historyError}}</p></div>
    <div v-if="confirmClear" class="scene-assistant__confirm" role="group" aria-label="确认清空对话"><p>删除本场当前账号的已保存对话？此操作无法撤销，不影响训练档案、评分和经验资料。</p><div><button type="button" @click="confirmClear = false">保留对话</button><button type="button" :disabled="historyLoading||!historyReady" @click="clear">确认清空</button></div></div>
    <div v-if="contextChanged" class="scene-assistant__stale"><span>{{ focusChanged ? '当前关注对象已切换，旧回答仍保留供对照。' : '现场或回放时刻已变化，旧回答不会自动更新。' }}</span><button type="button" :disabled="pending" @click="refreshContext">{{ focusChanged ? '解读当前对象' : '按新快照重答' }}</button></div>
      <section v-if="settingsOpen" id="scene-assistant-settings" class="scene-assistant__settings" aria-label="模型设置详情">
        <h3>模型设置</h3>
        <template v-if="provider?.configured"><p>普通模型 {{ availableModels.standard || '未配置' }}</p><p>深度模型 {{ availableModels.deep || '未配置' }}</p></template>
        <p v-else>管理员需在根目录 .env 配置模型地址、模型名称与密钥，然后重启后端。</p>
        <p>授权仅在本场页面内有效，刷新或切换场次需重新勾选。未授权时使用离线规则解读；已配置不代表本次调用一定成功，请以回答标注的模式为准。</p>
        <p v-if="statusError" role="alert">{{ statusError }}</p>
        <p>{{embeddingAvailable?'语义检索已配置，需在对话区单独授权；未授权时使用关键词。':knowledgeStatusError||'语义检索未配置，可继续使用关键词检索。'}}</p>
        <button type="button" :disabled="pending || configurationLoading" @click="loadStatus">重新检查配置</button>
      </section>
      <section v-if="!messages.length" class="scene-assistant__welcome"><AppIcon name="brain" :size="32" /><h3>看不懂现场？<br />从一个问题开始。</h3><p>我可以结合本场居民、道路和任务解释当前情况，带你找到对应的操作入口。</p><p class="scene-assistant__boundary">只读建议，不替你执行指令。回答标注数据时间；演练变化后请重新提问。</p></section>
      <section v-if="questionsOpen || !messages.length" id="scene-assistant-questions" class="scene-assistant__questions" aria-label="常见场景问题">
        <h3>可以这样问</h3>
        <div class="scene-assistant__suggestions"><button v-for="item in suggestions" :key="item" type="button" :disabled="pending || configurationLoading || historyLoading || !historyReady" @click="send(item)">{{ item }}<AppIcon name="arrowRight" :size="14" /></button></div>
      </section>
      <div role="log" aria-label="场景对话记录" aria-live="polite" :aria-busy="pending">
      <button v-if="nextHistoryPage!==null" type="button" :disabled="pending||historyLoading" @click="loadConversation(true)">加载更早对话</button>
      <article v-for="(message, index) in messages" :key="index" class="scene-assistant__message" :data-role="message.role">
        <div class="scene-assistant__speaker"><strong>{{ message.role === 'user' ? '你' : '安巷教练' }}</strong><span v-if="message.reply">{{ message.reply.mode === 'model' ? `${message.reply.answer_mode === 'deep' ? '深度' : '普通'} · ${message.reply.model}` : '离线规则' }} · {{ clock(message.reply.context.at_seconds) }}{{ message.reply.context.historical ? ' 回放' : ' 快照' }}</span></div>
        <p class="scene-assistant__text"><template v-for="(fragment, part) in fragments(message)" :key="part"><button v-if="fragment.source" type="button" class="scene-assistant__citation" :aria-label="'查看依据 ' + fragment.source" @click="revealSource($event, fragment.source)">{{ fragment.text }}</button><template v-else>{{ fragment.text }}</template></template></p>
        <template v-if="message.reply">
          <p class="scene-assistant__notice">{{ message.reply.notice }}</p>
          <SpeechPlayback :drill-id="drillId" v-if="message.reply===lastReply" :text="message.content" :active="open&&activeView==='chat'&&!pending" :api-base-url="apiBaseUrl" :access-token="accessToken" />
          <p v-if="message.reply.knowledge" class="scene-assistant__notice">{{message.reply.knowledge.notice}}</p>
          <details class="scene-assistant__sources"><summary>查看现场与知识依据 · {{ message.reply.sources.length }} 项</summary>
            <dl><div v-for="source in message.reply.sources" :key="source.id" :data-source="source.id" tabindex="-1">
              <dt>[{{ source.id }}] {{ source.title }}</dt>
              <dd v-if="source.version">V{{source.version}} · {{source.anchor}} · {{source.category==='official_summary'?'官方资料摘要':source.category==='platform_guide'?'项目训练说明':'用户发布资料'}}<br/>{{source.publisher}}</dd>
              <dd v-if="source.match"><KnowledgeMatch :value="source.match"/></dd>
              <dd>{{ source.detail }}</dd>
              <dd v-if="source.applicability"><KnowledgeApplicability :value="source.applicability"/></dd>
              <dd v-if="source.document_id"><button type="button" @click="navigate({kind:'knowledge',label:'核对引用版本',document_id:source.document_id,version_id:source.version_id,chunk_id:source.chunk_id})">{{source.chunk_id?'定位引用片段':'核对引用资料版本'}}</button></dd><dd v-if="source.source_url"><a :href="source.source_url" target="_blank" rel="noopener noreferrer">打开资料来源</a></dd>
            </div></dl>
          </details>
          <div v-if="message.reply.actions.length" class="scene-assistant__actions"><button v-for="action in message.reply.actions" :key="action.kind + (action.resident_id || '')" type="button" @click="navigate(action,messages[index-1]?.content)">{{ actionLabel(action) }}<AppIcon name="arrowRight" :size="15" /></button></div>
        </template>
      </article>
      <section v-if="pending" class="scene-assistant__stream" aria-label="本次回答进度">
        <div class="scene-assistant__speaker"><strong>安巷教练</strong><span role="status">{{provider?.streaming?pendingStage:useModel?'正在生成回答…':'正在读取场景依据…'}}</span></div>
        <p v-if="pendingText" class="scene-assistant__text" aria-live="off">{{pendingText}}<span class="scene-assistant__stream-cursor" aria-hidden="true">▍</span></p>
        <p class="scene-assistant__notice">{{pendingText?'回答正在逐段生成，可随时停止；完整回答核对后显示引用。':'先核对现场和资料；有新内容时会直接显示。'}}</p>
      </section>
      </div>
      <div v-if="error" class="scene-assistant__error" role="alert"><p>{{ error }}</p><button v-if="error.includes('关注对象不属于')" type="button" @click="error='';emit('close')">返回场景重选对象</button><button v-else type="button" :disabled="pending" @click="send(lastQuestion)">重试本次问题</button></div>
    </div>
    <div v-show="activeView==='plan'" class="scene-assistant__log" aria-label="目标计划工作区">
      <AgentPlanWorkspace :embedding-available="embeddingAvailable" @household="id=>navigate({kind:'households',household_id:id,label:'核实住户通知'})" @building-focus="id=>emit('buildingFocus',id)" @passage="id=>navigate({kind:'focus',object_kind:'passage',edge_id:id,label:'定位放行通道'})"
        :api-base-url="apiBaseUrl" :access-token="accessToken" :drill-id="drillId" :active="open&&activeView==='plan'" :historical="atSeconds!==null" :model-available="!!provider?.configured" :live-feed="agentFeed" :connection="connection" :goal-draft="goalDraft" :plan-focus="planFocus" :focus-id="focusContext?.kind==='resident'?focusContext.id:undefined" @preview="previewPlan" @resident-focus="id=>navigate({kind:'focus',label:'定位目标居民',resident_id:id})" @robot="navigate({kind:'focus',object_kind:'robot',label:'定位机器人'})" @vehicle="navigate({kind:'focus',object_kind:'vehicle',label:'查看消防车调度'})" @indoor="id=>navigate({kind:'indoor',door_id:id,label:'检查受阻房门'})" @missions="navigate({kind:'missions',label:'查看案例责任任务'})" @task="id=>navigate({kind:'missions',label:'查看任务核验依据',task_id:id})" @rollcall="navigate({kind:'rollcall',label:'前往集合清点'})" @knowledge="(id,version,chunk)=>navigate({kind:'knowledge',label:'核对知识资料',document_id:id,version_id:version,chunk_id:chunk})" @replay="at=>navigate({kind:'replay',label:'回看决策结果',at_seconds:at})" />
    </div>
    <div v-show="activeView==='chat'" class="scene-assistant__compose">
      <SpeechInput :drill-id="drillId" v-if="open && activeView==='chat'" :key="`${drillId}:${atSeconds??'live'}`" :api-base-url="apiBaseUrl" :access-token="accessToken" :disabled="pending" @activity="value=>voiceBusy=value" @transcript="appendTranscript" />
      <div class="scene-assistant__question-heading"><button type="button" :aria-expanded="questionsOpen || !messages.length" aria-controls="scene-assistant-questions" @click="toggleHelp('questions')">常见问题<AppIcon name="chevron" :size="14" /></button><button v-if="canDraftGoal&&atSeconds===null" type="button" class="scene-assistant__goal-handoff" :disabled="voiceBusy||pending" @click="draftGoal()">转为疏散目标<AppIcon name="arrowRight" :size="16"/></button><span v-else>{{ useModel && provider?.configured ? '本次发送给模型' : '本次为离线解读' }}</span></div>
      <form @submit.prevent="send()">
        <label class="sr-only" for="scene-assistant-question">向场景助手提问</label>
        <div class="scene-assistant__draft">
          <div v-if="completion" class="scene-assistant__ghost" aria-hidden="true"><span>{{question}}</span>{{completion.suffix}}</div>
          <textarea id="scene-assistant-question" ref="input" v-model="question" rows="2" maxlength="2000"
            :placeholder="completion?'':'问问当前现场，例如：谁还没有到集合点？'" :disabled="pending"
            :aria-describedby="completion?'scene-assistant-input-hint scene-assistant-completion-help':'scene-assistant-input-hint'"
            @keydown="onKey" @compositionstart="composing=true" @compositionend="composing=false"></textarea>
        </div>
        <button v-if="completion" id="scene-assistant-completion-help" type="button" class="scene-assistant__complete"
          :aria-label="'填入建议：'+completion.question" @click="acceptCompletion" @keydown.esc.stop.prevent="dismissedCompletion=completionKey;input?.focus()">
          <span v-if="mobile">填入建议</span><template v-else><kbd>Tab</kbd><span>填入建议</span><kbd>Esc</kbd><span>取消</span></template>
        </button>
        <div class="scene-assistant__send">
          <span id="scene-assistant-input-hint">{{ question.length }}/2000 · Shift+Enter 换行</span>
          <button v-if="pending" type="button" @click="stop">停止等待</button>
          <button v-else type="submit" :disabled="!question.trim() || configurationLoading || voiceBusy || historyLoading || !historyReady"><AppIcon name="send" :size="16" />{{voiceBusy?'等待语音完成':useModel && provider?.configured ? '发送给模型' : '离线解读' }}</button>
        </div>
      </form>
      <p class="scene-assistant__disclaimer">对话按本场与当前账号保存，刷新可恢复。清空只删除对话；模型授权仍需每次进入后确认。</p>
    </div>
  </aside>
</template>
<style scoped>
.scene-assistant__history{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;padding-block:12px;border-block:1px solid #41675b;font-size:14px;line-height:1.7;}
.scene-assistant__history button{min-height:44px;white-space:normal;font-size:14px;}
.scene-assistant__history p{flex-basis:100%;margin:0;color:#ffbe9c;overflow-wrap:anywhere;}
.scene-assistant__stream{padding-block:12px;border-top:1px solid #41675b;min-width:0;overflow-wrap:anywhere;}
.scene-assistant__stream-cursor{display:inline-block;margin-inline-start:3px;color:#cce8ba;}
</style>
