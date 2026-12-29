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
const reduced=()=>document.documentElement.dataset.reduceMotion==='true'||matchMedia('(prefers-reduced-motion: reduce)').matches
let tour:Tour|undefined
let elapsed=0, loadingTimer=0, disposed=false
let entrance:Animation|undefined
let pendingView:'kitchen'|'overview'|null=null
function play(value:boolean) {
  if(tour)tour.playing=playing.value=value
}
const frame=()=>new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()))
async function load(next:View,at=0,run=!reduced()){
  if(loading.value||disposed)return
  help.value=false
  loading.value=true
  error.value=''
  play(false)
  const change=kitchenView(next)!==indoor.value
  loadingTimer=window.setTimeout(()=>{showLoading.value=true},360)
  try{
    await frame()
    if(!host.value||disposed)return
    if(!tour){
      tour=new Tour(host.value,t=>{elapsed=t},()=>{},v=>{free.value=v})
      await tour.init(()=>{})
    }
    if(disposed)return
    await tour.select(next)
    if(disposed)return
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
  }
}
function changeScene(next:'overview'|'kitchen'){
  help.value=false
  if(loading.value){pendingView=next;return}
  if(!error.value&&!still.value&&view.value===next&&!free.value)return
  void router.replace({hash:next==='kitchen'?'#kitchen':''})
  void load(next)
}
function reset(){
  if(loading.value)return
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
  if(event.code==='KeyF'){toggleCamera();return}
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
  void load(view.value,at,!reduced()&&!extended&&!['truck','west'].includes(initial))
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
  <main id="main-content" class="tour" data-ui-theme="immersive" :aria-busy="loading">
    <div ref="host" class="viewport" :aria-label="indoor?'厨房火灾三维场景':'小区三维场景'" @pointerdown="help=false"/>
    <img v-if="still||firstFrame" class="tour-still" :src="'/assets/blender/renders/'+selected+'.png'" alt=""/>
    <header class="tour-head">
      <div class="tour-tools">
        <button ref="helpButton" type="button" aria-label="操作说明" :aria-expanded="help" aria-controls="tour-help" @click="help=!help">
          <AppIcon name="help" :size="17"/><span>操作说明</span>
        </button>
      </div>
      <nav class="tour-switch" aria-label="漫游场景" :data-indoor="indoor">
        <button v-for="[id,label] in views" :key="id" type="button" :aria-pressed="!still&&selected===id" @click="changeScene(id)">{{label}}</button>
      </nav>
    </header>
    <Transition name="help">
      <aside v-if="help" id="tour-help" role="dialog" aria-label="漫游操作说明">
        <div class="help-head"><strong>漫游操作</strong><button type="button" aria-label="关闭操作说明" title="关闭" @click="closeHelp"><AppIcon name="close" :size="19"/></button></div>
        <dl>
          <div><dt>转动视角</dt><dd>拖动画面</dd></div>
          <div><dt>缩放</dt><dd>滚轮或双指捏合</dd></div>
          <div><dt>平移</dt><dd>按住右键拖动</dd></div>
          <div><dt>移动</dt><dd><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd></dd></div>
          <div><dt>下降 / 上升</dt><dd><kbd>Q</kbd><kbd>E</kbd></dd></div>
          <div><dt>加速</dt><dd>按住 <kbd>Shift</kbd></dd></div>
          <div><dt>自由视角 / 返回</dt><dd><kbd>F</kbd></dd></div>
        </dl>
        <div class="help-actions">
          <button type="button" :disabled="loading||!!error" @click="reset"><AppIcon name="target" :size="16"/>重置视角</button>
          <button v-if="!still" type="button" :disabled="loading||!!error" @click="play(!playing)"><AppIcon :name="playing?'pause':'play'" :size="15"/>{{playing?'暂停动态':'继续动态'}}</button>
        </div>
        <RouterLink to="/projects" class="tour-back"><AppIcon name="back" :size="17"/>返回工作台 <kbd>Esc</kbd></RouterLink>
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
.tour-head { position:absolute; inset:max(var(--inset),env(safe-area-inset-top)) var(--inset) auto; display:flex; justify-content:space-between; align-items:flex-start; gap:8px; pointer-events:none; }
.tour-tools,.tour-switch,.tour-loading,.tour-error,.help-actions,button,.tour-back { display:flex; align-items:center; }
.tour-tools,.tour-switch,.tour-loading,.tour-error,#tour-help { background:#081e1ac7; border:1px solid #ffffff29; border-radius:12px; box-shadow:0 5px 24px #03120c1c; backdrop-filter:blur(16px); }
.tour-tools,.tour-switch { padding:4px; gap:2px; pointer-events:auto; }
button,.tour-back { font:inherit; color:inherit; text-decoration:none; gap:7px; justify-content:center; padding:5px 13px; border:0; border-radius:8px; background:none; min-height:35px; cursor:pointer; white-space:nowrap; }
.tour-back { width:100%; margin-top:7px; color:#c0d4ca; justify-content:flex-start; padding:6px 2px; }
.tour-back kbd { margin-left:auto; }
.help-head { display:flex; align-items:center; justify-content:space-between; margin-bottom:6px; font-size:17px; }
.help-head button { width:34px; height:34px; padding:0; margin-right:-6px; }
.help-head button:hover { background:#ffffff21; }
.tour-tools button { padding-inline:9px; }
button:disabled { opacity:.55; }
button:focus-visible,.tour-back:focus-visible { outline:2px solid #a0efcf; outline-offset:2px; }
button:hover,.tour-back:hover,.tour-tools button[aria-expanded=true] { background:#ffffff14; }
.tour-switch { position:fixed; right:max(var(--inset),env(safe-area-inset-right)); bottom:max(var(--inset),env(safe-area-inset-bottom)); display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); isolation:isolate; }
.tour-switch::before { position:absolute; inset:4px auto 4px 4px; width:calc(50% - 5px); content:""; background:#a0efcf; border-radius:8px; z-index:-1; }
.tour-switch[data-indoor=true]::before { transform:translateX(calc(100% + 2px)); }
.tour-switch button[aria-pressed=true] { color:#123b34; font-weight:650; background:none; }
.tour-switch:has(button[aria-pressed=true]):before { opacity:1; }
.tour-switch:not(:has(button[aria-pressed=true])):before { opacity:0; }
#tour-help { position:absolute; top:calc(max(var(--inset),env(safe-area-inset-top)) + 54px); left:var(--inset); width:min(314px,100% - 2 * var(--inset)); max-height:calc(100dvh - 2 * var(--inset) - 112px); overflow:auto; padding:14px 18px 16px; background:#081e1af0; transform-origin:top left; }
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
.tour-loading i { width:15px; height:15px; border:2px solid #ffffff38; border-top-color:#a0efcf; border-radius:50%; animation:spin .8s linear infinite; }
.tour-error { width:min(90%,460px); flex-wrap:wrap; padding:18px; }
.tour-error span { width:100%; color:#c7d9ce; overflow-wrap:anywhere; }
@keyframes spin { to { transform:rotate(1turn) } }
@media(prefers-reduced-motion:no-preference) {
  .tour-switch::before,button,.tour-back { transition:transform .26s cubic-bezier(.22,.76,.22,1),background-color .17s,color .16s; }
  .help-enter-active,.help-leave-active { transition:opacity .18s,transform .22s cubic-bezier(.22,.76,.22,1); }
  .help-enter-from,.help-leave-to { opacity:0; transform:translateY(-5px) scale(.98); }
}
@media(max-width:540px) {
  .tour { --inset:10px; font-size:13px; }
  .tour-tools button,.tour-switch button { padding-inline:8px; min-height:36px; }
  .tour-tools button { gap:4px; }
}
</style>
