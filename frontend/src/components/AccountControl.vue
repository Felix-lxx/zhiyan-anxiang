<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { gsap } from 'gsap'
import { accountProfile } from '../api/account'
import { reducedMotion } from '../composables/workspaceMotion'
import AppIcon from './AppIcon.vue'

const props=defineProps<{name:string;loading:boolean;error:boolean}>()
const emit=defineEmits<{retry:[]}>()
const router=useRouter(), route=useRoute()
const root=ref<HTMLElement>()
const menu=ref<HTMLElement>()
const toggle=ref<HTMLButtonElement>()
const panelId=useId()
const expanded=ref(false)
const offline=ref(!navigator.onLine)
const status=computed(()=>offline.value?'网络已断开':props.loading?'正在连接':props.error?'连接待恢复':'系统在线')
const destinations=[
  {tab:'profile',label:'个人资料',icon:'profile'},
  {tab:'preferences',label:'阅读与操作偏好',icon:'settings'},
  {tab:'security',label:'登录与安全',icon:'shieldCheck'},
] as const
const subtitle=computed(()=>{
  const profile=accountProfile.value
  if(!profile)return ''
  return [profile.organization,profile.job_title,profile.duty_shift].filter(Boolean).join(' · ')
    || (profile.role===props.name ? '登录账号 · '+profile.username : profile.role)
})

function onlineChanged(){
  const wasOffline=offline.value
  offline.value=!navigator.onLine
  if(wasOffline&&!offline.value&&!props.loading)emit('retry')
}
onMounted(()=>{
  window.addEventListener('offline',onlineChanged)
  window.addEventListener('online',onlineChanged)
})
onBeforeUnmount(()=>{
  window.removeEventListener('offline',onlineChanged)
  window.removeEventListener('online',onlineChanged)
})
function navigate(accountTab='profile'){
  close()
  void router.push({name:'projects',query:{section:'account',accountTab:accountTab==='profile'?undefined:accountTab}})
}
function close(restore=false){
  expanded.value=false
  if(restore)toggle.value?.focus({preventScroll:true})
}
function outside(event:Event){
  if(!root.value?.contains(event.target as Node))close()
}
function jump(toEnd:boolean){
  const items=menu.value?.querySelectorAll<HTMLButtonElement>('button:not(:disabled)')
  if(items?.length)items[toEnd?items.length-1:0]?.focus({preventScroll:true})
}
function move(direction:number){
  const items=Array.from(menu.value?.querySelectorAll<HTMLButtonElement>('button:not(:disabled)')??[])
  if(!items.length)return
  const index=items.indexOf(document.activeElement as HTMLButtonElement)
  const next=index===-1?(direction>0?0:items.length-1):(index+direction+items.length)%items.length
  items[next]?.focus({preventScroll:true})
}
async function open(direction=1){
  expanded.value=true
  await nextTick()
  if(expanded.value)move(direction)
}
watch(()=>route.fullPath,()=>close())
watch(expanded,(visible,_,cleanup)=>{
  if(!visible||!menu.value)return
  const panel=menu.value
  const motion=reducedMotion()?undefined:gsap.timeline()
  motion?.fromTo(panel,{opacity:.3,y:-8},{opacity:1,y:0,duration:.22,ease:'power2.out',clearProps:'opacity,transform'})
    .fromTo(panel.querySelectorAll('button'),{x:7,opacity:.45},{x:0,opacity:1,stagger:.035,duration:.2,clearProps:'opacity,transform'},.04)
  document.addEventListener('pointerdown',outside)
  document.addEventListener('focusin',outside)
  cleanup(()=>{
    document.removeEventListener('pointerdown',outside)
    document.removeEventListener('focusin',outside)
    motion?.kill()
  })
},{flush:'post'})
</script>

<template>
  <div ref="root" class="operator" :class="{'is-open':expanded,'is-pending':loading,'is-offline':error||offline}"
    @keydown.esc.stop.prevent="close(true)">
    <button class="operator-profile" aria-label="打开个人中心" :title="name+' · '+status" type="button" @click="navigate()">
      <span class="operator-badge"><img src="/assets/exhibits/warden.svg" alt="" width="42" height="42"/><i/></span>
      <span class="operator-label">
        <b>{{name}}</b>
        <small role="status">{{status}}</small>
      </span>
    </button>
    <button ref="toggle" type="button" class="operator-toggle" :aria-expanded="expanded" aria-haspopup="menu"
      :aria-controls="expanded?panelId:undefined" :aria-label="expanded?'收起账户菜单':'打开账户菜单'" title="账户菜单"
      @click="expanded?close(true):open()" @keydown.down.prevent="open()" @keydown.up.prevent="open(-1)">
      <AppIcon name="chevron" :size="21"/>
    </button>
    <div v-if="expanded" ref="menu" :id="panelId" role="menu" aria-label="账户菜单" class="operator-menu"
      @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)"
      @keydown.home.prevent="jump(false)" @keydown.end.prevent="jump(true)">
      <header>
        <b>{{name}}</b>
        <small>{{subtitle||status}}</small>
      </header>
      <button v-for="item in destinations" :key="item.tab" role="menuitem" tabindex="-1" type="button"
        :aria-current="route.query.section==='account'&&(route.query.accountTab||'profile')===item.tab?'page':undefined"
        @click="navigate(item.tab)">
        <AppIcon :name="item.icon"/>{{item.label}}<AppIcon name="arrowRight" :size="16"/>
      </button>
      <button v-if="error&&!offline" role="menuitem" type="button" tabindex="-1" @click="close(true);emit('retry')">
        <AppIcon name="refresh"/>重试连接
      </button>
    </div>
  </div>
</template>

<style scoped>
.atlas-home__bar .operator {
  --light:#229665; --status:#356d58; position:relative; z-index:25; display:flex; align-items:center; flex:none;
  gap:0; border-radius:28px 12px 12px 28px; flex-wrap:nowrap;
}
.operator.is-pending { --light:#e6ad47; --status:#835414; }
.operator.is-offline { --light:#cc5737; --status:#a03e23; }
.operator:is(:hover,:focus-within,.is-open) { background:#e6ede6; }
.operator button { color:#163b31; cursor:pointer; font:inherit; border:0; background:transparent; }
.operator :is(.operator-profile,.operator-toggle) { display:flex; align-items:center; padding:4px; }
.operator .operator-profile { border-radius:28px 6px 6px 28px; gap:11px; text-align:left; }
.operator-badge { position:relative; flex:none; width:41px; height:41px; border-radius:50%; box-shadow:0 2px 4px #163e3224; }
.operator-badge img { width:100%; height:100%; display:block; }
.operator-badge i {
  position:absolute; width:13px; height:13px; border:2.2px solid #f9f8f2; border-radius:50%; background:var(--light); right:-1px; bottom:0;
}
.operator-label { display:grid; gap:3px; min-width:0; }
.operator-label b { font-size:var(--ui-label-size); max-width:min(14vw,195px); overflow:hidden; white-space:nowrap; text-overflow:ellipsis; line-height:1.32; font-weight:630; color:#153a31; }
.operator-label small { font-size:max(12px,calc(var(--ui-meta-size) - 1px)); line-height:1.2; letter-spacing:.055em; color:var(--status); }
.operator .operator-toggle { justify-content:center; width:39px; min-height:44px; margin-left:7px; border-radius:8px; color:#35604f; }
.operator-toggle::before { content:''; position:absolute; height:18px; margin-right:38px; border-inline-start:1px solid #c8d6cc; }
.operator-toggle:hover,.operator-toggle[aria-expanded=true] { color:#10382c; background:#d6e5da; }
.operator-toggle[aria-expanded=true] svg { transform:rotate(180deg); }
.operator-menu {
  position:absolute; top:calc(100% + 8px); right:0; padding:6px; border-radius:15px;
  width:min(284px,calc(100vw - 32px)); background:#fffdf7; border:1px solid #ccd8cb;
  box-shadow:0 14px 44px #0e2f2326,0 2px 8px #10251d0c;
  max-height:min(440px,calc(100dvh - 90px)); overflow:auto;
}
.operator-menu header {
  padding:16px; border-radius:10px; display:grid; gap:4px; margin-bottom:6px; color:#fff8e6; overflow-wrap:anywhere;
  color-scheme:dark; background:linear-gradient(100deg,#163d33 12%,transparent 100%),url('/assets/patterns/account.svg') 140% 74% / 75% auto no-repeat,#296451;
}
.operator-menu header b { font-size:18px; font-weight:600; }
.operator-menu header small { font-size:var(--ui-meta-size); color:#d5eadb; }
.operator-menu button {
  display:flex; width:100%; align-items:center; gap:13px; padding:11px 14px; min-height:46px;
  border-radius:8px; font-size:var(--ui-label-size); text-align:left;
}
.operator-menu button svg { color:#31715b; }
.operator-menu button svg:last-child { margin-left:auto; opacity:.64; }
.operator-menu button:is([aria-current],:hover,:focus-visible) { background:#e3efe5; }
.operator button:focus-visible { outline:2px solid #22654e; outline-offset:1px; }
@media(prefers-reduced-motion:no-preference){
  .operator,.operator-toggle { transition:background-color .2s; }
  .operator-toggle svg,.operator-badge { transition:transform .25s cubic-bezier(.2,.74,.24,1); }
  .operator-profile:is(:hover,:focus-visible) .operator-badge { transform:translateY(-1px) rotate(-6deg); }
}
@media(max-width:720px){
  .operator .operator-profile { gap:8px; padding-inline:0; }
  .operator-label b { font-size:15px; max-width:clamp(78px,25vw,138px); }
  .operator-badge { width:36px; height:36px; }
  .operator .operator-toggle { width:34px; margin-left:2px; }
  .operator-toggle::before { display:none; }
}
@media(max-width:355px){
  .operator-label { display:none; }
  .operator .operator-profile { padding:4px; }
}
</style>
