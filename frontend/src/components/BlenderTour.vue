<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AppIcon from './AppIcon.vue'
import { Tour, duration, kitchenView, studioView, type View } from '../three/tour'

const host = ref<HTMLDivElement>()
const view = ref<View>('overview')
const time = ref(0)
const playing = ref(false)
const loading = ref('')
const textureStatus = ref('')
const error = ref('')
const minimal = ref(false)
const free = ref(false)
const native = ref(location.hash === '#renders')
const photo = ref('overview')
const starting = ref(!native.value && (!location.hash || location.hash==='#live'))
const photos = [
  ['overview','入口鸟瞰'],['east','长楼侧鸟瞰'],['west','西侧车位'],['truck','南侧车位'],
  ['patrol','环岛巡检'],['gate','保安亭'],['kitchen','厨房全景'],['stove','灶台近景'],['table','餐桌'],
] as const
function showRender() {
  play(false)
  photo.value = view.value==='west' || view.value==='gate' || kitchenView(view.value) ? view.value : active.value
  tour?.setInteractive(false)
  native.value = true
}
function enter() {
  const id = photo.value
  void select(id==='east'?'overview':id as View,0,id!=='truck'&&id!=='west')
}
const driving = ref(false)
const tabs = [
  ['overview','小区全景'], ['truck','云梯消防车'], ['patrol','巡检车'], ['kitchen','南巷厨房'],
] as const
const places = [['gate','保安亭'],['shed','车棚通道'],['entry','单元门廊']] as const
const kitchen = [['kitchen','厨房全景'],['stove','灶台近景'],['table','餐桌']] as const
const active = computed(() => kitchenView(view.value) ? 'kitchen'
  : view.value==='studioTruck' ? 'truck' : view.value==='studioPatrol' ? 'patrol'
  : view.value==='west' ? 'truck' : view.value==='truck' || view.value==='patrol' ? view.value : 'overview')
const phase = computed(() => {
  if (view.value==='table') return '餐区近景'
  if (active.value==='kitchen') return '油锅起火'
  if (active.value==='patrol') return studioView(view.value) ? '转向演示' : '环岛巡检'
  if (active.value==='overview') return '环岛巡检'
  const t = time.value
  return t<19 ? (driving.value || studioView(view.value) ? '车辆行驶' : '车位待命') : t<25 ? '开舱 · 支腿展开' : t<31 ? '举升 · 伸梯' : t<33 ? '云梯展开' : '收梯 · 复位'
})
let tour: Tour | undefined
function play(value:boolean) {
  if (tour) tour.playing = playing.value = value
}
async function select(next: View, at?: number, run=true, drive=false) {
  if (loading.value) return
  play(false)
  const name=[...tabs,...places,...kitchen].find(([id])=>id===next)?.[1]
  loading.value=free.value && view.value===next?'正在返回机位…':'正在切换'+(name??'机位')+'…'
  if (kitchenView(next) && !kitchenView(view.value)) loading.value = '正在载入南巷厨房'
  try {
    // Paint the disabled controls before the first frame of a heavy scene.
    await new Promise<void>(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())))
    if (!host.value) return
    if (!tour) {
      tour = new Tour(host.value!, t => {time.value=t}, label => {textureStatus.value=label}, active => {free.value=active})
      await tour.init(label => {loading.value=label})
    }
    await tour.select(next,drive)
    driving.value=drive
    native.value = false
    view.value = next
    if (at !== undefined) tour.seek(at)
    play(run)
    await new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()))
  } catch (cause) { report(cause) }
  finally { loading.value=''; starting.value=false }
}
function seek(event: Event) {
  play(false)
  tour?.seek(Number((event.target as HTMLInputElement).value))
}
function report(cause: unknown) {
  error.value = cause instanceof Error ? cause.message : '请确认浏览器已启用硬件加速'
}
async function toggleCamera() {
  if (!tour || loading.value || native.value) return
  if (free.value) await select(view.value,time.value,playing.value,driving.value)
  else tour.freeCamera(true)
}
function keyboard(e: KeyboardEvent) {
  if (e.metaKey || e.ctrlKey || e.altKey || e.isComposing) return
  if (e.code==='KeyF' && !e.repeat) { void toggleCamera(); return }
  if (e.key==='Escape') minimal.value=false
  if (e.target instanceof HTMLInputElement || e.target instanceof HTMLButtonElement || loading.value) return
  if (native.value && e.code==='Space') { e.preventDefault(); enter(); return }
  if (e.code==='Space') { e.preventDefault(); play(!playing.value) }
}
function reload() { window.location.reload() }
onMounted(async () => {
  window.addEventListener('keydown',keyboard)
  if (!native.value) {
    const id = window.location.hash.slice(1)
    if (id==='extended' || id==='west-extended') await select(id==='extended'?'truck':'west',32,false)
    else if (id==='ladder') await select('truck',23)
    else if (id==='stove' || id==='table') await select(id,0)
    else if (id==='kitchen' || id==='truck' || id==='patrol' || id==='west') await select(id,0,id!=='truck'&&id!=='west')
    else await select('overview',0,!matchMedia('(prefers-reduced-motion: reduce)').matches)
  }
})
onBeforeUnmount(() => { window.removeEventListener('keydown',keyboard); tour?.dispose() })
</script>
<template>
  <main id="main-content" class="tour" :class="{ minimal }">
    <div class="viewport" ref="host" aria-label="社区消防三维场景" />
    <img v-if="starting" class="native" src="/assets/blender/renders/overview.png" alt="Blender 鸟瞰预览，正在加载三维场景" />
    <img v-if="native" class="native" :src="'/assets/blender/renders/'+photo+'.png'" :alt="'Blender 原生渲染 · '+photos.find(p=>p[0]===photo)?.[1]" />
    <small v-if="textureStatus&&!minimal&&!native" class="hd">{{ textureStatus }}</small>
    <header>
      <a href="/projects" title="返回工作台"><AppIcon name="building" :size="28"/>智演安巷</a>
      <nav aria-label="场景">
        <button :disabled="!!loading" :aria-pressed="native" @click="showRender">Blender 原图</button>
        <button v-for="[id,label] in tabs" :key="id" :aria-pressed="!native&&active===id" :disabled="!!loading"
          @click="select(id,0,id!=='truck')">{{ label }}</button>
      </nav>
      <div class="actions">
        <button v-if="!loading&&!native&&!error" class="mode" :aria-pressed="free" title="F 切换自由视角" @click="toggleCamera">
          <AppIcon name="compass" :size="17"/>{{ free?'返回机位':'自由漫游' }}
        </button>
        <button class="hide" @click="minimal=!minimal"><AppIcon :name="minimal?'eye':'eyeOff'" :size="17"/>{{ minimal?'显示控制':'隐藏控制' }}</button>
      </div>
    </header>
    <div v-if="error" class="status" role="alert">场景加载失败 · {{ error }}<button @click="reload">重试</button></div>
    <footer v-else-if="native" class="shots">
      <div v-if="loading" class="waiting" role="status"><span class="spinner"/>{{loading}}</div>
      <div class="angles">
        <button v-for="[id,label] in photos" :key="id" :disabled="!!loading" :aria-pressed="photo===id" @click="photo=id">{{label}}</button>
        <button class="ladder" :disabled="!!loading" @click="enter">进入实时漫游 →</button>
      </div>
    </footer>
    <div v-else-if="loading" class="status" :class="{starting}" role="status"><span class="spinner"/>{{ loading }}</div>
    <aside v-if="!loading&&!native&&!minimal&&!error" class="guide" :class="{free}">
      <b>{{ free?'自由视角':'F 自由漫游' }}</b>
      <span>WASD 移动 · 拖动转向</span>
      <span v-if="free">Q / E 升降 · Shift 加速</span>
      <span>中键上下拖动 / 滚轮缩放</span>
      <span v-if="free">右键平移</span>
      <button v-if="free" type="button" @click="toggleCamera">找回主体 · F 返回机位</button>
    </aside>
    <footer v-if="!loading&&!native&&!error">
      <div class="angles">
        <template v-if="active==='kitchen'||active==='overview'">
          <button v-for="[id,label] in (active==='kitchen'?kitchen:places)" :key="id"
            :aria-pressed="view===id" @click="select(id)">{{ label }}</button>
        </template>
        <template v-else>
          <button v-if="active==='truck'" :aria-pressed="view==='truck'&&!driving" @click="select('truck',0,false)">南侧车位</button>
          <button v-if="active==='truck'" :aria-pressed="view==='west'" @click="select('west',0,false)">西侧车位</button>
          <button v-if="active==='truck'" :aria-pressed="driving" @click="select('truck',0,true,true)">行驶演示</button>
          <button v-else :aria-pressed="!studioView(view)" @click="select('patrol',0)">小区跟车</button>
          <button :aria-pressed="studioView(view)" @click="select(active==='truck'?'studioTruck':'studioPatrol',0)">原版动画</button>
        </template>
        <template v-if="active==='truck'||active==='overview'">
          <button class="ladder" @click="select(view==='studioTruck'||view==='west'?view:'truck',23)">展开云梯</button>
          <button @click="select(view==='studioTruck'||view==='west'?view:'truck',32,false)">查看全伸</button>
        </template>
      </div>
      <div class="transport">
        <button class="play" :aria-label="playing?'暂停':'播放'" @click="play(!playing)"><AppIcon :name="playing?'pause':'play'"/></button>
        <button aria-label="复位" title="复位" @click="select(view,0,false,driving)"><AppIcon name="refresh" :size="17"/></button>
        <span>{{phase}}</span>
        <input type="range" aria-label="动画进度" min="0" :max="duration(view)" step=".01" :value="time" @input="seek"/>
        <output>{{ time.toFixed(1) }} / {{ duration(view).toFixed(0) }} s</output>
      </div>
    </footer>
  </main>
</template>
<style scoped>
.tour{position:fixed;inset:0;background:#03120c;color:#f8f5ec;isolation:isolate;font:14px/1.5 system-ui,"Microsoft YaHei",sans-serif}
.native{position:absolute;width:100%;height:calc(100% - 126px);inset:66px 0 60px;object-fit:contain;background:#03120c}
.minimal .native{height:100%;inset:0}
.shots{bottom:12px}
.waiting{display:flex;align-items:center;gap:12px;background:#081e1aef;padding:12px 20px;border-radius:12px}
button:disabled{opacity:.6;cursor:wait}
.viewport.baked-kitchen ~ .hd::before{content:"Blender 原机位 · 实时烟火　"}
.viewport:not(.projected):not(.baked-kitchen){filter:contrast(1.075) saturate(1.09)}
.viewport.projected ~ .hd::before{content:"Blender 入口光影 · 车辆实时　"}
.viewport{position:absolute;inset:0;z-index:-1;touch-action:none;cursor:grab}
.viewport:active{cursor:grabbing}
.actions{display:flex;gap:8px}
.mode,.guide{background:#081e1ad9;backdrop-filter:blur(16px);border:1px solid #ffffff29;border-radius:12px}
.guide{position:absolute;right:24px;bottom:20px;pointer-events:none;display:grid;gap:3px;padding:10px 14px;font-size:12px;color:#e2eae5}
.guide b{font-size:13px;color:#a0efcf}
@media(max-width:1100px){.actions button{padding:8px;font-size:12px}.hd,.guide{display:none}}
@media(max-width:990px){header a{font-size:0;gap:0;padding:6px}nav button{padding:7px 9px}}
header,nav,footer,.angles,.transport,button,a,.status{display:flex;align-items:center}
header{position:absolute;top:20px;left:24px;right:24px;justify-content:space-between;pointer-events:none}
header>*{pointer-events:auto}
a,button{color:inherit;font:inherit;border:none;cursor:pointer;text-decoration:none;gap:7px;white-space:nowrap;padding:9px 15px;border-radius:8px;background:none;justify-content:center;transition:background .16s}
a{font-size:18px;font-weight:700;letter-spacing:2px;padding-left:10px}
a svg{color:#ffbe72}
nav,.angles,.transport,.status,a,.hide{background:#081e1ad9;backdrop-filter:blur(18px);border:1px solid #ffffff29;box-shadow:0 6px 24px #01100d26;border-radius:13px}
nav{position:absolute;left:50%;transform:translateX(-50%);padding:4px}
button:hover:not([aria-pressed=true]),a:hover{background:#32564e}
button[aria-pressed=true],.play{color:#10362e;background:#a0efcf;font-weight:650}
.ladder{color:#ffcb85;font-weight:650}
footer{position:absolute;bottom:20px;left:50%;transform:translateX(-50%);flex-direction:column;gap:10px;max-width:calc(100vw - 24px)}
.hd{position:fixed;bottom:16px;left:20px;color:#f5f4e9;font-size:12px;text-shadow:0 1px 4px black;pointer-events:none}
.angles{padding:3px;justify-content:center;flex-wrap:wrap}
.angles button{font-size:13px;padding:7px 14px}
.transport{padding:8px 16px 8px 9px;width:min(620px,calc(100vw - 24px));gap:10px}
.transport button{padding:8px}
.transport span{white-space:nowrap;min-width:98px}
input{flex:1;min-width:40px;accent-color:#95efcb;cursor:pointer}
output{font:12px ui-monospace,monospace;white-space:nowrap;color:#d5e7e0}
.status{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);padding:16px 22px;gap:14px}
.spinner{width:19px;height:19px;border-radius:50%;border:2px solid #ffffff38;border-top-color:#a0efcf;animation:spin 1s linear infinite}
.status.starting{top:auto;bottom:8px;transform:translateX(-50%);padding:10px 16px}
@keyframes spin{to{transform:rotate(360deg)}}
.minimal :is(nav,footer,a,.mode){display:none}
.minimal header{justify-content:end}
.minimal .hide{opacity:.32}
.minimal .hide:hover{opacity:1}
@media(max-width:820px){.hd{display:none}header{top:10px;left:12px;right:12px}nav{top:55px;max-width:100%;overflow:auto}nav button{padding:8px 6px;font-size:12px}.native{top:104px;height:calc(100% - 218px)}.angles{flex-wrap:wrap}.angles button{padding:6px 9px}footer{bottom:12px}.transport{gap:4px;font-size:12px}.transport span{min-width:auto}.status{width:max-content;max-width:85vw}}
.guide,.transport,.angles,.status{background:#071e19f5}
.guide,.guide b,.transport,.angles button,output{font-size:16px}
.guide button{pointer-events:auto;color:#0a3027;background:#a0efcf;font-weight:700;margin-top:6px}
.transport button,.angles button,.mode{min-height:44px}
@media(max-width:1180px){.guide{display:none}.guide.free{display:grid;bottom:158px;right:12px;font-size:14px}}
@media(max-width:820px){.guide.free{bottom:176px;padding:4px}.guide.free :is(span,b){display:none}.guide button{margin:0}.transport,.angles button,output{font-size:14px}.transport{flex-wrap:wrap}.transport input{min-width:60px}.transport span{flex:1}}
</style>
