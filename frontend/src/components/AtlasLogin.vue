<script setup lang="ts">
import { ref } from 'vue'
import AppIcon from './AppIcon.vue'
import ScenePlate from './ScenePlate.vue'
import { useReveal } from '../composables/workspaceMotion'
import EntryProgress, { type EntryPhase } from './EntryProgress.vue'
defineProps<{ username: string; password: string; busy: boolean; phase: EntryPhase; error: string }>()
const emit = defineEmits<{ 'update:username': [value: string]; 'update:password': [value: string]; login: []; join: [code: string]; 'clear-error': [] }>()
const mode = ref<'director' | 'participant'>('director')
useReveal(mode,['.atlas-login__auth h1','.atlas-login__form .atlas-input,.atlas-login__form label','.atlas-login__submit'])
const reveal = ref(false), code = ref('')
const capsLock = ref(false)
function chooseMode(next:'director'|'participant') {
  if (next === mode.value) return
  reveal.value = false
  capsLock.value = false
  mode.value = next
  emit('clear-error')
}
function submit() { if (mode.value === 'participant') emit('join', code.value.trim()); else emit('login') }
</script>
<template>
  <main id="main-content" class="atlas-login" :data-mode="mode">
    <section class="atlas-login__scene" aria-label="社区消防演练">
      <ScenePlate class="atlas-login__image" :src="mode==='director'?'/assets/atlas-community-night.png':'/assets/exhibits/responder.webp'"
        :alt="mode==='director'?'夜间社区消防演练场景效果图':'雨后小区入口的两名消防员正在联络调度'" priority/>
      <div class="atlas-login__brand"><img src="/assets/atlas-emblem.svg" class="atlas-login-mark" alt="" width="76" height="80"/><div><strong>智演安巷</strong><span>面向老旧小区消防治理的数字孪生与智能决策平台</span></div></div>
    </section>
    <section class="atlas-login__auth" aria-labelledby="login-title">
      <header><h1 id="login-title">{{mode==='director'?'工作台登录':'加入演练'}}</h1></header>
      <div class="atlas-login__roles" role="group" aria-label="选择使用端">
        <button type="button" :disabled="busy" :aria-pressed="mode === 'director'" @click="chooseMode('director')"><AppIcon name="command" :size="27" /><span><strong>总控导演</strong><small>账号登录</small></span></button>
        <button type="button" :disabled="busy" :aria-pressed="mode === 'participant'" @click="chooseMode('participant')"><AppIcon name="users" :size="27" /><span><strong>参演处置</strong><small>加入码参演</small></span></button>
      </div>
      <form class="atlas-login__form" @submit.prevent="submit">
        <template v-if="mode === 'director'">
          <label for="username">账号</label><div class="atlas-input"><AppIcon name="person" /><input id="username" name="username" spellcheck="false" :value="username" @input="emit('update:username', ($event.target as HTMLInputElement).value)" autocomplete="username" placeholder="请输入账号" :disabled="busy" required maxlength="64" /></div>
          <label for="password">密码 <small v-if="capsLock" role="status">大写锁定已开启</small></label>
          <div class="atlas-input"><AppIcon name="lock" /><input id="password" :value="password" @input="emit('update:password', ($event.target as HTMLInputElement).value)" :type="reveal ? 'text' : 'password'"
            @keyup="capsLock=$event.getModifierState('CapsLock')" @blur="capsLock=false" autocomplete="current-password" placeholder="请输入密码" :disabled="busy" required maxlength="128" /><button type="button" :aria-label="reveal ? '隐藏密码' : '显示密码'" @click="reveal = !reveal"><AppIcon :name="reveal ? 'eyeOff' : 'eye'" /></button></div>
        </template>
        <template v-else>
          <label for="join-code">演练加入码</label><div class="atlas-input"><AppIcon name="phone" /><input id="join-code" v-model="code" placeholder="粘贴加入码或参演链接" maxlength="2048" autocomplete="off" spellcheck="false" aria-describedby="join-hint" required :disabled="busy" /></div>
          <small id="join-hint">使用导演分享的 32 位加入码或完整参演链接。</small>
        </template>
        <p v-if="error" class="atlas-error" role="alert">{{ error }}</p>
        <div v-if="busy" class="atlas-login__submit atlas-login__progress"><EntryProgress :phase="phase" /></div>
        <button v-else class="atlas-login__submit" type="submit"><span>{{ mode === 'participant' ? '加入演练' : '进入工作台' }}</span><AppIcon name="arrowRight" /></button>
      </form>
      <footer><AppIcon name="lock" :size="17" />本地部署</footer>
    </section>
  </main>
</template>
<style scoped>
.atlas-login {
  display:grid; grid-template-columns:1fr minmax(370px,38.5%);
  min-height:100dvh; color:var(--atlas-ink); background:var(--atlas-paper);
}
.atlas-login button { cursor:pointer; }
.atlas-login button:disabled { opacity:.5; cursor:not-allowed; }
.atlas-login__scene {
  position:relative; isolation:isolate; overflow:hidden;
  min-height:100dvh; padding:64px 22px 64px 6.5%; color:#f4f2e8;
}
.atlas-login__scene .atlas-login__image { position:absolute; inset:0; width:100%; height:100%; z-index:-2; }
.atlas-login__scene::after {
  content:''; position:absolute; inset:0; z-index:-1;
  background:linear-gradient(180deg,#021512c7 0%,#03171375 35%,transparent 65%,#031512b3 100%);
}
.atlas-login__brand { display:flex; align-items:center; gap:28px; min-width:0; padding-right:4%; }
.atlas-login__brand>div { min-width:0; overflow-wrap:anywhere; }
.atlas-login__brand strong { display:block; font:700 clamp(40px,3.8vw,66px)/1.25 var(--atlas-display); letter-spacing:.08em; }
.atlas-login__brand span { display:block; margin-top:10px; font-size:clamp(15px,1.5vw,24px); letter-spacing:.12em; line-height:1.65; text-wrap:balance; }

.atlas-login__auth {
  display:flex; flex-direction:column; justify-content:center; min-width:0;
  gap:clamp(18px,3.1vh,34px); padding:clamp(28px,6vh,72px) clamp(30px,4vw,72px);
}
.atlas-login__auth>:is(header,.atlas-login__roles,.atlas-login__form,footer) { width:100%; max-width:510px; align-self:center; }
.atlas-login__auth h1 { display:flex; align-items:center; gap:25px; margin:0; font:700 clamp(34px,3vw,48px)/1.2 var(--atlas-display); }
.atlas-login__auth h1::after { content:''; height:1px; flex:1; background:var(--atlas-line); }
.atlas-login__auth footer { display:flex; justify-content:center; gap:9px; margin-top:8px; color:var(--atlas-muted); }
.atlas-login__roles { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
.atlas-login__roles button {
  display:flex; align-items:center; justify-content:center; gap:13px;
  min-width:0; min-height:86px; padding:14px 8px;
  color:inherit; background:#fffdf8bd; border:1px solid var(--atlas-line); border-radius:11px;
}
.atlas-login__roles button[aria-pressed=true] { color:#f9f8ed; background:#1b5147; border-color:#1b5147; box-shadow:0 5px 15px #0e362615; }
.atlas-login__roles button[aria-pressed=true] svg { color:#a7e3c6; }
.atlas-login__roles button:not(:disabled,[aria-pressed=true]):hover { border-color:#6b9786; }
.atlas-login__roles strong { display:block; font-weight:650; font-size:18px; }
.atlas-login__roles small { display:block; margin-top:3px; opacity:.8; }
.atlas-login__roles small,.atlas-login__form>small,.atlas-login__auth footer { font-size:14px; line-height:1.6; }

.atlas-login__form { display:grid; gap:10px; }
.atlas-login__form label { font-size:16px; font-weight:650; margin-top:8px; }
.atlas-login__form label small { color:var(--status-warning); margin-left:10px; font-size:14px; }
.atlas-login__form>small { color:var(--atlas-muted); }
.atlas-input {
  display:flex; align-items:center; gap:14px; padding:0 15px; min-height:54px;
  color:#44695e; background:#fffefa; border:1px solid #bfcbc1; border-radius:9px;
}
.atlas-input:focus-within { outline:2px solid var(--action-focus); outline-offset:2px; }
.atlas-input>svg { flex:none; }
.atlas-input input { width:100%; min-width:0; border:0; outline:0; background:transparent; box-shadow:none; padding:14px 0; color:#193b31; font-size:16px; }
.atlas-input button { display:grid; place-items:center; min-width:44px; min-height:44px; border:0; background:none; color:inherit; }
.atlas-login__submit {
  display:flex; justify-content:center; align-items:center; gap:20px; min-height:58px; margin-top:20px;
  background:#1b5147; color:#fff; border:0; border-radius:9px; font-size:19px; font-weight:650;
}
button.atlas-login__submit:hover { background:#133c33; }
.atlas-login__progress { padding:8px 18px; }
.atlas-login__progress .entry-progress { gap:7px; }
.atlas-error { background:#f8e4de; padding:12px; color:#8b3223; border-radius:4px; margin:4px 0; font-size:14px; }

@media(min-width:901px) {
  .atlas-login__auth header { margin-bottom:30px; }
}
@media(max-width:1366px) {
  .atlas-login__scene { padding-top:50px; }
  .atlas-login__brand { gap:18px; }
}
@media(max-width:800px) {
  .atlas-login { grid-template-columns:1fr; }
  .atlas-login__scene { min-height:0; padding:24px 16px 16px; }
  .atlas-login__brand strong { font-size:34px; }
  .atlas-login__brand span { letter-spacing:.04em; }
  .atlas-login__auth { padding:30px 24px; }
  .atlas-login__roles button { flex-wrap:wrap; text-align:center; gap:7px; }
  .atlas-login__roles strong { font-size:16px; }
}
</style>
