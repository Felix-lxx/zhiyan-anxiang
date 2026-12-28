<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AppIcon from './AppIcon.vue'

const dialog = ref<HTMLDialogElement>()
const key = 'patrol-guide-v1'
function open() {
  dialog.value?.showModal()
  dialog.value?.querySelector('article')?.scrollTo(0, 0)
}
function remember() {
  try { localStorage.setItem(key, 'read') } catch { /* Storage may be disabled. */ }
}
onMounted(() => {
  try { if (localStorage.getItem(key)) return } catch { /* Still show the guide. */ }
  open()
})
</script>

<template>
  <button class="secondary-button guide-link" type="button" @click="open"><AppIcon name="help" :size="18"/>巡检操作指南</button>
  <Teleport to="body">
    <dialog ref="dialog" aria-labelledby="patrol-guide-title" @close="remember">
      <header><h2 id="patrol-guide-title">自定义巡检操作指南</h2><button type="button" autofocus @click="dialog?.close()">关闭</button></header>
      <article tabindex="0">
        <p>第一次可以从单车、单个电气故障开始。先让车辆在起火前发现隐患，再练习封路或多车巡检。</p>
        <ol>
          <li><h3>创建场景草稿</h3>在「场景准备」选「新建场景 → 自定义巡检」，输入 2–120 个字的名称，如“北侧路口巡检”，点「创建场景草稿」。已有草稿可直接进入「隐患与巡检」。底图需要住宅楼和连通道路。</li>
          <li><h3>标出隐患</h3>在空白草稿上点「试用入门示例」，系统将填入起点、巡检点和电气故障并自动试算。也可在二维图上手动点击起点路口旁的空地。看到菱形和 X、Y 坐标就选好了。也可手填 0–100 米内的坐标。车棚报警要选车棚，厨房要选住宅、楼层和房间。</li>
          <li><h3>选路线和巡检点</h3>入门示例用 1 辆车，按指定点顺序巡检。手动选点时，请在「巡检车起点」选择靠近隐患的路口。
            <dl>
              <dt>路网覆盖</dt><dd>遍历起点连通的可通行道路。勾选巡检点后会切换为指定点顺序巡检。</dd>
              <dt>指定点顺序巡检</dt><dd>至少选 1 个路口。首车按勾选顺序走最短可行路径，可上下调整顺序。只选起点时可能原地停留。</dd>
              <dt>循环巡检</dt><dd>按选点路线返回起点，反复巡检。留空则循环覆盖可达路网。</dd>
            </dl>
            首次不封路。勾选「初始封路」后车辆会绕行或跳过不可达点。检查二维图上的路线，必要时取消封路或更换起点。
          </li>
          <li><h3>试算探测条件</h3>默认车速 2 米/秒，半径 12 米，视场 360°，每 2 秒采样，连续 3 次命中才发现。默认无潜伏，开演后 120 秒起火，发现后有 60 秒处置。潜伏时间必须短于起火倒计时。
            <p>修改后自动试算。拖动「推演时刻」看车辆、路线和覆盖范围。若连续识别不足，靠近路线选点、降低车速或增加半径和时限。建筑会遮挡视线。仅在刻意训练漏检时允许不可观测点位。</p>
          </li>
          <li><h3>保存、校验并发布</h3>看到「试算完成」后点「保存场景参数」，确认显示已保存版本号。点「发布检查」进入「校验与发布」，也可用「保存并检查」一次完成这两步。校验未通过时按提示定位修改，保存后重新「运行完整性校验」。通过后点「发布当前版本」。</li>
          <li><h3>进入演练并核验</h3>看到「已发布」后点「进入演练」。若场次仍在等待，点「开始演练」。点「巡检」查看车辆采样。发现隐患后点「查看核查任务」。单人练习可点「总控代办此任务」，到位后点「回执已到达目标」。在处置窗口内填写至少 6 字的处置结果，条件满足后点「提交核验证据」。看到「隐患核验已完成」后点「结束巡检」，进入复盘。若超时起火，先确认警报，再按任务安排疏散、接应和清点。</li>
        </ol>
      </article>
      <footer><button type="button" class="primary-button" @click="dialog?.close()">知道了，开始配置</button></footer>
    </dialog>
  </Teleport>
</template>

<style scoped>
.guide-link{display:inline-flex;align-items:center;gap:6px;min-height:44px;margin-left:auto}
dialog{width:min(680px,94vw);max-height:90dvh;padding:0;border:0;border-radius:12px;background:#faf9f4;color:#203b34;box-shadow:0 18px 60px #0b201f44}
dialog[open]{display:flex;flex-direction:column}
dialog::backdrop{background:#0e241fc2}
header,footer{display:flex;align-items:center;justify-content:space-between;padding:12px 22px;border-bottom:1px solid #d9ded6}
footer{justify-content:flex-end;border-top:1px solid #d9ded6}
button{cursor:pointer;min-height:44px}
header button{font:inherit;color:inherit;border:0;background:none}
h2{font-size:21px;margin:0}
article{overflow:auto;overscroll-behavior:contain;padding:0 24px 18px;font-size:16px;line-height:1.75}
ol{padding-left:24px}
li::marker,dt{font-weight:700;color:#12624d}
h3{margin:18px 0 4px;font-size:18px}
dl{margin:12px 0;padding:10px 16px;background:#e9f1eb;border-radius:6px}
dd{margin:0 0 6px}
</style>
