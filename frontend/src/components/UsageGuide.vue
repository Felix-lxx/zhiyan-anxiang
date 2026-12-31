<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import AppIcon from './AppIcon.vue'
import ScenePlate from './ScenePlate.vue'
import { useReveal } from '../composables/workspaceMotion'

const images = {
  responder: '/assets/exhibits/responder.webp',
  drawing: '/assets/exhibits/drawing-table.webp',
  community: '/assets/guide-community.webp',
  drill: '/assets/guide-drill.webp',
  patrol: '/assets/atlas-patrol.png',
  kitchen: '/assets/atlas-kitchen-night.webp',
  dispatch: '/assets/guide-dispatch.webp',
  review: '/assets/guide-review.webp',
}
const destinations = {
  home: ['打开演练首页', '/projects'],
  tour: ['进入三维漫游', '/tour'],
  map: ['打开社区管理', '/projects?section=communities'],
  knowledge: ['查阅知识与预案', '/projects?section=knowledge'],
  history: ['打开复盘记录', '/projects?section=history'],
} as const
type Topic = {
  name: string
  title: string
  image: keyof typeof images
  link: keyof typeof destinations
  steps: [string, string][]
}

const topics: Topic[] = [
  {
    name: '启动与登录', title: '开始第一次演练', image: 'community', link: 'home',
    steps: [
      ['启动系统', '双击项目目录里的 start.cmd，保持启动窗口打开。工作台就绪后，浏览器会自动打开。'],
      ['选择身份', '导演选「总控导演」并用账号登录。参演成员选「参演处置」，输入导演分享的加入码。'],
      ['进入现场', '在首页选择已发布的场景，点「进入演练」。核对训练简报、人员和资源后点「开始演练」。'],
      ['继续上次', '回到首页点「继续训练」，或在「复盘记录」中找到未结束的场次。离开前如需停止计时，先暂停演练。'],
      ['加载超时', '先检查启动窗口里的提示。服务就绪后，在页面重试或重新登录。'],
    ],
  },
  {
    name: '三维漫游', title: '查看小区与厨房', image: 'kitchen', link: 'tour',
    steps: [
      ['切换场景', '从左栏打开「三维漫游」。在右上角切换「小区场景」和「厨房火灾」。'],
      ['转向与缩放', '按住鼠标左键拖动转向，右键拖动平移。用滚轮或双指缩放。'],
      ['车辆跟拍', '按 0 看消防车，T 展开或收回云梯。按 1 跟随巡逻车，G 发射探测波。手机可在「操作说明」里点按键位。点「小区场景」返回鸟瞰。'],
      ['自由移动', '按 F 切换自由视角。用 W、A、S、D 移动，Q 下降，E 上升，按住 Shift 加速。'],
      ['重置与暂停', '点右下角「操作说明」，可重置视角、暂停或继续动态。点右上角「×」或按 Esc 收起面板。'],
      ['退出漫游', '点左上角「返回工作台」，或在说明收起时按 Esc 退出。漫游不计入演练成绩。'],
    ],
  },
  {
    name: '固定场景', title: '准备充电棚或住宅厨房火灾', image: 'drill', link: 'home',
    steps: [
      ['社区底图', '在首页选好案例，打开「场景准备」。核对住宅楼、充电棚和路网，缺少对象时点「打开地图编辑器」。'],
      ['人员与出口', '设置参演人数、重点人员和南侧通道状态，核对可用出口。'],
      ['火源与烟气', '充电棚案例选起火车棚。住宅厨房案例选楼栋、楼层、厨房和初始房门状态，再预览火点。'],
      ['处置任务', '核对任务触发条件、责任角色和时限。出现缺项提示时，按提示补齐任务。'],
      ['校验与发布', '保存并检查，按校验结果返回对应步骤修正。通过后点「发布当前版本」，再创建演练场次。'],
    ],
  },
  {
    name: '自定义巡检', title: '新建或继续编辑存档', image: 'patrol', link: 'home',
    steps: [
      ['新建存档', '在首页选「自定义巡检」，填名称，选「沿用社区底图」或「空白地图」，点「新建存档」。'],
      ['继续编辑', '「继续编辑」按最近修改时间排序。看地图缩略图和布置数量，点整行打开存档。每份存档的地图单独保存，改动不会覆盖原社区底图或已创建的演练。'],
      ['地图与人员', '第一步画路、放楼和设施。第二步拖入老人、出口和集合点。选「指定疏散路线」，依次点路口，最后点出口。'],
      ['险情与任务', '第三步放起火点或封路。第四步填写巡检内容、位置和时限，点「添加巡检任务」。如需中途发生险情，拖入事件并设触发秒数。'],
      ['保存与发布', '地图即时保存。人员、险情和任务改好后点「保存」。可点「查看三维场景」检查位置。第五步「校验并发布」后点「开始演练」。'],
      ['现场布置', '运行或暂停时，点顶栏「现场布置」添加火点、老人、封路或突发事件。再点一次返回观察。手机上按钮显示为「布置」。'],
    ],
  },
  {
    name: '地图与改错', title: '拖放设施、连路和撤销', image: 'drawing', link: 'map',
    steps: [
      ['选择地图', '要改公共底图，从「社区管理」点「编辑地图」。只改某份存档，从「自定义巡检」打开存档，进入「社区地图」。'],
      ['放置对象', '将住宅楼、充电棚、消火栓或消防站拖到图上。拖动可调整位置。修改名称和尺寸后点「保存对象属性」。'],
      ['绘制道路', '用「连放路口」依次点地图，路口自动相连。也可用「画道路」按住拖画，或用「连接两点」点两个已有路口。'],
      ['调整路线', '按 Esc 退出工具，再拖动路口。需要转弯时选路段，点「插入拐点」。先查看「规划检查」，再到第二步设置疏散出口。'],
      ['纠正误操作', '选中对象按 Delete，或用「擦除」点错画的路段。当前编辑中可用 Ctrl+Z 撤销、Ctrl+Y 重做。删除路口前先核对相连道路。'],
    ],
  },
  {
    name: '巡检与任务', title: '发现隐患并提交证据', image: 'responder', link: 'home',
    steps: [
      ['设置盲巡', '从「自定义巡检」入口点「盲巡训练」。在「隐患与巡检」选点，设置巡检路线和探测条件，校验并发布。'],
      ['查看任务', '开演后观察巡检车进度。在「当前任务」查看隐患位置、责任人和剩余时间。漏检起火后按新增任务继续处置。'],
      ['安排人员', '在「处置任务」中分配给在线成员。单人练习可选「总控代办此任务」。多人协作从「手机参演」生成邀请。'],
      ['完成核验', '接收后点「回执已到达目标」。按任务要求报告动作完成，填写操作和结果，再点「提交核验证据」。'],
      ['任务超时', '查看未完成原因。标为「可补救」的任务仍能核验，补交不会恢复按时完成的分数。'],
    ],
  },
  {
    name: '双车调度', title: '从发车到到场处置', image: 'drill', link: 'knowledge',
    steps: [
      ['下达指令', '在现场打开「车辆调度与到场处置」，选车辆和到场位置，点「预览到场路线」，核对后确认发车。'],
      ['检查进度', '分别查看两辆车的受理、出发和到场状态。点「定位车辆」核对位置。到场后还要执行处置。'],
      ['道路受阻', '查看受阻原因，点「重算路线」。仍然不通时，改选可达路口，或按演练情景复通道路。'],
      ['消防车', '切到「供水与喷水」，核对水源和火点。点「预览喷水处置」并确认，观察处置进度与火情变化。'],
      ['救护车', '先清点符合接运条件的人员。救护车到同侧出口后，在「接运与移交」选择人员。接运后驶向另一出口，完成医疗移交。'],
    ],
  },
  {
    name: '疏散与清点', title: '查找未到人员并核验到场', image: 'dispatch', link: 'home',
    steps: [
      ['查看名单', '打开「集合清点」，对照到场、已清点和待核验人数。到场后还需逐人核对。'],
      ['定位人员', '展开「尚未到场」名单，定位居民。遇到路线受阻或老人等待接应时，点「安排分流与重点护送」。'],
      ['排查受阻', '检查可用出口、封路和火点。楼内受阻时查看所在楼层的烟气、房门和楼梯状态，再预览疏散路线。'],
      ['确认清点', '演练运行时，核对到场人员的身份和状态，逐人勾选后确认。未到场的人保留在待查名单。'],
      ['核对遗留', '清点后返回「当前任务」，核对火情控制、任务证据和在途车辆。'],
    ],
  },
  {
    name: '结束与复盘', title: '从失分证据到下一轮训练', image: 'review', link: 'history',
    steps: [
      ['结束前核对', '点「结束演练」，分开检查人员撤离、集合清点、任务核验和火情控制。还有事项可处理时，返回现场。'],
      ['提前结束', '确认「结束并评分」后，本场结果冻结。未完成事项会保留在记录中，得分不代表处置全部完成。'],
      ['定位证据', '在「复盘记录」点「查看复盘」，选一项失分，查看关联事件及发生时刻。拖动时间轴核对当时的位置和指令。专业结论未生成时，仍可查看评分与证据，或点「重试分析」。'],
      ['比较方案', '在有分支功能的场次，将回放停到关键指令前，点「创建决策分支」，只更换一项决策，再用「双世界比较」看差异。'],
      ['再次训练', '点「再练一轮」，针对上次遗漏重新处置。结束后用「对比两轮结果」核对清点、任务和得分是否改善。'],
    ],
  },
]
const selected = ref(0)
useReveal(selected,['.guide-art h2','.guide-actions li'],'right')
const panel = ref<HTMLElement>()
const current = computed(() => topics[selected.value] ?? topics[0]!)
const destination = computed(() => destinations[current.value.link])
function choose(index: number) {
  if (topics[index]) selected.value = index
}
async function turn(index: number) {
  choose(index)
  await nextTick()
  panel.value?.focus({ preventScroll: true })
  if (panel.value && panel.value.getBoundingClientRect().top < 0) {
    panel.value.scrollIntoView({ block: 'start' })
  }
}
</script>

<template>
  <section class="home-view home-guide-page" aria-labelledby="guide-view-title">
    <header class="guide-heading">
      <h1 id="guide-view-title" tabindex="-1">使用说明</h1>
      <RouterLink :to="destination[1]" class="guide-action">{{ destination[0] }}<AppIcon name="arrowRight" :size="18" /></RouterLink>
    </header>
    <div class="guide-layout">
      <nav class="guide-index" aria-label="使用说明目录">
        <button v-for="(topic, i) in topics" :key="topic.name" type="button"
          :aria-current="selected === i ? 'step' : undefined" aria-controls="guide-article" @click="choose(i)">
          <span aria-hidden="true">{{ String(i + 1).padStart(2, '0') }}</span>{{ topic.name }}
          <AppIcon name="chevron" :size="16" />
        </button>
      </nav>
      <label class="guide-picker">
        <span>目录</span>
        <select :value="selected" @change="choose(Number(($event.target as HTMLSelectElement).value))">
          <option v-for="(topic, i) in topics" :key="topic.name" :value="i">{{i + 1}} · {{topic.name}}</option>
        </select>
      </label>
      <article id="guide-article" ref="panel" class="guide-article" aria-labelledby="guide-topic" tabindex="-1">
        <header class="guide-art">
          <ScenePlate :src="images[current.image]" alt="" effect="chapter" :position=".61"/>
          <div class="guide-chapter">
            <span>{{String(selected+1).padStart(2,'0')}} / {{String(topics.length).padStart(2,'0')}}</span>
            <h2 id="guide-topic" aria-live="polite">{{ current.title }}</h2>
          </div>
          <div class="guide-track" aria-hidden="true"><i :style="{width:(selected+1)/topics.length*100+'%'}"/></div>
        </header>
        <ol class="guide-actions" :key="selected">
          <li v-for="[label, text] in current.steps" :key="label"><strong>{{label}}</strong><span>{{text}}</span></li>
        </ol>
        <footer>
          <button type="button" :disabled="!selected" @click="turn(selected - 1)"><AppIcon name="back" :size="18"/>上一节</button>
          <button v-if="selected < topics.length - 1" type="button" @click="turn(selected + 1)">下一节 · {{topics[selected + 1]?.name}}<AppIcon name="arrowRight" :size="18"/></button>
          <RouterLink v-else to="/projects">回到演练首页<AppIcon name="arrowRight" :size="18"/></RouterLink>
        </footer>
      </article>
    </div>
  </section>
</template>

<style scoped>
.home-guide-page { color:var(--text-primary); font-size:var(--ui-body-size); }
.guide-heading { display:flex; gap:10px; align-items:center; justify-content:space-between; flex-wrap:wrap; margin-bottom:16px; }
.guide-heading h1 { margin:0; font:700 clamp(26px,2.6vw,42px)/1.3 var(--atlas-display); }
.guide-action,.guide-article footer :is(a,button) { display:inline-flex; align-items:center; justify-content:center; gap:8px; min-height:42px; padding:6px 14px; border:1px solid var(--border-default); border-radius:var(--radius-sm); background:var(--surface-panel); color:var(--action-primary); text-decoration:none; font-size:var(--ui-label-size); font-weight:600; }
.guide-action:hover,.guide-article footer :is(a,button:enabled):hover { background:var(--color-brand-100); }
.guide-layout { display:grid; grid-template-columns:var(--workspace-grid); gap:var(--workspace-gap); align-items:start; }
.guide-index { display:grid; grid-column:span 3; min-width:0; gap:4px; }
.guide-index button { display:flex; align-items:center; gap:clamp(10px,1vw,20px); min-height:clamp(50px,6.5vh,78px); width:100%; text-align:left; background:none; color:var(--text-primary); border:0; border-radius:var(--radius-sm); padding:8px clamp(10px,1.3vw,24px); font-size:clamp(var(--ui-body-size),1.1vw,20px); font-weight:600; }
.guide-index button span { color:var(--text-secondary); font:500 .88em/1.2 var(--atlas-display); font-variant-numeric:tabular-nums; }
.guide-index button svg { margin-left:auto; transform:rotate(-90deg); opacity:.6; }
.guide-index button:hover { background:var(--surface-panel); }
.guide-index button[aria-current] { background:var(--action-primary); color:var(--surface-panel); }
.guide-index button[aria-current] span,.guide-index button[aria-current] svg { color:inherit; opacity:1; }
.guide-picker { display:none; }
.guide-article { grid-column:span 9; min-width:0; overflow:hidden; background:var(--surface-panel); border:1px solid var(--border-default); border-radius:var(--radius-md); scroll-margin-block:12px; }
.guide-article:focus { outline:none; }
.guide-art { display:flex; align-items:flex-end; position:relative; isolation:isolate; padding:clamp(16px,1.7vw,32px); min-height:clamp(138px,20vh,272px); overflow:hidden; background:var(--atlas-green); }
.guide-art .scene-plate,.guide-art::after { position:absolute; inset:0; width:100%; height:100%; z-index:-1; }
.guide-chapter>span { display:block; color:#e3efdc; font-weight:600; font-size:14px; letter-spacing:.12em; margin-bottom:8px; }
.guide-track { position:absolute; inset:auto 0 0; height:4px; background:#0a2d2670; }
.guide-track i { display:block; height:100%; background:#afe5c2; }
@media(prefers-reduced-motion:no-preference){ :root:not([data-reduce-motion=true]) .guide-track i { transition:width .5s var(--atlas-ease); } }
.guide-art::after { content:''; background:linear-gradient(0deg,rgb(3 24 19 / 84%),transparent 83%),linear-gradient(95deg,rgb(5 22 16 / 30%),transparent 70%); }
.guide-art h2 { font:700 clamp(22px,1.75vw,32px)/1.45 var(--atlas-display); color:var(--surface-panel); margin:0; text-wrap:balance; }
.guide-actions { margin:0; list-style:none; padding:0 clamp(16px,1.7vw,32px); }
.guide-actions li { display:grid; grid-template-columns:6em 1fr; align-items:baseline; column-gap:12px; padding:clamp(10px,1.5vh,20px) 0; line-height:1.7; }
.guide-actions li+li { border-top:1px solid var(--atlas-line); }
.guide-actions strong { font-weight:650; color:var(--action-primary); }
.guide-actions span { overflow-wrap:anywhere; }
.guide-article footer { display:flex; justify-content:space-between; gap:8px; flex-wrap:wrap; padding:10px clamp(14px,1.6vw,32px) 16px; align-items:center; }
.guide-article footer button:disabled { opacity:.45; cursor:default; }
.guide-article footer :is(button,a):last-child { background:var(--action-primary); border-color:transparent; color:white; }
.guide-article footer :is(button,a):last-child:hover { background:var(--action-primary-hover); }
.home-guide-page :is(a,button,select):focus-visible { outline:3px solid var(--action-focus); outline-offset:2px; }
@media (min-width:901px) and (max-width:1100px) {
  .guide-index { grid-column:span 4; }
  .guide-article { grid-column:span 8; }
}
@media (max-width:900px) {
  .guide-index { display:none; }
  .guide-picker { grid-column:1/-1; display:flex; gap:12px; align-items:center; font-weight:600; }
  .guide-picker select { flex:1; min-width:0; min-height:44px; padding:8px; border:1px solid var(--border-default); border-radius:var(--radius-sm); background:var(--surface-panel); color:inherit; font-size:inherit; }
  .guide-article { grid-column:1/-1; }
  .guide-heading { gap:8px; }
}
@media (max-width:680px) {
  .guide-art { min-height:130px; }
  .guide-actions li { grid-template-columns:1fr; gap:3px; }
  .guide-article footer :is(button,a) { padding-inline:10px; gap:5px; }
}
@media (prefers-reduced-motion:no-preference) {
  html:not([data-reduce-motion="true"]) .guide-actions { animation:guide-in .22s var(--ease-out); }
  html:not([data-reduce-motion="true"]) .guide-art img { animation:guide-in .3s var(--ease-out); }
  .guide-index button { transition:color .15s,background-color .15s; }
}
@keyframes guide-in {
  from { opacity:0; transform:translateY(4px); }
  to { opacity:1; transform:translateY(0); }
}
</style>
