<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from './AppIcon.vue'
import CaseSwitch from './CaseSwitch.vue'
import ScenePlate from './ScenePlate.vue'
import { useProjectMotion, useReveal } from '../composables/workspaceMotion'
import CommunityLibrary from './CommunityLibrary.vue'
import CommunityPlan from './CommunityPlan.vue'
import CommunityReadiness from './CommunityReadiness.vue'
import TrainingHomeActions from './TrainingHomeActions.vue'
import ReplayDial from './ReplayDial.vue'
import { displayTime, elapsedClock } from '../domain/displayTime'
import { scenarioArt } from '../domain/scenarioArt'
import AccountCenter from './AccountCenter.vue'
import AccountControl from './AccountControl.vue'
import KnowledgeCenter from './KnowledgeCenter.vue'
import { accountProfile } from '../api/account'
import { createApiClient, type ReportFormat } from '../api/client'
import ReportExport from './ReportExport.vue'
import type { Community, Scene } from '../domain/models'
import type { DrillIndex, Simulation } from '../domain/drill'
import '../atlas-home.css'
const DigitalTwinArena = defineAsyncComponent(() => import('./DigitalTwinArena.vue'))
const homeArena=ref<InstanceType<typeof DigitalTwinArena>>()
const props = defineProps<{ apiBaseUrl:string; accessToken:string; username:string; role:string }>()
const emit = defineEmits<{ logout:[]; openMap:[community:Community]; openOperations:[community:Community] }>()
const api=createApiClient(props.apiBaseUrl,()=>props.accessToken), route=useRoute(), router=useRouter()
type HistoryRow=DrillIndex & {sceneId:string;sceneName:string}
const allCommunities=ref<Community[]>([]), allScenes=ref<Scene[]>([]), history=ref<HistoryRow[]>([])
const showTestData=ref(false)
import { trainingExample } from '../domain/demoRecords'
const communities=computed(()=>{
  const regular=allCommunities.value.filter(c=>!trainingExample(c.name))
  return showTestData.value||!regular.length?allCommunities.value:regular
})
function defaultCommunity(){
  const preferred=accountProfile.value?.default_community_id
  return communities.value.find(c=>c.id===preferred)?.id??communities.value[0]?.id??''
}
const scenes=computed(()=>showTestData.value?allScenes.value:allScenes.value.filter(item=>!trainingExample(item.name)))
watch(showTestData,()=>{
  if(!community.value){
    communityId.value=defaultCommunity()
    void loadScenes()
    return
  }
  sceneId.value=scenes.value.find(s=>s.id===sceneId.value)?.id||scenes.value.find(s=>s.status==='published')?.id||scenes.value[0]?.id||''
  void loadHistory()
})
const communityId=ref(''), sceneId=ref(''), busy=ref(false), loading=ref(true), error=ref(''), guidance=ref(true)
const section=computed(()=>String(route.query.section || 'home'))
const shell=ref<HTMLElement>()
useProjectMotion(section,shell)
const historySearch=ref(''), historyStatus=ref('all')
const historyScene=ref(''), historyFrom=ref(''), historyTo=ref(''), historySort=ref('newest'), historyPage=ref(1), historyError=ref('')
const dateError=computed(()=>Boolean(historyFrom.value && historyTo.value && historyFrom.value>historyTo.value))
interface HistoryPage {items:HistoryRow[]; total:number; matched:number; page:number; page_size:number; latest_unfinished:HistoryRow|null; latest_review?:HistoryRow|null}
const latestReview = ref<HistoryRow | null>(null)
const historyTotal=ref(0), historyMatched=ref(0), historyLoading=ref(false), unfinished=ref<HistoryRow|null>(null)
const pageCount=computed(()=>Math.max(1,Math.ceil(historyMatched.value/20)))
// Keep each recorded name intact. Split only a matching scene prefix so
// consecutive rounds have a distinct subtitle instead of repeating a title.
const visibleHistory=computed(()=>{
  const art=new Map(allScenes.value.map(s=>[s.id,scenarioArt(s.capabilities?.code)]))
  return history.value.map(run=>{
    const [day,clock]=displayTime(run.created_at).split(/\s+/)
    const prefix=run.sceneName+' · '
    const split=Boolean(run.sceneName)&&run.name.startsWith(prefix)
    return {
      ...run, picture:art.get(run.sceneId), day,clock,
      title:split?run.sceneName:run.name,
      detail:split?run.name.slice(prefix.length):run.name.includes(run.sceneName)?'':run.sceneName,
    }
  })
})
const focusRun=ref('')
const dialRun=computed(()=>history.value.find(row=>row.id===focusRun.value)??history.value[0])
function selectTime(run:HistoryRow){
  focusRun.value=run.id
  const dial=shell.value?.querySelector<HTMLElement>('.review-dial')
  if(dial&&dial.getBoundingClientRect().top<0)dial.scrollIntoView({block:'center'})
  dial?.querySelector('canvas')?.focus({preventScroll:true})
}
const filtered=computed(()=>Boolean(historySearch.value||historyStatus.value!=='all'||historyScene.value||historyFrom.value||historyTo.value||historySort.value!=='newest'))
let historyRequest=0, historyController:AbortController|undefined, historyTimer:ReturnType<typeof setTimeout>|undefined
async function loadHistory(){
 const id=++historyRequest; historyController?.abort()
 if(!communityId.value || (section.value==='history'&&dateError.value)){history.value=[];historyMatched.value=0;historyLoading.value=false;return}
 historyController=new AbortController();historyLoading.value=true;historyError.value='';history.value=[]
 const isHistory=section.value==='history'
 const query=new URLSearchParams({page:String(isHistory?historyPage.value:1),page_size:isHistory?'20':'3'})
 query.set('include_test',String(showTestData.value))
 if(isHistory){
  query.set('search',historySearch.value);query.set('status',historyStatus.value);query.set('sort',historySort.value)
  if(historyScene.value)query.set('scene_id',historyScene.value)
  if(historyFrom.value)query.set('start',new Date(historyFrom.value+'T00:00:00').toISOString())
  if(historyTo.value)query.set('end',new Date(historyTo.value+'T23:59:59.999').toISOString())
 }
 try{
  const result=await api.get<HistoryPage>('/communities/'+communityId.value+'/drill-history?'+query,{signal:historyController.signal})
  if(id!==historyRequest)return
  history.value=result.items;historyTotal.value=result.total;historyMatched.value=result.matched;unfinished.value=result.latest_unfinished;latestReview.value=result.latest_review??null
  if(isHistory)historyPage.value=result.page
 }catch(cause){if(id===historyRequest && !(cause instanceof DOMException&&cause.name==='AbortError'))historyError.value=cause instanceof Error?cause.message:'演练记录读取失败，请重试。'}
 finally{if(id===historyRequest)historyLoading.value=false}
}
function scheduleHistory(){
 if(!['home','history','training'].includes(section.value))return
 historyController?.abort();historyRequest++;historyLoading.value=true;history.value=[]
 if(historyTimer)clearTimeout(historyTimer)
 historyTimer=setTimeout(()=>void loadHistory(),250)
}
watch([historySearch,historyStatus,historyScene,historyFrom,historyTo,historySort],()=>{historyPage.value=1;scheduleHistory()})
watch(historyPage,()=>scheduleHistory())
function clearHistoryFilters(){historySearch.value='';historyStatus.value='all';historyScene.value='';historyFrom.value='';historyTo.value='';historySort.value='newest'}
const exporting = ref(false), exportError = ref('')
let exportController: AbortController | undefined
watch([communityId, section, historyPage], () => { exportError.value = '' })
onBeforeUnmount(() => exportController?.abort())
async function exportHistory(format: ReportFormat) {
  if (!history.value.length || exporting.value || historyLoading.value || dateError.value) return
  const ids = history.value.map(run => run.id)
  const page = historyPage.value
  exportController = new AbortController()
  exporting.value = true
  exportError.value = ''
  try {
    const report = await api.reportBlob(`/communities/${communityId.value}/drill-history/report.${format}`, format,
      { drill_ids: ids }, exportController.signal)
    const link = document.createElement('a')
    const url = URL.createObjectURL(report)
    link.href = url
    link.download = `演练分析报表-第${page}页-${new Date().toLocaleDateString('sv-SE')}.${format}`
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 30000)
  } catch (cause) {
    if (!exportController.signal.aborted) exportError.value = cause instanceof Error ? cause.message : '报表生成失败，请重试。'
  } finally {
    exporting.value = false
  }
}
const accountName=computed(()=>accountProfile.value?.display_name||props.username)
const community=computed(()=>communities.value.find(c=>c.id===communityId.value))
const scene=computed(()=>scenes.value.find(s=>s.id===sceneId.value))
const scenePreview=ref<Simulation|null>(null)
const previewLoading=ref(false)
const previewMode=ref<'cover'|'spatial'|'plan'>('cover'), previewError=ref('')
useReveal(()=>sceneId.value,['.atlas-case__select','.atlas-case__details dl>div'])
useReveal(()=>previewMode.value,['.atlas-case__visual > .scene-plate,.atlas-case__visual > .community-plan,.atlas-case__visual > .twin-stage'])
const caseReady=computed(()=>!loading.value&&!previewLoading.value&&!previewError.value&&Boolean(scenePreview.value)&&scene.value?.status==='published')
const caseStateLabel=computed(()=>loading.value||previewLoading.value?'正在核对场景':previewError.value?'需要检查配置':caseReady.value?'可以创建演练':'等待准备')
const caseStateDetail=computed(()=>loading.value||previewLoading.value?'正在读取配置与通行模型':previewError.value?'预览未通过，请先处理左侧提示':caseReady.value?'':'完成场景配置并发布后开始演练')
const parameters=computed(()=>scene.value?.versions[scene.value.versions.length-1]?.parameters)
const isKitchenCase=computed(()=>scene.value?.capabilities?.code==='kitchen_fire'||parameters.value?.fire_source_type==='kitchen')
const isPatrolCase=computed(()=>scene.value?.capabilities?.code==='outdoor_patrol')
const caseCover = computed(() => scenarioArt(isPatrolCase.value?'outdoor_patrol'
  :isKitchenCase.value?'kitchen_fire':'night_charging_shed_fire')!)
watch(homeArena, arena => {
  if (isKitchenCase.value) arena?.focusKitchen()
}, { flush: 'post' })
const isFreePlacement=computed(()=>parameters.value?.fire_source_type==='custom')
function openPlacement(){
  if(!isFreePlacement.value||!community.value||!scene.value)return
  void router.push({name:'scenes',params:{communityId:community.value.id},query:{case:'outdoor_patrol',scene:scene.value.id,view:'3d'}})
}
async function chooseCase(code:'kitchen_fire'|'night_charging_shed_fire'|'outdoor_patrol') {
 const matches=scenes.value.filter(item=>item.capabilities?.code===code)
 const existing=matches.find(item=>item.status==='published')??matches[0]
 if(existing&&code!=='outdoor_patrol'){sceneId.value=existing.id;return}
 busy.value=true;error.value=''
 try{
   const target=community.value??await api.post<Community>('/communities/demo')
   await router.push({name:'scenes',params:{communityId:target.id},query:{case:code}})
 }catch(cause){error.value=cause instanceof Error?cause.message:'案例准备入口暂时不可用，请重试。'}finally{busy.value=false}
}
let generation=0
function navigate(value:string){void router.push({name:'projects',query:value==='home'?{}:{section:value}})}
async function load(){
 loading.value=true;error.value=''
 try{
   allCommunities.value=await api.get<Community[]>('/communities')
   if(!community.value)communityId.value=defaultCommunity()
   if(communityId.value)await loadScenes()
   else{allScenes.value=[];history.value=[];sceneId.value=''}
 }
 catch(e){error.value=e instanceof Error?e.message:'读取失败，请重试。'}finally{loading.value=false}
}
async function loadScenes(){
 if(historyTimer)clearTimeout(historyTimer)
 historyController?.abort();historyRequest++;unfinished.value=null;latestReview.value=null;historyTotal.value=0;historyMatched.value=0
 const previousScene=sceneId.value, id=++generation;allScenes.value=[];history.value=[];sceneId.value='';error.value='';historyError.value='';historyPage.value=1
 try{
 const result=await api.get<Scene[]>('/communities/'+communityId.value+'/scenes');if(id!==generation)return
 allScenes.value=result;sceneId.value=scenes.value.find(s=>s.id===previousScene)?.id||scenes.value.find(s=>s.status==='published')?.id||scenes.value[0]?.id||''
 if(!result.some(s=>s.id===historyScene.value))historyScene.value=''
 await loadHistory()
 }catch(e){if(id===generation)error.value=e instanceof Error?e.message:'读取场景失败。'}
}
async function prepare(){
 if(community.value){await router.push({name:'scenes',params:{communityId:community.value.id},query:isFreePlacement.value?{case:'outdoor_patrol'}:{scene:sceneId.value||undefined}});return}
 busy.value=true;error.value=''
 try{const c=await api.post<Community>('/communities/demo');await router.push({name:'scenes',params:{communityId:c.id}})}
 catch(e){error.value=e instanceof Error?e.message:'创建失败。'}finally{busy.value=false}
}
async function enter(){
 if(previewError.value){await prepare();return}
 if(scene.value?.status==='published'&&community.value){await router.push({name:'operations',params:{communityId:community.value.id},query:{scene:scene.value.id,new:'1'}});return}
 if(community.value&&scene.value){await prepare();return}
 busy.value=true;error.value=''
 try{const result=await api.post<{community:Community}>('/communities/demo-ready');emit('openOperations',result.community)}
 catch(e){error.value=e instanceof Error?e.message:'准备演练失败。'}finally{busy.value=false}
}
function replay(d:HistoryRow,second?:number){if(community.value)void router.push({name:'operations',params:{communityId:community.value.id},query:{scene:d.sceneId,drill:d.id,mode:'replay',history_at:second===undefined?undefined:String(second)}})}
function continueRun(d:HistoryRow){if(community.value)void router.push({name:'operations',params:{communityId:community.value.id},query:{scene:d.sceneId,drill:d.id}})}

function resultLabel(d:DrillIndex){return d.score?.recommendations[0]||({running:'演练进行中',paused:'演练已暂停',ready:'等待启动'}[d.status]??'等待复盘')}
watch([sceneId, section], async ([id, current], _, onCleanup) => {
  previewLoading.value = false
  scenePreview.value = null
  previewMode.value = 'cover'
  previewError.value = ''
  if (!id || !['home', 'training'].includes(current)) return
  previewLoading.value = true
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  try {
    const result = await api.get<{ simulation: Simulation }>('/scenes/' + id + '/preview?minute=0', { signal: controller.signal })
    if (!controller.signal.aborted) scenePreview.value = result.simulation
  } catch (cause) {
    if (!controller.signal.aborted) previewError.value = cause instanceof Error ? cause.message : '场景预览读取失败，请在场景准备中检查配置。'
  } finally {
    if (!controller.signal.aborted) previewLoading.value = false
  }
})
watch(section, (current, previous) => {
  window.scrollTo({top:0,behavior:'instant'})
  if (previous === 'account' && accountProfile.value?.default_community_id) communityId.value = accountProfile.value.default_community_id
  if (current === 'home' || current === 'history') void load()
})
onBeforeUnmount(()=>{generation++;historyRequest++;historyController?.abort();if(historyTimer)clearTimeout(historyTimer)})
onMounted(load)
</script>
<template>
<main id="main-content" ref="shell" class="atlas-home" :data-section="section" :data-case="isPatrolCase?'patrol':isKitchenCase?'kitchen':'charging'">
 <aside class="atlas-sidebar">
  <i class="atlas-glider" aria-hidden="true"/>
  <button class="atlas-sidebar__brand" title="智演安巷——面向老旧小区消防治理的数字孪生与智能决策平台" @click="navigate('home')"><img class="atlas-sidebar__mark" src="/assets/atlas-emblem.svg" width="56" height="60" alt=""/><strong>智演安巷</strong></button>
  <nav aria-label="工作空间导航">
    <button :aria-current="section==='home'?'page':undefined" @click="navigate('home')"><AppIcon name="dashboard" :size="22"/>演练首页</button>
    <button @click="$router.push('/tour')"><AppIcon name="cube" :size="22"/>三维漫游</button>
    <button @click="prepare"><AppIcon name="designMap" :size="22"/>场景准备</button>
    <button :aria-current="section==='history'?'page':undefined" @click="navigate('history')"><AppIcon name="history" :size="22"/>复盘记录</button>
    <button :aria-current="section==='knowledge'?'page':undefined" @click="navigate('knowledge')"><AppIcon name="book"/>知识与预案</button>
    <button :aria-current="section==='communities'?'page':undefined" @click="navigate('communities')"><AppIcon name="neighborhood" :size="22"/>社区管理</button>
    <button :aria-current="section==='guide'?'page':undefined" @click="navigate('guide')"><AppIcon name="help"/>使用说明</button>
  </nav>
  <div class="atlas-sidebar__alley" aria-hidden="true"></div>
  <div class="atlas-sidebar__foot">
    <button :aria-current="section==='account'?'page':undefined" @click="navigate('account')"><AppIcon name="profile" :size="22"/>个人中心</button>
  </div>
 </aside>
 <div class="atlas-home__body">
  <header class="atlas-home__bar">
    <div>
      <strong>{{community?.name.split(' · ')[0]||'安巷社区'}}</strong>
      <span class="atlas-context">老旧小区消防治理数字孪生与智能决策</span>
    </div>
    <AccountControl :name="accountName" :loading="loading" :error="Boolean(error)" @retry="load"/>
  </header>
  <section v-if="section==='home'||section==='history'||section==='training'" class="atlas-home__content">
   <header class="atlas-home__title"><h1>{{section==='history'?'复盘记录':'演练工作台'}}</h1><label v-if="communities.length>1" class="atlas-community-switch"><span>社区</span><select v-model="communityId" @change="loadScenes"><option v-for="c in communities" :key="c.id" :value="c.id">{{c.name}}</option></select></label>
   <details class="home-display-options"><summary><AppIcon name="settings" :size="17"/>显示选项</summary><label class="home-test-data"><input v-model="showTestData" type="checkbox"/>显示验收社区、场景与记录</label></details>
   <button v-if="section==='history'" type="button" class="history-refresh" :disabled="loading || historyLoading" @click="load">
     <AppIcon name="refresh" :size="17"/>刷新记录
   </button></header>
   <p v-if="error" class="atlas-home__error" role="alert">{{error}}<button @click="load">重新加载</button></p>
   <TrainingHomeActions v-if="section!=='history'" :api-base-url="apiBaseUrl" :access-token="accessToken" :unfinished="unfinished" :review="latestReview" :loading="loading||historyLoading" :busy="busy" @resume="unfinished&&continueRun(unfinished)" @prepare="prepare" @review="latestReview&&replay(latestReview)" />
   <nav v-if="section!=='history'" class="home-case-switch" aria-label="选择火灾案例">
     <CaseSwitch kind="charging" :disabled="loading||busy" :selected="Boolean(scene)&&!isKitchenCase&&!isPatrolCase" @click="chooseCase('night_charging_shed_fire')">充电棚火灾</CaseSwitch>
     <CaseSwitch kind="kitchen" :disabled="loading||busy" :selected="Boolean(scene)&&isKitchenCase" @click="chooseCase('kitchen_fire')">住宅厨房火灾</CaseSwitch>
     <CaseSwitch kind="patrol" :disabled="loading||busy" :selected="isPatrolCase" @click="chooseCase('outdoor_patrol')">自定义巡检</CaseSwitch>
   </nav>
   <div v-if="section!=='history'" class="atlas-case">
    <figure class="atlas-case__visual" :class="{ 'atlas-case__visual--kitchen': isKitchenCase && previewMode !== 'cover' }">
      <div v-if="loading && !scene" class="home-case-loading" role="status">正在读取案例…</div>
      <CommunityPlan v-else-if="previewMode==='plan' && scenePreview" :simulation="scenePreview"/>
      <DigitalTwinArena v-else-if="previewMode==='spatial' && scenePreview" ref="homeArena" :key="sceneId"
        :simulation="scenePreview" :robot="null" status="paused" :elapsed-seconds="0" compact :interactive="false" :camera-enabled="false"/>
      <ScenePlate v-else priority :src="caseCover.src" :alt="caseCover.alt"
        :align="caseCover.x" :position="caseCover.y"/>
      <span class="atlas-case__location">
        <AppIcon name="target" :size="16"/>
        {{ community?.name.split(' · ')[0] || '安巷社区' }} · {{ previewMode==='cover' ? '场景效果图' : previewMode==='spatial' ? '实际配置 · 拖动旋转、滚轮缩放' : '实际配置 · 平面路网' }}
      </span>
      <div v-if="previewError" class="atlas-case__preview-error" role="status">{{previewError}}<button @click="prepare">检查场景配置</button></div>
      <div class="atlas-case__views" role="group" aria-label="场景视图">
        <button :aria-pressed="previewMode==='cover'" @click="previewMode='cover'">效果图</button>
        <button :aria-pressed="previewMode==='spatial'" :disabled="!scenePreview" @click="previewMode='spatial'">三维预览</button>
        <button :aria-pressed="previewMode==='plan'" :disabled="!scenePreview" @click="previewMode='plan'">平面图</button>
      </div>
    </figure>
    <article class="atlas-case__details" :data-scene="sceneId">
      <div class="atlas-case__select" :class="{'has-scenes':scenes.length}">
        <h2 :key="sceneId">{{scene?.name||'夜间充电棚火灾'}}</h2>
        <template v-if="scenes.length">
          <AppIcon name="chevron" :size="19"/>
          <select v-model="sceneId" aria-label="更换场景" title="更换场景"><option v-for="s in scenes" :key="s.id" :value="s.id">{{s.name}}</option></select>
        </template>
        <button v-else @click="prepare">准备场景<AppIcon name="arrowRight" :size="16"/></button>
      </div>
     <dl>
       <div><AppIcon name="users"/><dt>涉及人数</dt><dd>{{scenePreview?.summary.total??parameters?.resident_count??'—'}} <small>人</small></dd><span v-if="scenePreview?.summary.vulnerable">含 {{scenePreview.summary.vulnerable}} 名重点人员</span></div>
       <div><AppIcon name="exitDoor"/><dt>疏散出口</dt><dd>{{scenePreview?.road_network?.nodes.filter(n=>n.is_exit).length??'—'}} <small>个</small></dd></div>
       <div><AppIcon name="truck"/><dt>应急车辆</dt><dd>{{scenePreview?.vehicles?.length??'—'}} <small>辆</small></dd><span v-if="scenePreview?.patrol?.vehicles?.length">巡检广播机器人 {{ scenePreview.patrol.vehicles.length }} 台</span></div>
     </dl>
     <div class="atlas-case__ready" :class="{'is-ready':caseReady}" role="status"><AppIcon :name="caseReady?'check':'clock'" :size="25"/><strong>{{caseStateLabel}}</strong><span v-if="caseStateDetail">{{caseStateDetail}}</span></div>
     <div class="case-actions">
       <button v-if="isFreePlacement" class="case-place" :disabled="busy||loading" @click="openPlacement">
         <AppIcon name="patrolMap"/>自由布置
       </button>
       <button class="atlas-case__enter" :disabled="busy||loading||previewLoading" @click="enter"><AppIcon name="play"/>{{busy?'正在准备…':previewError?'检查场景配置':scene&&scene.status!=='published'?'继续场景准备':'进入演练'}}</button>
     </div>
    </article>
   </div>
   <details v-if="section!=='history'&&community" class="home-readiness-details"><summary><AppIcon name="inspect"/>社区准备检查</summary><CommunityReadiness :community-id="community.id" :api-base-url="apiBaseUrl" :access-token="accessToken"/></details>
   <section class="atlas-history">
    <header v-if="section!=='history'"><h2>最近演练</h2><button @click="navigate('history')">查看全部记录<AppIcon name="arrowRight" :size="18"/></button></header>
    <div v-if="section==='history'" class="history-tools">
     <div class="atlas-history__filters">
      <label>搜索演练<input v-model="historySearch" type="search" placeholder="演练或场景名称" /></label>
      <label>演练状态<select v-model="historyStatus" aria-label="演练状态"><option value="all">全部状态</option><option value="ready">待开始</option><option value="running">进行中</option><option value="paused">已暂停</option><option value="ended">已结束</option></select></label>
      <label>所属场景<select v-model="historyScene" aria-label="所属场景"><option value="">全部场景</option><option v-for="s in scenes" :key="s.id" :value="s.id">{{s.name}}</option></select></label>
      <label>开始日期<input v-model="historyFrom" type="date"/></label>
      <label>截止日期<input v-model="historyTo" type="date" :min="historyFrom||undefined"/></label>
      <label>排序<select v-model="historySort" aria-label="排序"><option value="newest">最近创建优先</option><option value="oldest">最早创建优先</option><option value="score">得分从高到低</option></select></label>
      <div class="history-filter-actions"><span role="status">{{ historyMatched }} / {{ historyTotal }} 条</span><button v-if="filtered" @click="clearHistoryFilters">清除筛选</button>
      <ReportExport label="导出本页报表" :disabled="!history.length||historyLoading||loading||dateError||Boolean(historyError)"
        :exporting="exporting" @export="exportHistory"/>
      </div>
     </div>
     <ReplayDial :run="dialRun" @replay="second=>dialRun&&replay(dialRun,second)"/>
    </div>
    <p v-if="exportError" class="atlas-home__error" role="alert">{{ exportError }}</p>
    <p v-if="historyError" class="atlas-home__error" role="alert">{{historyError}}<button @click="load">重新读取</button></p><p v-if="dateError" role="alert">截止日期不能早于开始日期。</p>
    <div class="atlas-history__scroll" :aria-busy="historyLoading" role="region" aria-label="演练记录列表" tabindex="0">
      <table>
        <thead><tr><th>序号</th><th>演练场景</th><th>演练时间</th><th>开场人数</th><th>得分</th><th>关键结论</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="(d,i) in visibleHistory" :key="d.id" class="history-row" :data-status="d.status" :data-cued="section==='history'&&dialRun?.id===d.id">
            <td>{{String((section==='history'?(historyPage-1)*20:0)+i+1).padStart(2,'0')}}</td>
            <td>
              <div class="history-identity" :title="d.name">
                <img v-if="d.picture" :src="d.picture.thumb" :style="{objectPosition:d.picture.x*100+'% 50%'}" loading="lazy" alt=""/>
                <div>
                  <strong>{{d.title}}</strong>
                  <small><span v-if="d.detail">{{d.detail}}</span><time v-if="d.status!=='ready'" :datetime="'PT'+Math.floor(d.elapsed_seconds)+'S'"><AppIcon name="clock" :size="14"/>{{elapsedClock(d.elapsed_seconds)}}</time></small>
                </div>
              </div>
            </td>
            <td>
              <button v-if="section==='history'" class="history-pick" :aria-pressed="dialRun?.id===d.id"
                :title="'在上方表盘中定位 '+d.name" @click="selectTime(d)">
                <time class="history-stamp" :datetime="d.created_at">{{d.day}} <span>{{d.clock}}</span></time>
                <AppIcon name="target" :size="16"/>
              </button>
              <time v-else class="history-stamp" :datetime="d.created_at">{{d.day}} <span>{{d.clock}}</span></time>
            </td>
            <td>{{d.resident_count??'—'}} 人</td>
            <td class="atlas-history__score"><template v-if="d.score">{{d.score.total_score}}<small> 分</small></template><span v-else aria-label="尚未评分">—</span></td>
            <td><span :class="{'history-state':d.status!=='ended'}">{{resultLabel(d)}}</span></td>
            <td><div class="atlas-history__actions">
              <button v-if="d.status!=='ended'" class="atlas-history__action resume" type="button" @click="continueRun(d)">
                <AppIcon name="play" :size="16"/><span>{{d.status==='ready'?'开始演练':'继续演练'}}</span>
              </button>
              <button class="atlas-history__action review" type="button" @click="replay(d)">
                <AppIcon name="history" :size="17"/><span>查看复盘</span>
              </button>
            </div></td>
          </tr>
          <tr v-if="!visibleHistory.length"><td colspan="7" class="history-empty">{{loading||historyLoading?'正在读取演练记录…':historyTotal?'没有匹配的记录，请调整搜索词或状态。':'尚无演练记录。完成首次演练后，将在这里保留过程与证据。'}}</td></tr>
        </tbody>
      </table>
    </div>
    <nav v-if="section==='history'&&historyMatched" class="history-pagination" aria-label="演练记录分页"><span>每页 20 条 · 第 {{historyPage}} / {{pageCount}} 页</span><button type="button" :disabled="historyLoading||historyPage<=1" @click="historyPage--">上一页</button><button type="button" :disabled="historyLoading||historyPage>=pageCount" @click="historyPage++">下一页</button></nav>
   </section>
   <div v-if="guidance&&section!=='history'" class="atlas-home__guide"><AppIcon name="help"/><p>首次演练可先核对地图、人员和设备。</p><button @click="prepare">前往场景准备<AppIcon name="arrowRight" :size="16"/></button><button aria-label="关闭首次使用提示" @click="guidance=false"><AppIcon name="close" :size="16"/></button></div>
  </section>
  <KnowledgeCenter v-else-if="section==='knowledge'" :api-base-url="apiBaseUrl" :access-token="accessToken"/>
  <AccountCenter v-else-if="section==='account'" :api-base-url="apiBaseUrl" :access-token="accessToken" @logout="emit('logout')"/>
  <CommunityLibrary v-else :key="section" class="atlas-library" v-bind="props" @logout="emit('logout')" @open-map="c=>emit('openMap',c)" @open-operations="c=>emit('openOperations',c)"/>
 </div>
 <canvas class="atlas-trail" aria-hidden="true" width="0" height="0"/>
</main>
</template>

<style scoped>
.home-test-data { display:flex; align-items:center; gap:10px; min-height:44px; margin-bottom:16px; font-size:14px; color:var(--text-secondary); }
.atlas-home__title{flex-wrap:wrap;gap:12px 20px;padding-bottom:14px;margin-bottom:4px}
.atlas-home__title .atlas-community-switch{margin-left:0;min-width:0;color:var(--atlas-muted);font-size:14px}
.atlas-community-switch select{width:auto;max-width:min(34vw,340px);text-overflow:ellipsis;padding:3px 8px;color:var(--atlas-ink)}
.atlas-home__title .home-display-options{margin-left:auto}
.history-refresh{display:flex;gap:7px;align-items:center;min-height:44px;background:none;border:none;color:var(--text-secondary);font-size:14px}
.history-refresh:focus-visible,.history-refresh:hover,.home-display-options>summary:hover{color:var(--action-primary)}
.atlas-history .atlas-history__filters{padding:16px 0 0;margin-bottom:16px}
.atlas-history td strong { text-wrap:pretty; }
@media(max-width:520px) {
 .atlas-home__title .history-refresh{margin-left:auto}
}
.home-display-options>summary{gap:7px}
.home-display-options{margin-bottom:0;color:var(--text-secondary);font-size:14px}.home-display-options>summary{cursor:pointer;min-height:44px;display:flex;align-items:center;justify-content:flex-end}.home-readiness-details{border-block:1px solid var(--border-default);margin-block:24px}.home-readiness-details>summary{display:flex;align-items:center;flex-wrap:wrap;gap:12px;min-height:64px;cursor:pointer;font-weight:600}.home-readiness-details>summary span{margin-left:auto;color:var(--text-secondary);font-size:14px;font-weight:400}.home-readiness-details>summary:after{content:'+';font-size:24px;font-weight:400}.home-readiness-details[open]>summary:after{content:'−'}
:deep(.atlas-case__visual){min-height:360px;max-height:none}:deep(.atlas-case__details h2){font-size:clamp(24px,2.2vw,32px);line-height:1.35}:deep(.atlas-case__details dl>div){padding-block:12px}@media(max-width:900px){:deep(.atlas-case__visual){min-height:260px;max-height:300px}.home-readiness-details>summary span{margin-left:0;width:100%}}
.home-test-data input { width:18px; height:18px; accent-color:var(--action-primary); }
.atlas-home .atlas-home__content .atlas-case__details dl>div{align-items:center;row-gap:2px;padding:9px 2px}
.atlas-home .atlas-home__content .atlas-case__details h2{margin-top:12px;overflow-wrap:anywhere}
.atlas-home .atlas-home__content .atlas-case__visual{border-radius:8px;overflow:hidden}
.atlas-home .atlas-home__content .atlas-case__ready{padding:10px 14px}
.atlas-home .atlas-home__content .atlas-case__ready strong{font-size:17px}
.home-case-switch { display:flex; flex-wrap:wrap; gap:12px; margin-bottom:20px; }
.home-case-switch button { flex:1 1 260px; display:flex; align-items:center; gap:14px; text-align:left; padding:14px 18px; min-height:64px; border:1px solid var(--border-default); border-radius:8px; background:var(--surface-panel); color:var(--text-primary); }
.home-case-switch button[aria-pressed=true] { background:var(--color-brand-100); border-color:var(--action-primary); }
.home-case-switch strong { display:block; font-size:18px; }
.home-case-loading { display:grid; place-content:center; height:100%; color:var(--color-paper); }
/* Keep the complete case and entry control above the fold on laptop displays.
   Secondary counts share their label's line at this width. */
@media(min-width:1101px) and (max-height:860px) {
 .atlas-home .atlas-home__content{padding-top:12px}
 .atlas-home .atlas-home__title{padding-bottom:9px}
 .home-case-switch{margin-bottom:15px}
 .home-case-switch button{padding-block:10px}
 .atlas-home .atlas-case__details{padding-top:0}
 .atlas-home .atlas-home__content .atlas-case__details h2{margin-top:8px}
 .atlas-home .atlas-case__details>p{margin-bottom:10px}
 .atlas-home .atlas-case__details dl{margin-bottom:12px}
 .atlas-home .atlas-home__content .atlas-case__details dl>div{grid-template-columns:24px max-content minmax(0,1fr) max-content;padding-block:9px;column-gap:9px}
 .atlas-case__details dl>div>dd{grid-area:1/4}
 .atlas-home .atlas-case__details dl>div>span{grid-area:1/3}
 .atlas-home .atlas-case__enter{margin-top:10px}
}
@media(min-width:1101px) and (max-height:740px){
 .atlas-home .atlas-home__content .atlas-case__details dl>div{padding-block:7px}
 .atlas-home .atlas-home__content .atlas-case__ready{padding-block:7px}
}
.atlas-case__visual>.scene-plate { position:absolute; inset:0; }
.case-actions { display:flex; gap:10px; align-items:stretch; margin-top:12px; }
.case-actions .case-place { display:inline-flex; align-items:center; justify-content:center; gap:7px; flex:1 0 auto; min-width:36%; padding:0 10px; border:1px solid #9db9ae; background:#f8fbf4; color:var(--action-primary); font-size:16px; font-weight:600; border-radius:7px; }
.case-actions .case-place:hover { background:var(--color-brand-100); border-color:var(--action-primary); }
.case-actions .atlas-case__enter { flex:1 1 100%; width:auto; }
@media (max-width:430px){
 .case-actions { gap:7px; }
 .case-actions .case-place { padding-inline:7px; gap:4px; }
 .case-actions .atlas-case__enter { padding-inline:6px; gap:5px; font-size:16px; }
}
.atlas-history__filters{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;align-items:end;margin-bottom:20px}.atlas-history__filters label{display:grid;gap:6px;min-width:0;font-size:var(--ui-meta-size,14px)}.atlas-history__filters input,.atlas-history__filters select{min-width:0;width:100%;min-height:44px;font-size:var(--ui-body-size,16px);padding:8px 12px;border:1px solid var(--border-default);border-radius:var(--radius-sm);background:var(--surface-panel);color:var(--text-primary)}
.history-filter-actions{grid-column:1/-1;display:flex;align-items:center;gap:12px 24px;flex-wrap:wrap}.history-filter-actions span{margin-right:auto}.history-filter-actions button,.history-pagination button{min-height:44px;border:1px solid var(--border-default);border-radius:var(--radius-sm);padding:8px 14px;font-size:var(--ui-body-size,16px)}.history-pagination{display:flex;align-items:center;justify-content:flex-end;gap:12px;flex-wrap:wrap;margin-top:18px}.history-pagination span{margin-right:auto;font-size:var(--ui-meta-size,14px)}.history-scene-name{display:block;margin-top:4px;font-size:var(--ui-meta-size,14px);color:var(--text-secondary)}.atlas-history button:disabled{opacity:.5;cursor:not-allowed}
@media(max-width:760px){.atlas-history__filters{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:540px){
 .atlas-home{grid-template-columns:minmax(0,1fr)}
 .atlas-case__views button{padding-inline:clamp(5px,2.5vw,13px);white-space:nowrap}
 .atlas-home__bar>div:first-child{min-width:0;flex-wrap:wrap}
 .atlas-home__bar{height:auto;min-height:55px;flex-wrap:wrap;padding-block:10px}
}
@media(max-width:420px){.atlas-history__filters{grid-template-columns:minmax(0,1fr)}}
</style>
