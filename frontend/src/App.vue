<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AtlasLogin from './components/AtlasLogin.vue'
import EntryProgress, { entryTimeoutMs, type EntryPhase } from './components/EntryProgress.vue'
import './entry.css'
import { ApiError, createApiClient, setTokenRefreshHandler, setUnauthorizedHandler } from './api/client'
import type { Community, HealthResponse, LoginResponse } from './domain/models'
import type { AccountProfile } from './domain/account'
import { applyAccountProfile } from './api/account'
import './styles/readability.css'

type HealthState = 'checking' | 'healthy' | 'degraded' | 'unreachable'
type AppView = 'login' | 'projects' | 'map' | 'scenes' | 'operations' | 'participant'

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? `${location.protocol}//${location.hostname}:8000/api/v1`
const route = useRoute()
const router = useRouter()
const username = ref('admin')
const password = ref('')
const isSubmitting = ref(false)
const loginError = ref('')
const healthState = ref<HealthState>('checking')
const healthDetail = ref('正在连接服务…')
// Reload restores the HttpOnly session. Never persist an access token in Web Storage.
localStorage.removeItem('zhiyan_access_token')
const accessToken = ref<string | null>(null)
const activeUsername = ref('')
const activeRole = ref('')
const selectedCommunity = ref<Community | null>(null)
const routeError = ref('')
const sessionReady = ref(false)
const communityLoading = ref(false)
const entryPhase = ref<EntryPhase>('session')
const entryTimeout = () => AbortSignal.timeout(entryTimeoutMs)
const isTimeout = (cause: unknown) => cause instanceof DOMException && cause.name === 'TimeoutError'
let communityGeneration = 0
const activeView = computed<AppView>(() => {
  const names: Record<string, AppView> = { login: 'login', projects: 'projects', map: 'map', scenes: 'scenes', operations: 'operations', 'participant-local': 'participant', 'participant-invite': 'participant' }
  return names[String(route.name)] ?? (accessToken.value ? 'projects' : 'login')
})
const participantDrillId = computed(() => route.name === 'participant-invite' ? String(route.params.drillId ?? '') : '')
const participantInviteCode = computed(() => route.name === 'participant-invite' ? String(route.query.code ?? '') : '')
const participantTargetId = computed(() => participantDrillId.value || (route.name === 'participant-local' && typeof route.query.drill === 'string' ? route.query.drill : ''))
const participantSceneId = computed(() => route.name === 'participant-local' && typeof route.query.scene === 'string' ? route.query.scene : undefined)
const api = createApiClient(apiBaseUrl, () => accessToken.value)
async function refreshSessionToken(optional = false): Promise<string | null> {
  const signal = entryTimeout()
  const refresh = async (): Promise<string | null> => {
    try {
      const payload = await api.post<LoginResponse | null>('/auth/refresh' + (optional ? '?optional=true' : ''), undefined, { auth: false, signal })
      if (!payload) return null
      accessToken.value = payload.access_token
      activeUsername.value = payload.username
      activeRole.value = payload.role
      return payload.access_token
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) return null
      throw cause
    }
  }
  // Serialize cookie rotation across tabs where Web Locks are available.
  return navigator.locks ? navigator.locks.request('zhiyan-refresh-session', { signal }, refresh) : refresh()
}
setTokenRefreshHandler(refreshSessionToken)
setUnauthorizedHandler(() => {
  const redirect = route.fullPath
  clearSession()
  loginError.value = '登录已失效，请重新登录。'
  if (!route.meta.public) void router.replace({ name: 'login', query: { redirect } })
})

const statusLabel = computed(() => {
  const labels: Record<HealthState, string> = {
    checking: '正在检查服务',
    healthy: '服务已就绪',
    degraded: '服务降级运行',
    unreachable: '服务暂不可达',
  }
  return labels[healthState.value]
})

async function checkHealth(): Promise<void> {
  healthState.value = 'checking'
  healthDetail.value = '正在连接服务…'

  try {
    const payload = await api.get<HealthResponse>('/health', { auth: false, signal: entryTimeout() })
    healthState.value = payload.status
    healthDetail.value =
      payload.database.status === 'healthy'
        ? '应用与数据库连接正常'
        : '应用可用，数据库尚未连接；可先检查本地容器'
  } catch {
    healthState.value = 'unreachable'
    healthDetail.value = '未连接到后端，请先启动 FastAPI 服务'
  }
}

async function submitLogin(): Promise<void> {
  if (isSubmitting.value) return
  loginError.value = ''
  routeError.value = ''
  entryPhase.value = 'login'
  isSubmitting.value = true

  try {
    const payload = await api.post<LoginResponse>('/auth/login', { username: username.value.trim(), password: password.value }, { auth: false, signal: entryTimeout() })

    accessToken.value = payload.access_token
    activeUsername.value = payload.username
    activeRole.value = payload.role
    await loadAccountProfile()
    entryPhase.value = 'opening'
    const redirect = typeof route.query.redirect === 'string' && route.query.redirect.startsWith('/') ? route.query.redirect : '/projects'
    await router.replace(redirect)
  } catch (error) {
    loginError.value = isTimeout(error) ? '登录超时，请重试。' : error instanceof TypeError ? '暂时无法连接服务，请检查服务状态后重试。' : error instanceof Error ? error.message : '登录失败，请检查服务与账号信息。'
  } finally {
    isSubmitting.value = false
  }
}

async function joinByCode(code: string): Promise<void> {
  if (isSubmitting.value) return
  entryPhase.value = 'invite'
  loginError.value = ''; isSubmitting.value = true
  try {
    code = code.trim().replace(/[-\s]/g, '').toUpperCase()
    if (!/^[a-f0-9]{32}$/i.test(code)) throw new Error('请粘贴导演提供的完整 32 位演练加入码。')
    const invite = await api.get<{ drill_id: string; code: string }>(`/participant/resolve?code=${encodeURIComponent(code)}`, { auth: false, signal: entryTimeout() })
    await router.push({ name: 'participant-invite', params: { drillId: invite.drill_id }, query: { code: invite.code } })
  } catch (cause) { loginError.value = isTimeout(cause) ? '验证加入码超时，请重试。' : cause instanceof Error ? cause.message : '加入失败，请重试。' }
  finally { isSubmitting.value = false }
}

async function restoreSession(): Promise<void> {
  sessionReady.value = false
  entryPhase.value = 'session'
  try {
    // The refresh response already contains the validated username and role.
    if (!accessToken.value && !await refreshSessionToken(true)) return
    await loadAccountProfile()
    entryPhase.value = 'opening'
    if (route.name === 'login') {
      const redirect = typeof route.query.redirect === 'string' && route.query.redirect.startsWith('/') ? route.query.redirect : '/projects'
      await router.replace(redirect)
    }
  } catch (cause) {
    const message = isTimeout(cause) ? '恢复登录超时，请重试或重新登录。' : '暂时无法验证登录，请检查服务后重试。'
    if (route.name === 'login') loginError.value = message
    else routeError.value = message
  } finally { sessionReady.value = true }
}

async function loadAccountProfile() {
  entryPhase.value = 'profile'
  try { applyAccountProfile(await api.get<AccountProfile>('/account/profile', { signal: AbortSignal.timeout(2500) })) }
  catch { applyAccountProfile(null) } // Account service failure must not hide the main workspace.
}
function clearSession(): void {
  applyAccountProfile(null)
  localStorage.removeItem('zhiyan_access_token')
  accessToken.value = null
  activeUsername.value = ''
  activeRole.value = ''
  password.value = ''
  selectedCommunity.value = null
}
async function logout(): Promise<void> {
  try { if (accessToken.value) await api.post('/auth/logout') }
  finally { clearSession(); await router.replace('/login') }
}

function openMap(community: Community): void {
  selectedCommunity.value = community
  void router.push({ name: 'map', params: { communityId: community.id } })
}
function openOperations(community: Community): void { selectedCommunity.value = community; void router.push({ name: 'operations', params: { communityId: community.id }, query: { autostart: '1' } }) }
function openDrill(sceneId: string, drillId: string): void { if (selectedCommunity.value) void router.push({ name: 'operations', params: { communityId: selectedCommunity.value.id }, query: { scene: sceneId, drill: drillId } }) }
function trainingRouteQuery(): Record<string, string> {
  const query: Record<string, string> = {}
  for (const key of ['scene', 'drill']) {
    const value = route.query[key]
    if (typeof value === 'string') query[key] = value
  }
  return query
}
function openParticipant(): void { if (selectedCommunity.value) void router.push({ name: 'participant-local', params: { communityId: selectedCommunity.value.id }, query: trainingRouteQuery() }) }
function returnToOperations(): void { if (selectedCommunity.value) void router.push({ name: 'operations', params: { communityId: selectedCommunity.value.id }, query: trainingRouteQuery() }) }
function leaveParticipant(): void {
  if (participantDrillId.value) { void router.replace(accessToken.value ? '/projects' : '/login'); return }
  returnToOperations()
}

function returnToProjects(): void {
  selectedCommunity.value = null
  void router.push('/projects')
}
function openScenes(): void { if (selectedCommunity.value) void router.push({ name: 'scenes', params: { communityId: selectedCommunity.value.id } }) }
function returnToMap(): void { if (selectedCommunity.value) void router.push({ name: 'map', params: { communityId: selectedCommunity.value.id } }) }

async function syncRouteCommunity(): Promise<void> {
  const generation = ++communityGeneration
  const communityId = typeof route.params.communityId === 'string' ? route.params.communityId : ''
  if (!communityId || !accessToken.value) { communityLoading.value = false; if (!communityId) selectedCommunity.value = null; return }
  if (selectedCommunity.value?.id === communityId) return
  routeError.value = ''
  selectedCommunity.value = null; communityLoading.value = true
  try { const community = await api.get<Community>(`/communities/${encodeURIComponent(communityId)}`, { signal: entryTimeout() }); if (generation === communityGeneration) selectedCommunity.value = community }
  catch (cause) {
    if (generation !== communityGeneration) return
    routeError.value = isTimeout(cause) ? '读取社区项目超时，请重试。' : cause instanceof Error ? cause.message : '社区项目加载失败。'
    selectedCommunity.value = null
  } finally { if (generation === communityGeneration) communityLoading.value = false }
}
function routeBack(): void { if (activeView.value === 'scenes') returnToMap(); else if (activeView.value === 'participant') leaveParticipant(); else returnToProjects() }

function retryEntry(): void {
  routeError.value = ''
  if (accessToken.value) void syncRouteCommunity()
  else void restoreSession()
}

watch(() => [route.fullPath, accessToken.value, sessionReady.value] as const, async () => {
  if (!sessionReady.value || routeError.value) return
  const isPublic = Boolean(route.meta.public)
  if (!isPublic && !accessToken.value) {
    await router.replace({ name: 'login', query: route.path === '/projects' ? {} : { redirect: route.fullPath } })
    return
  }
  await syncRouteCommunity()
}, { immediate: true })

onMounted(() => {
  if (route.name === 'tour') return
  void checkHealth()
  const invite = location.hash.match(/^#\/participant\/([^?]+)\?code=([^&]+)/)
  if (invite) void router.replace({ name: 'participant-invite', params: { drillId: decodeURIComponent(invite[1]) }, query: { code: decodeURIComponent(invite[2]) } })
  else void restoreSession()
})
</script>

<template>
  <a class="skip-link" href="#main-content">跳到主要内容</a>
  <RouterView v-if="route.name === 'tour'" />
  <main id="main-content" v-else-if="activeView !== 'login' && !participantDrillId && (!sessionReady || communityLoading || routeError)" class="route-state">
    <h1>{{ routeError ? '页面暂时无法打开' : '正在打开工作空间' }}</h1>
    <EntryProgress v-if="!routeError" :phase="communityLoading ? 'community' : entryPhase" />
    <p v-if="routeError" role="alert">{{ routeError }}</p>
    <div v-if="routeError"><button class="primary-button" @click="retryEntry">重新加载</button><button class="secondary-button" @click="routeError = ''; accessToken ? returnToProjects() : router.replace('/login')">{{ accessToken ? '返回项目' : '重新登录' }}</button></div>
  </main>
  <RouterView v-else-if="activeView !== 'login' && (participantDrillId || accessToken && (activeView === 'projects' || selectedCommunity))" v-slot="{ Component }">
    <component :is="Component" :key="activeView === 'participant' ? route.fullPath : String(route.name) + String(route.params.communityId ?? route.params.drillId ?? '')" :api-base-url="apiBaseUrl" :access-token="accessToken" :community="selectedCommunity" :username="activeUsername" :role="activeRole" v-bind="activeView === 'participant' ? {drillId:participantTargetId || undefined,sceneId:participantSceneId,inviteCode:participantInviteCode || undefined} : {}" @logout="logout" @open-map="openMap" @open-operations="openOperations" @open-drill="openDrill" @open-scenes="openScenes" @participant="openParticipant" @back="routeBack" />
  </RouterView>

  <AtlasLogin v-else v-model:username="username" v-model:password="password" :busy="isSubmitting || !sessionReady" :phase="entryPhase" :error="loginError" :status="statusLabel" :detail="healthDetail" :healthy="healthState === 'healthy'" :checking="healthState === 'checking'" :unavailable="healthState === 'unreachable'" @login="submitLogin" @join="joinByCode" @check="checkHealth" />
</template>

<style scoped>
.route-state { min-height:100dvh; display:flex; flex-direction:column; justify-content:center; align-items:center; gap:1rem; padding:2rem; background:var(--surface-page,#f3f1e9); color:var(--text-primary,#173f3e); text-align:center }
.route-state h1 { font-size:1.6rem; margin:0 }
.route-state .entry-progress { max-width:360px; color:var(--action-primary); margin-top:8px }
.route-state>div { display:flex; flex-wrap:wrap; gap:1rem }
</style>
