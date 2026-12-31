<script setup lang="ts">
import type { MapObjectType, RoadEdgeStatus, MapObject, RoadNode, RoadEdge, ReachabilityResult } from '../domain/map'
import { computed, nextTick, onMounted, onActivated, onDeactivated, onBeforeUnmount, ref, watch } from 'vue'
import { sendCommand } from '../api/commands'
import type { Scene } from '../domain/models'
import type { SurveySite } from '../domain/patrol'
import { address } from '../domain/mapDirector'
import { useReveal } from '../composables/workspaceMotion'
import { steps, shelves, tools, nearbyNode, buildingOnRoad, placementName, walkingPreview, type Tool } from '../domain/map-workshop'
import { copyGraph, distance, projectPoint, simplifyStroke, snapRoadPoint, type RoadVersion } from '../domain/road-sketch'
import { useMapExercise } from './useMapExercise'
import { useWorkshopHistory } from './useWorkshopHistory'
import { useRoadTools } from './useRoadTools'
import ExerciseInspector from './ExerciseInspector.vue'

import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import type { Community } from '../domain/models'
import SiteIllustration from './SiteIllustration.vue'
import AppIcon from './AppIcon.vue'
import UiConfirmDialog from './ui/UiConfirmDialog.vue'
import { createApiClient } from '../api/client'
import { groupMapMarkers } from '../domain/map-marker-layout'
import '../exercise.css'
import '../map-editor.css'
import '../map-workshop.css'



type CanvasTool = 'select' | 'place-object' | 'place-node' | 'connect' | 'stamp' | 'brush' | 'erase'
interface CanvasPoint { x: number; y: number }
interface DragState { kind: 'object' | 'node'; id: string; origin: CanvasPoint; pointerId: number; moved: boolean }
interface PlanningIssue { id: string; tone: 'warning' | 'danger'; title: string; detail: string; layer: 'objects' | 'network'; targetId?: string; point?: CanvasPoint }

const props = defineProps<{ apiBaseUrl: string; accessToken: string; community: Community; embedded?: boolean; scene?: Scene|null }>()
const emit = defineEmits<{ back: []; openScenes: []; saved:[scene:Scene]; dirty:[value:boolean]; saving:[value:boolean];
  openDrill:[sceneId:string,drillId:string]; advanced:[scene:Scene|null] }>()
const router=useRouter()
const api = createApiClient(props.apiBaseUrl, () => props.accessToken)
const route = useRoute()
const objectTypes: Array<{ value: MapObjectType; label: string }> = [
  { value: 'building', label: '楼栋' }, { value: 'road', label: '道路' }, { value: 'fire_lane', label: '消防通道' },
  { value: 'exit', label: '安全出口' }, { value: 'assembly_point', label: '集合点' }, { value: 'fire_hydrant', label: '消火栓' },
  { value: 'charging_shed', label: '充电棚' }, { value: 'micro_fire_station', label: '微型消防站' },
]

const objects = ref<MapObject[]>([])
const nodes = ref<RoadNode[]>([])
const edges = ref<RoadEdge[]>([])
const reachability = ref<ReachabilityResult | null>(null)
const selectedObjectId = ref<string | null>(null)
const selectedNodeId = ref<string | null>(null)
const selectedEdgeId = ref<string | null>(null)
const activeLayer = ref<'objects' | 'network'>('objects')
const networkPanel = ref<'nodes' | 'edges' | 'status'>('nodes')
const canvasTool = ref<CanvasTool>('select')
const placementType = ref<MapObjectType>('building')
const draftPoint = ref<CanvasPoint | null>(null)
const pointerPoint = ref<CanvasPoint>({ x: 50, y: 50 })
const connectionStartId = ref<string | null>(null)
const dragState = ref<DragState | null>(null)
const suppressedPointerClick = ref<string | null>(null)
const canvasRef = ref<HTMLElement | null>(null)
const canvasSize = ref({ width: 0, height: 0, compact: false })
watch(canvasRef, (element, _, onCleanup) => {
  if (!element) return
  const media = window.matchMedia('(max-width: 620px)')
  const measure = () => {
    const rect = element.getBoundingClientRect()
    canvasSize.value = { width: rect.width, height: rect.height, compact: media.matches }
  }
  const observer = new ResizeObserver(measure)
  observer.observe(element); media.addEventListener('change', measure); measure()
  onCleanup(() => { observer.disconnect(); media.removeEventListener('change', measure) })
})
const objectMarkerGroups = computed(() => design.step===0 && (activeLayer.value === 'objects'||erasing.value)
  ? groupMapMarkers(objects.value, canvasSize.value.width, canvasSize.value.height, canvasSize.value.compact, selectedObjectId.value) : [])
const nearbyObjects = computed(() => objectMarkerGroups.value.find(group => group.members.some(item => item.id === selectedObjectId.value))?.members ?? [])
function selectNearby(event: Event): void {
  const object = objects.value.find(item => item.id === (event.target as HTMLSelectElement).value)
  if (object) selectObject(object)
}
const objectNameInput = ref<HTMLInputElement | null>(null)
const nodeNameInput = ref<HTMLInputElement | null>(null)

const diagnosticsOpen = ref(false)
const deleteConfirmationOpen = ref(false)
const isLoading = ref(true)
const isSaving = ref(false)
const isDeleting = ref(false)
const isNetworkLoading = ref(true)
const isNetworkSaving = ref(false)
const loadError = ref('')
const actionError = ref('')
const actionNotice = ref('')
const networkError = ref('')
const networkNotice = ref('')
const form = ref({ object_type: 'building' as MapObjectType, name: '', x: 50, y: 50, note: '' })
const buildingForm=ref({floors:6,width:16,depth:9,stair_width:1.2,rooms:''})
const nodeForm = ref({ name: '', x: 50, y: 50, is_exit: false })
const edgeForm = ref({ name: '', start_node_id: '', end_node_id: '', width_meters: 4, status: 'open' as RoadEdgeStatus })

const selectedObject = computed(() => objects.value.find((item) => item.id === selectedObjectId.value) ?? null)
const selectedNode = computed(() => nodes.value.find((item) => item.id === selectedNodeId.value) ?? null)
const connectionStart = computed(() => nodes.value.find((item) => item.id === connectionStartId.value) ?? null)
const currentVersion = computed(() => props.community.versions[props.community.versions.length - 1]?.name ?? '初始社区版本')
const gridStep = 2
const site=computed<SurveySite>(()=>({
  bounds_m:[100,100] as [number,number],nodes:nodes.value,edges:edges.value,
  objects:objects.value.map(o=>{
    const size=(key:string,fallback:number)=>Math.max(2,Math.min(20,Number(o.properties[key])||fallback))
    return {id:o.id,name:o.name,type:o.object_type,...o.geometry,width:size('width',5),depth:size('depth',3),floors:Number(o.properties.floors??6)}
  })
}))
const graph=computed(()=>({nodes:nodes.value,edges:edges.value}))
const design=useMapExercise(api,props.community,props.scene,site,graph,scene=>{
  emit('saved',scene)
  if(!props.embedded&&route.query.design!==scene.id)void router.replace({query:{...route.query,design:scene.id}})
},!!props.embedded)
const history=useWorkshopHistory(api,mapUrl,objects,design)
const roads=useRoadTools(api,networkUrl,nodes,edges,isNetworkSaving,reachability,networkError,networkNotice,history.road,history.reset)
const erasing=computed(()=>canvasTool.value==='erase')
const busy=computed(()=>history.applying||isSaving.value||isDeleting.value||isNetworkSaving.value||design.pending)
const roadLayer=computed(()=>design.step===0&&activeLayer.value==='network')
const showNodes=computed(()=>roadLayer.value||design.step===1||(!design.step&&erasing.value))
const sceneMarkers=computed(()=>design.placements.map((p,index)=>{
  const o=site.value.objects.find(object=>object.id===p.object_id)
  const target=o??p
  const same=design.placements.slice(0,index).filter(other=>p.object_id?other.object_id===p.object_id:other.x===p.x&&other.y===p.y).length
  return {p,index,x:target.x,y:target.y,offset:same}
}).filter(({p})=>design.step>0&&(design.step===4||p.kind==='elder'||(!p.at_s&&design.step>=2)||design.step===3)))
const selectedEdge=computed(()=>edges.value.find(e=>e.id===selectedEdgeId.value))
const editRoad=ref({name:'',width_meters:4,status:'open' as RoadEdgeStatus})
const edgePick=ref<CanvasPoint|null>(null)
const deletingRoad=ref<{node?:RoadNode;edge?:RoadEdge}|null>(null)
const skipLayerChange=ref(false)
const draw=ref<{id:number;points:CanvasPoint[]}|null>(null)
const dragTool=ref<{id:number;start:CanvasPoint;kind:Tool;client:CanvasPoint;point?:CanvasPoint;moved:boolean}|null>(null)
const dragPlacement=ref<{id:number;index:number;point:CanvasPoint;moved:boolean}|null>(null)
const ghost=computed(()=>dragTool.value?.moved?dragTool.value:null)
const routeLabel=(id:string)=>design.activePath.indexOf(id)+1
const mapHint=computed(()=>{
  if(erasing.value)return ['点选楼栋、设施、路口或路段擦除，按 Esc 退出。','点老人、出口或集合点擦除。','点火点或封路标记擦除。','点定时事件擦除。'][design.step]
  if(design.tool==='escape')return '依次点途经路口，最后点绿色出口。'
  if(design.tool==='brush')return '按住拖动画路，松开保存。交叉处自动生成路口。'
  if(design.tool==='junction')return roads.tail?'继续点地图连路，按 Esc 结束。':'点地图放起点，再点下一处自动连路。'
  if(canvasTool.value==='connect')return connectionStart.value?'再点一个路口完成连线。':'依次点两个路口，自动连成道路。'
  if(design.tool==='block')return '点选道路封路，再点一次取消。'
  if(design.tool==='gate')return '点击路口或路段设置出口。'
  if(design.tool)return '点击地图放置'+tools[design.tool][0]+'。'
  if(design.step>=2&&walking.value.blocked)return '指定路线受阻，可调整火点、封路或疏散路线。'
  if(canvasTool.value==='place-object'||canvasTool.value==='place-node')return '点击画布确定位置，再核对属性。'
  return ['将工具拖到地图，或选中工具后点击放置。','把老人放进楼内或空地，再选择出口。','将火点放在道路、楼栋或充电棚。','添加巡检任务，拖入需要定时触发的事件。','核对地图与任务，确认后发布。'][design.step]
})
const stageCount=computed(()=>design.step===0?objects.value.length+' 个对象 · '+edges.value.length+' 段道路':
  design.step===1?design.elders+' 位老人 · '+design.exits.length+' 个出口':design.step===2?design.blocked.size+' 段封路':
  design.step===3?design.tasks.length+' 项巡检':design.published?'已发布':'待发布')
const basePins=computed(()=>site.value.objects.filter(o=>['exit','fire_hydrant','assembly_point','fire_lane','road'].includes(o.type)))
function symbol(type:string){return tools[type as Tool]?.[1]??'target'}
function color(type:string){return tools[type as Tool]?.[2]??'#296455'}
function labelAbove(item:MapObject){
  const y=item.geometry.y+Number(item.properties.depth??3)/2
  return y>92 || objects.value.some(other=>other.id!==item.id && Math.abs(other.geometry.x-item.geometry.x)<7 &&
    other.geometry.y>=y && other.geometry.y-y<7)
}
const placementPreview=computed(()=>{
  if(design.step!==0||activeLayer.value!=='objects'||(!draftPoint.value&&!selectedObject.value))return null
  const {x,y,object_type}=form.value
  if(!Number.isFinite(x)||!Number.isFinite(y))return null
  const {width,depth}=buildingForm.value
  if(selectedObject.value && x===selectedObject.value.geometry.x && y===selectedObject.value.geometry.y &&
      (object_type!=='building'||(width===Number(selectedObject.value.properties.width??5)&&depth===Number(selectedObject.value.properties.depth??3))))return null
  return {x,y,width:object_type==='building'?width:5,depth:object_type==='building'?depth:3}
})
const lastMove=computed(()=>{
  const edit=history.previous
  return edit?.type==='object'&&edit.before&&edit.after&&
    (edit.before.geometry.x!==edit.after.geometry.x||edit.before.geometry.y!==edit.after.geometry.y)?edit.after:null
})
const selectedLabel=computed(()=>{
  if(erasing.value||draftPoint.value||design.step===4)return ''
  if(design.step)return design.current?placementName(design.current):''
  if(roadLayer.value)return selectedEdge.value?.name??selectedNode.value?.name??''
  return selectedObject.value?.name??''
})
const removalHint=computed(()=>{
  const id=selectedObject.value?.id
  const linked=design.placements.filter(p=>p.object_id===id).length+design.routes.filter(r=>r.building_id===id).length+
    design.tasks.filter(t=>t.object_id===id).length
  return '确认删除“'+selectedObject.value?.name+'”？'+(linked?'当前布置中关联的 '+linked+' 项设置将一并移除。':'')+'可撤销，已有演练不受影响。'
})
const roadRemovalHint=computed(()=>{
  const node=deletingRoad.value?.node, edge=deletingRoad.value?.edge
  const related=node?edges.value.filter(e=>e.start_node_id===node.id||e.end_node_id===node.id):edge?[edge]:[]
  const linked=design.placements.filter(p=>related.some(e=>p.edge_ids.includes(e.id))).length+
    (node?design.routes.filter(r=>r.exit_node_id===node.id||r.via_node_ids.includes(node.id)).length:0)
  return '删除“'+(node?.name??edge?.name)+'”'+(node&&related.length?'及相连的 '+related.length+' 段路':'')+'？'+
    (linked?'将同时移除 '+linked+' 项关联布置。':'')+'可撤销。'
})

const planningIssues = computed<PlanningIssue[]>(() => {
  const issues: PlanningIssue[] = []
  const degree = new Map(nodes.value.map((node) => [node.id, 0]))
  for (const edge of edges.value) {
    degree.set(edge.start_node_id, (degree.get(edge.start_node_id) ?? 0) + 1)
    degree.set(edge.end_node_id, (degree.get(edge.end_node_id) ?? 0) + 1)
    if (edge.width_meters < 3.5) {
      const start = nodeById(edge.start_node_id); const end = nodeById(edge.end_node_id)
      issues.push({ id: `narrow-${edge.id}`, tone: 'warning', title: `${edge.name}宽度不足`, detail: `${edge.width_meters} 米，消防车辆通行与人员对向疏散可能受限。`, layer: 'network', targetId: edge.id, point: start && end ? { x: (start.x + end.x) / 2, y: (start.y + end.y) / 2 } : undefined })
    }
  }
  for (const node of nodes.value) {
    if ((degree.get(node.id) ?? 0) === 0) issues.push({ id: `isolated-${node.id}`, tone: 'danger', title: `${node.name}未接入路网`, detail: '节点没有任何道路连接，无法参与疏散路径计算。', layer: 'network', targetId: node.id, point: { x: node.x, y: node.y } })
  }
  if (!nodes.value.some((node) => node.is_exit)) issues.push({ id: 'no-network-exit', tone: 'danger', title: '未设置疏散出口节点', detail: '至少需要一个出口节点才能检查完整撤离路径。', layer: 'network' })
  if (!objects.value.some((item) => item.object_type === 'fire_hydrant')) issues.push({ id: 'no-hydrant', tone: 'warning', title: '未登记消火栓', detail: '现场处置无法判断最近取水点。', layer: 'objects' })
  if (!objects.value.some((item) => item.object_type === 'assembly_point')) issues.push({ id: 'no-assembly', tone: 'warning', title: '未登记集合点', detail: '可在人员与疏散中拖入集合点，未布置时由系统在出口附近安排。', layer: 'objects' })
  for (const item of objects.value.filter((entry) => ['building', 'exit', 'fire_hydrant'].includes(entry.object_type))) {
    const nearest = nodes.value.length ? Math.min(...nodes.value.map((node) => Math.hypot(node.x - item.geometry.x, node.y - item.geometry.y))) : Infinity
    if (nearest > 25) issues.push({ id: `far-${item.id}`, tone: 'warning', title: `${item.name}远离道路节点`, detail: '距离路口超过 25 米，可在楼旁加设支路。', layer: 'objects', targetId: item.id, point: item.geometry })
  }
  return issues
})

function slotUrl(path:string) {
  return props.embedded&&props.scene?path+'?scene_id='+encodeURIComponent(props.scene.id):path
}
function mapUrl(objectId?:string) {
  return slotUrl('/communities/'+props.community.id+'/map-objects'+(objectId?'/'+objectId:''))
}
function networkUrl(path = ''): string { return slotUrl(`/communities/${props.community.id}/road-network${path}`) }
function typeLabel(type: MapObjectType): string { return objectTypes.find((item) => item.value === type)?.label ?? type }
function compactObjectLabel(object: MapObject): string {
  if (object.object_type === 'building') return `${object.name.match(/\d+/)?.[0] ?? ''}楼`
  return ({ road: '路', fire_lane: '通', exit: '门', assembly_point: '集', fire_hydrant: '栓', charging_shed: '棚', micro_fire_station: '站' } as Partial<Record<MapObjectType, string>>)[object.object_type] ?? '点'
}
function nodeById(nodeId: string): RoadNode | undefined { return nodes.value.find((node) => node.id === nodeId) }
function clamp(value: number): number { return Math.min(100, Math.max(0, value)) }
function snap(value: number): number { return clamp(Math.round(value / gridStep) * gridStep) }
function pointFromEvent(event: PointerEvent | MouseEvent): CanvasPoint {
  const rect = canvasRef.value?.getBoundingClientRect()
  if (!rect) return { x: 50, y: 50 }
  return { x: snap(((event.clientX - rect.left) / rect.width) * 100), y: snap(((event.clientY - rect.top) / rect.height) * 100) }
}
function clearMessages(): void { actionError.value = ''; actionNotice.value = ''; networkError.value = ''; networkNotice.value = '' }
function setLayer(layer: 'objects' | 'network'): void {
  if(busy.value)return
  activeLayer.value = layer; setTool('select'); draftPoint.value = null
}
function setTool(tool: CanvasTool): void {
  design.reset();roads.tail=null;draw.value=null;diagnosticsOpen.value=false
  canvasTool.value = tool; draftPoint.value = null; connectionStartId.value = null; clearMessages()
  if (tool === 'place-object') resetObjectForm()
  if (tool === 'place-object') actionNotice.value = `在图上点击放置${typeLabel(placementType.value)}，坐标将自动吸附。`
  if (tool === 'place-node') networkNotice.value = '在图上点击确定道路节点位置。'
  if (tool === 'connect') networkNotice.value = '依次点两个路口，自动保存道路。'
}
function resetObjectForm(): void { form.value = { object_type: placementType.value, name: '', x: 50, y: 50, note: '' }; buildingForm.value={floors:6,width:16,depth:9,stair_width:1.2,rooms:''};selectedObjectId.value = null; draftPoint.value = null; actionError.value = '' }
function resetNodeForm(): void { nodeForm.value = { name: '', x: 50, y: 50, is_exit: false }; selectedNodeId.value = null; draftPoint.value = null; networkError.value = '' }
function selectObject(mapObject: MapObject): void {
  selectedObjectId.value = mapObject.id; draftPoint.value = null
  form.value = { object_type: mapObject.object_type, name: mapObject.name, x: mapObject.geometry.x, y: mapObject.geometry.y, note: typeof mapObject.properties.note === 'string' ? mapObject.properties.note : '' }
  buildingForm.value={floors:Number(mapObject.properties.floors??6),width:Number(mapObject.properties.width??5),depth:Number(mapObject.properties.depth??3),stair_width:Number(mapObject.properties.stair_width??1.2),rooms:mapObject.properties.room_layout?JSON.stringify(mapObject.properties.room_layout,null,2):''}
  actionError.value = ''; actionNotice.value = ''
}
function selectNode(node: RoadNode): void {
  selectedEdgeId.value=null;selectedNodeId.value = node.id; draftPoint.value = null
  nodeForm.value = { name: node.name, x: node.x, y: node.y, is_exit: node.is_exit }
  networkPanel.value = 'nodes'; networkError.value = ''; networkNotice.value = ''
}

async function loadObjects(): Promise<void> {
  isLoading.value = true; loadError.value = ''
  try {
    objects.value = await api.get<MapObject[]>(mapUrl())
  } catch (error) { loadError.value = error instanceof Error ? error.message : '无法读取社区地图，请稍后重试。' }
  finally { isLoading.value = false }
}
async function loadReachability(): Promise<void> {
  reachability.value = await api.get<ReachabilityResult>(networkUrl('/reachability'))
}
async function loadNetwork(clearHistory=true): Promise<void> {
  isNetworkLoading.value = true; networkError.value = ''
  try {
    const payload = await api.get<RoadVersion>(networkUrl())
    roads.sync(payload,clearHistory)
    await loadReachability()
    edgeForm.value.start_node_id ||= nodes.value[0]?.id ?? ''; edgeForm.value.end_node_id ||= nodes.value[1]?.id ?? ''
  } catch (error) { networkError.value = error instanceof Error ? error.message : '无法读取道路网络，请稍后重试。' }
  finally { isNetworkLoading.value = false }
}

function objectPayload(): Record<string, unknown> {
  // The property form edits the note, not the frozen model/fixture metadata.
  const properties = { ...selectedObject.value?.properties }
  if(form.value.object_type==='building'){
    const {rooms,...dimensions}=buildingForm.value
    Object.assign(properties,dimensions)
    if(rooms.trim()){
      try{properties.room_layout=JSON.parse(rooms)}catch{throw new Error('房间表JSON格式不正确，请核对括号、引号与逗号。')}
    }else delete properties.room_layout
  }
  if (form.value.note.trim()) properties.note = form.value.note.trim()
  else delete properties.note
  return {
    object_type: form.value.object_type,
    name: form.value.name.trim(),
    geometry: { x: Number(form.value.x), y: Number(form.value.y) },
    properties,
  }
}
async function saveObject(): Promise<void> {
  actionError.value = ''; actionNotice.value = ''; isSaving.value = true
  try {
    const editing = selectedObject.value
    if(!editing||editing.object_type!==form.value.object_type||editing.geometry.x!==form.value.x||editing.geometry.y!==form.value.y||
        Number(editing.properties.width??5)!==buildingForm.value.width||Number(editing.properties.depth??3)!==buildingForm.value.depth){
      const conflict=obstacleError(form.value.object_type,form.value,buildingForm.value.width,buildingForm.value.depth,editing?.id)
      if(conflict)throw new Error(conflict)
    }
    const saved = editing ? await api.patch<MapObject>(history.path(editing), objectPayload()) : await api.post<MapObject>(mapUrl(), objectPayload())
    history.object(editing,saved)
    objects.value = editing ? objects.value.map((item) => item.id === saved.id ? saved : item) : [...objects.value, saved]
    selectObject(saved); canvasTool.value = 'select'; actionNotice.value = editing ? '对象属性与位置已保存。' : '对象已放置，可直接拖动调整。'
  } catch (error) { actionError.value = error instanceof Error ? error.message : '地图对象保存失败，请稍后重试。' }
  finally { isSaving.value = false }
}
async function saveNode(): Promise<void> {
  networkError.value = ''; networkNotice.value = ''; isNetworkSaving.value = true
  try {
    const editing = selectedNode.value; const body = { ...nodeForm.value, name: nodeForm.value.name.trim(), x: Number(nodeForm.value.x), y: Number(nodeForm.value.y) }
    const before = copyGraph(graph.value)
    const saved = editing ? await api.patch<RoadNode>(networkUrl(`/nodes/${editing.id}`), body) : await api.post<RoadNode>(networkUrl('/nodes'), body)
    await loadNetwork(false)
    if(!networkError.value)history.road(before,graph.value)
    selectNode(saved); canvasTool.value = 'select'; networkNotice.value = editing ? '节点信息与位置已保存。' : '道路节点已放置，可继续连接道路。'
  } catch (error) { networkError.value = error instanceof Error ? error.message : '道路节点保存失败，请稍后重试。' }
  finally { isNetworkSaving.value = false }
}
async function addEdge():Promise<void>{
  const a=nodeById(edgeForm.value.start_node_id),b=nodeById(edgeForm.value.end_node_id)
  if(!a||!b)return
  if(await roads.draw([a,b],{name:edgeForm.value.name.trim(),width_meters:Number(edgeForm.value.width_meters),status:edgeForm.value.status})){
    canvasTool.value='select';connectionStartId.value=null;networkPanel.value='status';edgeForm.value.name=''
  }
}
async function changeEdgeStatus(edge:RoadEdge,status:RoadEdgeStatus){
  const next=copyGraph(graph.value)
  next.edges.find(e=>e.id===edge.id)!.status=status
  if(await roads.commit(next,'通行状态已保存。')&&selectedEdgeId.value===edge.id)editRoad.value.status=status
}
async function editEdge(){
  const next=copyGraph(graph.value),edge=next.edges.find(e=>e.id===selectedEdgeId.value)
  if(edge){Object.assign(edge,editRoad.value);await roads.commit(next,'已更新道路。')}
}
async function deleteRoad(target=deletingRoad.value){
  if(!target)return
  const next=copyGraph(graph.value)
  if(target.node){
    const id=target.node.id
    next.nodes=next.nodes.filter(n=>n.id!==id)
    next.edges=next.edges.filter(e=>e.start_node_id!==id&&e.end_node_id!==id)
  }else if(target.edge)next.edges=next.edges.filter(e=>e.id!==target.edge!.id)
  if(await roads.commit(next,'已删除，可撤销。')){resetNodeForm();selectedEdgeId.value=null}
  deletingRoad.value=null
}
async function addBend(atClick=false){
  if(!selectedEdge.value)return
  const id=await roads.insert(selectedEdge.value,atClick?edgePick.value??undefined:undefined)
  if(id&&nodeById(id)){selectNode(nodeById(id)!);networkNotice.value='已插入路口，拖动即可改变道路走向。'}
}
async function undoEdit(back:boolean){
  const entry=back?history.previous:history.next
  if(!entry||busy.value)return
  if(taskDirty.value){design.error='请先保存或取消当前巡检任务。';return}
  const wasMove=back&&!!lastMove.value
  cancelPointer()
  go(entry.step)
  if(!design.step)activeLayer.value=entry.type==='road'?'network':'objects'
  const message=wasMove?'已撤销移动，原坐标已恢复。':(back?'已撤销':'已重做')+entry.label+'。'
  try{
    const done=await history.apply(back,next=>roads.commit(next,message,false))
    if(!done){if(design.step)design.error=networkError.value;return}
    if(done.edit.type==='object'){
      if(done.saved)selectObject(done.saved)
      else resetObjectForm()
    }
    if(done.edit.type==='road'){
      selectedEdgeId.value=null;resetNodeForm()
      networkNotice.value=message
    }
    setTool('select')
    if(design.step)design.notice=message
    else if(done.edit.type==='road')networkNotice.value=message
    else actionNotice.value=message
    if(design.routeHome&&!design.buildings.some(b=>b.id===design.routeHome))design.routeHome=null
  }catch(error){
    const reason=error instanceof Error?error.message:'操作失败，修改记录仍保留。'
    if(design.step)design.error=reason
    else actionError.value=reason
  }
}
function deleteSelection(){
  if(busy.value||!selectedLabel.value)return
  if(design.step){design.erase(design.selected);design.notice='已删除标记，可撤销。';return}
  if(!roadLayer.value)requestDelete()
  else if(selectedEdge.value)deletingRoad.value={edge:selectedEdge.value}
  else if(selectedNode.value)deletingRoad.value={node:selectedNode.value}
}
function toggleErase(){
  const next=erasing.value?'select':'erase'
  cancelPointer()
  setTool(next)
  selectedNodeId.value=null;selectedEdgeId.value=null;selectedObjectId.value=null
  resetNodeForm();resetObjectForm()
}

async function persistObjectPosition(id: string, origin: CanvasPoint): Promise<void> {
  const item = objects.value.find((entry) => entry.id === id); if (!item) return
  isSaving.value=true
  try {
    const conflict=obstacleError(item.object_type,item.geometry,Number(item.properties.width??5),Number(item.properties.depth??3),item.id)
    if(conflict)throw new Error(conflict)
    const saved = await api.patch<MapObject>(history.path(item), { geometry: item.geometry }); objects.value = objects.value.map((entry) => entry.id === id ? saved : entry); if (selectedObjectId.value === id) selectObject(saved)
    history.object({...item,geometry:origin},saved)
    actionNotice.value = `${saved.name}已移动到 X ${saved.geometry.x}、Y ${saved.geometry.y}。`
  } catch (error) { item.geometry = origin; if (selectedObjectId.value === id) { form.value.x = origin.x; form.value.y = origin.y }; actionError.value = `${error instanceof Error ? error.message : '位置保存失败。'} 已恢复原位置。` }
  finally {isSaving.value=false}
}
async function persistNodePosition(id:string,origin:CanvasPoint){
  await roads.move(id,origin)
  const n=nodeById(id)
  if(n){nodeForm.value.x=n.x;nodeForm.value.y=n.y}
}
function startDrag(kind: 'object' | 'node', id: string, event: PointerEvent): void {
  if (busy.value || design.step || canvasTool.value !== 'select' || event.button !== 0) return
  event.preventDefault(); event.stopPropagation()
  if (kind === 'object') { const item = objects.value.find((entry) => entry.id === id); if (!item) return; selectObject(item); dragState.value = { kind, id, origin: { ...item.geometry }, pointerId: event.pointerId, moved: false } }
  else { const node = nodes.value.find((entry) => entry.id === id); if (!node) return; selectNode(node); dragState.value = { kind, id, origin: { x: node.x, y: node.y }, pointerId: event.pointerId, moved: false } }
  ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
}
function handleCanvasPointerMove(event: PointerEvent): void {
  pointerPoint.value = pointFromEvent(event); const dragging = dragState.value; if (!dragging) return
  dragging.moved = dragging.moved || Math.hypot(pointerPoint.value.x - dragging.origin.x, pointerPoint.value.y - dragging.origin.y) >= gridStep
  if(!dragging.moved || dragging.pointerId!==event.pointerId)return
  if (dragging.kind === 'object') { const item = objects.value.find((entry) => entry.id === dragging.id); if (item) { item.geometry = { ...pointerPoint.value }; form.value.x = item.geometry.x; form.value.y = item.geometry.y } }
  else { const node = nodes.value.find((entry) => entry.id === dragging.id); if (node) { node.x = pointerPoint.value.x; node.y = pointerPoint.value.y; nodeForm.value.x = node.x; nodeForm.value.y = node.y } }
}
function finishDrag(event: PointerEvent): void {
  const dragging = dragState.value; if (!dragging || dragging.pointerId !== event.pointerId) return
  dragState.value = null; if (!dragging.moved) return
  suppressedPointerClick.value = `${dragging.kind}:${dragging.id}`
  window.setTimeout(()=>{suppressedPointerClick.value=null},0)
  if (dragging.kind === 'object') void persistObjectPosition(dragging.id, dragging.origin); else void persistNodePosition(dragging.id, dragging.origin)
}
function handleObjectClick(mapObject: MapObject): void {
  if (suppressedPointerClick.value === `object:${mapObject.id}`) { suppressedPointerClick.value = null; return }
  if(busy.value)return
  selectObject(mapObject)
  if(erasing.value){activeLayer.value='objects';requestDelete()}
}
async function nudge(kind: 'object' | 'node', id: string, event: KeyboardEvent): Promise<void> {
  const delta: Record<string, CanvasPoint> = { ArrowLeft: { x: -gridStep, y: 0 }, ArrowRight: { x: gridStep, y: 0 }, ArrowUp: { x: 0, y: -gridStep }, ArrowDown: { x: 0, y: gridStep } }
  if (busy.value || design.step || !delta[event.key] || canvasTool.value !== 'select') return
  event.preventDefault(); const change = delta[event.key]
  if (kind === 'object') { const item = objects.value.find((entry) => entry.id === id); if (!item) return; const origin = { ...item.geometry }; item.geometry = { x: clamp(origin.x + change.x), y: clamp(origin.y + change.y) }; await persistObjectPosition(id, origin) }
  else { const node = nodes.value.find((entry) => entry.id === id); if (!node) return; const origin = { x: node.x, y: node.y }; node.x = clamp(origin.x + change.x); node.y = clamp(origin.y + change.y); await persistNodePosition(id, origin) }
}
function handleCanvasClick(event: MouseEvent): void {
  if(skipLayerChange.value||busy.value||diagnosticsOpen.value)return
  if(design.tool){void dropTool(design.tool,rawPoint(event));return}
  if(design.step)return
  if ((event.target as HTMLElement).closest('.map-marker,.road-node,.network-hit-line,.map-diagnostic-pin')) return
  if(!['place-object','place-node'].includes(canvasTool.value))return
  const point = pointFromEvent(event); draftPoint.value = point
  if (canvasTool.value === 'place-object' && activeLayer.value === 'objects') {
    if(selectedObject.value){resetObjectForm();draftPoint.value=point}
    selectedObjectId.value = null; form.value = { object_type: placementType.value, name: `${typeLabel(placementType.value)} ${objects.value.filter((item) => item.object_type === placementType.value).length + 1}`, x: point.x, y: point.y, note: '' }
    actionNotice.value = `已吸附到 X ${point.x}、Y ${point.y}，确认名称后保存。`; void nextTick(() => objectNameInput.value?.select())
  } else if (canvasTool.value === 'place-node' && activeLayer.value === 'network') {
    selectedNodeId.value = null; nodeForm.value = { name: `道路节点 ${nodes.value.length + 1}`, x: point.x, y: point.y, is_exit: false }; networkPanel.value = 'nodes'
    networkNotice.value = `节点位置为 X ${point.x}、Y ${point.y}，确认属性后保存。`; void nextTick(() => nodeNameInput.value?.select())
  }
}
function handleNodeClick(node:RoadNode):void{
  if(busy.value||skipLayerChange.value)return
  if (suppressedPointerClick.value === 'node:'+node.id) { suppressedPointerClick.value = null; return }
  if(erasing.value){
    if(design.step===1){
      if(node.is_exit)void removeGate(node.id)
      else design.error='该路口未设置为出口。删除路口请回到社区地图。'
    }else{activeLayer.value='network';selectNode(node);deletingRoad.value={node}}
    return
  }
  if(design.step===1){
    if(design.tool==='gate')void setGate(node)
    else if(design.tool==='escape')design.routePoint(node.id)
    else if(design.tool)void dropTool(design.tool,node)
    else if(node.is_exit){design.tool='escape';design.routePoint(node.id)}
    else {design.reset();design.tool='escape';design.routePoint(node.id)}
    return
  }
  if(design.tool==='junction'){void dropTool('junction',node);return}
  if(canvasTool.value!=='connect'){selectNode(node);return}
  if(!connectionStartId.value){connectionStartId.value=node.id;networkNotice.value='已选 '+node.name+'，请点终点。';return}
  const start=connectionStart.value;connectionStartId.value=null
  if(start&&start.id!==node.id)void roads.draw([start,node])
  else networkNotice.value='已取消起点。'
}
function selectEdge(edge:RoadEdge,event?:MouseEvent){
  if(busy.value)return
  if(erasing.value){
    activeLayer.value='network'
    deletingRoad.value={edge}
    if(!design.placements.some(p=>p.edge_ids.includes(edge.id))){const item=deletingRoad.value;deletingRoad.value=null;void deleteRoad(item)}
    return
  }
  edgePick.value=event?rawPoint(event):null
  if(design.tool==='junction'||design.tool==='gate'||design.tool==='block'){
    if(event)void dropTool(design.tool,rawPoint(event),edge.id)
    return
  }
  selectedEdgeId.value=edge.id;selectedNodeId.value=null;networkPanel.value='status'
  editRoad.value={name:edge.name,width_meters:edge.width_meters,status:edge.status}
  clearMessages()
}
function focusIssue(issue: PlanningIssue): void {
  go(0);setLayer(issue.layer); diagnosticsOpen.value = true
  if (issue.layer === 'objects' && issue.targetId) { const item = objects.value.find((entry) => entry.id === issue.targetId); if (item) selectObject(item) }
  if (issue.layer === 'network' && issue.targetId) { const node = nodes.value.find((entry) => entry.id === issue.targetId); const edge = edges.value.find((entry) => entry.id === issue.targetId); if (node) selectNode(node); if (edge) selectEdge(edge) }
}
function requestDelete(): void { if (selectedObject.value) deleteConfirmationOpen.value = true }
async function deleteSelectedObject(): Promise<void> {
  const editing = selectedObject.value; if (!editing) return
  isDeleting.value = true; actionError.value = ''; actionNotice.value = ''
  try {
    const token=await history.remove(editing)
    history.object(editing,null,token)
    if(design.routeHome===editing.id)design.routeHome=null
    resetObjectForm();actionNotice.value=editing.name+'已删除，可撤销。'
    if(design.step)design.notice=actionNotice.value
  }catch(error){
    actionError.value=error instanceof Error?error.message:'地图对象删除失败，请稍后重试。'
    if(design.step)design.error=actionError.value
  }finally{deleteConfirmationOpen.value=false;isDeleting.value=false}
}

watch(placementType, (type) => { if (!selectedObject.value) form.value.object_type = type })
async function locatePreparationIssue() {
  if(isLoading.value || isNetworkLoading.value)return
  const query=route.query
  if(query.node){
    setLayer('network')
    const node=nodes.value.find(item=>item.id===query.node)
    if(node){selectNode(node);networkNotice.value=`已定位 ${node.name}，请检查相邻道路与出口连通。`}
    else networkNotice.value='目标节点已不存在，请重新运行准备检查。'
  }else if(query.object){
    setLayer('objects')
    const object=objects.value.find(item=>item.id===query.object)
    if(object){selectObject(object);actionNotice.value=`已定位 ${object.name}，修改后点击保存。`}
    else actionNotice.value='目标对象已不存在，请重新运行准备检查。'
  }else if(query.layer==='network'){
    setLayer('network');setTool(query.tool==='connect'?'connect':'place-node')
    if(query.tool==='place-node'){resetNodeForm();nodeForm.value.is_exit=true;networkNotice.value='请在图上放置出口节点，保存后连接到现有道路。'}
  }else if(objectTypes.some(type=>type.value===query.object_type)){
    setLayer('objects');placementType.value=query.object_type as MapObjectType
    resetObjectForm();setTool('place-object')
  }else return
  await nextTick()
  const marker=canvasRef.value?.querySelector<HTMLElement>('[data-selected="true"]')
  if(marker){marker.scrollIntoView({block:'nearest',inline:'nearest'});marker.focus({preventScroll:true})}
  else canvasRef.value?.scrollIntoView({block:'center'})
}
watch(()=>route.query,()=>void locatePreparationIssue())
const inspector=ref<InstanceType<typeof ExerciseInspector>|null>(null)
const taskDirty=ref(false)
const unsaved=computed(()=>design.dirty||taskDirty.value)
// Keep the canvas stationary. Only the controls follow the step indicator.
useReveal(()=>design.step,[
  '.map-workbench .workshop-shelf > section,.map-workbench .workshop-index',
  '.map-workbench .map-inspector',
],(step,previous)=>step>previous?'right':'left')

const highlight = ref<{x:number;y:number}>()
function locateRow(event:Event) {
  const row=(event.target as Element).closest<HTMLElement>('[data-map-x]')
  highlight.value=row ? {x:Number(row.dataset.mapX),y:Number(row.dataset.mapY)} : undefined
}
watch([()=>design.step,activeLayer],()=>{
  highlight.value=undefined
  canvasRef.value?.closest('.map-workbench')?.querySelector('.workshop-shelf')?.scrollTo(0,0)
},{flush:'post'})
const running=ref(false)
function commitTask(){
  return design.step!==3||!taskDirty.value||!!inspector.value?.submitTask()
}
async function saveDesign(){
  if(commitTask())await design.persist()
}
const discard=ref(false)
let leaveResolve:((answer:boolean)=>void)|undefined
function leave(answer:boolean){discard.value=false;leaveResolve?.(answer);leaveResolve=undefined}
onBeforeRouteLeave(()=>{
  if(props.embedded)return true
  if(busy.value)return false
  if(!unsaved.value)return true
  discard.value=true
  return new Promise<boolean>(resolve=>{leaveResolve=resolve})
})
watch(unsaved,v=>emit('dirty',v),{flush:'sync'})
watch(busy,v=>emit('saving',v),{flush:'sync'})
function go(step:number){
  if(busy.value||step<0||step>4||!commitTask())return
  setTool('select');activeLayer.value=step===0?'objects':'network'
  design.step=step;selectedNodeId.value=null;selectedEdgeId.value=null
  void nextTick(()=>{const panel=canvasRef.value?.closest('.map-workbench')?.querySelector('.map-inspector');if(panel)panel.scrollTop=0})
  if(step===1&&!design.exits.length)chooseTool('gate')
  if(step===2)chooseTool('fire')
}
async function advanced(){
  if(busy.value||!commitTask())return
  let scene=design.scene
  if(design.dirty) {
    scene=await design.persist()??null
    if(!scene){if(design.step===0)actionError.value=design.error;return}
  }
  if(props.embedded)emit('advanced',scene)
  else await router.push({name:'scenes',params:{communityId:props.community.id},query:{case:'outdoor_patrol',scene:scene?.id,view:'3d'}})
}
async function run(){
  if(!design.published||!design.scene||running.value)return
  running.value=true
  try{
    const scene=design.scene
    const drill=await api.post<{id:string}>('/scenes/'+scene.id+'/drills',{name:scene.name+' · 自定义演练'})
    try{await sendCommand(api,drill.id,'/state',{action:'start'},'PATCH')}
    catch{ /* Open this exact drill for recovery even if its start receipt was lost. */ }
    emit('openDrill',scene.id,drill.id)
  }catch(cause){design.error=cause instanceof Error?cause.message:'创建演练失败，请重试。'}
  finally{running.value=false}
}
function rawPoint(e:MouseEvent):CanvasPoint{
  const box=canvasRef.value!.getBoundingClientRect()
  return {x:clamp(Math.round((e.clientX-box.left)*1000/box.width)/10),y:clamp(Math.round((e.clientY-box.top)*1000/box.height)/10)}
}
function inside(e:MouseEvent){
  const rect=canvasRef.value?.getBoundingClientRect()
  return !!rect&&e.clientX>=rect.left&&e.clientX<=rect.right&&e.clientY>=rect.top&&e.clientY<=rect.bottom
}
function chooseTool(kind:Tool){
  if(busy.value)return
  const tail=roads.tail
  setTool(kind==='brush'?'brush':kind==='connect'?'connect':'stamp')
  design.tool=kind
  if(!design.step){
    if(kind==='brush'||kind==='connect'||kind==='junction'){
      activeLayer.value='network'
      networkPanel.value='nodes'
      if(kind==='junction')roads.tail=tail
      if(kind==='connect')networkNotice.value='点两个路口，完成后自动保存。'
    }else{
      activeLayer.value='objects'
      placementType.value=kind as MapObjectType;resetObjectForm()
    }
  }
}
function obstacleError(type:MapObjectType,point:CanvasPoint,w:number,h:number,ignore?:string){
  if(type!=='building')return ''
  const box={...point,width:w,depth:h,type,id:'draft',name:'草稿'}
  if(point.x-w/2<0||point.x+w/2>100||point.y-h/2<0||point.y+h/2>100)return '楼栋超出边界，请向内移动。'
  const other=site.value.objects.find(o=>o.id!==ignore&&['building','charging_shed','micro_fire_station'].includes(o.type)&&
    Math.abs(o.x-point.x)<(o.width+w)/2&&Math.abs(o.y-point.y)<(o.depth+h)/2)
  if(other)return '此处与'+other.name+'重叠，请换个位置。'
  const crossed=buildingOnRoad(box,graph.value)
  return crossed?'楼栋压住了'+crossed.name+'，请移到路旁。':''
}
async function dropAsset(type:MapObjectType,p:CanvasPoint){
  const error=obstacleError(type,p,8,6)
  if(error){actionError.value=error;return}
  const base=typeLabel(type)
  let number=objects.value.filter(o=>o.object_type===type).length+1
  const label=()=>type==='building'?number+' 号楼':base+' '+number
  while(objects.value.some(o=>o.name===label()))number++
  isSaving.value=true
  try{
    const item=await api.post<MapObject>(mapUrl(),{object_type:type,name:label(),geometry:p,
      properties:type==='building'?{floors:6,width:8,depth:6,stair_width:1.2}:{}})
    history.object(null,item);objects.value.push(item);selectObject(item)
    if(!design.step){design.reset();canvasTool.value='select'}
    else {design.reset();design.notice=item.name+'已放置。'}
    actionNotice.value=item.name+'已放置。'
  }catch(cause){actionError.value=cause instanceof Error?cause.message:'放置失败，请重试。';design.error=actionError.value}
  finally{isSaving.value=false}
}
async function setGate(p:CanvasPoint){
  clearMessages()
  const id=await roads.junction(p,true)
  design.error=networkError.value
  if(id){design.reset();design.notice='已设置疏散出口。';canvasTool.value='select'}
}
async function removeGate(id:string){
  const next=copyGraph(graph.value)
  const n=next.nodes.find(n=>n.id===id)
  if(!n)return
  n.is_exit=false
  if(await roads.commit(next,'已取消出口。')){
    design.reset();design.notice='已取消出口，原道路保留。'
  }else design.error=networkError.value
}
async function dropTool(kind:Tool,p:CanvasPoint,edgeId?:string){
  if(busy.value)return
  clearMessages()
  if(kind==='junction'){
    const id=await roads.junction(p)
    if(id){selectedNodeId.value=id;selectedEdgeId.value=null;const node=nodeById(id)!;nodeForm.value={name:node.name,x:node.x,y:node.y,is_exit:node.is_exit}}
  }else if(kind==='gate')await setGate(p)
  else if(kind==='brush'||kind==='connect'||kind==='escape'){
    const node=nearbyNode(nodes.value,p)
    if(node&&kind!=='brush')handleNodeClick(node)
    else if(kind==='escape')design.error='请点选道路上的路口。'
  }else if(!design.step||kind==='assembly_point')await dropAsset(kind as MapObjectType,p)
  else{design.place(kind,p,edgeId);if(!design.tool)canvasTool.value='select'}
}
function beginToolDrag(kind:Tool,e:PointerEvent){
  if(busy.value||!e.isPrimary||e.button!==0)return
  const p={x:e.clientX,y:e.clientY}
  dragTool.value={id:e.pointerId,kind,start:p,client:p,moved:false}
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}
function hoverTool(e:PointerEvent){
  const drag=dragTool.value
  if(!drag||drag.id!==e.pointerId)return
  drag.client={x:e.clientX,y:e.clientY}
  if(!drag.moved&&distance(drag.start,drag.client)<5)return
  drag.moved=true
  drag.point=inside(e)?rawPoint(e):undefined
  if(drag.point)pointerPoint.value=drag.point
}
function ignoreClick(){
  skipLayerChange.value=true
  window.setTimeout(()=>{skipLayerChange.value=false},0)
}
async function endToolDrag(e:PointerEvent){
  const drag=dragTool.value
  if(!drag||drag.id!==e.pointerId)return
  dragTool.value=null
  if(!drag.moved)return
  ignoreClick()
  if(!inside(e))return
  const p=rawPoint(e)
  chooseTool(drag.kind)
  await dropTool(drag.kind,p)
}
function beginDrawing(e:PointerEvent){
  if(canvasTool.value!=='brush'||e.button!==0||!e.isPrimary||busy.value||diagnosticsOpen.value)return
  e.preventDefault()
  draw.value={id:e.pointerId,points:[rawPoint(e)]}
  canvasRef.value!.setPointerCapture(e.pointerId)
}
function movePointer(e:PointerEvent){
  if(draw.value?.id===e.pointerId){
    const points=draw.value.points,p=rawPoint(e)
    if(distance(points[points.length-1],p)>.45)points.push(p)
    pointerPoint.value=p;return
  }
  if(dragPlacement.value?.id===e.pointerId){
    const drag=dragPlacement.value
    const p=rawPoint(e)
    if(distance(p,drag.point)>.4)drag.moved=true
    if(drag.moved)drag.point=p
    return
  }
  handleCanvasPointerMove(e)
}
function endPointer(e:PointerEvent){
  const stroke=draw.value
  if(stroke&&stroke.id===e.pointerId){
    draw.value=null;ignoreClick()
    const end=rawPoint(e)
    if(stroke.points.length<2&&distance(end,stroke.points[0])<1){
      networkNotice.value='按住鼠标拖动绘制，松开自动保存。';return
    }
    const points=simplifyStroke([...stroke.points,end])
    points[0]=snapRoadPoint(graph.value,points[0])
    void roads.draw(points)
    return
  }
  const marker=dragPlacement.value
  if(marker&&marker.id===e.pointerId){
    dragPlacement.value=null;ignoreClick()
    if(marker.moved&&inside(e))design.move(marker.index,rawPoint(e))
    else design.choose(marker.index)
    return
  }
  finishDrag(e)
}
function cancelPointer(){
  const drag=dragState.value
  if(drag?.kind==='node'){
    const node=nodeById(drag.id);if(node){Object.assign(node,drag.origin);selectNode(node)}
  }else if(drag){
    const obj=objects.value.find(o=>o.id===drag.id);if(obj){obj.geometry=drag.origin;selectObject(obj)}
  }
  draw.value=null;dragState.value=null;dragPlacement.value=null;dragTool.value=null
}
function pickMarker(index:number){
  const p=design.placements[index]
  if(!p||busy.value)return
  if(erasing.value){
    if(!design.available.some(entry=>entry.index===index)){
      design.error='请在对应步骤移除此标记。';return
    }
    design.erase(index);design.notice='已移除标记，可撤销。';return
  }
  if(design.step===4||!design.available.some(entry=>entry.index===index)){
    go(p.kind==='elder'?1:p.at_s?3:2)
  }
  setTool('select');design.choose(index)
}
function beginMarker(index:number,e:PointerEvent){
  if(e.button!==0||busy.value||erasing.value||design.tool||design.step===4||!design.available.some(entry=>entry.index===index))return
  if(design.placements[index]?.edge_ids.length)return
  dragPlacement.value={id:e.pointerId,index,point:rawPoint(e),moved:false}
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}
function keyboard(e:KeyboardEvent){
  if((e.target as HTMLElement)?.closest('input,textarea,select,[contenteditable=true]')||busy.value||discard.value||deletingRoad.value||deleteConfirmationOpen.value)return
  if(e.key==='Escape'){cancelPointer();setTool('select');selectedNodeId.value=null;selectedEdgeId.value=null;return}
  if((e.key==='Delete'||e.key==='Backspace')&&selectedLabel.value){
    e.preventDefault()
    if(!e.repeat)deleteSelection()
    return
  }
  if((e.ctrlKey||e.metaKey)&&['z','y'].includes(e.key.toLowerCase())){
    e.preventDefault();void undoEdit(e.key.toLowerCase()==='z'&&!e.shiftKey)
  }
}
const drawingCoords=computed(()=>draw.value?.points.map(p=>p.x+','+p.y).join(' '))
const projection=ref<SurveySite>()
watch(()=>design.step>0?JSON.stringify([nodes.value,edges.value,objects.value]):'',async (key,_,onCleanup)=>{
  projection.value=undefined
  if(!key||!nodes.value.length||!design.buildings.length)return
  const controller=new AbortController()
  onCleanup(()=>controller.abort())
  const path=props.embedded&&design.scene?'/scenes/'+design.scene.id:'/communities/'+props.community.id
  try{
    const result=await api.get<SurveySite>(path+'/exercise-map',{signal:controller.signal})
    if(!controller.signal.aborted)projection.value=result
  }catch{ /* The editable road network remains available if access preview is offline. */ }
})
const walking=computed(()=>{
  if(design.step===0||!projection.value||!design.activePath.length)return {paths:[],blocked:false}
  // Mark initial outdoor fires on the preview only. The runtime independently
  // recalculates the route as the fire spreads, is suppressed or a road reopens.
  const fires=design.step<2?[]:design.placements.filter(p=>p.kind==='fire'&&!p.object_id&&!p.at_s)
  const unavailable=new Set(design.blocked)
  if(fires.length){
    const byId=new Map(nodes.value.map(n=>[n.id,n]))
    for(const edge of edges.value){
      const a=byId.get(edge.start_node_id),b=byId.get(edge.end_node_id)
      if(a&&b&&fires.some(p=>distance(p,projectPoint(p,a,b))<=edge.width_meters/2))unavailable.add(edge.id)
    }
  }
  return walkingPreview(projection.value,graph.value,design.routeHome,design.activePath,unavailable)
})
const routeCoords=computed(()=>{
  if(walking.value.paths.length||walking.value.blocked)return walking.value.paths
  return design.path.length?[design.path.map(p=>p.x+','+p.y).join(' ')]:[]
})
onMounted(async () => {
  window.addEventListener('keydown',keyboard)
  await Promise.all([loadObjects(),loadNetwork()])
  if(!props.embedded&&typeof route.query.design==='string'){
    try{
      const scenes=await api.get<Scene[]>('/communities/'+props.community.id+'/scenes')
      const saved=scenes.find(s=>s.id===route.query.design&&s.versions[s.versions.length - 1]?.parameters.fire_source_type==='custom')
      if(saved)design.restore(saved)
    }catch{actionError.value='场景暂未读取，请刷新页面。'}
  }
  await locatePreparationIssue()
})
onDeactivated(()=>window.removeEventListener('keydown',keyboard))
onActivated(()=>{
  window.addEventListener('keydown',keyboard)
  // A preview round trip preserves the active step and the history of the canvas.
  // A saved edit in 3D becomes one reversible change when returning to the map.
  if(props.scene&&props.scene!==design.scene&&!design.dirty){
    const prior=JSON.stringify(design.layout)
    design.restore(props.scene)
    if(prior!==JSON.stringify(design.layout)){
      design.reset()
      history.fromPreview(prior)
    }
  }
})
onBeforeUnmount(()=>window.removeEventListener('keydown',keyboard))
</script>

<template>
  <component :is="embedded?'section':'main'" :id="embedded?undefined:'main-content'" class="workspace-shell map-editor map-workshop" :data-step="design.step" :class="{'map-workshop--embedded':embedded}">
    <header v-if="!embedded" class="workspace-header">
      <button class="workspace-brand workspace-brand--button" type="button" @click="emit('back')"><AppIcon name="back" />智演安巷</button>
      <div class="workspace-header__tools"><button class="text-action" type="button" @click="emit('openScenes')"><AppIcon name="tasks" />场景草稿</button><button class="text-action" type="button" @click="emit('back')">返回项目登记</button></div>
    </header>

    <section class="workspace-content" aria-labelledby="map-title">
      <div class="map-heading">
        <div class="workshop-name">
          <h1 id="map-title" :title="community.name">{{embedded?'自定义巡检':community.name.split(' · ')[0]+' · 社区地图'}}</h1>
          <span>{{design.scene?.name||currentVersion}}</span>
        </div>
        <div class="workshop-actions">
          <button type="button" :disabled="busy" @click="advanced"><AppIcon name="cube" :size="17"/>查看三维场景</button>
          <button type="button" class="workshop-save" :disabled="busy||(!unsaved&&!!design.scene)" @click="saveDesign"><AppIcon name="check" :size="17"/>{{design.pending?'保存中…':unsaved||!design.scene?'保存':'已保存'}}</button>
        </div>
      </div>
      <nav class="workshop-steps" :style="{'--active-step':design.step}" aria-label="场景配置步骤">
        <button v-for="(label,i) in steps" :key="label" type="button" :aria-current="design.step===i?'step':undefined" :data-prior="design.step>i" :disabled="busy" @click="go(i)">
          <b>{{i+1}}</b><span>{{label}}</span>
        </button>
      </nav>

      <div class="map-workbench">
        <aside class="map-index workshop-shelf" aria-label="地图工具箱"
          @pointerover="locateRow" @focusin="locateRow" @pointerleave="highlight=undefined" @focusout="highlight=undefined"
          @click="highlight=undefined">
          <div v-if="!design.step" class="map-layer-tabs" role="tablist" aria-label="地图图层"><button :aria-selected="activeLayer === 'objects'" role="tab" type="button" @click="setLayer('objects')">空间对象</button><button :aria-selected="activeLayer === 'network'" role="tab" type="button" @click="setLayer('network')">道路网络</button></div>
          <section v-for="group in shelves[design.step]" :key="group.title">
            <h3>{{group.title}}</h3>
            <div class="workshop-tiles">
              <button v-for="kind in group.items" :key="kind" type="button" :data-kind="kind" :aria-pressed="design.tool===kind" :style="{'--tool':tools[kind][2]}" :disabled="busy||isNetworkLoading||isLoading"
                @pointerdown="beginToolDrag(kind,$event)" @pointermove="hoverTool" @pointerup="endToolDrag" @pointercancel="cancelPointer"
                @click="!skipLayerChange&&chooseTool(kind)">
                <AppIcon :name="tools[kind][1]" :size="24"/><span>{{tools[kind][0]}}</span>
              </button>
            </div>
          </section>
          <div class="workshop-index" v-if="!design.step">
            <h3>{{activeLayer==='objects'?'已放置':'路口'}} <span>{{activeLayer==='objects'?objects.length:nodes.length}}</span></h3>
            <button v-for="item in activeLayer==='objects'?objects:[]" :key="item.id" :data-map-x="item.geometry.x" :data-map-y="item.geometry.y" type="button" :style="{'--tool':color(item.object_type)}" :aria-pressed="selectedObjectId===item.id" @click="setTool('select');selectObject(item)">
              <AppIcon :name="symbol(item.object_type)" :size="22"/><span>{{item.name}}</span>
              <small v-if="item.object_type==='building'&&item.properties.floors">{{item.properties.floors}} 层</small>
            </button>
            <button v-for="n in activeLayer==='network'?nodes:[]" :key="n.id" :data-map-x="n.x" :data-map-y="n.y" type="button" :aria-pressed="selectedNodeId===n.id" @click="design.tool==='connect'?handleNodeClick(n):(setTool('select'),selectNode(n))">
              <AppIcon :name="n.is_exit?'door':'junction'" :size="22"/><span>{{n.name}}</span><small v-if="n.is_exit">出口</small>
            </button>
          </div>
          <div v-else-if="design.step===1" class="workshop-index">
            <h3>住宅楼 <span>{{design.buildings.length}}</span></h3>
            <button v-for="b in design.buildings" :key="b.id" :data-map-x="b.x" :data-map-y="b.y" type="button" :aria-pressed="design.routeHome===b.id" @click="design.routeHome=b.id;chooseTool('escape')"><AppIcon name="building" :size="22"/><span>{{b.name}}</span><small v-if="b.floors">{{b.floors}} 层</small></button>
          </div>
          <div v-else class="workshop-index">
            <h3>布置清单 <span>{{sceneMarkers.length}}</span></h3>
            <button v-for="m in sceneMarkers" :key="m.index" type="button" :data-map-x="m.x" :data-map-y="m.y"
              :style="{'--tool':color(m.p.kind)}" :aria-pressed="design.selected===m.index" @click="pickMarker(m.index)">
              <AppIcon :name="symbol(m.p.kind)" :size="22"/>
              <span>{{placementName(m.p)}}<small>{{address(m.p,projection??site)}}</small></span>
              <small v-if="m.p.at_s">{{m.p.at_s}} 秒</small>
            </button>
          </div>
        </aside>
        <section class="map-stage" aria-label="社区地图编辑画布">
          <div class="map-toolrail" role="toolbar" aria-label="地图编辑工具">
            <template v-if="design.step">
              <button v-if="design.step!==4" type="button" :aria-pressed="!design.tool&&!erasing" @click="setTool('select')"><AppIcon name="move"/>选择与拖动</button>
              <span class="rail-hint">{{mapHint}}</span>
            </template>
            <template v-else>
            <button type="button" class="workshop-pointer" aria-label="选择与拖动" title="选择与拖动 (Esc)" :aria-pressed="canvasTool === 'select'" @click="setTool('select')"><AppIcon name="move"/></button>
            <template v-if="activeLayer === 'objects'"><select v-model="placementType" aria-label="待放置对象类型"><option v-for="type in objectTypes" :key="type.value" :value="type.value">{{ type.label }}</option></select><button type="button" :aria-pressed="canvasTool === 'place-object'" @click="setTool('place-object')"><AppIcon name="plus" />放置到图上</button></template>
            <template v-else>
              <button type="button" :aria-pressed="canvasTool==='place-node'" @click="setTool('place-node');resetNodeForm();networkPanel='nodes'"><AppIcon name="plus"/>放置节点</button>
              <label class="road-width">路宽<input type="number" v-model.number="roads.width" min=".5" max="30" step=".5" aria-label="新道路宽度"/>米</label>
            </template>
            </template>
            <div class="workshop-history" role="group" aria-label="编辑操作">
              <button type="button" :title="(history.previous?'撤销'+history.previous.label:'撤销')+' (Ctrl+Z)'" aria-label="撤销" :disabled="busy||!history.previous" @click="undoEdit(true)"><AppIcon name="undo" :size="17"/><span>撤销</span></button>
              <button type="button" :title="(history.next?'重做'+history.next.label:'重做')+' (Ctrl+Y)'" aria-label="重做" :disabled="busy||!history.next" @click="undoEdit(false)"><AppIcon name="redo" :size="17"/><span>重做</span></button>
              <button v-if="design.step!==4" type="button" :aria-label="erasing?'退出擦除':'擦除'" title="点选地图内容擦除，Esc 退出" :aria-pressed="erasing" :disabled="busy" @click="toggleErase"><AppIcon name="eraser" :size="18"/><span>{{erasing?'退出擦除':'擦除'}}</span></button>
              <button v-if="selectedLabel" type="button" class="workshop-remove" :title="'删除'+selectedLabel+' (Delete)'" aria-label="删除选中项" :disabled="busy" @click="deleteSelection"><AppIcon name="bin" :size="17"/><span>删除</span></button>
            </div>
            <button v-if="!design.step" class="map-check-button" type="button" :data-has-issues="planningIssues.length > 0" :aria-expanded="diagnosticsOpen" @click="diagnosticsOpen = !diagnosticsOpen"><AppIcon name="pulse" />规划检查 {{ planningIssues.length }}</button>
            <span class="map-coordinate-readout">X {{ +pointerPoint.x.toFixed(1) }} · Y {{ +pointerPoint.y.toFixed(1) }}</span>
          </div>
          <div v-if="design.step===0&&(design.notice||design.error)" class="workshop-banner" :role="design.error?'alert':'status'">{{design.error||design.notice}}</div>
          <label v-if="nearbyObjects.length > 1" class="map-nearby-picker">此处 {{nearbyObjects.length}} 个相近对象
            <select :value="selectedObjectId" @change="selectNearby"><option v-for="item in nearbyObjects" :key="item.id" :value="item.id">{{item.name}}</option></select>
            <span>选择具体对象后可拖动或用方向键移动，坐标保持真实位置。</span>
          </label>

          <div class="map-sheet" :data-step="design.step">
          <div v-if="(activeLayer === 'objects' && isLoading) || (activeLayer === 'network' && isNetworkLoading)" class="map-canvas map-canvas--state">正在读取社区空间数据…</div>
          <div v-else-if="(activeLayer === 'objects' && loadError) || (activeLayer === 'network' && networkError && !nodes.length && !design.tool)" class="map-canvas map-canvas--state map-canvas--error" role="alert"><p>{{ activeLayer === 'objects' ? loadError : networkError }}</p><button class="secondary-button" type="button" @click="activeLayer === 'objects' ? loadObjects() : loadNetwork()">重新加载</button></div>
          <div v-else ref="canvasRef" class="map-canvas map-canvas--interactive" :data-tool="canvasTool" :data-placing="design.tool" :data-stage="design.step" @click="handleCanvasClick" @pointerdown="beginDrawing" @pointermove="movePointer" @pointerup="endPointer" @pointercancel="cancelPointer">
            <svg class="map-plan" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
              <SiteIllustration :site="site" :selected="design.step===1?design.routeHome:!design.step?selectedObjectId:null" grid/>
              <g v-if="design.step>0" fill="none" stroke-linecap="round">
                <line v-for="edge in edges.filter(e=>design.blocked.has(e.id))" :key="edge.id" :x1="nodeById(edge.start_node_id)?.x" :y1="nodeById(edge.start_node_id)?.y" :x2="nodeById(edge.end_node_id)?.x" :y2="nodeById(edge.end_node_id)?.y" stroke="#b44235" :stroke-width="edge.width_meters"/>
                <line v-for="segment in projection?.walkways??[]" :key="segment.id" :x1="segment.start.x" :x2="segment.end.x" :y1="segment.start.y" :y2="segment.end.y" stroke="#a3a48a" :stroke-width="Math.min(segment.width_meters,1.4)" stroke-dasharray=".85 .5"/>
                <g v-for="(points,index) in routeCoords" :key="index" class="workshop-route">
                  <polyline :points="points" stroke="#f6fff6" stroke-width="1.8" stroke-linejoin="round"/>
                  <polyline :points="points" pathLength="1" stroke="#057559" stroke-width="1.05" stroke-linejoin="round"/>
                </g>
              </g>
              <g v-if="drawingCoords" fill="none" stroke-linejoin="round" stroke-linecap="round">
                <polyline :points="drawingCoords" stroke="#fffef1" :stroke-width="+roads.width+1.3"/>
                <polyline :points="drawingCoords" stroke="#176b5c" :stroke-width="roads.width" opacity=".86"/>
                <polyline :points="drawingCoords" stroke="white" stroke-dasharray="1.3 1.1" stroke-width=".32"/>
              </g>
              <line v-if="design.tool==='junction'&&roads.tail" stroke="#176b5c" stroke-width=".55" stroke-dasharray="1.4 1" :x1="nodeById(roads.tail)?.x" :y1="nodeById(roads.tail)?.y" :x2="pointerPoint.x" :y2="pointerPoint.y"/>
              <circle v-if="ghost?.point" :cx="ghost.point.x" :cy="ghost.point.y" fill="#effff4a3" r="2.5" stroke="#135b48" stroke-width=".3"/>
              <rect v-if="placementPreview" :x="placementPreview.x-placementPreview.width/2" :y="placementPreview.y-placementPreview.depth/2"
                :width="placementPreview.width" :height="placementPreview.depth" fill="#ffcf7277" stroke="#9b551c" stroke-dasharray=".8 .4" stroke-width=".4"/>
            </svg>
            <svg v-if="roadLayer||(!design.step&&erasing)||design.tool==='gate'||design.tool==='block'" class="network-lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
              <g v-for="edge in edges" :key="edge.id" @click.stop="selectEdge(edge,$event)" @dblclick.stop="roadLayer&&!design.tool&&addBend(true)"><line class="network-hit-line" :x1="nodeById(edge.start_node_id)?.x" :y1="nodeById(edge.start_node_id)?.y" :x2="nodeById(edge.end_node_id)?.x" :y2="nodeById(edge.end_node_id)?.y" /><line :class="[`network-line--${edge.status}`, { 'network-line--selected': edge.id === selectedEdgeId }]" :x1="nodeById(edge.start_node_id)?.x" :y1="nodeById(edge.start_node_id)?.y" :x2="nodeById(edge.end_node_id)?.x" :y2="nodeById(edge.end_node_id)?.y" /></g>
              <line v-if="connectionStart" class="network-line--draft" :x1="connectionStart.x" :y1="connectionStart.y" :x2="pointerPoint.x" :y2="pointerPoint.y" />
            </svg>
            <button v-for="group in objectMarkerGroups" :key="group.object.id" class="map-marker" :data-above="labelAbove(group.object)" :title="group.members.map(o=>o.name).join('、')" :class="`map-marker--${group.object.object_type}`" :data-selected="group.object.id === selectedObjectId" :data-short="group.members.length>1 ? group.members.length+'处' : compactObjectLabel(group.object)" :data-dragging="dragState?.kind === 'object' && dragState.id === group.object.id" :style="{ left: `${group.object.geometry.x}%`, top: `${group.object.geometry.y}%`, '--offset': (Number(group.object.properties.depth??3)/2 * canvasSize.height/100+3)+'px' }" type="button" :aria-label="group.members.length>1 ? `${group.object.name}附近${group.members.length}个对象，选择后可切换具体对象` : `${group.object.name}，拖动或使用方向键调整位置`" @pointerdown="(group.members.length===1 || selectedObjectId===group.object.id) && startDrag('object', group.object.id, $event)" @click.stop="handleObjectClick(group.object)" @keydown="nudge('object', group.object.id, $event)"><span>{{ typeLabel(group.object.object_type) }}</span>
              <AppIcon v-if="['fire_hydrant','fire_lane','assembly_point','exit','road'].includes(group.object.object_type)"
                :name="group.object.object_type==='fire_hydrant'?'hydrant':group.object.object_type==='assembly_point'?'people':group.object.object_type==='exit'?'door':'route'" :size="18"/>
              <strong>{{ group.object.name }}</strong></button>
            <button v-for="node in showNodes ? nodes : []" :key="node.id" class="road-node" :title="node.name" :data-order="design.step===1?routeLabel(node.id):0" :class="{ 'road-node--exit': node.is_exit, 'road-node--isolated': !!reachability?.exit_node_count&&reachability.unreachable_node_ids.includes(node.id) }" :data-selected="node.id === selectedNodeId || node.id === connectionStartId || node.id===roads.tail || design.step===1&&routeLabel(node.id)>0" :data-short="node.is_exit ? '门' : '点'" :data-dragging="dragState?.kind === 'node' && dragState.id === node.id" :style="{ left: `${node.x}%`, top: `${node.y}%` }" type="button" :aria-label="`${node.name}${node.is_exit ? '，疏散出口' : ''}`" @pointerdown="startDrag('node', node.id, $event)" @click.stop="handleNodeClick(node)" @keydown="nudge('node', node.id, $event)"><span>{{design.step===1&&routeLabel(node.id)?routeLabel(node.id):node.is_exit?'出':''}}</span><strong>{{ node.name }}</strong></button>
            <template v-if="(roadLayer&&!erasing)||design.step">
              <button v-for="o in (design.step===1&&erasing?basePins.filter(o=>o.type==='assembly_point'):[])" :key="o.id" type="button" class="workshop-base-pin workshop-removable" :aria-label="'擦除'+o.name" :style="{left:o.x+'%',top:o.y+'%',background:color(o.type)}" @click.stop="selectedObjectId=o.id;requestDelete()"><AppIcon name="people" :size="14"/></button>
              <span v-for="o in basePins.filter(o=>!(design.step===1&&erasing&&o.type==='assembly_point'))" :key="o.id" class="workshop-base-pin" :style="{left:o.x+'%',top:o.y+'%',background:color(o.type)}"><AppIcon :name="symbol(o.type)" :size="14"/></span>
              <span v-for="b in design.buildings" :key="b.id" class="workshop-building-name" :style="{left:b.x+'%',top:(b.y+b.depth/2)+'%'}">{{b.name}}</span>
            </template>
            <button v-for="m in sceneMarkers" :key="'placement-'+m.index" type="button" class="workshop-placement" :data-selected="design.selected===m.index" :data-kind="m.p.kind"
              :style="{left:(dragPlacement?.index===m.index&&dragPlacement.moved?dragPlacement.point.x:m.x)+'%',top:(dragPlacement?.index===m.index&&dragPlacement.moved?dragPlacement.point.y:m.y)+'%',background:color(m.p.kind),'--shift':m.offset*16+'px'}"
              :title="address(m.p,projection??site)" :aria-label="placementName(m.p)+' · '+address(m.p,projection??site)" @pointerdown.stop="beginMarker(m.index,$event)" @click.stop="!skipLayerChange&&pickMarker(m.index)">
              <AppIcon :name="symbol(m.p.kind)" :size="20"/><small v-if="m.p.at_s">+{{m.p.at_s}}s</small><small v-else-if="m.p.count>1">×{{m.p.count}}</small>
            </button>
            <i v-if="highlight" class="workshop-locator" aria-hidden="true" :style="{left:highlight.x+'%',top:highlight.y+'%'}"/>
            <div v-if="draftPoint || placementPreview" class="map-draft-marker" :style="{ left: `${placementPreview?.x??draftPoint?.x}%`, top: `${placementPreview?.y??draftPoint?.y}%` }"><span>待保存</span></div>
            <button v-for="issue in planningIssues.filter((item) => !design.step && !design.tool && item.layer === activeLayer && item.point)" :key="issue.id" class="map-diagnostic-pin" :data-tone="issue.tone" :style="{ left: `${issue.point?.x}%`, top: `${issue.point?.y}%` }" type="button" :aria-label="issue.title" @click.stop="focusIssue(issue)">!</button>
            <aside v-if="diagnosticsOpen" class="map-diagnostics" aria-label="规划检查结果"><div><strong>规划检查</strong><button type="button" aria-label="关闭规划检查" @click="diagnosticsOpen = false"><AppIcon name="close" /></button></div><p v-if="!planningIssues.length">当前未发现基础空间配置问题。</p><button v-for="issue in planningIssues" v-else :key="issue.id" type="button" :data-tone="issue.tone" @click="focusIssue(issue)"><strong>{{ issue.title }}</strong><span>{{ issue.detail }}</span></button></aside>
          </div>
          </div>
          <div class="map-stage__caption">
            <span>{{design.step?stageCount:mapHint}}</span>
            <div class="workshop-actions">
              <button v-if="design.step" type="button" :disabled="busy" @click="go(design.step-1)">上一步</button>
              <button v-if="design.step<4" type="button" :disabled="busy" class="workshop-next" @click="go(design.step+1)">下一步 · {{steps[design.step+1]}} <AppIcon name="arrowRight" :size="16"/></button>
            </div>
          </div>
        </section>
        <ExerciseInspector v-if="design.step" ref="inspector" @task-dirty="taskDirty=$event" :design="design" :site="projection??site" :blocked="walking.blocked" @jump="go" @run="run" @pick-route="chooseTool('escape')" @gate="removeGate" />
        <aside v-else-if="activeLayer === 'objects'" class="map-inspector" aria-labelledby="inspector-title">
          <div class="map-inspector__heading"><h2 id="inspector-title">{{ selectedObject ? '对象属性' : draftPoint ? '确认放置' : '空间对象' }}</h2><button v-if="selectedObject || draftPoint" class="text-action" type="button" :disabled="isSaving || isDeleting" @click="resetObjectForm">取消选择</button></div>
          <p v-if="actionError" class="message message--error" role="alert">{{ actionError }}</p>
          <p v-else-if="actionNotice" class="message message--success" role="status">{{ actionNotice }}</p>
          <div v-else-if="!selectedObject && !draftPoint" class="map-lesson">
            <strong>{{canvasTool==='place-object'?'点选地图位置':'拖入楼栋或设施'}}</strong>
            <p>{{canvasTool==='place-object'?'调整名称和位置后确认放置。':'选中已有对象可以移动、改名和调整尺寸。'}}</p>
          </div>
          <p v-else>{{selectedObject?'已选 '+selectedObject.name:'确认放置位置'}}</p>
          <button v-if="selectedObject && lastMove?.id===selectedObject.id" type="button" class="secondary-button" :disabled="isSaving" @click="undoEdit(true)">撤销上次移动</button>
          <form class="map-object-form" @submit.prevent="saveObject">
            <label for="object-type">对象类型</label><select id="object-type" v-model="form.object_type"><option v-for="type in objectTypes" :key="type.value" :value="type.value">{{ type.label }}</option></select>
            <label for="object-name">对象名称</label><input id="object-name" ref="objectNameInput" v-model="form.name" required minlength="2" maxlength="120" placeholder="例如：1 号住宅楼" />
            <div class="coordinate-fields"><div><label for="object-x">横坐标 X</label><input id="object-x" v-model.number="form.x" type="number" required min="0" max="100" step="any" /></div><div><label for="object-y">纵坐标 Y</label><input id="object-y" v-model.number="form.y" type="number" required min="0" max="100" step="any" /></div></div>
            <p class="form-hint">中心坐标以米为单位，X 向右，Y 向下。</p>
            <label for="object-note">现场备注 <span>可选</span></label><textarea id="object-note" v-model="form.note" rows="2" maxlength="500" placeholder="例如：六层住宅，东侧有疏散楼梯。"></textarea>
            <details v-if="form.object_type==='building'" class="map-building-properties"><summary>住宅尺寸与房间表</summary>
              <label>楼层数<input v-model.number="buildingForm.floors" type="number" min="1" max="20" step="1" required/></label>
              <label>建筑宽度（米）<input v-model.number="buildingForm.width" type="number" min="2" max="20" step="0.1" required/></label>
              <label>建筑进深（米）<input v-model.number="buildingForm.depth" type="number" min="2" max="20" step="0.1" required/></label>
              <label>楼梯净宽（米）<input v-model.number="buildingForm.stair_width" type="number" min="0.6" max="3" step="0.1" required/></label>
              <label>每层房间表（JSON，可留空采用现有双房模板）<textarea v-model="buildingForm.rooms" rows="6" maxlength="16000" spellcheck="false" placeholder='[{"id":"kitchen_a","label":"101户厨房","x_offset":-2.1,"y_offset":-2.35,"width":3.6,"depth":3,"capacity":4}]'/></label>
              <p>房间位置相对楼栋中心，前沿须对齐公共走廊并避开楼梯；示例适用16×9米建筑。当前支持走廊式、每间1–4人的站位模型，保存时校验净空与总容量。</p>
            </details>
            <div class="object-form-actions">
            <button class="primary-button" type="submit" :disabled="isSaving || isDeleting || (!selectedObject && !draftPoint)">{{ isSaving ? '正在保存…' : selectedObject ? '保存对象属性' : '确认放置对象' }}</button>
            <button v-if="selectedObject" class="danger-button" type="button" :disabled="isSaving || isDeleting" @click="requestDelete">删除此对象</button>
            </div>
          </form>
        </aside>

        <aside v-else class="map-inspector network-inspector" aria-labelledby="network-title">
          <div class="map-inspector__heading"><h2 id="network-title">道路网络</h2><button class="text-action" type="button" :disabled="isNetworkLoading || isNetworkSaving" @click="loadNetwork()">重新检查</button></div>
          <p v-if="networkError" class="message message--error" role="alert">{{ networkError }}</p><p v-else-if="networkNotice" class="message message--success" role="status">{{ networkNotice }}</p>
          <p v-else class="form-hint">拖路口调整道路，点路段插入拐点。</p>
          <section v-if="reachability" class="reachability-result" :data-status="reachability.status" aria-live="polite"><strong>{{ reachability.summary }}</strong><p>出口 {{ reachability.exit_node_count }} 个 · 可达 {{ reachability.reachable_nodes }}/{{ reachability.total_nodes }} · 阻断 {{ reachability.blocked_edge_count }} 条</p></section>
          <nav class="network-editor-tabs" aria-label="道路网络编辑任务"><button type="button" :aria-pressed="networkPanel === 'nodes'" @click="networkPanel = 'nodes'"><AppIcon name="target" /><span>节点</span><b>{{ nodes.length }}</b></button><button type="button" :aria-pressed="networkPanel === 'edges'" @click="networkPanel = 'edges'"><AppIcon name="route" /><span>连线</span><b>{{ edges.length }}</b></button><button type="button" :aria-pressed="networkPanel === 'status'" @click="networkPanel = 'status'"><AppIcon name="pulse" /><span>状态</span><b>{{ edges.length }}</b></button></nav>
          <form v-if="networkPanel === 'nodes'" class="map-object-form network-form" @submit.prevent="saveNode">
            <div class="form-title-row"><h3>{{ selectedNode ? '编辑道路节点' : '确认节点位置' }}</h3><button v-if="selectedNode || draftPoint" class="text-action" type="button" @click="resetNodeForm">新增节点</button></div>
            <p class="form-hint">使用上方“放置节点”在画布确定位置，已保存节点可直接拖动。</p>
            <label for="node-name">节点名称</label><input id="node-name" ref="nodeNameInput" v-model="nodeForm.name" required minlength="2" maxlength="120" placeholder="例如：3 号楼路口" />
            <div class="coordinate-fields"><div><label for="node-x">横坐标 X</label><input id="node-x" v-model.number="nodeForm.x" type="number" required min="0" max="100" step="any" /></div><div><label for="node-y">纵坐标 Y</label><input id="node-y" v-model.number="nodeForm.y" type="number" required min="0" max="100" step="any" /></div></div>
            <label class="checkbox-field" for="node-exit"><input id="node-exit" v-model="nodeForm.is_exit" type="checkbox" />作为疏散出口节点</label>
            <button class="secondary-button" type="submit" :disabled="isNetworkSaving || (!selectedNode && !draftPoint)">{{ isNetworkSaving ? '正在保存…' : selectedNode ? '保存节点修改' : '确认放置节点' }}</button>
            <button v-if="selectedNode" class="danger-button" type="button" :disabled="busy" @click="deletingRoad={node:selectedNode}">删除路口</button>
          </form>
          <form v-else-if="networkPanel === 'edges'" class="map-object-form network-form" @submit.prevent="addEdge">
            <h3>道路参数</h3><p class="form-hint">可用画布“连接两点”快速选择起终点，也可在此手动切换。</p>
            <p v-if="nodes.length < 2" class="network-inline-warning">至少需要两个道路节点。</p>
            <template v-else><label for="edge-name">道路名称</label><input id="edge-name" v-model="edgeForm.name" required minlength="2" maxlength="120" placeholder="例如：北侧消防通道" /><div class="coordinate-fields"><div><label for="edge-start">起点</label><select id="edge-start" v-model="edgeForm.start_node_id"><option v-for="node in nodes" :key="node.id" :value="node.id">{{ node.name }}</option></select></div><div><label for="edge-end">终点</label><select id="edge-end" v-model="edgeForm.end_node_id"><option v-for="node in nodes" :key="node.id" :value="node.id">{{ node.name }}</option></select></div></div><label for="edge-width">有效宽度（米）</label><input id="edge-width" v-model.number="edgeForm.width_meters" type="number" required min="0.5" max="30" step="0.1" /><button class="secondary-button" type="submit" :disabled="isNetworkSaving || edgeForm.start_node_id === edgeForm.end_node_id">{{ isNetworkSaving ? '正在连接…' : '保存道路连接' }}</button></template>
          </form>
          <form v-else-if="selectedEdge" class="map-object-form network-form" @submit.prevent="editEdge">
            <div class="form-title-row"><h3>编辑道路</h3><button type="button" class="text-action" @click="selectedEdgeId=null">全部路段</button></div>
            <label for="road-name">道路名称</label><input id="road-name" v-model.trim="editRoad.name" minlength="2" maxlength="120" required/>
            <label for="road-width">有效宽度（米）</label><input id="road-width" v-model.number="editRoad.width_meters" min=".5" max="30" step=".1" type="number" required/>
            <label for="road-status">通行状态</label><select id="road-status" v-model="editRoad.status"><option value="open">畅通</option><option value="restricted">受限</option><option value="blocked">阻断</option></select>
            <button class="primary-button" type="submit" :disabled="busy">保存道路修改</button>
            <button class="secondary-button" type="button" :disabled="busy" @click="addBend(!!edgePick)">插入拐点</button>
            <button class="danger-button" type="button" :disabled="busy" @click="deletingRoad={edge:selectedEdge}">删除路段</button>
          </form>
          <section v-else class="edge-register" aria-labelledby="edge-register-title"><h3 id="edge-register-title">道路通行状态</h3><div v-if="edges.length"><div v-for="edge in edges" :key="edge.id" class="edge-row" :data-selected="edge.id === selectedEdgeId" @click="selectEdge(edge)"><div><strong>{{ edge.name }}</strong><span>{{ nodeById(edge.start_node_id)?.name }} — {{ nodeById(edge.end_node_id)?.name }} · {{ edge.width_meters }} 米</span></div><select @click.stop :value="edge.status" :disabled="isNetworkSaving" :aria-label="`${edge.name}通行状态`" @change="changeEdgeStatus(edge, ($event.target as HTMLSelectElement).value as RoadEdgeStatus)"><option value="open">畅通</option><option value="restricted">受限</option><option value="blocked">阻断</option></select></div></div><div v-else class="network-panel-empty"><AppIcon name="route" /><strong>尚无道路</strong><p>在画布上依次点击两个节点完成连线。</p><button class="secondary-button" type="button" @click="networkPanel = 'edges'; setTool('connect')">开始连接</button></div></section>

        </aside>
      </div>
    </section>
    <UiConfirmDialog :open="deleteConfirmationOpen" title="删除地图对象" :description="removalHint" confirm-label="删除对象" danger :busy="isDeleting" @cancel="deleteConfirmationOpen = false" @confirm="deleteSelectedObject" />
    <UiConfirmDialog :open="!!deletingRoad" title="删除道路" :description="roadRemovalHint" confirm-label="删除" danger :busy="isNetworkSaving" @cancel="deletingRoad=null" @confirm="deleteRoad()"/>
    <UiConfirmDialog :open="discard" title="布置还未保存" description="离开将放弃未保存的场景布置。社区地图已单独保存。" confirm-label="放弃并离开" cancel-label="继续编辑" danger @cancel="leave(false)" @confirm="leave(true)"/>
    <Teleport to="body"><span v-if="ghost" class="workshop-ghost" :style="{left:ghost.client.x+'px',top:ghost.client.y+'px',color:tools[ghost.kind][2]}"><AppIcon :name="tools[ghost.kind][1]" :size="25"/>{{tools[ghost.kind][0]}}</span></Teleport>
  </component>
</template>
