<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import DigitalTwinArena from './DigitalTwinArena.vue'
import type {PointM} from '../domain/patrol'

const props = withDefaults(defineProps<{
  simulation: Record<string, unknown> | null
  loading?: boolean
  error?: string
  minute?: number
  draft?: boolean
  fireLevel?: string
  smokeLevel?: string
  riskLevel?: string
  compact?: boolean
  fireSourceSelection?: { enabled: boolean; selectedId: string; eligibleIds: string[] }
  selectedSourceName?: string
  roomSelection?:boolean
  groundSelection?:boolean
  facilityIds?:string[]
  placementPoints?:PointM[]
  setupGuide?:string
  atSeconds?:number
}>(), { loading: false, error: '', minute: 0, draft: false, fireLevel: '—', smokeLevel: '—', riskLevel: '—', compact: false })
const emit = defineEmits<{ fireSourcePick: [objectId: string]; fireRoomPick:[value:{floor:number;room:string}];groundPick:[point:PointM] }>()

type ArenaSimulation = NonNullable<InstanceType<typeof DigitalTwinArena>['$props']['simulation']>
const arena = ref<InstanceType<typeof DigitalTwinArena>>()
const roomDetail = ref(false)
function inspectRoom() {
  if(roomDetail.value)arena.value?.focusIndoorFloor(arenaSimulation.value?.world?.parameters?.fire_floor??1)
  else arena.value?.focusKitchen()
  roomDetail.value=!roomDetail.value
}
const arenaSimulation = computed(() => props.simulation as ArenaSimulation | null)
const structuralKey = computed(() => {
  const value = props.simulation as { world?: { fire_origin?: unknown; objects?: unknown[]; parameters?: unknown }; residents?: unknown[]; spatial_network?: { stair_width?: number }; road_network?: { nodes?:Array<{id:string;x:number;y:number}>; edges?:Array<{id:string;start:unknown;end:unknown;width_meters:number}> }; environment?: { east_hydrant?: string } } | null
  // Fire, risk and routes update in place. Rebuilding them on each point pick
  // destroys the user's camera and reloads assets unnecessarily.
  const parameters=value?.world?.parameters as {start_time?:string;fire_source_type?:string;fire_floor?:number;fire_source_object_id?:string}|undefined
  const roads=[value?.road_network?.nodes?.map(n=>[n.id,n.x,n.y]),value?.road_network?.edges?.map(e=>[e.id,e.start,e.end,e.width_meters])]
  return JSON.stringify([value?.world?.objects,roads, parameters?.start_time, parameters?.fire_source_type==='kitchen'?[parameters.fire_source_object_id,parameters.fire_floor]:null, value?.residents?.length, value?.spatial_network?.stair_width])
})
watch(structuralKey,()=>{roomDetail.value=false})
</script>

<template>
  <section class="scene-live-preview" :class="{ 'scene-live-preview--large': !compact }" aria-label="场景三维实时预览">
    <header v-if="!setupGuide">
      <div><AppIcon name="eye" /><span>三维现场预览</span></div>
      <button v-if="arenaSimulation?.environment.indoor" type="button" class="scene-live-preview__inspect" :aria-pressed="roomDetail" @click="inspectRoom">{{roomDetail ? '楼层全景' : '厨房近景'}}</button>
      <span :data-draft="draft">{{ draft ? '未保存试算' : '已保存版本' }}</span>
    </header>
    <div v-if="setupGuide" class="patrol-setup-guide"><span>{{setupGuide}}</span>
      <button v-if="arenaSimulation?.environment.indoor" type="button" :aria-pressed="roomDetail" @click="inspectRoom">{{roomDetail?'楼层全景':'厨房近景'}}</button>
    </div>
    <div v-else-if="roomSelection" class="scene-live-preview__source-guide"><AppIcon name="building" :size="20"/><p><strong>厨房起火 · 楼内分区预览</strong><span>点击厨房台面或地面标记选房间；配置区切换楼栋、楼层和房门。烟气颜色随推演时刻更新。</span></p></div>
    <div v-if="fireSourceSelection" class="scene-live-preview__source-guide" role="status"><AppIcon name="fire" :size="20"/><p><strong>点选高亮充电棚设置火点</strong><span>当前选择：{{ selectedSourceName || '尚未选择' }}。金色为已选，浅绿为候选；保存后用于新场次。</span></p></div>
    <div class="scene-live-preview__viewport">
      <DigitalTwinArena v-if="arenaSimulation" ref="arena" :key="structuralKey" :simulation="arenaSimulation" :robot="null" :status="arenaSimulation.map_only?'paused':'running'" :elapsed-seconds="atSeconds??minute * 60" compact :interactive="false" :effects-enabled="true" :camera-enabled="false" :fire-source-selection="fireSourceSelection" :room-selection="roomSelection" :ground-selection="groundSelection" :facility-ids="facilityIds" :placement-points="placementPoints" @ground-pick="point=>emit('groundPick',point)" @fire-source-pick="id => emit('fireSourcePick', id)" @fire-room-pick="value=>emit('fireRoomPick',value)" />
      <div v-else-if="loading" class="scene-live-preview__state"><AppIcon name="refresh" /><strong>正在计算三维现场</strong><span>读取社区版本、路网与人员配置…</span></div>
      <div v-else class="scene-live-preview__state" :data-error="Boolean(error)"><AppIcon :name="error ? 'pulse' : 'building'" /><strong>{{ error ? '暂时无法生成预览' : '等待场景参数' }}</strong><span>{{ error || '选择起火点后即可生成与正式演练一致的现场。' }}</span></div>
      <div v-if="loading && arenaSimulation" class="scene-live-preview__updating"><AppIcon name="refresh" />正在更新</div>
      <div v-if="error && arenaSimulation" class="scene-live-preview__error" role="alert"><strong>{{arenaSimulation.map_only?'当前仅显示底图':'当前显示上一次成功预览'}}</strong><span>{{ error }} 修改参数后将重新计算。</span></div>
    </div>
    <footer v-if="!setupGuide">
      <span><small>时刻</small><strong>{{ atSeconds===undefined?`${minute} 分钟`:`${atSeconds} 秒` }}</strong></span>
      <span><small>火势</small><strong>{{ fireLevel }}</strong></span>
      <span><small>烟气</small><strong>{{ smokeLevel }}</strong></span>
      <span><small>风险</small><strong>{{ riskLevel }}</strong></span>
      <p>拖动旋转 · 滚轮缩放</p>
    </footer>
    <div v-else-if="arenaSimulation&&!arenaSimulation.map_only" class="patrol-readout">
      <span>火势 <b>{{fireLevel}}</b></span><span>烟气 <b>{{smokeLevel}}</b></span>
      <span v-if="arenaSimulation.patrol">覆盖 <b>{{arenaSimulation.patrol.covered_m2}} m²</b></span>
    </div>
  </section>
</template>

<style scoped>
.patrol-readout,.patrol-setup-guide{display:flex;align-items:center;gap:16px;color:#cbe8df;font-size:14px;padding:5px 14px}
.patrol-setup-guide button{white-space:nowrap;cursor:pointer;margin-left:auto;padding:4px 8px;background:none;border:1px solid #70a092;border-radius:4px;color:inherit}
.patrol-readout{border-top:1px solid #45635d;justify-content:space-around}
.patrol-readout b{color:white}
.patrol-setup-guide{padding:6px 14px;background:#193e35;color:#dff9ee;font-size:14px;line-height:1.5}
.scene-live-preview>header{flex-wrap:wrap;gap:8px}
.scene-live-preview__inspect{margin-left:auto;min-height:44px;padding:8px 12px;border:1px solid #648b7e;border-radius:6px;background:#1b4639;color:#eef5ef;font:inherit;font-size:14px;cursor:pointer}
.scene-live-preview__inspect:focus-visible{outline:2px solid #a1e4c9;outline-offset:2px}
</style>
