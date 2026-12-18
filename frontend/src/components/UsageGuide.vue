<script setup lang="ts">
import { computed, ref } from 'vue'
import AppIcon from './AppIcon.vue'

const steps = [
  {
    title: '准备社区地图',
    description: '在「社区管理」中选择或新建社区。点击「编辑地图」，标出楼栋、道路、消防设施和集合点后保存。',
    image: '/assets/guide-community.webp',
    alt: '社区入口通向住宅楼和中心广场，路旁设有消火栓和充电棚',
    caption: '社区道路与集合点',
    action: '打开社区管理',
    to: '/projects?section=communities',
  },
  {
    title: '选择案例并进入演练',
    description: '在「演练首页」选择充电棚或住宅厨房火灾。核对起火点、人数和出口后，点击「进入演练」。',
    image: '/assets/guide-drill.webp',
    alt: '夜间住宅楼旁的充电棚内，一辆电动自行车起火冒烟',
    caption: '夜间充电棚火灾',
    action: '前往演练首页',
    to: '/projects',
  },
  {
    title: '在三维现场下达指令',
    description: '点选居民、道路或机器人，查看路线和风险。确认疏散、封路或调度指令后，查看任务回执。',
    image: '/assets/guide-dispatch.webp',
    alt: '社区工作人员在门岗前引导居民离开，巡检机器人跟随队伍',
    caption: '居民疏散与机器人调度',
    action: '查阅知识与预案',
    to: '/projects?section=knowledge',
  },
  {
    title: '回放并比较结果',
    description: '在「复盘记录」中找到场次，点击「查看复盘」。沿时间轴回看指令，核对拥堵、烟气暴露和集合清点结果。',
    image: '/assets/guide-review.webp',
    alt: '社区工作人员在屏幕上对照两条通往不同出口的疏散路线',
    caption: '两条疏散路线对比',
    action: '打开复盘记录',
    to: '/projects?section=history',
  },
] as const

const selected = ref(0)
const current = computed(() => steps[selected.value] ?? steps[0])
</script>

<template>
  <section class="home-view home-guide-page" aria-labelledby="guide-view-title">
    <header class="guide-heading">
      <h1 id="guide-view-title" tabindex="-1">使用说明</h1>
      <p>从社区建模到复盘，四步完成一次消防演练。</p>
    </header>
    <div class="guide-layout">
      <ol class="guide-steps">
        <li v-for="(step, index) in steps" :key="step.image" :class="{ 'is-selected': selected === index }">
          <img class="guide-inline" :src="step.image" :alt="step.alt" width="1586" height="992" loading="lazy" />
          <span class="guide-index" aria-hidden="true">{{ index + 1 }}</span>
          <div>
            <h2>
              <button type="button" :aria-pressed="selected === index" aria-controls="guide-scene" @click="selected = index">
                {{ step.title }}<AppIcon name="chevron" :size="18" />
              </button>
              <span class="guide-inline">{{ step.title }}</span>
            </h2>
            <p>{{ step.description }}</p>
            <RouterLink class="guide-inline entry-link" :to="step.to">{{ step.action }}<AppIcon name="arrowRight" :size="17" /></RouterLink>
          </div>
        </li>
      </ol>
      <div class="guide-gallery">
        <figure id="guide-scene" aria-live="polite">
          <img :src="current.image" :alt="current.alt" width="1586" height="992" />
          <figcaption>
            <span><AppIcon name="target" :size="17" />场景示意 · {{ selected + 1 }} / {{ steps.length }}</span>
            <strong>{{ current.caption }}</strong>
            <RouterLink :to="current.to">{{ current.action }}<AppIcon name="arrowRight" :size="18" /></RouterLink>
          </figcaption>
        </figure>
        <div class="guide-thumbnails" role="group" aria-label="切换步骤配图">
          <button v-for="(step, index) in steps" :key="step.image" type="button" :aria-label="'查看' + step.caption + '示意图'"
            :aria-pressed="selected === index" aria-controls="guide-scene" @click="selected = index">
            <img :src="step.image" width="1586" height="992" alt="" />
            <AppIcon v-if="selected === index" name="check" :size="20" />
          </button>
        </div>
      </div>
    </div>
    <aside class="guide-tip">
      <AppIcon name="split" :size="22" />
      <h2>复盘练习</h2>
      <p>把回放停在分配出口前，从这一刻创建分支。只更换疏散出口，再看哪条路线排队更短、到达集合点的人更多。</p>
    </aside>
  </section>
</template>

<style scoped>
.home-guide-page { font-size:var(--ui-body-size); }
.guide-heading { display:flex; gap:8px 24px; flex-wrap:wrap; align-items:center; margin-bottom:24px; }
.guide-heading h1 { font:700 clamp(28px,2.4vw,38px)/1.4 var(--atlas-display); }
.guide-heading p,.guide-steps p { color:var(--text-secondary); line-height:1.75; }
.guide-layout { display:grid; grid-template-columns:minmax(0, 46fr) minmax(0, 54fr); gap:clamp(24px,2.5vw,48px); }
.guide-steps { display:grid; list-style:none; padding:0; margin:0; border-block:1px solid var(--atlas-line); }
.guide-steps li { position:relative; display:grid; grid-template-columns:auto 1fr; align-content:center; gap:16px; padding:18px clamp(12px,1.2vw,24px); }
.guide-steps li + li { border-top:1px solid var(--atlas-line); }
@media (min-width:1101px) {
  .guide-steps li:not(.is-selected):hover { background:var(--surface-panel); }
  .guide-steps .is-selected { background:var(--color-brand-100); box-shadow:inset 3px 0 var(--action-primary); }
}
.guide-index { display:grid; place-items:center; width:32px; height:32px; color:var(--action-primary); font-weight:600; border:1px solid var(--border-default); border-radius:50%; }
.is-selected .guide-index { background:var(--action-primary); color:white; border-color:var(--action-primary); }
.guide-steps h2 { font-size:clamp(19px,1.3vw,23px); line-height:1.5; }
.guide-steps button { display:flex; gap:8px; align-items:center; justify-content:space-between; min-height:32px; width:100%; padding:0; background:none; border:0; color:inherit; text-align:left; }
.guide-steps button::after { content:''; position:absolute; inset:0; }
.guide-steps button svg { color:var(--action-primary); transform:rotate(-90deg); }
.guide-steps p { margin-top:6px; }
.guide-gallery { display:grid; grid-template-rows:1fr auto; gap:16px; }
.guide-gallery figure { position:relative; margin:0; overflow:hidden; border-radius:var(--radius-sm); background:var(--atlas-green); }
.guide-gallery img { display:block; width:100%; height:100%; object-fit:cover; }
.guide-gallery figure > img { position:absolute; inset:0; }
.guide-gallery figure::before { content:''; display:block; aspect-ratio:16/10; }
.guide-gallery figcaption { position:absolute; inset:0; display:flex; align-items:flex-end; justify-content:space-between; gap:12px; padding:clamp(16px,1.5vw,28px); color:white; background:linear-gradient(transparent 55%,rgb(3 20 16 / 88%)); }
.guide-gallery figcaption span { position:absolute; top:16px; left:16px; display:flex; gap:8px; align-items:center; background:rgb(5 25 20 / 84%); border:1px solid rgb(255 255 255 / 32%); border-radius:4px; padding:7px 12px; font-size:var(--ui-meta-size); font-variant-numeric:tabular-nums; }
.guide-gallery strong { font:700 clamp(20px,1.55vw,28px)/1.5 var(--atlas-display); padding-bottom:3px; }
.guide-gallery a { display:inline-flex; align-items:center; gap:10px; min-height:44px; padding:8px 16px; background:var(--atlas-paper); color:var(--atlas-green); font-weight:600; white-space:nowrap; text-decoration:none; border-radius:var(--radius-sm); }
.guide-gallery a:hover { background:var(--color-brand-100); }
.guide-thumbnails { display:grid; grid-template-columns:repeat(4,1fr); gap:14px; }
.guide-thumbnails button { position:relative; padding:0; aspect-ratio:1.85; border:none; border-radius:6px; background:var(--atlas-green); }
.guide-thumbnails img { position:absolute; inset:0; border-radius:inherit; }
.guide-thumbnails button:hover img { opacity:.8; }
.guide-thumbnails button[aria-pressed=true] { outline:2px solid var(--action-primary); outline-offset:3px; }
.guide-thumbnails button:focus-visible { outline:3px solid var(--atlas-orange); outline-offset:3px; }
.guide-thumbnails svg { position:absolute; bottom:6px; right:6px; border-radius:50%; padding:3px; background:var(--surface-panel); color:var(--atlas-green); }
.guide-tip { display:flex; align-items:baseline; gap:12px; margin-top:28px; padding:18px 20px; color:var(--atlas-green); background:color-mix(in srgb,var(--color-brand-100) 55%,var(--atlas-paper)); border-radius:var(--radius-sm); }
.guide-tip svg { align-self:center; }
.guide-tip h2 { flex:none; font-size:1.08em; }
.guide-tip p { line-height:1.75; }
.guide-steps .guide-inline { display:none; }
@media (min-width:1101px) and (max-width:1400px) {
  .guide-steps li { padding-block:12px; gap:12px; }
  .guide-steps p { line-height:1.6; }
  .guide-gallery { position:sticky; top:20px; max-height:41vw; }
}
@media (max-width:1100px) {
  .guide-layout { display:block; }
  .guide-gallery,.guide-steps button { display:none; }
  .guide-steps { grid-template-columns:repeat(2,minmax(0,1fr)); gap:28px 24px; border:none; }
  .guide-steps li,.guide-steps li + li { padding:0; border:none; gap:12px; align-content:start; }
  .guide-steps .guide-inline { display:block; }
  .guide-steps img { grid-column:1/-1; width:100%; height:auto; border-radius:var(--radius-sm); }
  .guide-steps .entry-link { display:inline-flex; gap:8px; padding-inline:0; margin-top:4px; }
  .guide-index { background:var(--action-primary); color:white; border-color:var(--action-primary); }
  .guide-tip { display:grid; grid-template-columns:auto 1fr; gap:6px 10px; }
  .guide-tip p { grid-column:1/-1; }
}
@media (max-width:730px) {
  .guide-steps { grid-template-columns:1fr; gap:20px; }
  .guide-heading { margin-bottom:18px; }
}
</style>
