<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from './AppIcon.vue'
import { Tour, kitchenView, type View } from '../three/tour'


const host=ref<HTMLDivElement>()
const help=ref(false), helpButton=ref<HTMLButtonElement>()
const loading=ref(false), showLoading=ref(false), firstFrame=ref(true)
const error=ref(''), free=ref(false), playing=ref(false)
const router=useRouter()
const views=[['overview','小区场景'],['kitchen','厨房火灾']] as const
const initial=location.hash.slice(1)
const initialViews:Record<string,View>={
  extended:'truck','west-extended':'west',ladder:'truck',truck:'truck',west:'west',
  patrol:'patrol',kitchen:'kitchen',table:'table',stove:'stove',gate:'gate',shed:'shed',entry:'entry',
}
const view=ref<View>(Object.prototype.hasOwnProperty.call(initialViews,initial)?initialViews[initial]:'overview')
const indoor=computed(()=>kitchenView(view.value))
const selected=computed(()=>indoor.value?'kitchen':'overview')
const still=ref(initial==='renders')
type CameraChoice='kitchen'|'overview'|'truck'|'patrol'
const showcase=ref(initial==='ladder'||initial==='extended')
const following=computed(()=>free.value||still.value||showcase.value ? null
  : view.value==='truck'||view.value==='patrol'?view.value:null)
const ladder=ref<Tour['ladderStatus']>('stowed'), scanning=ref(false)
const ladderOut=computed(()=>ladder.value==='extended'||ladder.value==='extending')

const reduced=()=>document.documentElement.dataset.reduceMotion==='true'||matchMedia('(prefers-reduced-motion: reduce)').matches
let tour:Tour|undefined
let elapsed=0, loadingTimer=0, disposed=false
let entrance:Animation|undefined
let pendingView:CameraChoice|null=null
let pendingAction:'truck'|'patrol'|null=null
function syncClock(value:number){
  elapsed=value
  if(!tour)return
  ladder.value=tour.ladderStatus
  scanning.value=tour.scanning
}
function play(value:boolean) {
  if(tour)tour.playing=playing.value=value
}
const frame=()=>new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()))
async function load(next:View,at=0,run=!reduced(),demo=false){
  if(loading.value||disposed)return
  help.value=false
  loading.value=true
  error.value=''
  play(false)
  const change=kitchenView(next)!==indoor.value
  loadingTimer=window.setTimeout(()=>{showLoading.value=true},360)
  try{
    if(!tour)await frame()
    if(!host.value||disposed)return
    if(!tour){
      tour=new Tour(host.value,syncClock,()=>{},v=>{free.value=v})
      await tour.init(()=>{})
    }
    if(disposed)return
    await tour.select(next,false,demo)
    if(disposed)return
    showcase.value=demo
    view.value=next
    still.value=false
    tour.seek(at)
    play(run)
    await frame()
    if(!disposed&&host.value&&!reduced()&&(firstFrame.value||change)){
      entrance?.cancel()
      entrance=host.value.animate([{opacity:.58},{opacity:1}],{duration:320,easing:'ease-out'})
    }
  }catch(cause){
    if(!disposed){
      error.value=cause instanceof Error?cause.message:'请确认浏览器已启用硬件加速'
      tour?.dispose()
      tour=undefined
    }
  }finally{
    window.clearTimeout(loadingTimer)
    loading.value=false
    showLoading.value=false
    firstFrame.value=false
    const queued=pendingView
    pendingView=null
    if(!disposed&&queued&&queued!==view.value)changeScene(queued)
    else if(pendingAction){
      const action=pendingAction
      pendingAction=null
      if(!disposed&&!error.value&&action===following.value)vehicleAction()
    }
  }
}
function changeScene(next:CameraChoice){
  help.value=false
  pendingAction=null
  if(loading.value){pendingView=next;return}
  if(!error.value&&!still.value&&!showcase.value&&view.value===next&&!free.value)return
  const sameCourt=!kitchenView(next)&&!indoor.value&&!!tour
  void router.replace({hash:next==='overview'?'':'#'+next})
  void load(next,sameCourt?elapsed:0,sameCourt?playing.value:!reduced())
}
function vehicleAction(){
  if(!tour||loading.value||still.value||error.value)return
  help.value=false
  if(following.value==='truck')tour.toggleLadder(reduced())
  if(following.value==='patrol')tour.emitRadar(reduced())
}
function reset(){
  if(loading.value)return
  void router.replace({hash:indoor.value?'#kitchen':''})
  void load(selected.value,elapsed,playing.value)
}
function toggleCamera(){
  if(!tour||loading.value||still.value)return
  help.value=false
  if(free.value)reset()
  else tour.freeCamera(true)
}
function closeHelp(){
  help.value=false
  helpButton.value?.focus({preventScroll:true})
}
function keyboard(event:KeyboardEvent){
  if(event.ctrlKey||event.altKey||event.metaKey||event.isComposing||event.repeat)return
  if(event.key==='Escape'){
    event.preventDefault()
    if(help.value)closeHelp()
    else void router.push('/projects')
    return
  }
  if(event.key==='?'){event.preventDefault();help.value=!help.value;return}
  if(event.target instanceof HTMLElement&&event.target.matches('input,select,textarea,[contenteditable=true]'))return
  if(event.code==='KeyF'){event.preventDefault();toggleCamera();return}
  if(['Digit0','Numpad0','Digit1','Numpad1'].includes(event.code)&&!event.shiftKey){
    event.preventDefault()
    changeScene(event.code.endsWith('0')?'truck':'patrol')
    return
  }
  if(event.code==='KeyT'||event.code==='KeyG'){
    const target=event.code==='KeyT'?'truck':'patrol'
    if(loading.value){pendingAction=target;return}
    if(following.value===target){
      event.preventDefault()
      vehicleAction()
    }
    return
  }
  if(event.code==='Space'&&!(event.target instanceof HTMLButtonElement)&&!loading.value){
    event.preventDefault()
    if(still.value)void load('overview')
    else play(!playing.value)
  }
}
onMounted(()=>{
  window.addEventListener('keydown',keyboard)
  if(still.value)return
  const extended=initial==='extended'||initial==='west-extended'
  const at=extended?32:initial==='ladder'?23:0
  void load(view.value,at,!reduced()&&!extended&&!['truck','west'].includes(initial),showcase.value)
})
onBeforeUnmount(()=>{
  disposed=true
  window.clearTimeout(loadingTimer)
  window.removeEventListener('keydown',keyboard)
  entrance?.cancel()
  tour?.dispose()
})
</script>

<template>
  <main id="main-content" class="tour" data-ui-theme="immersive" :aria-busy="loading"
    :data-follow="following" :data-ladder="following==='truck'?ladder:undefined"
    :data-scan="following==='patrol'?scanning:undefined">
    <div ref="host" class="viewport" :aria-label="indoor?'厨房火灾三维场景':'小区三维场景'" @pointerdown="help=false"/>
    <img v-if="still||firstFrame" class="tour-still" :src="'/assets/blender/renders/'+selected+'.png'" alt=""/>
    <header class="tour-head">
      <RouterLink to="/projects" class="tour-back" title="返回工作台 (Esc)"><AppIcon name="back" :size="18"/>返回工作台</RouterLink>
      <nav class="tour-switch" aria-label="漫游场景" :data-indoor="indoor">
        <button v-for="[id,label] in views" :key="id" type="button" :aria-pressed="!still&&selected===id" @click="changeScene(id)">{{label}}</button>
      </nav>
    </header>
    <div class="tour-tools">
      <button ref="helpButton" type="button" aria-label="操作说明" :aria-expanded="help" aria-controls="tour-help" @click="help=!help">
        <AppIcon name="help" :size="17"/><span>操作说明</span>
      </button>
    </div>
    <Transition name="help">
      <aside v-if="help" id="tour-help" role="dialog" aria-label="漫游操作说明">
        <div class="help-head"><strong>漫游操作</strong><button type="button" aria-label="关闭操作说明" title="关闭" @click="closeHelp"><AppIcon name="close" :size="19"/></button></div>
        <dl>
          <div><dt>转动视角</dt><dd>拖动画面</dd></div>
          <div><dt>缩放</dt><dd>滚轮或双指捏合</dd></div>
          <div><dt>平移</dt><dd>自由视角右键拖动</dd></div>
          <div><dt>移动</dt><dd><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd></dd></div>
          <div><dt>下降 / 上升</dt><dd><kbd>Q</kbd><kbd>E</kbd></dd></div>
          <div><dt>加速</dt><dd>按住 <kbd>Shift</kbd></dd></div>
          <div><dt>自由视角 / 返回</dt><dd><kbd>F</kbd></dd></div>
          <div class="help-group"><dt>消防车第三人称</dt><dd>
            <button class="help-key" aria-label="消防车第三人称视角" aria-keyshortcuts="0" @click="changeScene('truck')"><kbd>0</kbd></button>
          </dd></div>
          <div><dt>展开 / 收回云梯</dt><dd>消防车视角
            <button class="help-key" :disabled="following!=='truck'" :aria-label="ladderOut?'收回云梯':'展开云梯'" aria-keyshortcuts="T" @click="vehicleAction"><kbd>T</kbd></button>
          </dd></div>
          <div><dt>巡逻车第三人称</dt><dd>
            <button class="help-key" aria-label="巡逻车第三人称视角" aria-keyshortcuts="1" @click="changeScene('patrol')"><kbd>1</kbd></button>
          </dd></div>
          <div><dt>发射探测波</dt><dd>巡逻车视角
            <button class="help-key" :disabled="following!=='patrol'" aria-label="发射探测波" aria-keyshortcuts="G" @click="vehicleAction"><kbd>G</kbd></button>
          </dd></div>
          <div><dt>关闭说明 / 退出漫游</dt><dd><kbd>Esc</kbd></dd></div>
        </dl>
        <div class="help-actions">
          <button type="button" :disabled="loading||!!error" @click="reset"><AppIcon name="target" :size="16"/>重置视角</button>
          <button v-if="!still" type="button" :disabled="loading||!!error" @click="play(!playing)"><AppIcon :name="playing?'pause':'play'" :size="15"/>{{playing?'暂停动态':'继续动态'}}</button>
        </div>
      </aside>
    </Transition>
    <div v-if="error" class="tour-error" role="alert">
      <strong>三维场景暂时无法打开</strong><span>{{error}}</span>
      <button type="button" @click="load(view)">重新加载</button>
    </div>
    <div v-else-if="showLoading" class="tour-loading" role="status"><i/>正在载入场景…</div>
  </main>
</template>

<style scoped>
.tour { position:fixed; inset:0; isolation:isolate; overflow:hidden; background:#03120c; color:#f8f5ec; font:14px/1.5 system-ui,"Microsoft YaHei",sans-serif; --inset:clamp(14px,1.6vw,28px); }
.viewport,.tour-still { position:absolute; inset:0; width:100%; height:100%; }
.viewport { touch-action:none; cursor:grab; }
.viewport:active { cursor:grabbing; }
.viewport:not(.projected):not(.baked-kitchen) { filter:contrast(1.075) saturate(1.09); }
.tour-still { object-fit:contain; background:#03120c; pointer-events:none; }
.tour-head { position:absolute; inset:max(var(--inset),env(safe-area-inset-top)) max(var(--inset),env(safe-area-inset-right)) auto max(var(--inset),env(safe-area-inset-left)); display:flex; justify-content:space-between; align-items:flex-start; gap:8px; pointer-events:none; }
.tour-tools,.tour-switch,.tour-loading,.tour-error,.help-actions,button,.tour-back { display:flex; align-items:center; }
.tour-tools,.tour-switch,.tour-loading,.tour-error,#tour-help,.tour-head .tour-back { background:#081e1ad9; border:1px solid #ffffff29; border-radius:12px; box-shadow:0 5px 24px #03120c1c; backdrop-filter:blur(16px); }
.tour-tools,.tour-switch { padding:4px; gap:2px; pointer-events:auto; }
button,.tour-back { font:inherit; color:inherit; text-decoration:none; gap:7px; justify-content:center; padding:5px 13px; border:0; border-radius:8px; background:none; min-height:35px; cursor:pointer; white-space:nowrap; }
.tour-back { pointer-events:auto; min-height:45px; font-weight:600; }
.tour-head .tour-back:hover { background:#214a3de8; }
.tour-tools { position:absolute; right:max(var(--inset),env(safe-area-inset-right)); bottom:max(var(--inset),env(safe-area-inset-bottom)); }
.help-head { display:flex; align-items:center; justify-content:space-between; margin-bottom:6px; font-size:17px; }
.help-head button { width:34px; height:34px; padding:0; margin-right:-6px; }
.help-head button:hover { background:#ffffff21; }
.tour-tools button { padding-inline:9px; }
button:disabled { opacity:.55; }
button:focus-visible,.tour-back:focus-visible { outline:2px solid #a0efcf; outline-offset:2px; }
button:hover,.tour-back:hover,.tour-tools button[aria-expanded=true] { background:#ffffff14; }
.tour-switch { position:relative; display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); isolation:isolate; }
.tour-switch::before { position:absolute; inset:4px auto 4px 4px; width:calc(50% - 5px); content:""; background:#a0efcf; border-radius:8px; z-index:-1; }
.tour-switch[data-indoor=true]::before { transform:translateX(calc(100% + 2px)); }
.tour-switch button[aria-pressed=true] { color:#123b34; font-weight:650; background:none; }
.tour-switch:has(button[aria-pressed=true]):before { opacity:1; }
.tour-switch:not(:has(button[aria-pressed=true])):before { opacity:0; }
#tour-help { position:absolute; bottom:calc(max(var(--inset),env(safe-area-inset-bottom)) + 56px); right:max(var(--inset),env(safe-area-inset-right)); width:min(314px,100% - 2 * var(--inset)); max-height:calc(100dvh - max(var(--inset),env(safe-area-inset-top)) - max(var(--inset),env(safe-area-inset-bottom)) - 112px); overflow:auto; padding:14px 18px 16px; background:#081e1af0; transform-origin:bottom right; }
dl { margin:0; }
dl>div { display:flex; justify-content:space-between; align-items:center; gap:9px; min-height:37px; }
dt { color:#c0d4ca; }
dd { margin:0; }
kbd { display:inline-block; min-width:24px; text-align:center; margin-left:4px; padding:2px 5px; border:1px solid #ffffff3d; background:#ffffff0d; border-radius:5px; font:600 13px/1.35 system-ui,sans-serif; }
.help-actions { margin-top:9px; padding-top:13px; border-top:1px solid #ffffff21; gap:8px; }
.help-actions button,.tour-error button { flex:1; background:#ffffff13; border:1px solid #ffffff1d; padding:6px; }
.help-actions button:hover,.tour-error button:hover { background:#ffffff25; }
.tour-loading,.tour-error { position:absolute; bottom:calc(var(--inset) + 52px); left:50%; transform:translateX(-50%); padding:9px 15px; gap:10px; }
.tour-loading { pointer-events:none; }
.tour:has(#tour-help) :is(.tour-loading,.tour-error) { visibility:hidden; }
.tour-loading i { width:15px; height:15px; border:2px solid #ffffff38; border-top-color:#a0efcf; border-radius:50%; animation:spin .8s linear infinite; }
.tour-error { width:min(90%,460px); flex-wrap:wrap; padding:18px; }
.tour-error span { width:100%; color:#c7d9ce; overflow-wrap:anywhere; }
@keyframes spin { to { transform:rotate(1turn) } }
@media(prefers-reduced-motion:no-preference) {
  .tour-switch::before,button,.tour-back { transition:transform .26s cubic-bezier(.22,.76,.22,1),background-color .17s,color .16s; }
  .help-enter-active,.help-leave-active { transition:opacity .18s,transform .22s cubic-bezier(.22,.76,.22,1); }
  .help-enter-from,.help-leave-to { opacity:0; transform:translateY(5px) scale(.98); }
}
@media(max-width:540px) {
  .tour { --inset:10px; font-size:13px; }
  .tour-tools button,.tour-switch button { padding-inline:8px; min-height:36px; }
  .tour-back { padding-inline:10px; min-height:46px; gap:4px; }
  .tour-tools button { gap:4px; }
}
@media(max-width:340px) {
  .tour-switch button,.tour-back { padding-inline:5px; }
}
.help-group { border-top:1px solid #ffffff24; margin-top:8px; padding-top:7px; }
.help-key { display:inline-flex; padding:0; min-width:38px; margin-right:-6px; }
.help-key kbd { margin:0; }
.help-key:not(:disabled) kbd { background:#235040; border-color:#72ac95; color:#e5fff1; }
.help-key:disabled { opacity:1; cursor:default; }
</style>
