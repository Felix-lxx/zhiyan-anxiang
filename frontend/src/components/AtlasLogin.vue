<script setup lang="ts">
import { ref } from 'vue'
import AppIcon from './AppIcon.vue'
import EntryProgress, { type EntryPhase } from './EntryProgress.vue'
defineProps<{ username: string; password: string; busy: boolean; phase: EntryPhase; error: string; status: string; detail: string; healthy: boolean; checking: boolean; unavailable: boolean }>()
const emit = defineEmits<{ 'update:username': [value: string]; 'update:password': [value: string]; login: []; join: [code: string]; check: [] }>()
const mode = ref<'director' | 'participant'>('director')
const reveal = ref(false), code = ref('')
function submit() { if (mode.value === 'participant') emit('join', code.value.trim()); else emit('login') }
</script>
<template>
  <main id="main-content" class="atlas-login">
    <section class="atlas-login__scene" aria-label="社区消防演练">
      <img class="atlas-login__image" src="/assets/atlas-community-night.png" alt="夜间社区消防演练场景效果图" fetchpriority="high" />
      <div class="atlas-login__brand"><img src="/assets/atlas-emblem.svg" class="atlas-login-mark" alt="" width="76" height="80"/><div><strong>智演安巷</strong><span>面向老旧小区消防治理的数字孪生与智能决策平台</span></div></div>
      <button class="atlas-health" type="button" aria-label="重新检查服务状态" :disabled="checking" @click="emit('check')" :title="detail"><i :data-healthy="healthy"></i><span role="status">{{ healthy ? '系统正常' : status }}<small v-if="!healthy">{{ checking ? '连接中' : '重新检查' }}</small></span></button>
    </section>
    <section class="atlas-login__auth" aria-labelledby="login-title">
      <header><h1 id="login-title">身份验证</h1></header>
      <div class="atlas-login__roles" role="group" aria-label="选择使用端"><button :disabled="busy" :aria-pressed="mode === 'director'" @click="mode = 'director'"><AppIcon name="command" :size="32" /><span><strong>总控导演</strong><small>账号登录</small></span></button><button :disabled="busy" :aria-pressed="mode === 'participant'" @click="mode = 'participant'"><AppIcon name="users" :size="32" /><span><strong>参演处置</strong><small>加入码参演</small></span></button></div>
      <form class="atlas-login__form" @submit.prevent="submit">
        <template v-if="mode === 'director'">
          <label for="username">账号</label><div class="atlas-input"><AppIcon name="person" /><input id="username" name="username" spellcheck="false" :value="username" @input="emit('update:username', ($event.target as HTMLInputElement).value)" autocomplete="username" placeholder="请输入账号" :disabled="busy" required maxlength="64" /></div>
          <label for="password">密码</label><div class="atlas-input"><AppIcon name="lock" /><input id="password" :value="password" @input="emit('update:password', ($event.target as HTMLInputElement).value)" :type="reveal ? 'text' : 'password'" autocomplete="current-password" placeholder="请输入密码" :disabled="busy" required maxlength="128" /><button type="button" :aria-label="reveal ? '隐藏密码' : '显示密码'" @click="reveal = !reveal"><AppIcon :name="reveal ? 'eyeOff' : 'eye'" /></button></div>
        </template>
        <template v-else>
        <label for="join-code">演练加入码</label><div class="atlas-input"><AppIcon name="phone" /><input id="join-code" v-model="code" placeholder="粘贴完整加入码…" maxlength="40" autocomplete="off" spellcheck="false" :required="mode === 'participant'" :disabled="busy" /></div><small>使用导演分享的 32 位加入码或参演链接</small>
        </template>
        <p v-if="error" class="atlas-error" role="alert">{{ error }}</p>
        <div v-if="busy" class="atlas-login__submit atlas-login__progress"><EntryProgress :phase="phase" /></div>
        <button v-else class="atlas-login__submit" type="submit" :disabled="unavailable"><span>{{ mode === 'participant' ? '加入演练' : '进入工作台' }}</span><AppIcon name="arrowRight" /></button>
      </form>
      <footer><AppIcon name="lock" :size="17" />本地部署</footer>
    </section>
  </main>
</template>
<style scoped>
.atlas-login{display:grid;grid-template-columns:61.5% 38.5%;min-height:100dvh;background:var(--atlas-paper);color:var(--atlas-ink)}.atlas-login__scene{position:relative;isolation:isolate;min-height:100dvh;padding:64px 6.5%;color:#f4f2e8;overflow:hidden}.atlas-login__image{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;z-index:-2}.atlas-login__scene:after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,#021512c7 0%,#03171375 35%,transparent 65%,#031512b3 100%);z-index:-1}.atlas-login__brand{display:flex;gap:28px;align-items:center}.atlas-login__brand>svg{color:#e3953e;flex-shrink:0}.atlas-login__brand strong{display:block;font-family:var(--atlas-display);font-size:clamp(40px,3.8vw,66px);letter-spacing:.08em;line-height:1.25}.atlas-login__brand span{display:block;margin-top:10px;font-size:clamp(15px,1.5vw,24px);letter-spacing:.12em}.atlas-login__features{margin-top:52px;display:grid;gap:24px}.atlas-login__features>div{display:flex;align-items:center;gap:26px}.atlas-login__features p{margin:0}.atlas-login__features strong{display:block;font-family:var(--atlas-display);font-size:21px}.atlas-login__features span{display:block;color:#d4d9d3;margin-top:8px;font-size:15px}.atlas-login__scene footer{position:absolute;bottom:32px;left:5%;font-size:12px;letter-spacing:.2em;display:flex;gap:24px}.atlas-login__scene footer span{border-inline:1px solid #bac6b7;padding-inline:24px}.atlas-login__auth{padding:clamp(40px,6.7vh,80px) clamp(30px,4vw,72px) 30px;display:flex;flex-direction:column;justify-content:center;gap:38px}.atlas-login__auth h1{font:700 clamp(34px,3vw,48px)/1.2 var(--atlas-display);margin:0;display:flex;align-items:center;gap:25px}.atlas-login__auth h1:after{content:'';height:1px;flex:1;background:var(--atlas-line)}.atlas-login__auth header p{font-size:13px;letter-spacing:.22em;color:var(--atlas-muted);margin:16px 0 0}.atlas-login__roles{display:grid;grid-template-columns:1fr 1fr;gap:10px}.atlas-login__roles button{display:flex;align-items:center;justify-content:center;gap:14px;border:1px solid var(--atlas-line);border-radius:4px;background:transparent;color:inherit;min-height:86px;padding:14px 8px}.atlas-login__roles button[aria-pressed=true]{background:var(--atlas-green);color:#f6f5ed}.atlas-login__roles strong,.atlas-login__roles small{display:block}.atlas-login__roles strong{font-size:20px}.atlas-login__roles small{font-size:12px;margin-top:7px;opacity:.8}.atlas-login__form{display:grid;gap:10px}.atlas-login__form label{font-weight:650;font-size:16px;margin-top:8px}.atlas-input{display:flex;align-items:center;gap:14px;border:1px solid #c4c8bf;border-radius:4px;padding:0 15px;background:#ffffff26;min-height:54px}.atlas-input:focus-within{outline:2px solid var(--action-focus);outline-offset:2px}.atlas-input input{width:100%;min-width:0;border:0;outline:0;background:transparent;box-shadow:none;padding:14px 0;color:inherit;font-size:16px}.atlas-input button{border:0;background:none;color:inherit;display:grid;place-items:center;min-width:32px;min-height:40px}.atlas-login__or{display:flex;align-items:center;gap:18px;margin:20px 0 10px;color:var(--atlas-muted)}.atlas-login__or:before,.atlas-login__or:after{content:'';height:1px;background:var(--atlas-line);flex:1}.atlas-login__form>small{color:var(--atlas-muted);font-size:12px}.atlas-login__submit{background:var(--atlas-green);color:#fff;border:0;border-radius:4px;display:flex;justify-content:center;align-items:center;gap:20px;min-height:58px;margin-top:20px;font-size:19px;font-weight:650}.atlas-login__submit:hover{background:#23523f}.atlas-login button:disabled{opacity:.5;cursor:not-allowed}.atlas-login__auth footer{display:flex;justify-content:center;gap:9px;color:var(--atlas-muted);font-size:13px}.atlas-error{background:#f8e4de;padding:12px;color:#8b3223;border-radius:4px;margin:4px 0;font-size:14px}.atlas-login button{cursor:pointer}@media(max-width:1366px){.atlas-login__auth{gap:24px}.atlas-login__scene{padding-top:50px}.atlas-login__features strong{font-size:18px}.atlas-login__brand{gap:18px}}@media(max-width:800px){.atlas-login{grid-template-columns:1fr}.atlas-login__scene{min-height:250px;padding:28px}.atlas-login__brand strong{font-size:34px}.atlas-login__brand>svg{width:48px;height:48px}.atlas-login__features,.atlas-login__scene footer{display:none}.atlas-login__auth{padding:30px 24px;gap:24px}.atlas-login__auth header p{letter-spacing:.1em}.atlas-login__roles strong{font-size:17px}.atlas-login__roles button{gap:9px}}
</style>
<style scoped>
/* Use the scene's free space so the status never overlaps the brand. */
.atlas-login__scene { display:flex; flex-direction:column; gap:28px; padding-bottom:22px; padding-right:22px; }
.atlas-login__brand { min-width:0; padding-right:4%; }
.atlas-login__brand>div { min-width:0; overflow-wrap:anywhere; }
.atlas-health {
  display:inline-flex; align-items:center; align-self:flex-end; gap:8px; flex:none;
  margin-top:auto; padding:7px 12px; min-height:34px;
  width:max-content; max-width:100%; border:0; border-radius:20px; font:inherit;
  font-size:13px; line-height:1.45; color:#f7f8f6; background:#061e19ce;
}
.atlas-health i { width:8px; height:8px; border-radius:50%; background:#ecb35c; }
.atlas-health i[data-healthy=true] { background:#46d68c; }
.atlas-health small { margin-left:8px; color:#e2eee9; }
.atlas-health:focus-visible { outline:2px solid white; outline-offset:3px; }
.atlas-login__auth { justify-content:center; }
.atlas-login__progress { padding:8px 18px; }
.atlas-login__progress .entry-progress { gap:7px; }
.atlas-login__auth>:is(header,.atlas-login__roles,.atlas-login__form,footer){width:100%;max-width:510px;align-self:center}
.atlas-login__auth footer { margin-top:24px; }

@media(min-width:901px){
  .atlas-login__scene{position:relative}
  .atlas-login__auth { padding-block:clamp(28px,6vh,72px); }
  .atlas-login__auth header { margin-bottom:30px }
  .atlas-login__brand span{line-height:1.65}
}
.atlas-login__scene footer { position:static; margin-top:auto; flex-wrap:wrap; gap:16px; }
.atlas-health small,.atlas-login__roles small,.atlas-login__form>small,.atlas-login__auth footer { font-size:14px; line-height:1.5; }
.atlas-input button { min-width:44px; min-height:44px; }
.atlas-login__roles button { min-width:0; }
@media(max-width:800px) {
  .atlas-login__scene { min-height:0; gap:20px; padding:28px 16px 14px 28px; }
  .atlas-login__scene footer { display:none; }
  .atlas-login__brand span { letter-spacing:.04em; }
  .atlas-login__roles button { flex-wrap:wrap; text-align:center; }
}
</style>
