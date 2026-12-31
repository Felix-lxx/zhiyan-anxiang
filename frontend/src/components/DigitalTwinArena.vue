<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { BuildingReleaseVisuals } from '../three/buildingReleaseVisuals'
import type { BuildingReleaseSignal } from '../domain/agent'
import { useSceneOverlayLayout } from '../composables/useSceneOverlayLayout'

const sceneUtilities = useSceneOverlayLayout()
import * as THREE from 'three'
import { drawingRatio, usesSoftwareRendering } from '../three/renderProfile'
import { releaseLighting } from '../three/releaseLighting'
import { ContactShading } from '../three/contactShading'
import { courtyardGround, fitChargingShelter } from '../three/courtyardGround'
import { residentialLayout, type Residence } from '../three/residentialLayout'
import { BlenderLibrary, fitResidence } from '../three/blenderAssets'
import { createFireStation, createRoadBarrier } from '../three/communityModels'
import { roadDistance } from '../three/roadSurface'
import { finishedRoads } from '../three/roadFinish'
import { SceneMaterials, displayHeight as legacyDisplayHeight } from '../three/sceneMaterials'
import { createPerson, createPatrolRobot, posePerson } from '../three/actors'
import { CrowdRenderer } from '../three/crowdRenderer'
import { ActorAssets, type ActorAssetStatus } from '../three/actorAssets'
import { ActorMotion, recordTrailVertex } from '../three/actorMotion'
import { helperIdentity, helperPresentation, meetingRoute, presentHelpers, type HelperState } from '../three/helperPresentation'
import { closeSky, detailVisibility } from '../three/sceneDetail'
import { responseCamera, sprayCamera, type ResponseView } from '../three/responseCamera'
import ResponseViewSelect from './ResponseViewSelect.vue'
import { VehicleVisuals } from '../three/vehicleVisuals'
import { RescueVisuals, type RescueResident } from '../three/rescueVisuals'
import type { Vehicle, SpatialPreview, RescueAction } from '../domain/drill'
import { IncidentClock, VisualClock } from '../three/visualClock'
import { FireEffects } from '../three/fireEffects'
import { placeSceneLabels } from '../three/sceneLabels'
import { createStairFlight, stairSurface, stairHeight, type StairSurface } from '../three/stairFlight'
import { createStairEnclosure, stairwellPlan, type KitchenStairwell } from '../three/kitchenStairwell'
import { batchStaticParts } from '../three/staticMeshBatch'
import { IndoorFireVisuals } from '../three/indoorFireVisuals'
import { indoorCameraOffset, kitchenFloorFrame, fireSourceCamera, kitchenCamera, stoveCamera } from '../three/indoorGeometry'
import { cutFloor, stairOpenings, floorContainsHeight } from '../three/indoorGeometry'
import type { IndoorState } from '../domain/indoor'
import { RoadVisuals } from '../three/roadVisuals'
import { createRouteGuide } from '../three/routeGuide'
import { assemblyAttendance, createAssemblyPoint, type AssemblyResident } from '../three/assemblyPoint'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import AppIcon from './AppIcon.vue'
import { CommunitySiteVisuals } from '../three/communitySiteVisuals'
import { floorConnectionPolygons, createFloorConnections, sideEntryClearance, type FloorPassage } from '../three/floorConnections'
import { declaredDoorways, renderedDoorways, type DwellingDoorways } from '../three/interiorDoorways'
import { alignPlanarTexture } from '../three/planarGeometry'
import { createFloorArchitecture, createCorridorFinish } from '../three/floorArchitecture'
import { createExitMarker, fitDetailedExit } from '../three/exitMarker'
import { fitStaticFootprint } from '../three/staticFootprint'
import { IncidentVisuals } from '../three/incidentVisuals'
import { createMapView, frameIncident } from '../three/mapView'
import type { FireSample, Incident } from '../domain/mapDirector'
import { PatrolMotion } from '../three/patrolMotion'
import { PatrolCoverage } from '../three/patrolCoverage'
import type { PointM, SurveyProjection } from '../domain/patrol'

interface WalkingPath {
  walk_path?: Array<{x:number; y:number; height?:number}>
  fire_avoidance?: 'waiting' | 'retreating' | 'escaping'
}
interface Resident extends RescueResident, WalkingPath { height?: number; building_id?: string; floor?: number; current_floor?: number; indoor_stage?: string; current_edge_id?: string | null; id: string; label: string; vulnerable: boolean; status: string; x: number; y: number; progress: number; exit?: 'north' | 'south'; behavior?: string; smoke_exposure?: number; congestion?: number; queue_seconds?: number; last_location?: string; assisted?: boolean; search_responsible?: string; speed_factor?: number; route_points?: Array<{ x: number; y: number; height?: number }>; route_edge_ids?: string[]; route_reachable?: boolean; estimated_seconds?: number }
interface SpatialEdgeState { id: string; name?:string; start_node_id?:string; end_node_id?:string; kind: string; start: { x: number; y: number; height: number }; end: { x: number; y: number; height: number }; width_meters: number; density_percent?: number; live_occupancy?: number; waiting_count?: number; capacity_persons?: number }
interface Resident { traits?:string[];walking_speed?:number;preparation_seconds?:number;household_label?:string;profile_label?:string;notification_state?:'unnotified'|'sent'|'confirmed'; motion_trace?: Array<{ x:number; y:number; height:number; at_seconds:number }> }
interface RoadEdgeState { geometry_blocked?: boolean; blocked_reason?: string; reserved_by_vehicle?: string | null; id: string; name: string; start: { x: number; y: number }; end: { x: number; y: number }; width_meters: number; status: 'open' | 'restricted' | 'blocked'; blocked_by_event: boolean; risk_score: number; smoke_risk?: number; density_percent?: number; live_occupancy?: number; waiting_count?: number; capacity_persons?: number; flow_capacity_per_second?: number }
interface Simulation {
  map_only?:boolean
  preview_passages?:SpatialEdgeState[]
  patrol?: SurveyProjection
  community?: import('../domain/community').CommunityTraining | null
  vehicles?: Vehicle[]
  spatial_network?: { nodes: Array<{id:string;name:string;x:number;y:number;height:number;kind:string;floor:number;is_exit?:boolean;building_id?:string;width?:number;depth?:number;door_aperture_width?:number}>; edges: SpatialEdgeState[]; stairwells?:Record<string,KitchenStairwell> }
  world?: { ignition_mode?:string; map_incidents?:Incident[]; residential_units?:{dwellings:DwellingDoorways[]};schema_version?: number; spatial_units?:{height_mode?:string;ground_floor_height_meters?:number}; parameters?: { start_time?: string; wind_direction?: string; fire_floor?:number }; fire_source?: { location: { object_id: string }; device_id?: string; ignition_position?: { x: number; y: number; height: number } }; objects: Array<{ id: string; name: string; type: string; x: number; y: number; width: number; depth: number; floors: number; entry: { x: number; y: number } }>; fire_origin: { x: number; y: number; height?:number } } | null
  helpers?: HelperState[]
  fire: { intensity: number; smoke_radius: number; temperature: number; sources?:FireSample[]; pedestrian_limits?: Array<{x:number; y:number; height:number; radius:number}> }
  environment: { power_interrupted?:boolean; indoor?:IndoorState; primary_hydrant_id?:string|null; hydrants?:Array<{id:string;name:string;state:string}>; south_lane: string; east_hydrant: string; visibility: number; blockages?: Array<{ x: number; y: number; target: string; road_edge_id?: string }> }
  sensors: { temperature: number; smoke_ppm: number; alarm: boolean }
  residents: Resident[]
  summary: { total: number; evacuated: number; moving: number; vulnerable: number; missing?: number; smoke_exposed?: number; congested?: number; north_load?: number; south_load?: number }
  road_network?: { nodes: Array<{ id: string; name: string; x: number; y: number; is_exit: boolean }>; edges: RoadEdgeState[] }
}
interface Robot { state: string; battery: number; x: number; y: number; route: string[]; reason: string; task_queue?: Array<{ id: string; label: string; status: string; progress?: number; ends_at_seconds?: number; route_points?: Array<{ x: number; y: number; height?: number }> }> }
interface DrillEvent { sequence: number; event_type: string; message: string; payload?: { origin?:number[]; target_xy_m?:number[]; x?: number; y?: number; target?: string; route_points?: Array<{ x: number; y: number; height?: number }>; severity?: string } }
export interface AssistantSceneContext { kind: 'resident' | 'road' | 'robot' | 'object'; id?: string; label: string; type?: string; detail?: string; x?: number; y?: number }
type SelectedObject = { deviceId?:string; doorId?:string; zoneId?:string; objectId?:string; hydrantId?:string; fireRoom?:{floor:number;room:string}; title: string; type: string; detail: string; action?: string; residentId?: string; roadEdgeId?: string; spatialEdgeId?:string; vehicleId?: string; x?: number; y?: number }
type SpatialIntent =
  | { kind: 'road'; edgeId: string }
  | { kind: 'robot'; x: number; y: number; target: string }
  | { kind: 'residents'; residentIds: string[]; exit: 'north' | 'south'; action: 'evacuate' | 'priority_assist' }
type OperationPreview = Omit<SpatialPreview, 'intent' | 'expected_sequence' | 'residents'> & {
  expected_sequence?: number
  residents?: Resident[]
}

const props = defineProps<{
  mapEditing?:boolean
  mapFlat?:boolean
  patrolEvidence?:SurveyProjection|null
  placementPoints?:PointM[]
  buildingSignals?:BuildingReleaseSignal[]
  routePreview?: Array<WalkingPath & {id:string;exit?:'north'|'south';route_kind?:'robot';route_points?: Array<{x:number;y:number;height?:number}>}>
  robotRoutePreview?: Array<{ x: number; y: number; height?: number }>
  operationPreview?: OperationPreview | null
  operationBusy?: boolean
  status: string
  elapsedSeconds: number
  robot: Robot | null
  simulation: Simulation | null
  interactive?: boolean
  events?: DrillEvent[]
  compact?: boolean
  worldLabel?: string
  effectsEnabled?: boolean
  highContrast?: boolean
  cameraEnabled?: boolean
  fireSourceSelection?: { enabled: boolean; selectedId: string; eligibleIds: string[] }
  roomSelection?: boolean
  groundSelection?: boolean
  facilityIds?:string[]
  indoorFloor?: number
}>()
const emit = defineEmits<{
  mapPress:[x:number,y:number]
  mapFallback:[]
  inject: [eventType: 'channel_blocked' | 'hydrant_failure' | 'resident_missing', context?: { x?: number; y?: number; target?: string; road_edge_id?: string; hydrant_id?:string }]
  robotCommand: [command: 'step' | 'broadcast' | 'replan']
  robotTarget: [context: { x: number; y: number; target: string }]
  residentCommand: [context: { residentIds: string[]; exit: 'north' | 'south'; action: 'evacuate' | 'priority_assist' }]
  previewAction: [intent: SpatialIntent]
  confirmAction: []
  cancelAction: []
  reopenRoad: [edgeId: string]
  selection: [ids: string[]]
  contextSelection: [context: AssistantSceneContext | null]
  askAssistant: [context: AssistantSceneContext]
  dispatchVehicle: [id: string]
  fireSourcePick: [objectId: string]
  fireRoomPick: [selection:{floor:number;room:string}]
  groundPick: [point:PointM]
  inspectIndoor: [doorId?: string]
  inspectDevice: [deviceId: string]
  indoorFocus: [value: { buildingId: string; floor: number;zoneId?:string }]
  indoorZone: [id:string]
}>()

const host = ref<HTMLDivElement | null>(null)
const signLayer = ref<HTMLDivElement | null>(null)
const signElements = new Map<THREE.Sprite,HTMLSpanElement>()
const viewMode = ref<'director' | 'robot' | 'resident' | 'rescue'>('director')
const selected = ref<SelectedObject | null>(null)
const isDraggingEvent = ref(false)
const selectedResident = ref('')
const renderError = ref('')
const interactionNotice = ref('')
const toolMode = ref<'inspect' | 'block' | 'robot' | 'residents'>('inspect')
const selectedResidents = ref<string[]>([])
const directorCue = ref('')
const inspectorOpen = computed(() => Boolean(selected.value && viewMode.value !== 'resident' && toolMode.value !== 'residents' && !props.compact && !props.operationPreview && !props.operationBusy))

function assistantContext(value: SelectedObject | null): AssistantSceneContext | null {
  if (!value) return null
  const kind: AssistantSceneContext['kind'] = value.residentId ? 'resident' : value.roadEdgeId ? 'road' : value.action === 'robot' || /机器人|具身智能体/.test(value.title + value.type) ? 'robot' : 'object'
  return { kind, id: value.residentId ?? value.roadEdgeId ?? value.deviceId ?? value.doorId ?? value.hydrantId ?? value.vehicleId ?? value.objectId, label: value.title, type: value.type, detail: value.detail, x: value.x, y: value.y }
}
function askAboutSelection(): void { const context = assistantContext(selected.value); if (context) emit('askAssistant', context) }
watch(selected, value => emit('contextSelection', assistantContext(value)), { deep: true })

let scene: THREE.Scene
let passageFocusGuide: THREE.Group | null = null
let camera: THREE.PerspectiveCamera
let renderer: THREE.WebGLRenderer
let controls: OrbitControls
let animationFrame = 0
const firstFrame = ref(true)
let software = false
let frameFence: WebGLSync | null = null
let nextDraw = 0
let slowDraw = false
let submittedAt = 0

function prioritizeInput(event: Event) {
  if (!slowDraw || !(event.target instanceof Node)) return
  if (event.target === renderer.domElement) nextDraw = 0
  else nextDraw = Math.max(nextDraw, performance.now() + 450)
}

// Never block the main thread waiting for an earlier software-rendered frame.
function framePending() {
  if (!frameFence) return false
  const gl = renderer.getContext() as WebGL2RenderingContext
  if (gl.clientWaitSync(frameFence, 0, 0) === gl.TIMEOUT_EXPIRED) return true
  gl.deleteSync(frameFence)
  frameFence = null
  // Software drivers can spend seconds presenting the frame after render()
  // returns. Measure through completion, then give the event loop a turn.
  const now = performance.now()
  const cost = now - submittedAt
  slowDraw = cost > 100
  if (slowDraw && !userOrbiting) {
    nextDraw = Math.max(nextDraw, now + Math.min(1500, cost * .8))
    return true
  }
  return false
}
const bufferSize = new THREE.Vector2()
const detailPosition = new THREE.Vector3()
const pendingDetails = new Map<THREE.Group, () => void>()

function requestDetail(root: THREE.Group, load: () => void) {
  if (customView.value || quality.value === 'low' || firstFrame.value) pendingDetails.set(root, load)
  else load()
}

function requestRobot(root: THREE.Group) {
  if (!root.userData.assetModelStatus && !pendingDetails.has(root))
    requestDetail(root, () => { void actorAssets.robot(root) })
}

function loadVisibleDetails() {
  for (const [root, load] of pendingDetails) {
    // At overview scale the rig of a single truck is larger than the whole
    // neighbourhood. Stream its moving parts only on approach.
    if(customView.value||quality.value==='low'){
      if(!root.visible)continue
      // Pooled resident models are children of their moving world anchors.
      root.getWorldPosition(detailPosition)
      if(camera.position.distanceToSquared(detailPosition)>(quality.value==='low'?18:44)**2)continue
    }
    pendingDetails.delete(root)
    load()
  }
}
let resizeObserver: ResizeObserver
let drawable = false
let robotGroup: THREE.Group
let routeLine: THREE.Line | null = null
let fireLight: THREE.PointLight
let ambientLight: THREE.HemisphereLight
let userOrbiting = false
let communityOverview = false
const helperMeshes = new Map<string, THREE.Group>()
let studioEnvironment: THREE.WebGLRenderTarget | undefined
const communityContext = new Set<THREE.Object3D>()
const roomInspection = ref(false)
const inspectionZoneId = ref<string>()
let groundPlane: THREE.Mesh
let sky:ReturnType<typeof closeSky>
let isNight=false
let courtyardShading: ContactShading | undefined
let blockageLayer: THREE.Group
let environmentAssetLayer: THREE.Group
let communitySite: CommunitySiteVisuals | null = null
let roadNetworkLayer: THREE.Group
let residentRouteLayer: THREE.Group
let residentTrailLayer: THREE.Group
let helperLinkLayer: THREE.Group
let indoorGeometry: THREE.Group
const marquee = ref<{left:number;top:number;width:number;height:number}|null>(null)
const sceneMaterials = new SceneMaterials(() => markRenderDirty())
let fireEffects: FireEffects
let lastFrameTime = 0
let visualSeconds = 0
const effectClock = new VisualClock()
const incidentClock = new IncidentClock()
let frameCount = 0
let sampleStarted = 0
let slowFrameSamples = 0
const fps = ref(0)
const customView = computed(()=>props.simulation?.world?.ignition_mode==='map'||Boolean(props.mapEditing))
let mapPixelRatio = 1
const quality = ref<'low' | 'medium' | 'high'>(window.innerWidth < 760 ? 'low' : customView.value || props.placementPoints || (navigator.hardwareConcurrency ?? 8) <= 4 ? 'medium' : 'high')
const residentMeshes = new Map<string, THREE.Group>()
let crowdRenderer: CrowdRenderer | undefined
const gateChoices = ref<Array<'gatenorth'|'gatesouth'>>([])
const incompatibleGates = ref(new Set<string>())
const pendingGates = ref(new Set<string>())
const failedGates = ref(new Set<'gatenorth'|'gatesouth'>())
const library = new BlenderLibrary(markRenderDirty, name => {
  if (name === 'gatenorth' || name === 'gatesouth') {failedGates.value.add(name);pendingGates.value.delete(name)}
  flashNotice('模型载入失败 · '+name)
})
// Keep off-screen buildings and street props off the network until the first exterior view.
const exteriorJobs: Array<() => Promise<void> | undefined> = []
const loadingExterior = ref(true)
let exteriorReady = false
let exteriorTimer = 0
function attachExterior(...args: Parameters<BlenderLibrary['attach']>) {
  if (exteriorReady) library.attach(...args)
  else exteriorJobs.push(() => library.attach(...args))
}
function loadExterior() {
  if (exteriorReady) return
  exteriorReady=true
  const jobs = exteriorJobs.splice(0).map(job => job())
  jobs.push(loadEnvironmentAssets().catch(() => {
    if (!destroyed) flashNotice('精细环境资源暂不可用，基础现场和演练操作仍可使用。')
  }))
  void Promise.allSettled(jobs).then(() => {
    if (!destroyed) { loadingExterior.value = false; renderDirty = true; if(renderer)renderer.shadowMap.needsUpdate=true
      if(outage){applyOutage(false);applyOutage(true)}
    }
  })
}
let residences = new Map<string,Residence>()
const buildingMeshes = new Map<string, THREE.Object3D>()
const buildingReleaseVisuals=new BuildingReleaseVisuals()
const fireSourceMarkers = new Map<string, THREE.Mesh<THREE.RingGeometry, THREE.MeshBasicMaterial>>()
let fireCore: THREE.Mesh
let indoorFireVisuals: IndoorFireVisuals | undefined
let indoorVisualKey=''
const indoorTargets=new Set<THREE.Object3D>()
function syncIndoorVisuals(){
  const indoor=props.simulation?.environment.indoor
  const key=indoor?.building_id??''
  if(!scene||key===indoorVisualKey)return
  if(indoorFireVisuals){
    for(let i=interactiveMeshes.length-1;i>=0;i--)if(indoorTargets.has(interactiveMeshes[i]!))interactiveMeshes.splice(i,1)
    indoorTargets.clear()
    indoorFireVisuals.group.removeFromParent();indoorFireVisuals.dispose();indoorFireVisuals=undefined
    if(selected.value?.zoneId||selected.value?.action?.startsWith('indoor-'))selected.value=null
  }
  indoorVisualKey=key
  if(indoor){
    indoorFireVisuals=new IndoorFireVisuals(indoor,worldPoint,(object,data)=>{
      register(object,data as Parameters<typeof register>[1]);indoorTargets.add(object)
    },props.simulation?.spatial_network?.edges,markRenderDirty)
    indoorFireVisuals.setQuality(quality.value)
    scene.add(indoorFireVisuals.group)
  }else if(indoorView.value)toggleIndoor(true)
}
const visibleIndoorFloor = ref<number>()
const visibleIndoorBuilding = ref('')
const indoorBuildings = computed(() => props.simulation?.world?.objects.filter(object => object.type === 'building' &&
  props.simulation?.spatial_network?.nodes.some(node => node.kind === 'corridor' && node.building_id === object.id)) ?? [])
const indoorFloors = computed(() => [...new Set(props.simulation?.spatial_network?.nodes.filter(node =>
  node.kind === 'corridor' && node.building_id === visibleIndoorBuilding.value).map(node => node.floor) ?? [])].sort((a, b) => a - b))
const residentTrails = new Map<string, THREE.Vector3[]>()
const residentTrailLines = new Map<string, THREE.Line>()
const helperLinkLines = new Map<string, THREE.Line>()
const stairSurfaces:StairSurface[]=[]
const stairHeatMeshes = new Map<string, THREE.Mesh>()
let roadHeatMesh: THREE.InstancedMesh | null = null
const indoorView = ref(false)
const previewFlames=computed(()=>props.simulation?.map_only&&customView.value&&!!props.simulation.fire.sources?.length)
function mapSource(source?:FireSample){
  return source&&props.simulation?.world?.map_incidents?.find(e=>e.id===source.hazard_id)
}
const showFireSource = computed(() => {
  const sim=props.simulation,primary=sim?.fire.sources?.[0],event=mapSource(primary)
  if(sim?.map_only||((sim?.patrol||customView.value)&&(primary?.intensity??sim?.fire.intensity??0)<=0))return false
  if(!indoorView.value)return true
  if(event)return event.object_id===visibleIndoorBuilding.value&&event.floor===visibleIndoorFloor.value
  return !sim?.environment.indoor||(visibleIndoorBuilding.value===sim.environment.indoor.building_id&&
    visibleIndoorFloor.value===sim.world?.parameters?.fire_floor)
})
const externalPlume=computed(()=>!indoorView.value&&!!mapSource(props.simulation?.fire.sources?.[0]))
const patrolCoverage=new PatrolCoverage()
const patrolMotion=new PatrolMotion()
const patrolActors=new Map<string,THREE.Group>()
const followedCar=ref('R-01')
const extraFires:FireEffects[]=[]
const placementPins:THREE.Mesh[]=[]
const survey=computed(()=>props.patrolEvidence??props.simulation?.patrol)
const currentPatrolCar=computed(()=>survey.value?.vehicles?.find(car=>car.robot_id===followedCar.value)??survey.value)
function patrolView(mode:'robot'|'overview'|'director',id='R-01'){
  if(!controls)return
  if(indoorView.value)toggleIndoor(true)
  followedCar.value=id
  setView(mode==='robot'?'robot':'director')
  if(mode==='overview'){
    normalLens()
    targetLookAt.set(0,0,0)
    const height=57/Math.tan(camera.fov*Math.PI/360)/Math.min(1,camera.aspect)
    controls.maxDistance=Math.max(controls.maxDistance,height+10)
    targetCameraPosition.set(0,height,.5)
    renderDirty=true
  }
}
const displayToolsOpen = ref(false)
const sceneToolsExpanded = ref(false)
const sceneToolsId = useId()
const interactiveMeshes: THREE.Object3D[] = []
const roadInteractiveMeshes = new Set<THREE.Object3D>()
const targetCameraPosition = new THREE.Vector3(66, 76, 74)
const targetLookAt = new THREE.Vector3(0, 0, 0)
const raycaster = new THREE.Raycaster()
const pointer = new THREE.Vector2()
const pointerStart = new THREE.Vector2()
const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)')
let reducedMotion = motionPreference.matches || document.documentElement.dataset.reduceMotion === 'true'
let qualityFactor = quality.value === 'high' ? 1 : quality.value === 'medium' ? .72 : .45
let pageVisible = !document.hidden
let renderDirty = true
let destroyed = false
const roadVisuals = new RoadVisuals()
let residentRouteSignature = ''
let robotRouteSignature = ''
let lastEntitySeconds = -1
let blockageSignature = ''
const hydrantModels: Array<{ id?:string; group: THREE.Group; paint: THREE.MeshStandardMaterial[]; warning: THREE.Mesh; isEast: boolean }> = []
const exitModels: Array<ReturnType<typeof createExitMarker> & { nodeId?: string; gate?: 'gatenorth'|'gatesouth'; load?:()=>void }> = []
const assemblyModels = new Map<string, ReturnType<typeof createAssemblyPoint>>()
const assemblyNodes = computed(() => props.simulation?.spatial_network?.nodes.filter(node => node.kind === 'assembly' && /^assembly:(north|south)$/.test(node.id)) ?? [])
const selectedAssembly = computed(() => assemblyNodes.value.find(node => node.name === selected.value?.title && selected.value?.type === '集合点'))
const assemblyPeople = computed(() => (props.simulation?.residents ?? []) as Array<Resident & AssemblyResident>)
const assemblyCounts = computed(() => selectedAssembly.value ? assemblyAttendance(assemblyPeople.value, selectedAssembly.value.id) : null)
const assemblyPending = computed(() => selectedAssembly.value ? assemblyPeople.value.filter(person => person.node_id === selectedAssembly.value!.id && person.status === 'evacuated' && !person.counted) : [])
const actorAssetStatus = ref<ActorAssetStatus>('ready')
const vehicleModelFailures=ref(0),vehicleModelLoading=ref(0)
const modelResourceStatus=computed<ActorAssetStatus>(()=>actorAssetStatus.value==='loading'||vehicleModelLoading.value||pendingGates.value.size?'loading':actorAssetStatus.value==='fallback'||vehicleModelFailures.value||failedGates.value.size?'fallback':'ready')
const retryingModels = ref(false)
function walkingSurface(x:number,z:number,reference:number):number {
  let nearest:number|undefined
  for(const surface of stairSurfaces){
    const height=stairHeight(surface,x,z,reference)
    if(height!==undefined&&(nearest===undefined||Math.abs(height-reference)<Math.abs(nearest-reference)))nearest=height
  }
  return nearest??reference
}
const actorAssets = new ActorAssets(status => { actorAssetStatus.value = status; renderDirty = true },walkingSurface)
async function retryActorModels() {
  if (retryingModels.value || destroyed) return
  retryingModels.value = true
  try {
    for (const item of exitModels) if(item.gate&&failedGates.value.has(item.gate))item.load?.()
    await Promise.allSettled([actorAssets.retryFailed(),vehicleVisuals?.retryFailed()])
  }
  finally { retryingModels.value = false }
}
const actorMotion = new ActorMotion()
let vehicleVisuals: VehicleVisuals | null = null
let rescueVisuals: RescueVisuals | null = null
const currentRobotTask = computed(() => props.robot?.task_queue?.find(task => ['executing', 'blocked'].includes(task.status)))
const robotProgress = computed(() => Math.round(100 * Math.max(0, Math.min(1, currentRobotTask.value?.progress ?? (['arrived', 'completed'].includes(props.robot?.state ?? '') ? 1 : 0)))))
const robotRemaining = computed(() => currentRobotTask.value?.ends_at_seconds === undefined || currentRobotTask.value.status === 'blocked' ? null : Math.max(0, Math.ceil(currentRobotTask.value.ends_at_seconds - props.elapsedSeconds)))
const robotStateLabel = computed(() => ({ idle: '待命', executing: '前往目标', blocked: '路线受阻', arrived: '已到达 · 等待广播', completed: '广播已完成', sensing: '感知现场', inspecting: '现场巡检', scanning: '扫描现场', verifying: '现场复核' }[props.robot?.state ?? ''] ?? '等待状态同步'))
const actorAssetLabel = computed(() => modelResourceStatus.value === 'loading' ? '精细模型正在加载；可继续演练' : modelResourceStatus.value === 'fallback' ? '部分精细模型加载失败，已使用轻量模型；可原地重试' : '当前现场所需模型已就绪；靠近对象查看细节')

const clockLabel = computed(() => `${String(Math.floor(props.elapsedSeconds / 60)).padStart(2, '0')}:${String(props.elapsedSeconds % 60).padStart(2, '0')}`)
const activeResident = computed(() => props.simulation?.residents.find((item) => item.id === selectedResident.value) ?? props.simulation?.residents.find((item) => item.status === 'moving'))
const activeHelper = computed(() => props.simulation?.helpers?.find((helper) => helper.resident_id === activeResident.value?.id))
const displayedHelpers = computed(() => presentHelpers([...(props.simulation?.helpers ?? []),...(props.simulation?.community?.visits??[])]))
const escortStatusLabel = computed(() => {
  switch (activeHelper.value?.state) {
    case 'completed': return '已护送到达'
    case 'escorting': return '已会合同行'
    case 'blocked': return '会合路线受阻'
    case 'approaching': return '护送员接近中'
    default: return activeResident.value?.assisted
      ? activeResident.value.status === 'evacuated' ? '已护送到达' : '护送中'
      : '未指派'
  }
})
const stairCongestion = computed(() => {
  const stairs = props.simulation?.spatial_network?.edges.filter((edge) => edge.kind === 'stairs') ?? []
  return {
    count: stairs.reduce((total, edge) => total + (edge.live_occupancy ?? 0) + (edge.waiting_count ?? 0), 0),
    density: stairs.reduce((peak, edge) => Math.max(peak, edge.density_percent ?? 0), 0),
  }
})
const indoorFlameBounds=computed(()=>{
  const indoor=props.simulation?.environment.indoor
  if(!indoor)return undefined
  const room=indoor.zones.find(zone=>zone.id===indoor.source_zone_id)
  const stove=indoor.equipment_layouts?.find(layout=>layout.room_id===indoor.source_zone_id)?.stove
  const anchor=props.simulation?.world?.fire_source?.ignition_position
  const elevation=room&&anchor?worldPoint(anchor.x,anchor.y,anchor.height).y-worldPoint(room.x,room.y,room.height).y:.8
  return {width:stove?.width??.45,depth:stove?.depth??.45,height:Math.max(.08,2.42-elevation)}
})
const povExposureLevel = computed(() => Math.min(100, Math.round((activeResident.value?.smoke_exposure ?? 0) * 6)))
const latestRoutePoints = computed(() => props.robotRoutePreview?.length ? props.robotRoutePreview : props.robot?.task_queue?.find((item) => ['executing', 'blocked'].includes(item.status))?.route_points ?? props.robot?.task_queue?.filter((item) => item.status === 'completed').slice(-1)[0]?.route_points ?? [])
const toolHelp = computed(() => ({ inspect: '拖动旋转视角，滚轮缩放；点击对象查看实时状态。', block: '点击有颜色的真实路段：红色封锁、橙色受限，提交后立即重算所有 A* 路线。', robot: '点击室外道路或建筑入口，预演机器人路线，再确认执行。', residents: '点击或拖动框选居民；点击出口预览，确认后观察连续行走与队列。' }[toolMode.value]))
const accessibleObjects = computed(() => [
  ...(props.simulation?.vehicles?.map(v => ({ key: `vehicle:${v.id}`, label: v.name })) ?? []),
  ...(props.robot ? [{ key: 'robot', label: '巡检广播机器人 R-01' }] : []),
  ...(props.simulation?.world?.objects.filter(o=>o.type!=='assembly_point' || !assemblyNodes.value.length).map(o => ({ key: `object:${o.id}`, label: o.name })) ?? [{ key: 'building-3', label: '3 号重点疏散楼栋' }, { key: 'east-hydrant', label: '东侧消火栓' }, { key: 'south-exit', label: '南门出口' }]),
  ...(props.simulation?.road_network?.edges.map((edge) => ({ key: `road:${edge.id}`, label: `${edge.name}（${edge.status === 'blocked' ? '已封锁' : edge.status === 'restricted' ? '受限' : '畅通'}）` })) ?? []),
  ...assemblyNodes.value.map(node => ({ key: node.id, label: `${node.name}（到达核验）` })),
  ...(props.simulation?.residents.map((resident) => ({ key: resident.id, label: `${resident.label}${resident.vulnerable ? '（重点人员）' : ''}` })) ?? []),
])

function displayHeight(height=0):number { return props.simulation?.world?.spatial_units?.height_mode==='meters'?height:legacyDisplayHeight(height) }
function floorHeight(floor:number):number { return props.simulation?.world?.spatial_units?.height_mode==='meters'?(floor-1)*3.2+(props.simulation.world.spatial_units.ground_floor_height_meters??.18):floor*1.92 }
function worldPoint(x: number, y: number, height = 0): THREE.Vector3 {
  return new THREE.Vector3(x - 50, displayHeight(height), y - 50)
}
function motionPoint(p: { x:number; y:number; height:number; at_seconds:number }) {
  return Object.assign(worldPoint(p.x,p.y,p.height), { at_seconds:p.at_seconds })
}

function material(color: number, roughness = 0.82, emissive = 0): THREE.MeshStandardMaterial {
  return new THREE.MeshStandardMaterial({ color, roughness, metalness: 0.06, emissive, emissiveIntensity: emissive ? 0.2 : 0 })
}

function roadDetail(edge: RoadEdgeState): string {
  if (edge.geometry_blocked) return `${edge.width_meters} 米 · 地图通行受阻 · ${edge.blocked_reason ?? '道路与楼体净距范围相交，请调整地图后新建场次。'}`
  const status = edge.status === 'blocked' ? '已封锁' : edge.reserved_by_vehicle ? '车辆通行管控 · 人员在入口等候' : edge.status === 'restricted' ? '通行受限' : '当前畅通'
  const capacity = edge.capacity_persons ? ` · 容量 ${edge.capacity_persons} 人` : ''
  const flow = edge.flow_capacity_per_second ? ` · 估算流量 ${edge.flow_capacity_per_second} 人/秒` : ''
  return `${edge.width_meters} 米 · ${status} · 综合风险 ${edge.risk_score} · 密度 ${edge.density_percent ?? 0}% · 通行 ${edge.live_occupancy ?? 0} 人 · 排队 ${edge.waiting_count ?? 0} 人${capacity}${flow}`
}

function register(object: THREE.Object3D, data: SelectedObject): void {
  object.userData.selection = data
  object.traverse((child) => { child.userData.selection = data })
  interactiveMeshes.push(object)
}

function addBuilding(lot:{id:string;name:string;floors:number;x:number;y:number}, residence:Residence):THREE.Group {
  const {name,floors}=lot
  const {x,y,width,depth,variant}=residence
  const building = new THREE.Group()
  // Keep real surveyed massing visible and pickable during progressive GLB loading.
  const volume=new THREE.Mesh(new THREE.BoxGeometry(width,residence.height,depth),
    new THREE.MeshStandardMaterial({color:0x79817b,roughness:.85}))
  volume.position.y=residence.height/2
  volume.name='surveyor-building-envelope'
  volume.material.userData.rest={transparent:false,opacity:1,depthWrite:true}
  const trim=new THREE.LineSegments(new THREE.EdgesGeometry(volume.geometry),
    new THREE.LineBasicMaterial({color:0xadc1ba,transparent:true,opacity:.4}))
  volume.add(trim);building.add(volume)
  const hour=Number.parseInt(props.simulation?.world?.parameters?.start_time?.split(':')[0]??'20',10)
  attachExterior(variant, building, model => {
    fitResidence(model,width,depth)
    volume.removeFromParent();volume.geometry.dispose();volume.material.dispose()
    trim.geometry.dispose();trim.material.dispose()
    model.traverse(child => {
      if (child instanceof THREE.Mesh) {
        // Cutaway opacity belongs to this building alone.
        child.material = child.material.clone()
        const mat = child.material
        if ((hour>=18||hour<6) && /curtain[14]$/.test(mat.name)) {
          mat.emissive.set(0xffaa56)
          mat.emissiveIntensity=2.6
        }
        mat.userData.rest = {transparent:mat.transparent,opacity:mat.opacity,depthWrite:mat.depthWrite}
        if(building.userData.cutaway) Object.assign(mat,{transparent:true,opacity:.13,depthWrite:false})
      }
    })
  })
  building.position.set(x-50,0,y-50)
  scene.add(building)
  register(building, {objectId:lot.id,title:name,type:`${floors} 层老旧住宅`,detail:'点击定位楼栋；使用楼内剖面查看居民与楼梯通行',x:lot.x,y:lot.y})
  return building
}

function addStreetLight(x: number, z: number, rotation = 0): void {
  const group = new THREE.Group()
  attachExterior('lamp',group,model=>{
    const box = new THREE.Box3().setFromObject(model)
    model.position.y = -box.min.y
  })
  const hour=Number.parseInt(props.simulation?.world?.parameters?.start_time?.split(':')[0]??'20',10)
  if(hour>=18||hour<6){const light=new THREE.PointLight(0xffd091,18,13,2);light.position.set(1.25,4.9,0);group.add(light)}
  group.position.set(x, 0, z); group.rotation.y = rotation; scene.add(group)
}

function publicApproaches(){
  const sim=props.simulation
  if(sim?.preview_passages)return sim.preview_passages
  return sim?.spatial_network?.edges.filter(edge=>{
    if(!['outdoor','assembly'].includes(edge.kind))return false
    if(sim.world?.ignition_mode!=='map')return true
    // Personal entry paths and individual assembly berths never change the
    // scenery. The same public footpaths are used before and after launch.
    return edge.id.startsWith('space:')&&(edge.kind==='outdoor'||/^assembly:(north|south)$/.test(edge.end_node_id??''))
  })??[]
}

async function loadEnvironmentAssets(): Promise<void> {
  const world=props.simulation?.world
  if(!world || destroyed)return
  const layout={
    objects:world.objects.map(o=>({...o,...residences.get(o.id)})),
    roads:props.simulation?.road_network?.edges??[],
    passages:publicApproaches(),
    protectedPoints:[
      ...(!customView.value?[{x:world.fire_origin.x,y:world.fire_origin.y,radius:2}]:[]),
      ...world.objects.filter(o=>o.type==='building').map(o=>({x:o.entry.x,y:o.entry.y,radius:2})),
      ...(props.simulation?.road_network?.nodes.filter(n=>n.is_exit).map(n=>({x:n.x,y:n.y,radius:4}))??[]),
    ],
  }
  const site=new CommunitySiteVisuals(layout,sceneMaterials,markRenderDirty,customView.value)
  groundPlane.material=courtyardGround(layout,site.plan,sceneMaterials)
  communitySite=site;site.setQuality(quality.value);environmentAssetLayer.add(site.group)
  if(props.mapEditing)mapProjection.notify()
  const result=await site.load()
  if(destroyed)return
  for(const root of site.group.children)if(root.name.startsWith('parking-'))register(root,{
    title:'社区停车位',type:'环境设施',detail:'静态停车环境，与可调度消防车和救护车分别显示。',
  })
  if(result.failed)flashNotice('部分环境模型读取失败，已保留基础环境，演练可继续。')
  if(mapEffects)refreshIncidents()
  markRenderDirty()
}

function addHydrant(name: string, x: number, z: number, isEast = false, id?:string): void {
  const group = new THREE.Group()
  const unavailable = isEast && props.simulation?.environment.east_hydrant === 'failed'
  const paint: THREE.MeshStandardMaterial[] = []
  attachExterior('hydrant', group, model => {
    model.traverse(child=>{
      if (!(child instanceof THREE.Mesh)) return
      const mat = child.material = child.material.clone()
      mat.userData.originalColor=mat.color.getHex()
      paint.push(mat)
      if(warning.visible)mat.color.setHex(0x5b625e)
    })
  })
  const warning = new THREE.Mesh(new THREE.RingGeometry(.9, 1.15, 24), new THREE.MeshBasicMaterial({ color: 0xe6a34a, side: THREE.DoubleSide }))
  warning.rotation.x = -Math.PI / 2; warning.position.y = .08; warning.visible=unavailable; group.add(warning)
  paint.forEach(m=>{m.userData.originalColor=m.color.getHex()})
  hydrantModels.push({id,group,paint,warning,isEast})
  group.position.set(x, 0, z); scene.add(group)
  register(group, { title: name, hydrantId:id, type: '消防水源', detail:'正在读取本场水源状态', action: id || isEast ? 'hydrant_failure' : undefined, x: x + 50, y: z + 50 })
}

function addExit(name: string, x: number, z: number, access?:{x:number;y:number},objectId?:string): void {
  const target=access??{x:x+50,y:z+50}
  const node=props.simulation?.road_network?.nodes.filter(item=>item.is_exit&&(item.name===name||Math.hypot(item.x-target.x,item.y-target.y)<.5))
    .sort((a,b)=>Math.hypot(a.x-target.x,a.y-target.y)-Math.hypot(b.x-target.x,b.y-target.y))[0]
  const roads=props.simulation?.road_network?.edges??[]
  const solids=props.simulation?.world?.objects.filter(o=>!['exit','assembly_point'].includes(o.type))??[]
  const marker=createExitMarker(node??target,roads,solids)
  const {group}=marker;group.userData.exitObjectId=objectId;scene.add(group)
  register(group, { title: name, type: '安全出口', detail: '正在读取出口相邻路段状态', x: group.position.x+50, y:group.position.z+50 })
  const gate=group.userData.portal && (/北门|north/i.test(name) ? 'gatenorth' : /南门|south/i.test(name) ? 'gatesouth' : undefined)
  const visual:typeof exitModels[number]={...marker,nodeId:node?.id}
  exitModels.push(visual)
  if (!gate) return
  const fallback=group.children.filter(child=>child.name.startsWith('exit-')&&child.name!=='exit-painted-threshold')
  visual.gate=gate
  if(!gateChoices.value.includes(gate))gateChoices.value.push(gate)
  visual.load=()=>{
    pendingGates.value.add(gate)
    attachExterior(gate,group,model=>{
    pendingGates.value.delete(gate)
    failedGates.value.delete(gate)
    if (!fitDetailedExit(model,group,roads,solids)) {
      incompatibleGates.value.add(gate)
      return false
    }
    incompatibleGates.value.delete(gate)
    if(isNight) {
      const entrance=new THREE.PointLight(0xffd494,23,9,2)
      entrance.position.set(.8,5.09,.41)
      const desk=new THREE.PointLight(0xffda95,5.9,3.6,2)
      desk.position.set(6.18,2.39,-.17)
      model.add(entrance,desk)
    }
    model.traverse(part=>{
      if(!(part instanceof THREE.Mesh) || !(part.material instanceof THREE.MeshStandardMaterial) || !part.material.name.startsWith('门灯暖白漫射罩'))return
      part.material=part.material.clone()
      part.material.color.copy(marker.materials[0]!.color)
      marker.materials.push(part.material)
    })
    fallback.forEach(child=>child.visible=false)
    })
  }
  visual.load()
}

function createFireSystem(): void {
  const origin = props.simulation?.world?.fire_source?.ignition_position ?? props.simulation?.world?.fire_origin
  const fx = origin ? origin.x - 50 : 13, fz = origin ? origin.y - 50 : -1
  const core = fireCore = new THREE.Mesh(new THREE.BoxGeometry(3,3,3), new THREE.MeshBasicMaterial({ visible: false }))
  core.position.set(fx, 1.5, fz); scene.add(core)
  register(core, { title: props.simulation?.environment.indoor ? '厨房起火点' : '充电棚起火点', type: props.simulation?.environment.indoor?'厨房火灾':'锂电池火灾', detail: '火势和烟气随服务端统一演练时钟演化' })
  fireLight = new THREE.PointLight(0xff4d1f, 7, 34, 1.4); fireLight.position.set(fx, 7, fz); scene.add(fireLight)
  fireEffects = new FireEffects(); fireEffects.group.position.set(fx,0,fz);scene.add(fireEffects.group)
}

function createRobot(): void {
  robotGroup = createPatrolRobot()
  const scan = new THREE.Mesh(new THREE.ConeGeometry(5.5, 12, 32, 1, true), new THREE.MeshBasicMaterial({ color: 0x42d4c8, transparent: true, opacity: .08, side: THREE.DoubleSide, depthWrite: false }))
  scan.rotation.x = -Math.PI / 2; scan.position.set(0, 1, -6); scan.visible=false;robotGroup.add(scan);robotGroup.userData.scan=scan
  robotGroup.position.copy(worldPoint(18, 53)); scene.add(robotGroup)
  register(robotGroup, { title: '巡检广播机器人 R-01', type: '具身智能体', detail: '点击后可推进感知—复核—上报—执行闭环', action: 'robot', x: 18, y: 53 })
  patrolActors.set('R-01',robotGroup)
  if(props.robot)requestRobot(robotGroup)
}

function createResidents(): void {
  const residents = props.simulation?.residents ?? []
  const dynamic=customView.value||Boolean(props.simulation?.patrol)
  const batch=dynamic || residents.length>60
  for (const resident of residents) {
    if(residentMeshes.has(resident.id)) continue
    const group = batch ? new THREE.Group() : createPerson(resident.id, resident.vulnerable,false,Array.isArray(resident.traits))
    group.name = resident.id; group.userData.vulnerable = resident.vulnerable
    group.userData.senior=customView.value && resident.traits?.includes('elder')
    group.userData.compositeNeeds=Array.isArray(resident.traits)
    group.position.copy(worldPoint(resident.x, resident.y, resident.height)); scene.add(group); residentMeshes.set(resident.id, group)
    register(group, { title: resident.label, type: resident.vulnerable ? '重点关照人员' : '参演居民智能体', detail: resident.vulnerable ? '移动速度较慢，需要优先引导至集合点' : '根据告警、广播和道路状态执行疏散', residentId: resident.id, x: resident.x, y: resident.y })
    if(crowdRenderer)crowdRenderer.actors.push(group)
    if (!batch) requestDetail(group, () => { void actorAssets.person(group, resident.id, resident.vulnerable) })
  }
  if (batch && !crowdRenderer && (residents.length || !props.simulation?.map_only)) {
    let slot = 0
    crowdRenderer = new CrowdRenderer([...residentMeshes.values()], () => {
      const id=`crowd-detail-${slot++}`
      const model = createPerson(id)
      requestDetail(model, () => { void actorAssets.person(model, id) })
      return model
    },dynamic?1000:residents.length)
    scene.add(crowdRenderer.group); interactiveMeshes.push(crowdRenderer.group)
  }
}

/** Optional reflections must never prevent the operational scene from loading. */
function refreshEnvironment():void {
  studioEnvironment?.dispose();studioEnvironment=undefined
  if (quality.value === 'low') { scene.environment = null; return }
  const environment=new RoomEnvironment(),generator=new THREE.PMREMGenerator(renderer)
  try {
    studioEnvironment=generator.fromScene(environment,.04,.1,100)
    scene.environment=studioEnvironment.texture;scene.environmentIntensity=indoorView.value ? .34 : .09
  } catch {
    scene.environment=null
  } finally { environment.dispose();generator.dispose() }
}

function buildScene(): void {
  const hour = Number.parseInt(props.simulation?.world?.parameters?.start_time?.split(':')[0] ?? '20', 10)
  const night = hour >= 18 || hour < 6
  isNight=night
  const background = night ? 0x061710 : 0x13261f
  scene = new THREE.Scene(); scene.background = new THREE.Color(background); scene.fog = new THREE.FogExp2(background, night ? .00135 : .0009)
  sky=closeSky(night);scene.add(sky)
  camera = new THREE.PerspectiveCamera(48, 1, .1, 400); camera.position.copy(targetCameraPosition)
  renderer = new THREE.WebGLRenderer({ antialias: qualityFactor >= .72, powerPreference: 'high-performance' })
  software = usesSoftwareRendering(renderer)
  if (software) {
    quality.value = 'low'
    document.addEventListener('pointerdown', prioritizeInput, true)
    document.addEventListener('input', prioritizeInput, true)
  }
  sceneMaterials.setQuality(quality.value)
  actorAssets.setQuality(quality.value)
  renderer.shadowMap.enabled = quality.value !== 'low'; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.AgXToneMapping; renderer.toneMappingExposure = night ? 1.03 : .8
  if (customView.value) {
    renderer.shadowMap.autoUpdate=false
    renderer.shadowMap.needsUpdate=true
  }
  if (!customView.value && !software && renderer.extensions.has('EXT_color_buffer_float') && !matchMedia('(pointer:coarse)').matches) {
    courtyardShading = new ContactShading()
  }
  host.value?.appendChild(renderer.domElement)
  controls = new OrbitControls(camera, renderer.domElement); controls.enableDamping = true; controls.dampingFactor = .075; controls.maxPolarAngle = Math.PI * .47; controls.minDistance = 2.5; controls.maxDistance = 145; controls.target.set(0, 0, 0); controls.addEventListener('change', markRenderDirty)
  controls.addEventListener('change',projectionChanged)
  controls.addEventListener('start', () => { userOrbiting = true;communityOverview=false })
  controls.addEventListener('end', () => { targetCameraPosition.copy(camera.position); targetLookAt.copy(controls.target); userOrbiting = false; renderDirty = true })
  ambientLight = new THREE.HemisphereLight(night ? 0xa4bbdc : 0xe0ebff, 0x948572, props.highContrast ? 3.2 : night ? .82 : .56); scene.add(ambientLight)
  const moon = new THREE.DirectionalLight(night ? 0xd1defa : 0xffead7, night ? 1.74 : 3.35); moon.position.set(42.66, 80.9, 40.45); moon.castShadow = quality.value !== 'low'; moon.shadow.mapSize.setScalar(quality.value==='high'?4096:2048); moon.shadow.camera.left = -65; moon.shadow.camera.right = 65; moon.shadow.camera.top = 65; moon.shadow.camera.bottom = -65; moon.shadow.normalBias = .022; moon.shadow.bias = -.00004; moon.shadow.radius = 3; scene.add(moon)
  groundPlane = new THREE.Mesh(new THREE.PlaneGeometry(102, 102), sceneMaterials.surface('paving',0xc2c0b1,48,48)); groundPlane.rotation.x = -Math.PI / 2; groundPlane.receiveShadow = true; scene.add(groundPlane)
  blockageLayer = new THREE.Group(); scene.add(blockageLayer)
  environmentAssetLayer = new THREE.Group(); scene.add(environmentAssetLayer)
  roadNetworkLayer = roadVisuals.group; scene.add(roadNetworkLayer)
  residentRouteLayer = new THREE.Group(); scene.add(residentRouteLayer)
  residentTrailLayer = new THREE.Group(); scene.add(residentTrailLayer)
  helperLinkLayer = new THREE.Group(); scene.add(helperLinkLayer)
  indoorGeometry = new THREE.Group(); scene.add(indoorGeometry); buildSpatialGeometry()
  const beforeCommunity = new Set(scene.children)
  if (props.simulation?.world) {
    const plinth = new THREE.Mesh(new THREE.BoxGeometry(102,1.25,102),sceneMaterials.surface('stone',0x615449,12,1))
    plinth.position.y = customView.value?-.7:-.635
    plinth.name = '小区地块'
    scene.add(plinth)
    buildFrozenCommunity()
  } else {
    const courtyard = new THREE.Group()
    scene.add(courtyard)
    groundPlane.position.y = -1
    attachExterior('court',courtyard,()=>{})
    attachExterior('canopy',courtyard,()=>{})
  }
  for(const object of scene.children)if(!beforeCommunity.has(object))communityContext.add(object)
  scene.add(patrolCoverage.group)
  createFireSystem(); createRobot(); createResidents(); updateEntities(); indoorGeometry.visible = false
  if(props.simulation?.environment.indoor)focusIndoorFloor(props.indoorFloor??props.simulation.world?.parameters?.fire_floor??1)
  renderer.domElement.addEventListener('pointerdown', onPointerDown)
  renderer.domElement.addEventListener('pointerup', onPointerUp)
  renderer.domElement.addEventListener('pointermove', onPointerMove)
  renderer.domElement.addEventListener('pointercancel', cancelMarquee)
  renderer.domElement.addEventListener('webglcontextlost', onContextLost)
  renderer.domElement.addEventListener('webglcontextrestored', onContextRestored)
  document.addEventListener('visibilitychange', onVisibilityChange)
  resizeObserver = new ResizeObserver(resize); if (host.value) resizeObserver.observe(host.value)
  resize()
  if (props.fireSourceSelection?.enabled && !props.simulation?.environment.indoor) {
    frameFireSources()
  } else if (!props.simulation?.environment.indoor) {
    const origin = props.simulation?.world?.fire_source?.ignition_position ?? props.simulation?.world?.fire_origin
    const overview=(!props.compact||props.simulation?.map_only||props.simulation?.patrol)&&frameCommunityOverview()
    if (!overview && origin) {
      targetLookAt.copy(worldPoint(origin.x, origin.y, origin.height))
      targetCameraPosition.copy(targetLookAt).add(props.compact ? new THREE.Vector3(24, 32, 30) : new THREE.Vector3(42, 48, 48))
      camera.position.copy(targetCameraPosition); controls.target.copy(targetLookAt)
    }
  }
  camera.position.copy(targetCameraPosition); controls.target.copy(targetLookAt); controls.update()
  // Give the toolbar a paint before submitting the first WebGL frame.
  animationFrame = requestAnimationFrame(() => { animationFrame = requestAnimationFrame(animate) })
}

function resize(): void {
  if (!host.value || !renderer || !camera) return
  const { clientWidth, clientHeight } = host.value
  // A replay can mount while the workspace transition still hides its grid.
  // Keep the last valid drawing buffer until ResizeObserver reports a usable size.
  const limit = quality.value === 'high' ? 1.5 : quality.value === 'medium' ? 1.25 : 1
  const ratio = drawingRatio(clientWidth, clientHeight, window.devicePixelRatio, customView.value?Math.min(limit,mapPixelRatio,Math.sqrt(2100000/Math.max(1,clientWidth*clientHeight))):limit, software && quality.value === 'low')
  drawable = clientWidth * ratio >= 1 && clientHeight * ratio >= 1
  if (!drawable) return
  renderer.getSize(bufferSize)
  if (bufferSize.x !== clientWidth || bufferSize.y !== clientHeight || ratio !== renderer.getPixelRatio())
    renderer.setDrawingBufferSize(clientWidth, clientHeight, ratio)
  bufferSize.set(clientWidth,clientHeight)
  projectionDirty=true
  camera.aspect = clientWidth / clientHeight
  camera.updateProjectionMatrix()
  renderDirty = true
  if (props.fireSourceSelection?.enabled && !props.simulation?.environment.indoor) frameFireSources()
  else if (indoorView.value && viewMode.value === 'director' && visibleIndoorFloor.value && !userOrbiting) {
    if(roomInspection.value&&inspectionZoneId.value)focusIndoorZone(inspectionZoneId.value);else focusIndoorFloor(visibleIndoorFloor.value, visibleIndoorBuilding.value)
  }
  else if(communityOverview&&!userOrbiting&&viewMode.value==='director'){
    frameCommunityOverview();camera.position.copy(targetCameraPosition);controls.target.copy(targetLookAt);controls.update()
  }
}

function normalLens() {
  communityOverview=false
  if (camera && (camera.fov!==48||camera.near!==.1)) {camera.fov=48;camera.near=.1;camera.updateProjectionMatrix()}
}

function frameCommunityOverview():boolean {
  if(!camera||!props.simulation?.world)return false
  // Use the touring camera's diagonal and frame the plinth, including the
  // near corner. A longer lens makes the far and near blocks comparable.
  camera.fov=props.mapEditing?33:28
  if(customView.value)camera.near=1.2
  const back=(props.mapEditing?new THREE.Vector3(-.13,1,.67):new THREE.Vector3(-1,.855,1)).normalize()
  const right=new THREE.Vector3(back.z,0,-back.x).normalize()
  const up=new THREE.Vector3().crossVectors(back,right)
  const vertical=Math.tan(THREE.MathUtils.degToRad(camera.fov/2))
  const horizontal=vertical*camera.aspect
  targetLookAt.set(0,props.mapEditing?0:-7,0)
  const halfX=horizontal*.966,halfY=vertical*.958
  let left=-Infinity,rightEdge=-Infinity,bottom=-Infinity,top=-Infinity
  let distance=1
  function fit(x:number,y:number,z:number) {
    const p=new THREE.Vector3(x,y,z).sub(targetLookAt)
    const depth=p.dot(back),u=p.dot(right),v=p.dot(up)
    if(!props.mapEditing){
      distance=Math.max(distance,depth+Math.max(Math.abs(u)/(horizontal*.93),Math.abs(v)/(vertical*.89)))
      return
    }
    left=Math.max(left,depth-u/halfX)
    rightEdge=Math.max(rightEdge,depth+u/halfX)
    bottom=Math.max(bottom,depth-v/halfY)
    top=Math.max(top,depth+v/halfY)
  }
  for(const dx of [-1,1])for(const dz of [-1,1]){
    fit(dx*51,-1.25,dz*51)
    fit(dx*51,2,dz*51)
    for(const block of residences.values()) fit(block.x-50+dx*block.width/2,block.height+2,block.y-50+dz*block.depth/2)
  }
  if(props.mapEditing){
    // Balance the four perspective constraints separately. The near edge
    // otherwise clips first, leaving a large empty strip above the far edge.
    distance=Math.max((left+rightEdge)/2,(top+bottom)/2)
    targetLookAt.addScaledVector(right,(rightEdge-left)*halfX/2)
      .addScaledVector(up,(top-bottom)*halfY/2)
    const toGround=-targetLookAt.y/back.y
    targetLookAt.addScaledVector(back,toGround)
    distance-=toGround
  }
  targetCameraPosition.copy(targetLookAt).addScaledVector(back,distance)
  controls.maxDistance=Math.max(145,distance*1.15)
  camera.far=Math.max(400,distance+180)
  camera.updateProjectionMatrix()
  communityOverview=true
  return true
}

function frameFireSources(): void {
  normalLens()
  const candidates = props.simulation?.world?.objects.filter(object => props.fireSourceSelection?.eligibleIds.includes(object.id)) ?? []
  if (!candidates.length || !camera) return
  const frame = fireSourceCamera(candidates.map(object => ({x:object.x-50,y:object.y-50,width:object.width,depth:object.depth})),camera.aspect)
  targetLookAt.copy(frame.target); targetCameraPosition.copy(frame.position)
  camera.position.copy(frame.position); controls.target.copy(frame.target); controls.update(); renderDirty=true
}

function markRenderDirty(): void { renderDirty = true }

function applyQuality(): void {
  qualityFactor=quality.value==='high'?1:quality.value==='medium'?.72:.45
  if(!renderer||!scene)return
  if (!firstFrame.value && Boolean(studioEnvironment) !== (quality.value !== 'low')) refreshEnvironment()
  renderer.shadowMap.enabled=!indoorView.value && quality.value!=='low'
  renderer.shadowMap.needsUpdate=true
  let lampCount=0
  scene.traverse(object=>{
    if(object instanceof THREE.DirectionalLight)object.castShadow=quality.value!=='low'
    if(object instanceof THREE.PointLight && object!==fireLight)object.visible=object.userData.indoor?indoorView.value:!indoorView.value&&lampCount++<(quality.value==='high'?10:quality.value==='medium'?5:2)
    if(object instanceof THREE.LOD && object.levels[1] && !object.parent?.userData.actorLod)object.levels[1].distance=object.parent?.userData.limbs ? (quality.value==='high'?32:quality.value==='medium'?22:14) : (quality.value==='high'?150:quality.value==='medium'?100:55)
  })
  actorAssets.setQuality(quality.value)
  sceneMaterials.setQuality(quality.value)
  communitySite?.setQuality(quality.value)
  indoorFireVisuals?.setQuality(quality.value)
  resize();renderDirty=true
}

function buildFrozenCommunity(): void {
  const edges=props.simulation?.road_network?.edges ?? []
  const lots=props.simulation?.world?.objects??[]
  const objects=props.simulation?.world?.ignition_mode==='map'?
    [...lots].sort((a,b)=>a.name.localeCompare(b.name,'zh-CN',{numeric:true})||a.id.localeCompare(b.id)):lots
  const paths=publicApproaches()
  residences=residentialLayout({objects,roads:edges,passages:paths})
  scene.add(finishedRoads(edges,paths,sceneMaterials,markRenderDirty))
  for (const edge of edges) {
    const dx=edge.end.x-edge.start.x,dz=edge.end.y-edge.start.y
    const length=Math.hypot(dx,dz)
    if (length>12) {
      // At a fork the nominal lamp position may be inside another lane.
      const offset=(edge.width_meters/2+.8)/length
      for(const fraction of [.5,.62,.38,.72,.28]){
        const p={x:edge.start.x+dx*fraction+dz*offset,y:edge.start.y+dz*fraction-dx*offset}
        if(edges.some(other=>roadDistance(p,other)<other.width_meters/2+.36))continue
        if(paths.some(path=>roadDistance(p,path)<path.width_meters/2+.24))continue
        addStreetLight(p.x-50,p.y-50,Math.atan2(dx,dz))
        break
      }
    }
  }
  for (const object of props.simulation?.world?.objects ?? []) {
    const x = object.x - 50, z = object.y - 50
    const home=residences.get(object.id)
    if (home) buildingMeshes.set(object.id,addBuilding(object,home))
    else if (object.type === 'fire_hydrant') addHydrant(object.name, x, z, /东/.test(object.name), object.id)
    else if (object.type === 'exit') addExit(object.name, x, z,object.entry,object.id)
    else if (['charging_shed', 'micro_fire_station'].includes(object.type)) {
      const mesh = object.type === 'charging_shed' ? new THREE.Group() : createFireStation(object.width,object.depth)
      if(object.type==='charging_shed')attachExterior('shed',mesh,model=>fitChargingShelter(model,object.width,object.depth))
      else fitStaticFootprint(mesh,object.width,object.depth)
      mesh.position.set(x, 0, z); scene.add(mesh)
      register(mesh, { title: object.name, type: object.type === 'charging_shed' ? '充电棚' : '微型消防站', detail: '本场次冻结地图对象 · 点击可指派机器人到接入点', objectId: object.id, x: object.entry.x, y: object.entry.y })
      if (object.type === 'charging_shed') {
        const radius = Math.max(object.width, object.depth) * .65 + 1
        const marker = new THREE.Mesh(new THREE.RingGeometry(radius, radius + .35, 48), new THREE.MeshBasicMaterial({ color: 0x95e5c6, side: THREE.DoubleSide, depthTest: false }))
        marker.rotation.x = -Math.PI / 2; marker.position.set(x, .25, z); marker.renderOrder = 20
        marker.userData.selection = { objectId: object.id }; marker.visible = false
        scene.add(marker); fireSourceMarkers.set(object.id, marker); interactiveMeshes.push(marker)
      }
    } else if (object.type === 'assembly_point' && !assemblyNodes.value.length) {
      const marker = createAssemblyPoint(object.name)
      marker.group.position.set(x, 0, z); scene.add(marker.group)
      register(marker.group, { title: object.name, type: '集合点', detail: '到达安全出口后，由参演人员逐人核验', x: object.entry.x, y: object.entry.y })
    }
    if (['building', 'exit', 'charging_shed'].includes(object.type) || (object.type === 'assembly_point' && !assemblyNodes.value.length)) {
      // Use native text at the viewport's resolution, independent of the
      // adaptive WebGL buffer. The invisible sprite remains the hit target.
      const label = new THREE.Sprite(new THREE.SpriteMaterial({visible:false}))
      const element = document.createElement('span')
      element.textContent = object.name
      element.hidden = true
      signLayer.value?.appendChild(element)
      signElements.set(label,element)
      label.userData.buildingLabel = object.id
      label.userData.labelPriority = object.type==='charging_shed' ? 2 : object.type==='building' ? 0 : 1
      label.userData.aspect = Math.min(492,Math.max(144,42*Array.from(object.name).length+44))/76
      const exit=object.type==='exit'?exitModels.find(item=>item.group.userData.exitObjectId===object.id):undefined
      if (home) label.position.set(home.x-50,home.height+1.65,home.y-50)
      else label.position.set(exit?.group.position.x??x,object.type==='exit'?6.35:4,exit?.group.position.z??z)
      label.scale.set(9,1.7,1)
      scene.add(label)
      if (object.type === 'charging_shed') register(label, { title: object.name, type: '充电棚', detail: '起火候选对象', objectId: object.id, x: object.entry.x, y: object.entry.y })
    }
  }
}

function buildSpatialGeometry(): void {
  const graph=props.simulation?.spatial_network
  if(!graph)return
  const passages=graph.edges.map(edge=>({...edge,start:{...edge.start,height:displayHeight(edge.start.height)},end:{...edge.end,height:displayHeight(edge.end.height)}}))
  const finishes:Array<{buildingId:string;height:number;x:number;y:number;width:number;depth:number}>=[]
  const nodesById=new Map(graph.nodes.map(node=>[node.id,node]))
  const connections=new Map<string,{buildingId?:string;passages:FloorPassage[];heights:Set<number>}>()
  const floorFinish=sceneMaterials.surface('interior_floor',props.simulation?.environment.indoor?0x7c8881:0xc8d2c6,1,1)
  const floorEdge=material(0x63756a,.86)
  const homeId=props.simulation?.residents.find(p=>p.building_id)?.building_id
  const homes=props.simulation?.world?.objects.filter(o=>o.type==='building') ?? []
  for(const home of homes) {
    const belongs=(n: typeof graph.nodes[number]) => n.building_id ? n.building_id===home.id : home.id===homeId
    const levels=[...new Set(graph.nodes.filter(n=>n.kind==='corridor' && belongs(n)).map(n=>n.height))].sort((a,b)=>a-b)
    const core=graph.stairwells?.[home.id]
    const plan=core&&stairwellPlan(core)
    for(const [index,height] of levels.entries()) {
      const floor = new THREE.Group()
      const below=levels[index-1]
      const pieces = plan ? cutFloor(plan.floor,below===undefined?[]:[plan.opening])
        : cutFloor({x:home.x,y:home.y,width:home.width*.96,depth:home.depth*.92},stairOpenings(passages,displayHeight(height)))
      if(core){
        const enclosure=createStairEnclosure(core,below===undefined?0:height-below,height)
        enclosure.position.copy(worldPoint(core.x,core.front,height))
        floor.add(enclosure)
      }
      for (const piece of pieces) {
        const slab = new THREE.Mesh(new THREE.BoxGeometry(piece.width,.12,piece.depth),[floorEdge,floorEdge,floorFinish,floorEdge,floorEdge,floorEdge])
        slab.position.copy(worldPoint(piece.x,piece.y,height));slab.position.y-=.07;slab.receiveShadow=true;floor.add(slab);alignPlanarTexture(slab,1.6)
        finishes.push({buildingId:home.id,height:displayHeight(height),x:piece.x-50,y:piece.y-50,width:piece.width,depth:piece.depth})
      }
      floor.userData.slice={buildingId:home.id,low:height,high:height};indoorGeometry.add(floor)
      // Detailed kitchens own their walls and furnishings; the schematic homes
      // receive a cutaway finish without inventing rooms or extra doors.
      if(props.simulation?.environment.indoor?.building_id!==home.id){
        const level=graph.nodes.find(n=>n.kind==='corridor'&&n.height===height&&belongs(n))?.floor??1
        floor.add(createFloorArchitecture({x:home.x,y:home.y,width:home.width*.96,depth:home.depth*.92},displayHeight(height),passages,sceneMaterials,level))
      }
    }
  }
  const drawnConnections = new Set<string>()
  for(const edge of graph.edges.filter(e=>e.id.startsWith('space:') && !e.id.includes(':resident-') || e.kind==='room' || e.kind==='stairs')) {
    const endpoints=[edge.start,edge.end].map(p=>[p.x,p.y,p.height]).sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)))
    const visualKey=JSON.stringify([edge.kind,endpoints,edge.width_meters])
    if (drawnConnections.has(visualKey)) continue
    drawnConnections.add(visualKey)
    const firstChild = indoorGeometry.children.length
    const startNode=(edge.start_node_id?nodesById.get(edge.start_node_id):undefined)??graph.nodes.find(n=>n.x===edge.start.x&&n.y===edge.start.y&&n.height===edge.start.height)
    const endNode=edge.end_node_id?nodesById.get(edge.end_node_id):undefined
    const buildingId=startNode?.building_id??endNode?.building_id
    const core=buildingId&&graph.stairwells?.[buildingId]
    const groupKey=buildingId??'outdoor'
    const connection=connections.get(groupKey)??{buildingId,passages:[],heights:new Set<number>()}
    connection.passages.push({...edge,start:{...edge.start,x:edge.start.x-50,y:edge.start.y-50,height:displayHeight(edge.start.height)},end:{...edge.end,x:edge.end.x-50,y:edge.end.y-50,height:displayHeight(edge.end.height)}})
    connection.heights.add(edge.start.height);connection.heights.add(edge.end.height);connections.set(groupKey,connection)
    const a=worldPoint(edge.start.x,edge.start.y,edge.start.height), b=worldPoint(edge.end.x,edge.end.y,edge.end.height)
    const horizontal=Math.hypot(b.x-a.x,b.z-a.z), rise=Math.abs(b.y-a.y)
    let sliceTop=Math.max(edge.start.height,edge.end.height)
    if(horizontal>.05) {
      const width=Math.max(.1,edge.width_meters)
      if(edge.kind==='stairs' && rise>.05) {
        const surface=stairSurface(a,b,width)
        // A return stair is entered from the apron at its end, never through a side rail.
        if(!core){
          const startClearance=sideEntryClearance(edge,true,graph.edges),endClearance=sideEntryClearance(edge,false,graph.edges)
          surface.startLandingClearance=a.y<=b.y?startClearance:endClearance
          surface.endLandingClearance=a.y<=b.y?endClearance:startClearance
        }else{
          // Both halves of a return flight belong to the upper storey's cutaway.
          sliceTop=floorHeight(Math.max(1,startNode?.floor??1,endNode?.floor??1))
        }
        const flight=createStairFlight(surface,core?sliceTop:undefined)
        if(core)batchStaticParts(flight.group)
        stairSurfaces.push(surface);indoorGeometry.add(flight.group)
        flight.heat.userData.density=0;stairHeatMeshes.set(edge.id,flight.heat)
      }
    }
    // Only the selected residents' confirmed routes receive navigation arrows.
    // Permanent centre-line rods looked like physical obstacles through stair flights.
    for(const child of indoorGeometry.children.slice(firstChild))child.userData.slice={buildingId,low:Math.min(edge.start.height,edge.end.height),high:sliceTop}
  }
  for(const connection of connections.values())for(const height of connection.heights){
    const elevation=displayHeight(height)
    if(elevation<.01)continue // The courtyard already owns the ground-level finish.
    const owned=finishes.filter(f=>f.buildingId===connection.buildingId&&Math.abs(f.height-elevation)<.005)
    // The enclosure already owns the whole flat half-landing, including the turn.
    if(!owned.length && connection.buildingId && graph.stairwells?.[connection.buildingId])continue
    const polygons=floorConnectionPolygons(connection.passages,elevation,owned)
    if(polygons.length){
      const deck=createFloorConnections(polygons,elevation-.01,floorFinish,1.6)
      deck.userData.slice={buildingId:connection.buildingId,low:height,high:height};indoorGeometry.add(deck)
    }
    if(props.simulation?.environment.indoor?.building_id!==connection.buildingId){
      const inlayMaterial=sceneMaterials.cloneSurface(floorFinish);inlayMaterial.color.setHex(0x8fa497)
      const inlay=createCorridorFinish(connection.passages,elevation,inlayMaterial)
      if(inlay){inlay.userData.slice={buildingId:connection.buildingId,low:height,high:height};indoorGeometry.add(inlay)}else inlayMaterial.dispose()
    }
  }
  const dwellings=props.simulation?.world?.residential_units?.dwellings??[]
  const portals=declaredDoorways(graph.nodes,graph.edges,dwellings,new Set(props.simulation?.environment.indoor?.doors.map(door=>door.id)??[]))
  for(const portal of renderedDoorways(portals,dwellings)){
    const frame=new THREE.Group(),frameMaterial=material(0x8b7257,.75)
    frame.name=`declared-doorway:${portal.id}`
    for(const side of [-1,1]){const jamb=new THREE.Mesh(new THREE.BoxGeometry(.065,2.1,.12),frameMaterial);jamb.position.set(side*(portal.width/2+.04),1.05,0);frame.add(jamb)}
    const lintel=new THREE.Mesh(new THREE.BoxGeometry(portal.width+.145,.08,.12),frameMaterial);lintel.position.y=2.14;frame.add(lintel)
    frame.position.copy(worldPoint(portal.x,portal.y,portal.height));frame.rotation.y=portal.rotation
    frame.userData.slice={buildingId:portal.buildingId,low:portal.height,high:portal.height};indoorGeometry.add(frame)
    register(frame,{title:portal.label,type:'已建模门洞',detail:'来自本户冻结的厨房门或入户门；本场未启用该门的交互控制。',x:portal.x,y:portal.y})
  }
  for (const node of assemblyNodes.value) {
    const marker=createAssemblyPoint(node.name)
    marker.group.position.copy(worldPoint(node.x,node.y,node.height))
    scene.add(marker.group); assemblyModels.set(node.id,marker)
    register(marker.group,{title:node.name,type:'集合点',detail:'以服务端到达和清点记录为准；选派路线不等于已经到达。',x:node.x,y:node.y})
  }
}
function showIndoor(): void {
  if(indoorView.value){toggleIndoor(false);return}
  const person=activeResident.value
  focusIndoorFloor(person?.current_floor ? Math.max(1,Math.ceil(person.current_floor)) : person?.floor ?? props.simulation?.world?.parameters?.fire_floor ?? 1,
    person?.building_id || visibleIndoorBuilding.value || props.simulation?.environment.indoor?.building_id || indoorBuildings.value[0]?.id)
}
function toggleIndoor(silent:boolean): void {
  normalLens()
  indoorView.value = !indoorView.value
  roomInspection.value=false
  syncIndoorContext()
  if(indoorGeometry) indoorGeometry.visible=indoorView.value
  const person = activeResident.value ?? props.simulation?.residents.find(p => p.floor)
  const home = props.simulation?.world?.objects.find(o => o.id === person?.building_id)
  const occupiedBuildings = new Set(props.simulation?.residents.map(p=>p.building_id))
  for(const child of scene.children) if(child.userData.buildingLabel) child.visible=true
  for (const [id, object] of buildingMeshes) {
    object.visible=true
    object.userData.cutaway=indoorView.value && occupiedBuildings.has(id)
    object.traverse(child => {
    const mesh = child as THREE.Mesh
    const materials = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []
    for (const mat of materials) {
      Object.assign(mat,object.userData.cutaway?{transparent:true,opacity:.13,depthWrite:false}:mat.userData.rest)
      mat.needsUpdate=true
    }
    })
  }
  if (home) {
    const exterior=indoorView.value?undefined:residences.get(home.id)
    viewMode.value = 'director'
    targetLookAt.set((exterior?.x??home.x)-50,(exterior?.height??home.floors*3)*.5,(exterior?.y??home.y)-50)
    targetCameraPosition.copy(targetLookAt).add(new THREE.Vector3(20, 10, 26)); controls.enabled = true
  }
  if(!indoorView.value)for(const child of indoorGeometry.children){child.visible=true;child.userData.sliceVisible=true}
  updateEntities()
  if(!silent)flashNotice(indoorView.value ? '楼内示意剖面：人物按服务端三维通道位置行走，不是真实户型或实测楼梯' : '已恢复建筑外观')
}
function focusIndoorFloor(floor:number,buildingId?:string):void {
  normalLens()
  const id=buildingId||props.simulation?.environment.indoor?.building_id||visibleIndoorBuilding.value||indoorBuildings.value[0]?.id
  const building=props.simulation?.world?.objects.find(object=>object.id===id)
  if(!building)return
  roomInspection.value=false
  floor=Math.max(1,Math.min(building.floors,Math.round(floor)))
  inspectionZoneId.value=undefined;indoorFireVisuals?.selectRoom(null)
  visibleIndoorFloor.value=floor;visibleIndoorBuilding.value=building.id
  if(!scene)return
  if(!indoorView.value)toggleIndoor(true)
  viewMode.value='director';controls.enabled=true
  syncIndoorContext()
  for(const model of buildingMeshes.values())model.visible=false
  targetLookAt.copy(worldPoint(building.x,building.y,floorHeight(floor)))
  targetLookAt.y+=1.4
  const indoor=props.simulation?.environment.indoor
  const rooms=indoor?.building_id===id ? indoor.zones.filter(zone=>zone.floor===floor&&zone.kind==='room') : []
  if (rooms.length && !props.roomSelection) {
    const core=props.simulation?.spatial_network?.stairwells?.[building.id]
    const frame=core?kitchenFloorFrame([stairwellPlan(core).floor],camera.aspect,core.front-core.back-core.landing_depth)
      :kitchenFloorFrame(rooms,camera.aspect)
    targetLookAt.copy(worldPoint(frame.x,frame.y,rooms[0]!.height))
    const shortScreen=THREE.MathUtils.clamp((700-renderer.domElement.clientHeight)/150,0,1)
    targetLookAt.y+=props.compact ? 1.25 : core?1.95+shortScreen:2.13
    targetCameraPosition.copy(targetLookAt).add(frame.offset)
  } else targetCameraPosition.copy(targetLookAt).add(indoorCameraOffset(building.width,building.depth,camera.aspect))
  for(const child of indoorGeometry.children){
    const slice=child.userData.slice
    child.userData.sliceVisible=Boolean(slice&&slice.buildingId===building.id&&
      Math.abs(slice.high-floorHeight(floor))<=.01)
    child.visible=child.userData.sliceVisible
  }
  camera.position.copy(targetCameraPosition);controls.target.copy(targetLookAt);controls.update()
  updateEntities();emit('indoorFocus',{buildingId:building.id,floor});renderDirty=true
}
function syncIndoorContext():void {
  if(!scene)return
  const interior=indoorView.value
  if(!interior)loadExterior()
  controls.minDistance=interior ? .48 : 2.5
  renderer.shadowMap.enabled=!interior && quality.value!=='low'
  for(const object of communityContext)object.visible=!interior
  for(const marker of assemblyModels.values())marker.group.visible=!interior
  for(const layer of [groundPlane,environmentAssetLayer,roadNetworkLayer,blockageLayer,vehicleVisuals?.layer,rescueVisuals?.layer])if(layer)layer.visible=!interior
  const hour=Number.parseInt(props.simulation?.world?.parameters?.start_time?.split(':')[0]??'20',10)
  const night=hour>=18||hour<6
  scene.background=new THREE.Color(interior?0x223a32:night?0x061710:0x13261f)
  scene.fog=interior?null:new THREE.FogExp2(night?0x061710:0x13261f,night ? .00135 : .0009)
  scene.environmentIntensity=interior ? .34 : .09
}
function focusKitchen():void {
  const id=props.simulation?.environment.indoor?.source_zone_id
  if(id)focusIndoorZone(id)
}
function focusIndoorZone(id:string):void {
  const indoor=props.simulation?.environment.indoor
  const zone=indoor?.zones.find(item=>item.id===id)
  if(!indoor||!zone||!scene)return
  focusIndoorFloor(zone.floor,indoor.building_id)
  // The existing indoor workspace owns the information; don't open another
  // object inspector over it when navigating from the plan.
  selected.value=null;selectedResident.value=''
  indoorFireVisuals?.selectRoom(id)
  if(zone.kind==='room'){
    roomInspection.value=true
    inspectionZoneId.value=id
    const room={x:zone.x-50,y:zone.y-50,width:zone.width,depth:zone.depth,height:worldPoint(zone.x,zone.y,zone.height).y}
    const anchor=indoor.equipment_layouts?.find(item=>item.room_id===zone.id)?.stove.ignition_position
    const frame=anchor && room.depth>=1.55
      ? stoveCamera(room,{x:anchor.x-50,y:anchor.y-50,height:displayHeight(anchor.height)},camera.aspect)
      : kitchenCamera(room,camera.aspect)
    targetLookAt.copy(frame.target);targetCameraPosition.copy(frame.position)
    camera.position.copy(frame.position);controls.target.copy(frame.target);controls.update()
  }
  emit('indoorFocus',{buildingId:indoor.building_id,floor:zone.floor,zoneId:id})
  renderDirty=true
}
function indoorActorVisible(person:{height?:number;building_id?:string;indoor_stage?:string;x:number;y:number}):boolean {
  if(!indoorView.value)return (person.height??0)===0
  if(!visibleIndoorFloor.value)return true
  if(person.indoor_stage==='outdoor')return false
  if(person.building_id&&person.building_id!==visibleIndoorBuilding.value)return (person.height??0)===0
  if(!person.building_id&&(person.height??0)>0){
    const home=indoorBuildings.value.find(b=>b.id===visibleIndoorBuilding.value)
    if(home&&(Math.abs(person.x-home.x)>home.width/2+1||Math.abs(person.y-home.y)>home.depth/2+1))return false
  }
  const height=person.height??0, level=floorHeight(visibleIndoorFloor.value)
  return height===0||floorContainsHeight(height,level,visibleIndoorFloor.value===1?0:floorHeight(visibleIndoorFloor.value-1)+.06)
}
function inspectResponse(value:string) {
  if(!controls || !camera || !value)return
  if(indoorView.value)toggleIndoor(true)
  if(toolMode.value!=='inspect')toolMode.value='inspect'
  viewMode.value='director';controls.enabled=true;selected.value=null
  if(value==='overview'){setView('director');return}
  const split=value.indexOf(':'), id=value.slice(split+1)
  let mode=value.slice(0,split) as ResponseView
  const gate=exitModels.find(item=>item.gate===id)
  const vehicle=props.simulation?.vehicles?.find(item=>item.id===id)
  const root=gate?.group??(mode==='scan'?patrolActors.get(id):vehicleVisuals?.layer.children.find(item=>item.name===id))
  if(!root||!root.visible){flashNotice('当前时刻无法定位该对象。');return}
  if (root instanceof THREE.Group) {
    const load = pendingDetails.get(root)
    if (load) { pendingDetails.delete(root); load() }
  }
  if(incompatibleGates.value.has(id)){
    mode='gate'
    flashNotice('该处精细门岗会占用道路或建筑，已保留净空标记。')
  }
  if(vehicle?.kind==='firetruck')mode='truck'
  normalLens()
  const service=vehicle?.service
  const impact=service?.action==='spray' && service.remaining_seconds>0 ? sprayImpact(service) : undefined
  const muzzle=impact ? vehicleVisuals?.serviceAnchors(id,impact)?.muzzle : undefined
  const frame=impact && muzzle
    ? sprayCamera(root,muzzle,impact,camera.aspect,Array.from(residences.values(),b=>
        new THREE.Box3().setFromCenterAndSize(
          new THREE.Vector3(b.x-50,b.height/2,b.y-50),new THREE.Vector3(b.width,b.height,b.depth))))
    : responseCamera(mode,root,camera.aspect)
  camera.fov=frame.fov;camera.updateProjectionMatrix()
  targetLookAt.copy(frame.target);targetCameraPosition.copy(frame.position)
  // Avoid flying the camera through closed buildings when jumping between entrances.
  camera.position.copy(frame.position);controls.target.copy(frame.target);controls.update()
  sceneToolsExpanded.value=false
  renderDirty=true
}

function focusPoint(x: number, y: number): void {
  normalLens()
  if(indoorView.value)toggleIndoor(true)
  viewMode.value = 'director'; controls.enabled = true
  targetLookAt.copy(worldPoint(x, y)); targetCameraPosition.copy(targetLookAt).add(new THREE.Vector3(15, 28, 26)); renderDirty = true
}
function focusBuilding(id:string):void{
  normalLens()
  const building=props.simulation?.world?.objects.find(item=>item.id===id&&item.type==='building')
  if(!building)return
  const home=residences.get(id)
  focusPoint(home?.x??building.x,home?.y??building.y)
  const height=home?.height??building.floors*3.2
  // Keep the roof status and entrance inside the central viewing area on
  // phones, where the view tools occupy the upper part of the canvas.
  targetLookAt.y=height*.8
  targetCameraPosition.copy(targetLookAt).add(new THREE.Vector3(24,height+30,38))
}
function clearPassageFocus():void {
  if(!passageFocusGuide)return
  passageFocusGuide.removeFromParent()
  disposeLayer(passageFocusGuide)
  passageFocusGuide=null
}
function focusPassage(id:string):void {
  if(!scene||!controls)return
  const sim=props.simulation
  const edge=sim?.spatial_network?.edges.find(item=>item.id===id)??sim?.road_network?.edges.find(item=>item.id===id)
  if(!edge){flashNotice('该通道不在当前场次中，请刷新方案后重新定位。');return}
  const node='start_node_id' in edge ? sim?.spatial_network?.nodes.find(item=>item.id===edge.start_node_id) : undefined
  const x=(edge.start.x+edge.end.x)/2,y=(edge.start.y+edge.end.y)/2
  if(node?.building_id)focusIndoorFloor(Math.max(1,node.floor),node.building_id)
  else {
    focusPoint(x,y)
    const span=Math.hypot(edge.start.x-edge.end.x,edge.start.y-edge.end.y)
    targetCameraPosition.copy(targetLookAt).add(new THREE.Vector3(8,Math.max(36,span*1.1),12))
    camera.position.copy(targetCameraPosition);controls.target.copy(targetLookAt);controls.update()
  }
  selectedResident.value=''
  selected.value={title:edge.name??'疏散通道',type:'放行条件关联通道',spatialEdgeId:id,
    roadEdgeId:sim?.road_network?.edges.some(item=>item.id===id)?id:undefined,x,y,
    detail:`净宽 ${edge.width_meters} 米 · 当前占用 ${edge.density_percent??0}% · 等待 ${edge.waiting_count??0} 人。高亮为服务端冻结通道，不改变现场通行状态。`}
  clearPassageFocus()
  const points=[edge.start,edge.end].map(point=>worldPoint(point.x,point.y,'height' in point?Number(point.height):0).add(new THREE.Vector3(0,.14,0)))
  passageFocusGuide=createRouteGuide(points,0xffd789)
  scene.add(passageFocusGuide)
  renderDirty=true
}
watch(()=>selected.value?.spatialEdgeId,id=>{if(!id)clearPassageFocus()})
function focusTaskTarget(task: {title:string;kind?:string;target_device_id?:string;target_floor?:number;target_position?:{x:number;y:number}}): void {
  const indoor=props.simulation?.environment.indoor
  if(indoor&&['gas_off','containment'].includes(task.kind??'')){
    const floor=task.target_floor??indoor.zones.find(zone=>zone.id===indoor.source_zone_id)?.floor??1
    focusIndoorFloor(floor,indoor.building_id)
    // Device and door selections belong to the same frozen geometry used by
    // the simulation; never synthesize an interactive object from a label.
    const target=task.target_device_id&&interactiveMeshes.find(mesh=>{
      const selection=mesh.userData.selection
      return selection?.deviceId===task.target_device_id||selection?.doorId===task.target_device_id
    })
    selected.value=target?target.userData.selection:null
    renderDirty=true
    return
  }
  selected.value=null
  if(task.target_position)focusPoint(task.target_position.x,task.target_position.y)
}
function focusResident(id: string): void {
  const person = props.simulation?.residents.find(p => p.id === id)
  if (!person || !scene || !controls) return
  // A task's location action is an inspection, not an implicit first-person
  // camera switch: an indoor eye camera can be facing a nearby wall.
  if (person?.indoor_stage && person.indoor_stage !== 'outdoor') focusIndoorFloor(Math.max(1,Math.ceil(person.current_floor??person.floor??1)),person.building_id)
  else focusPoint(person.x, person.y)
  viewMode.value = 'director'; toolMode.value = 'inspect'; controls.enabled = true
  selectedResident.value = id
  selected.value = { title: person.label, type: person.vulnerable ? '重点关照人员' : '参演居民智能体', detail: person.behavior ?? '等待指令', residentId: person.id, x: person.x, y: person.y }
  updateEntities(); renderDirty = true
}
function pointRobotAtSelection(): void {
  if (!props.interactive || selected.value?.x === undefined || selected.value?.y === undefined) return
  const room=selected.value.fireRoom
  const object=props.simulation?.world?.objects.find(o=>room?o.id===visibleIndoorBuilding.value:o.name===selected.value?.title)
  const x=object?.entry.x??selected.value.x,y=object?.entry.y??selected.value.y
  const target=room&&object?object.name+'入口 · '+selected.value.title:selected.value.title
  if(room)focusPoint(x,y)
  emit('previewAction',{kind:'robot',x,y,target})
}

function selectResidents(ids: string[]): void { selectedResidents.value=ids; toolMode.value='residents'; if(controls)controls.enabled=false; if(ids.some(id=>props.simulation?.residents.find(p=>p.id===id)?.indoor_stage!=='outdoor')&&!indoorView.value)showIndoor(); if(controls)controls.enabled=false; updateEntities() }
function selectCurrentResident(): void {
  const id = selected.value?.residentId ?? activeResident.value?.id
  if (!id) return
  setView('director')
  selectedResidents.value = [id]; toolMode.value = 'residents'; controls.enabled = false
  emit('selection', selectedResidents.value); updateEntities()
}
let mapEffects:IncidentVisuals|undefined
let outage=false
const blackedOut=new Map<THREE.PointLight|THREE.MeshStandardMaterial,number>()
function applyOutage(interrupted:boolean){
  if(outage===interrupted)return
  outage=interrupted
  if(outage){
    for(const group of [...communityContext,environmentAssetLayer])group.traverse(o=>{
      if(o instanceof THREE.PointLight){blackedOut.set(o,o.intensity);o.intensity=0}
      if(o instanceof THREE.Mesh&&o.material instanceof THREE.MeshStandardMaterial&&
         o.material.emissive.getHex()&&!blackedOut.has(o.material)){
        blackedOut.set(o.material,o.material.emissiveIntensity);o.material.emissiveIntensity=0
      }
    })
  }else{
    for(const [o,intensity] of blackedOut){
      if(o instanceof THREE.PointLight)o.intensity=intensity
      else o.emissiveIntensity=intensity
    }
    blackedOut.clear()
  }
}
function refreshIncidents(){
  const sim=props.simulation
  if(!sim)return
  const entries=props.simulation?.world?.map_incidents??[]
  if(!entries.length&&!mapEffects&&!customView.value)return
  if(!mapEffects){
    mapEffects=new IncidentVisuals(residences,buildingMeshes,()=>{
      if(destroyed||!renderer)return
      renderer.shadowMap.needsUpdate=true;markRenderDirty()
    },name=>flashNotice('场景模型加载失败 · '+name))
    scene.add(mapEffects.layer)
  }
  const was=[...mapEffects.collapsed].join(',')
  mapEffects.sync({events:entries,roads:sim.road_network?.edges??[],fires:sim.fire.sources??[],
    time:props.elapsedSeconds,indoor:indoorView.value,preview:!!sim.map_only,site:communitySite,
    wind:sim.world?.parameters?.wind_direction??'微风',
    position:source=>sourcePosition(source.hazard_id,worldPoint(...source.origin))})
  if(was!==[...mapEffects.collapsed].join(',')){
    renderer.shadowMap.needsUpdate=true
    projectionDirty=true
  }
  applyOutage(Boolean(props.simulation?.environment.power_interrupted))
}
function sourcePosition(id:string|undefined,fallback:THREE.Vector3){
  const incident=props.simulation?.world?.map_incidents?.find(e=>e.id===id)
  if(!incident||indoorView.value)return fallback
  const home=incident.object_id?residences.get(incident.object_id):undefined
  if(home&&!mapEffects?.collapsed.has(incident.object_id!)){
    // Exterior view shows the visible front of the affected storey. Indoor
    // inspection and all simulation calculations retain the real room origin.
    const floors=props.simulation?.world?.objects.find(o=>o.id===incident.object_id)?.floors??1
    const y=home.height*(incident.floor-.6)/Math.max(1,floors)
    return fallback.set(home.x-50+Math.max(-home.width*.4,Math.min(home.width*.4,incident.origin[0]-incident.x)),
      y,home.y-50+home.depth/2+.1)
  }
  if(incident.kind==='tree_fire')fallback.y+=3.5
  return fallback
}
// Use the same fire anchor for the effect and the water impact. Keep the
// assigned source even if another fire becomes more intense during this action.
function sprayImpact(action:RescueAction) {
  const sim=props.simulation, target=action.target
  if (!sim || !target) return
  const sources=sim.fire.sources??[]
  const source=action.hazard_id ? sources.find(f=>f.hazard_id===action.hazard_id)
    : sources.find(f=>Math.hypot(f.origin[0]-target.x,f.origin[1]-target.y)<.05)
  const fixed=sim.world?.fire_source?.ignition_position
  const origin=source && mapEffects ? worldPoint(...source.origin)
    : fixed && !mapEffects ? worldPoint(fixed.x,fixed.y,fixed.height)
    : worldPoint(target.x,target.y,target.height)
  const hazardId=source?.hazard_id??action.hazard_id
  const center=hazardId && !indoorView.value ? mapEffects?.fireCenter(hazardId) : undefined
  const impact=center??sourcePosition(hazardId,origin)
  impact.y+=.18
  return impact
}
function mapHome(){
  if(!controls)return
  if(indoorView.value)toggleIndoor(true)
  selected.value=null
  viewMode.value='director'
  controls.enabled=true
  frameCommunityOverview()
  camera.position.copy(targetCameraPosition)
  controls.target.copy(targetLookAt)
  controls.update()
  renderDirty=true
}
function mapCamera(){
  if(!renderer||!camera||!props.simulation?.world||renderError.value)return
  return {camera,canvas:renderer.domElement,objects:props.simulation.world.objects,
    buildings:residences,fallen:mapEffects?.collapsed,trees:communitySite?.plan}
}
const mapProjection=createMapView(
  mapCamera,
  mapHome,
  scale=>{
    if(!controls)return
    communityOverview=false
    const offset=camera.position.clone().sub(controls.target)
    offset.setLength(THREE.MathUtils.clamp(offset.length()*scale,controls.minDistance,controls.maxDistance))
    targetCameraPosition.copy(controls.target).add(offset)
    targetLookAt.copy(controls.target)
    renderDirty=true
  },p=>{
    const data=mapCamera()
    if(!controls||!data)return
    communityOverview=false
    const incident=props.simulation?.world?.map_incidents?.find(e=>e.kind==='collapse'&&e.object_id===p.object_id)
    const falling=!!incident&&!props.simulation?.map_only&&props.elapsedSeconds-incident.at_s<3
    const focus=frameIncident(data,p,falling)
    targetLookAt.copy(focus.target)
    targetCameraPosition.copy(focus.position)
    renderDirty=true
  })
let projectionDirty=true
let framesSubmitted=0
function projectionChanged(){projectionDirty=true}
defineExpose({ mapView:mapProjection.view, inspectResponse, patrolView, focusPoint, focusBuilding, focusResident, focusPassage, showIndoor, selectResidents, focusIndoorFloor, focusIndoorZone, focusKitchen, focusTaskTarget })

function animate(time = 0): void {
  animationFrame = requestAnimationFrame(animate)
  // Balanced and low quality cap expensive scene updates as well as GPU draws.
  const frameInterval = customView.value&&!software?0:quality.value === 'low' ? 1000 / 24 : quality.value === 'medium' ? 1000 / 30 : 0
  if (time - lastFrameTime < frameInterval && (!renderDirty || (software && !firstFrame.value))) return
  if (props.mapFlat || !pageVisible || !drawable || recoveringContext.value || framePending() || time < nextDraw) return
  const delta = Math.min(.05, Math.max(0, (time-lastFrameTime)/1000)); lastFrameTime=time
  // Reduced motion removes decorative pulses and camera easing, not the drill's
  // essential spatial feedback. Positions still stop at the server's last sample.
  const activelyAnimating = props.status === 'running'
  vehicleVisuals?.step(delta, activelyAnimating, time / 1000, !reducedMotion && props.effectsEnabled !== false)
  rescueVisuals?.step(delta, activelyAnimating, time / 1000, !reducedMotion && props.effectsEnabled !== false)
  const livePreview=previewFlames.value&&!reducedMotion&&!software&&props.effectsEnabled!==false
  if (!activelyAnimating && !renderDirty && !livePreview) return
  const fireScale = .8 + (props.simulation?.fire.intensity ?? 20) / 115
  if(activelyAnimating)visualSeconds+=delta
  const motionEnabled=!reducedMotion&&props.effectsEnabled!==false
  const effectTime=(customView.value?incidentClock:effectClock).at(props.elapsedSeconds,activelyAnimating&&motionEnabled,time)
  mapEffects?.step(livePreview?time*.001:effectTime,activelyAnimating&&motionEnabled)
  const wind = props.simulation?.world?.parameters?.wind_direction ?? '微风'
  const primary=props.simulation?.fire.sources?.[0]??props.simulation?.fire
  for(const [i,effect] of extraFires.entries()){
    const source=props.simulation?.fire.sources?.[i+1]
    if(source && effect.group.visible)effect.update(effectTime,source.intensity,source.smoke_radius,wind,camera,qualityFactor,false)
  }
  if(!externalPlume.value)fireEffects?.update(effectTime, showFireSource.value ? primary?.intensity ?? 0 : 0, primary?.smoke_radius ?? 8, wind, camera, qualityFactor,Boolean(props.simulation?.environment.indoor),indoorFlameBounds.value)
  if(fireLight)fireLight.visible=showFireSource.value
  if(fireCore)fireCore.visible=showFireSource.value
  for(const mesh of [...residentMeshes.values(),...helperMeshes.values()]) {
    const distance = actorMotion.step(mesh, delta, activelyAnimating, residentTrails.get(mesh.name))
    mesh.userData.frameDistance = distance; mesh.userData.moved = distance > .00001
    const moving=activelyAnimating && distance > .00001
    if (crowdRenderer && residentMeshes.has(mesh.name)) continue
    if (!actorAssets.updatePerson(mesh, delta, distance, activelyAnimating, camera)) {
      posePerson(mesh,moving,visualSeconds,Boolean(mesh.userData.exposed),Boolean(mesh.userData.crowded))
    }
  }
  crowdRenderer?.update(camera, new Set([...selectedResidents.value, activeResident.value?.id ?? '']), customView.value&&camera.position.distanceToSquared(controls.target)>75**2?0:quality.value === 'high' ? 24 : quality.value === 'medium' ? 12 : 6, time / 1000, activelyAnimating,
    (model, actor) => { if (!actorAssets.updatePerson(model, delta, actor.userData.frameDistance ?? 0, activelyAnimating, camera)) posePerson(model, actor.userData.moved, visualSeconds, actor.userData.exposed, actor.userData.crowded) })
  for(const actor of patrolActors.values()){
    if(!actor.visible)continue
    const distance=actor.userData.patrol?patrolMotion.step(actor,activelyAnimating,time):actorMotion.step(actor,delta,activelyAnimating)
    for(const wheel of actor.userData.wheels as THREE.Mesh[])wheel.rotation.x-=distance/.23
    const state=actor.userData.patrol?(survey.value?.sensor_active?'scanning':'idle'):props.robot?.state??'idle'
    actorAssets.updateRobot(actor,distance,state,activelyAnimating,visualSeconds)
  }
  if(patrolCoverage.group.visible)patrolCoverage.step(effectTime,activelyAnimating&&!reducedMotion,patrolActors)
  if (fireLight) {
    const strength=THREE.MathUtils.clamp((props.simulation?.fire.intensity??0)/100,0,1)
    const pulse=reducedMotion || props.effectsEnabled===false ? 0 : Math.sin(effectTime*11)+.4*Math.sin(effectTime*19)
    fireLight.intensity=strength<=0 ? 0 : props.simulation?.environment.indoor
      ? (1.4+strength*4.8)*(1+pulse*.1)
      : props.effectsEnabled===false ? 2.4 : 5.5+pulse*1.3+fireScale*2
  }
  if(roadHeatMesh){
    const weight=customView.value?THREE.MathUtils.smoothstep(camera.position.distanceTo(controls.target),23,78):1
    ;(roadHeatMesh.material as THREE.MeshBasicMaterial).opacity=weight*(.62+(reducedMotion?0:Math.sin(time*.0024)*.05))
  }
  for (const heat of stairHeatMeshes.values()) {
    const density = Number(heat.userData.density ?? 0)
    const heatMaterial = heat.material as THREE.MeshBasicMaterial
    heatMaterial.opacity = density<=0?0:.1+Math.min(100,density)*.004+(reducedMotion?0:Math.sin(time*.004+density)*.03)
  }
  for (const helper of helperMeshes.values()) {
    const pulse = helper.userData.meetingPulse as THREE.Mesh | undefined
    if (!pulse?.visible) continue
    const phase = reducedMotion ? 1 : 1 + Math.sin(time * .006) * .22
    pulse.scale.setScalar(phase); (pulse.material as THREE.MeshBasicMaterial).opacity = .75 - (phase - 1) * 1.3
  }
  updateCameraFollow()
  if (!userOrbiting) {
    if (reducedMotion || viewMode.value==='resident') { camera.position.copy(targetCameraPosition); controls.target.copy(targetLookAt) }
    else { camera.position.lerp(targetCameraPosition, 1-Math.exp(-delta*7)); controls.target.lerp(targetLookAt, 1-Math.exp(-delta*8)) }
  }
  controls.update()
  const distanceToFocus=camera.position.distanceTo(controls.target)
  if(customView.value){
    const near=distanceToFocus>65?1.2:.1
    if(camera.near!==near){camera.near=near;camera.updateProjectionMatrix();projectionDirty=true}
  }
  const detail=detailVisibility(distanceToFocus,indoorView.value)
  sky.visible=detail.sky>0
  if(sky.visible){
    sky.position.copy(camera.position)
    sky.material.uniforms.fade!.value=detail.sky
  }
  if(!indoorView.value)scene.environmentIntensity=.12+detail.sky*(isNight?.135:.34)
  for(const point of assemblyModels.values()){
    const sign=point.group.getObjectByName('assembly-wayfinding-label')
    if(sign)sign.visible=detail.labels
  }
  for(const pin of placementPins)if(pin.visible){
    pin.scale.setScalar(detail.markerScale)
    const paint=pin.material as THREE.MeshBasicMaterial
    paint.depthTest=distanceToFocus<30
    pin.position.y=1.65*detail.markerScale
  }
  const signs: THREE.Sprite[] = []
  const showLabels = !props.mapEditing && !indoorView.value && viewMode.value!=='resident' && detail.labels
  for (const child of signElements.keys()) {
    child.visible = false
    if (showLabels && child.position.distanceToSquared(camera.position)>144 &&
      !props.buildingSignals?.some(signal => signal.id===child.userData.buildingLabel)) signs.push(child)
  }
  if (signs.length) {
    const flames: THREE.Vector3[] = []
    if (fireEffects?.group.visible && primary?.intensity) flames.push(fireEffects.group.position)
    for (const source of props.simulation?.fire.sources ?? []) {
      if (source.intensity<=0) continue
      const center=mapEffects?.fireCenter(source.hazard_id)
      if (center) flames.push(center)
    }
    for (const effect of extraFires) if (effect.group.visible) flames.push(effect.group.position)
    placeSceneLabels(camera,bufferSize,signs,flames,Boolean(props.compact))
  }
  for (const [sign,element] of signElements) {
    if (element.hidden===sign.visible) element.hidden = !sign.visible
    if (!sign.visible) continue
    const {left,top,width} = sign.userData
    const transform = 'translate('+left+'px,'+top+'px)'
    if (element.style.transform!==transform) element.style.transform = transform
    if (element.style.width!==width+'px') element.style.width = width+'px'
  }
  buildingReleaseVisuals.step(camera,!indoorView.value&&viewMode.value!=='resident'&&!props.compact)
  if(indoorFireVisuals?.group.visible)indoorFireVisuals.step(effectTime,camera,qualityFactor,roomInspection.value,delta,activelyAnimating&&!reducedMotion&&props.effectsEnabled!==false)
  if (courtyardShading && !indoorView.value && quality.value === 'high' && !props.highContrast) {
    courtyardShading.render(renderer, scene, camera, camera.position.distanceTo(controls.target)>50 ? 2.6 : .9)
  } else renderer.render(scene, camera)
  if (props.mapEditing&&projectionDirty){projectionDirty=false;mapProjection.notify()}
  if (software) {
    const gl = renderer.getContext() as WebGL2RenderingContext
    frameFence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0)
    gl.flush()
    submittedAt = time
  }
  if (firstFrame.value) {
    firstFrame.value = false
    // Let the first input reach the toolbar before decoding the original exterior assets.
    exteriorTimer = window.setTimeout(() => {
      if (destroyed) return
      if (!indoorView.value) loadExterior()
      if (!studioEnvironment && quality.value !== 'low') refreshEnvironment()
      loadVisibleDetails()
      renderDirty = true
    }, software ? 480 : 0)
  } else if (pendingDetails.size) loadVisibleDetails()
  frameCount++;framesSubmitted++
  if(time-sampleStarted>=1000) {
    if(customView.value){
      renderer.domElement.dataset.frames=String(framesSubmitted)
      renderer.domElement.dataset.draws=String(renderer.info.render.calls)
      renderer.domElement.dataset.triangles=String(renderer.info.render.triangles)
    }
    fps.value=activelyAnimating?Math.round(frameCount*1000/(time-sampleStarted)):0
    if(customView.value && !software && activelyAnimating && time-sampleStarted<1350 && modelResourceStatus.value==='ready'){
      const before=mapPixelRatio
      if(fps.value<56)mapPixelRatio=Math.max(.66,mapPixelRatio-.09)
      else if(fps.value>74)mapPixelRatio=Math.min(1,mapPixelRatio+.04)
      if(before!==mapPixelRatio)resize()
    }
    if (activelyAnimating && modelResourceStatus.value==='ready' && !reducedMotion && fps.value > 0 && fps.value < 22) slowFrameSamples++
    else if (fps.value >= 28 || !activelyAnimating) slowFrameSamples=0
    if (slowFrameSamples >= 5 && quality.value !== 'low' && (quality.value==='high'||fps.value<13)) {
      quality.value = quality.value === 'high' ? 'medium' : 'low'
      slowFrameSamples=0
      if(!props.compact)flashNotice(`设备帧率偏低，已切换为${quality.value === 'medium' ? '均衡' : '流畅'}画质`)
    }
    frameCount=0;sampleStarted=time
  }
  const cameraSettled = camera.position.distanceTo(targetCameraPosition) < .08 && controls.target.distanceTo(targetLookAt) < .08
  renderDirty = !activelyAnimating && !reducedMotion && !cameraSettled
}

function updateCameraFollow(): void {
  if (viewMode.value === 'robot' && robotGroup) {
    const actor=patrolActors.get(followedCar.value)??robotGroup
    const offset = new THREE.Vector3(2.8, 3.4, 5.8).applyAxisAngle(new THREE.Vector3(0, 1, 0), actor.rotation.y)
    targetCameraPosition.copy(actor.position).add(offset)
    targetLookAt.copy(actor.position).add(new THREE.Vector3(0, .65, -1.2).applyAxisAngle(new THREE.Vector3(0,1,0),actor.rotation.y))
  }
  if (viewMode.value === 'resident' && activeResident.value) {
    const mesh = residentMeshes.get(activeResident.value.id)
    if (mesh) {
      // Follow the rendered actor's route tangent at corridor corners. A vector
      // towards the next snapshot cuts diagonally across turns and walls.
      const heading = new THREE.Vector3(0, 0, -1).applyQuaternion(mesh.quaternion)
      if (heading.lengthSq() < .01) heading.set(0, 0, -1)
      heading.y = 0; heading.normalize()
      targetCameraPosition.copy(mesh.position).add(new THREE.Vector3(0, 1.6, 0)).addScaledVector(heading, .18)
      // A level target makes OrbitControls lift the eye above the indoor cutaway.
      // Look slightly down the aisle so the counter and floor stay in view at 1.6 m.
      targetLookAt.copy(targetCameraPosition).addScaledVector(heading, indoorView.value ? 3 : 9)
      targetLookAt.y += indoorView.value ? -.65 : .08
    }
  }
}

function updateResidentTrail(resident: Resident, position: THREE.Vector3, reset: boolean, trace: THREE.Vector3[]): void {
  let points = residentTrails.get(resident.id)
  if (!points || reset) {
    // On a seek, snap or disconnection never connect the former position to
    // the new one. Only the confirmed trace can establish a continuous trail.
    points = trace.length && trace[trace.length-1]!.distanceToSquared(position)<.000001 ? trace.slice(-42) : []
    residentTrails.set(resident.id, points)
  }
  recordTrailVertex(points, position)
  const limit = qualityFactor === 1 ? 42 : 24
  if (points.length > limit) points.splice(0, points.length-limit)
  const shouldShow = resident.id === activeResident.value?.id || selectedResidents.value.includes(resident.id) || (resident.smoke_exposure ?? 0) > 5
  let line = residentTrailLines.get(resident.id)
  if (points.length > 1 && !line) {
    line = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: 0x67dfcf, transparent: true, opacity: .78, depthWrite: false }))
    line.position.y = .08
    residentTrailLayer.add(line); residentTrailLines.set(resident.id, line)
  }
  if (!line) return
  if (line.userData.tail !== points[points.length - 1]) {
    line.geometry.dispose()
    line.geometry = new THREE.BufferGeometry().setFromPoints(points)
    line.userData.tail = points[points.length - 1]
  }
  const trailMaterial = line.material as THREE.LineBasicMaterial
  trailMaterial.color.setHex((resident.smoke_exposure ?? 0) > 5 ? 0xff6248 : resident.assisted ? 0x6aa9ff : 0x67dfcf)
  trailMaterial.opacity = shouldShow ? .88 : .16
  line.visible = points.length > 1 && (resident.status !== 'waiting' || shouldShow)
}

function updateHelperLink(helper: NonNullable<Simulation['helpers']>[number], helperMesh: THREE.Group): void {
  const id = helperIdentity(helper)
  const points = meetingRoute(helper)
  const selectedTarget = helper.resident_id === selected.value?.residentId || helper.resident_id === selectedResident.value || selectedResidents.value.includes(helper.resident_id ?? '')
  const visible = selectedTarget && points.length > 1 && (indoorView.value || points.every(point => (point.height ?? 0) === 0))
  let line = helperLinkLines.get(id)
  if (!line && visible) {
    line = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineDashedMaterial({ color: 0x72b4ff, dashSize: .45, gapSize: .28, transparent: true, opacity: .78 }))
    helperLinkLayer.add(line); helperLinkLines.set(id, line)
  }
  if (line) line.visible = visible
  if (line && visible) {
    const signature = JSON.stringify(points)
    if (signature !== line.userData.signature) {
      line.geometry.dispose()
      line.geometry = new THREE.BufferGeometry().setFromPoints(points.map(point => worldPoint(point.x, point.y, point.height).add(new THREE.Vector3(0, .12, 0))))
      line.computeLineDistances(); line.userData.signature = signature
    }
  }
  const pulse = helperMesh.userData.meetingPulse as THREE.Mesh | undefined
  if (pulse) {
    pulse.visible = helper.state === 'escorting' || helper.state === 'at_door'
    ;(pulse.material as THREE.MeshBasicMaterial).color.setHex(helper.state==='at_door'?0xe8b966:0x74b7ff)
  }
}

function updateStairHeat(): void {
  for (const [edgeId, heat] of stairHeatMeshes) {
    const edge = props.simulation?.spatial_network?.edges.find((item) => item.id === edgeId)
    const density = edge?.density_percent ?? 0
    heat.userData.density = density
    const color = new THREE.Color(density > 70 ? 0xff4935 : density > 35 ? 0xffb43d : 0x54d4a4)
    ;(heat.material as THREE.MeshBasicMaterial).color.copy(color)
    heat.visible = density > 0 && heat.userData.sliceVisible !== false
  }
}

function updateEntities(): void {
  if(!scene||!renderer||!groundPlane||destroyed)return
  if (customView.value||props.simulation?.patrol) {
    createResidents()
    for(const actor of residentMeshes.values())actor.visible=false
  }
  syncIndoorVisuals()
  refreshIncidents()
  patrolCoverage.update(survey.value,worldPoint,props.elapsedSeconds)
  for(const pin of placementPins)pin.visible=false
  props.placementPoints?.forEach(([x,y],i)=>{
    const pin=placementPins[i]??=new THREE.Mesh(new THREE.OctahedronGeometry(.76),
      new THREE.MeshBasicMaterial({color:i?0x73ecdb:0xffbb42,toneMapped:false,depthTest:false,transparent:true}))
    if(!pin.parent){scene.add(pin);pin.renderOrder=200}
    pin.visible=true;pin.position.copy(worldPoint(x,y));pin.position.y=1.65
  })
  for(const effect of extraFires)effect.group.visible=false
  props.simulation?.fire.sources?.slice(1).forEach((source,i)=>{
    if(!indoorView.value&&mapSource(source))return
    const effect=extraFires[i]??=new FireEffects()
    if(!effect.group.parent)scene.add(effect.group)
    effect.group.position.copy(sourcePosition(source.hazard_id,worldPoint(...source.origin)))
    effect.group.scale.setScalar(mapEffects&&!indoorView.value?1.55:1)
    const incident=props.simulation?.world?.map_incidents?.find(e=>e.id===source.hazard_id)
    effect.group.visible=source.intensity>0&&(!indoorView.value||Boolean(incident&&
      incident.object_id===visibleIndoorBuilding.value&&incident.floor===visibleIndoorFloor.value))
  })
  patrolCoverage.group.visible=!indoorView.value
  if(selected.value?.spatialEdgeId){
    const id=selected.value.spatialEdgeId
    const edge=props.simulation?.road_network?.edges.find(item=>item.id===id)??props.simulation?.spatial_network?.edges.find(item=>item.id===id)
    selected.value.detail=edge?`净宽 ${edge.width_meters} 米 · 当前占用 ${edge.density_percent??0}% · 等待 ${edge.waiting_count??0} 人。${'status' in edge&&edge.status==='blocked'?'通道已封锁。':''}${'reserved_by_vehicle' in edge&&edge.reserved_by_vehicle?'应急车辆管制中。':''}`:'该通道已不在当前场次中，请重新定位。'
  }
  if(scene){
    if(buildingReleaseVisuals.layer.parent!==scene)scene.add(buildingReleaseVisuals.layer)
    buildingReleaseVisuals.sync(props.buildingSignals??[],props.simulation?.world?.objects.filter(item=>item.type==='building')??[],residences)
  }
  if (scene && props.simulation?.world) {
    const anchor = props.simulation.world.fire_source?.ignition_position
    const origin = anchor ?? props.simulation.world.fire_origin
    if (fireEffects) {
      const flame=props.simulation.fire.sources?.[0]
      fireEffects.group.position.copy(sourcePosition(flame?.hazard_id,
        flame&&mapEffects?worldPoint(...flame.origin):worldPoint(origin.x, origin.y, origin.height)))
      fireEffects.group.scale.setScalar(mapEffects&&!indoorView.value?1.55:1)
      // Historical scenes retain their original room-centre flame offset.
      if (props.simulation.environment.indoor && !anchor) fireEffects.group.position.y += .8
      fireEffects.group.visible = showFireSource.value&&!externalPlume.value
    }
    if (fireLight) {
      fireLight.position.copy(worldPoint(origin.x,origin.y,origin.height)).add(new THREE.Vector3(0,props.simulation.environment.indoor ? .5 : 2,0))
      const indoor=props.simulation.environment.indoor,room=indoor?.zones.find(zone=>zone.id===indoor.source_zone_id)
      fireLight.distance=room?Math.max(1.5,Math.min(room.width,room.depth)*1.2):34
      fireLight.decay=room?2:1.4
    }
    if(indoorFireVisuals&&props.simulation.environment.indoor){indoorFireVisuals.group.visible=indoorView.value&&visibleIndoorBuilding.value===props.simulation.environment.indoor.building_id;if(indoorFireVisuals.group.visible)indoorFireVisuals.update(props.simulation.environment.indoor,visibleIndoorFloor.value)}
    if (fireCore) {
      const bounds=indoorFlameBounds.value
      fireCore.scale.set(bounds?bounds.width/3:1,bounds?bounds.height/3:1,bounds?bounds.depth/3:1)
      fireCore.position.copy(worldPoint(origin.x,origin.y,origin.height)).add(new THREE.Vector3(0,bounds?bounds.height/2:1.5,0))
      if(customView.value){
        const data=props.simulation.world.map_incidents?.find(e=>e.id===props.simulation?.fire.sources?.[0]?.hazard_id)
        Object.assign(fireCore.userData.selection,{title:data?.location??'自定义火点',type:data?.title??'模拟火情'})
      }
      fireCore.userData.selection.objectId = props.simulation.world.fire_source?.location.object_id ?? props.simulation.world.objects.find(object => object.type === 'charging_shed' && object.x === origin.x && object.y === origin.y)?.id
    }
    for (const [id, marker] of fireSourceMarkers) {
      marker.visible = Boolean(props.fireSourceSelection?.enabled && props.fireSourceSelection.eligibleIds.includes(id))
      marker.material.color.setHex(id === props.fireSourceSelection?.selectedId ? 0xffca70 : 0x95e5c6)
    }
  }
  if (scene && props.simulation) {
    if (!vehicleVisuals) { vehicleVisuals = new VehicleVisuals(object => interactiveMeshes.push(object), () => { vehicleModelFailures.value=vehicleVisuals?.failedCount??0;vehicleModelLoading.value=vehicleVisuals?.loadingCount??0;renderDirty=true }, requestDetail); scene.add(vehicleVisuals.layer) }
    vehicleVisuals.update(props.simulation.vehicles ?? [], props.elapsedSeconds, props.status === 'running')
    vehicleVisuals.layer.visible=!indoorView.value
    if (!rescueVisuals) { rescueVisuals = new RescueVisuals(object => interactiveMeshes.push(object), (id,target) => vehicleVisuals?.serviceAnchors(id,target), sprayImpact); scene.add(rescueVisuals.layer) }
    rescueVisuals.update(props.simulation.vehicles ?? [], props.simulation.residents, props.elapsedSeconds, props.status === 'running')
    rescueVisuals.layer.visible=!indoorView.value
    if (selected.value?.vehicleId) {
      const vehicle = props.simulation.vehicles?.find(item => item.id === selected.value?.vehicleId)
      if (vehicle) Object.assign(selected.value, { x: vehicle.x, y: vehicle.y, detail: vehicle.service ? `${vehicle.service.label} · 剩余 ${vehicle.service.remaining_seconds} 秒。${vehicle.service.reason}` : `${vehicle.reason}${vehicle.passenger ? ` 车内人员：${vehicle.passenger.label}。` : ''}${vehicle.remaining_seconds === null ? '' : ` 剩余 ${vehicle.remaining_seconds} 秒。`}` })
    }
  }
  if (!scene || destroyed) return
  // Refresh click-time details and assistant context from each authoritative snapshot.
  const focus = selected.value
  if (focus?.residentId) {
    const person = props.simulation?.residents.find(item => item.id === focus.residentId)
    if (person) {
      const destination = person.exit === 'north' ? '北侧集合点' : person.exit === 'south' ? '南侧集合点' : '尚未分配出口'
      focus.x = person.x; focus.y = person.y
      focus.detail = `${person.last_location ?? '现场定位中'} · ${person.behavior ?? person.status} · ${destination} · 累计排队 ${Math.round(person.queue_seconds ?? 0)} 秒 · 烟气暴露 ${(person.smoke_exposure ?? 0).toFixed(1)}`
    } else selected.value = null
  } else if (focus?.action === 'robot' && props.robot) {
    focus.x = props.robot.x; focus.y = props.robot.y; focus.detail = props.robot.reason
  }
  if (props.elapsedSeconds < lastEntitySeconds) {
    // A replay seek starts a new visible history; never draw trails from the future.
    actorMotion.clear();indoorFireVisuals?.settleTransitions(); residentTrails.clear(); residentTrailLines.clear()
    disposeLayer(residentTrailLayer)
  }
  lastEntitySeconds = props.elapsedSeconds
  const flameLimits = (props.simulation?.fire.pedestrian_limits ?? []).map(limit => ({
    position: worldPoint(limit.x, limit.y, limit.height), radius: limit.radius
  }))
  const closedDoors = (props.simulation?.environment.indoor?.doors ?? [])
    .filter(door => door.state === 'closed' && door.portal)
    .map(door => ({position:worldPoint(door.portal!.x,door.portal!.y,door.portal!.height),
      normal:new THREE.Vector3(door.portal!.normal_x,0,door.portal!.normal_y),
      width:door.portal!.width,radius:door.portal!.clearance_radius}))
  for (const [id, marker] of assemblyModels) marker.update(assemblyAttendance(assemblyPeople.value,id))
  for (const exit of exitModels) {
    const node=props.simulation?.road_network?.nodes.find(item=>item.id===exit.nodeId)
    const edges=node ? props.simulation?.road_network?.edges.filter(edge=>[edge.start,edge.end].some(point=>Math.hypot(point.x-node.x,point.y-node.y)<.01)) ?? [] : []
    const blocked=edges.length>0 && edges.every(edge=>edge.status==='blocked')
    const restricted=edges.some(edge=>edge.status!=='open')
    const color=!edges.length ? 0x879790 : blocked ? 0xd9654e : restricted ? 0xd4a957 : 0x70a393
    exit.materials.forEach(item=>item.color.setHex(color))
    const detail=!edges.length ? '尚未关联道路节点，请在场景配置中检查出口接入。' : `出口接入${blocked?'已封锁':restricted?'部分受限':'畅通'} · 相邻道路排队 ${edges.reduce((sum,edge)=>sum+(edge.waiting_count??0),0)} 人。完整路线风险请以指派前预演为准。`
    exit.group.userData.selection.detail=detail
    if(selected.value?.title===exit.group.userData.selection.title && selected.value?.type==='安全出口') selected.value.detail=detail
  }
  for (const hydrant of hydrantModels) {
    const resource = props.simulation?.environment.hydrants?.find(item=>item.id===hydrant.id)
    const failed = resource ? resource.state==='failed' : hydrant.isEast && props.simulation?.environment.east_hydrant === 'failed'
    hydrant.warning.visible = failed
    hydrant.paint.forEach(m=>m.color.setHex(failed ? 0x5b625e : m.userData.originalColor))
    const selection = hydrant.group.userData.selection
    if(selection) {
      selection.detail=failed ? '水源异常 · 不可用；安排物业复核并选择备用水源' : '消防水源可用 · 以本场服务端资源状态为准'
      const focused = selected.value
      if (focused && focused.title === selection.title && focused.type === '消防水源') focused.detail = selection.detail
    }
  }
  const hour=Number.parseInt(props.simulation?.world?.parameters?.start_time?.split(':')[0] ?? '20',10)
  const night=hour>=18 || hour<6
  if (ambientLight) ambientLight.intensity = props.highContrast ? 3.2 : indoorView.value ? .88 : night ? (quality.value === 'low' ? 1.18 : .82) : .56
  if (scene.fog instanceof THREE.FogExp2) scene.fog.density = props.highContrast ? .001 : night ? .00135 : .0009
  ;(groundPlane.material as THREE.MeshStandardMaterial).color.setHex(night ? 0xc5d2d5 : 0xf4f1ea)
  for (const helper of displayedHelpers.value) {
    const id = helperIdentity(helper)
    let mesh = helperMeshes.get(id)
    if (!mesh) {
      mesh = createPerson(id, false, true)
      const meetingPulse = new THREE.Mesh(new THREE.RingGeometry(.62, .82, 24), new THREE.MeshBasicMaterial({ color: 0x74b7ff, transparent: true, opacity: .75, side: THREE.DoubleSide, depthWrite: false })); meetingPulse.rotation.x = -Math.PI / 2; meetingPulse.position.y = .06; meetingPulse.visible = false; mesh.add(meetingPulse); mesh.userData.meetingPulse = meetingPulse
      scene.add(mesh); helperMeshes.set(id, mesh); interactiveMeshes.push(mesh)
      const helper = mesh
      requestDetail(helper, () => { void actorAssets.person(helper, id, false, true) })
    }
    const presentation = helperPresentation(helper)
    const staffSelection:SelectedObject = {title:helper.staff_name??'护送员',type:'值守资源',residentId:helper.resident_id,x:helper.x,y:helper.y,
      detail:[helper.responsible,presentation.label,helper.behavior].filter(Boolean).join(' · ')}
    mesh.traverse(child=>{child.userData.selection=staffSelection})
    if (selected.value?.type==='值守资源' && selected.value.title===staffSelection.title) selected.value=staffSelection
    const staffRing=(mesh.userData.ring as THREE.Mesh|undefined)?.material as THREE.MeshBasicMaterial|undefined
    if(staffRing){staffRing.color.setHex(presentation.color);staffRing.opacity=helper.state==='completed'?.4:.8}
    const next=worldPoint(helper.x, helper.y, helper.height ?? 0)
    const route = (helper.walk_path ?? helper.route_points ?? []).map(point => worldPoint(point.x, point.y, point.height))
    actorMotion.accept(mesh, next, route, props.elapsedSeconds, props.status === 'running', performance.now(),
      (helper.motion_trace ?? []).map(motionPoint), closedDoors, flameLimits)
    mesh.userData.behaviorState = helper.state
    mesh.userData.crowded = (helper.congestion ?? 0) > 55
    mesh.userData.targetPosition=next;mesh.visible = indoorActorVisible(helper)
  }
  const visibleStaff = new Set(displayedHelpers.value.map(helperIdentity))
  for (const [id, mesh] of helperMeshes) if (!visibleStaff.has(id)) mesh.visible = false
  for (const [id, line] of helperLinkLines) if (!visibleStaff.has(id)) line.visible = false
  if (robotGroup) {
    const fleet=survey.value?.vehicles??[]
    for(const actor of patrolActors.values())actor.visible=false
    const now=performance.now()
    for(const car of fleet){
      let actor=patrolActors.get(car.robot_id)
      if(!actor){
        actor=createPatrolRobot()
        scene.add(actor);patrolActors.set(car.robot_id,actor)
        register(actor,{title:'巡检车 '+car.robot_id,type:'协同巡检',detail:'独立采样，覆盖面积按全队去重。'})
      }
      actor.userData.patrol=true
      actor.visible=!indoorView.value
      requestRobot(actor)
      patrolMotion.accept(actor,car,props.elapsedSeconds,props.status==='running',worldPoint,now)
      Object.assign(actor.userData.selection,{x:car.sensor_xy_m[0],y:car.sensor_xy_m[1]})
      if(actor.userData.scan)actor.userData.scan.visible=false
    }
    if(!fleet.length&&props.robot){
      robotGroup.userData.patrol=false
      robotGroup.visible=!indoorView.value
      requestRobot(robotGroup)
      const next=worldPoint(props.robot.x, props.robot.y)
      const taskRoute = currentRobotTask.value?.route_points ?? props.robot.task_queue?.filter(task => task.status === 'completed').slice(-1)[0]?.route_points ?? []
      actorMotion.accept(robotGroup,next,taskRoute.map(p=>worldPoint(p.x,p.y,p.height)),props.elapsedSeconds,props.status==='running')
      if(robotGroup.userData.scan)robotGroup.userData.scan.visible=!survey.value&&['sensing','inspecting','scanning','verifying'].includes(props.robot.state)
    }
    if (!props.robot && selected.value?.action === 'robot')selected.value=null
  }
  // Dispatch previews use this layer even in a custom exercise with no patrol robot.
  rebuildRoute()

  const crowdIncident=new Set(props.simulation?.world?.map_incidents?.flatMap(event=>
    event.kind==='stampede'&&!event.resolved?event.affected_ids:[])??[])
  for (const resident of props.simulation?.residents ?? []) {
    const mesh = residentMeshes.get(resident.id)
    if (mesh) {
      mesh.userData.crowdHold=crowdIncident.has(resident.id)&&resident.status!=='evacuated'
      mesh.userData.senior=customView.value&&resident.traits?.includes('elder')
      mesh.userData.vulnerable=resident.vulnerable
      const nextPosition=worldPoint(resident.x, resident.y, resident.height ?? 0)
      const trace = (resident.motion_trace ?? []).map(motionPoint)
      const reconciled = actorMotion.accept(mesh, nextPosition, (resident.walk_path ?? resident.route_points ?? []).map(p => worldPoint(p.x, p.y, p.height)), props.elapsedSeconds, props.status === 'running', performance.now(),
        trace, closedDoors, flameLimits)
      mesh.userData.targetPosition=nextPosition; mesh.visible = indoorView.value || !resident.indoor_stage || resident.indoor_stage === 'outdoor'
      const ringMaterial = (mesh.userData.ring as THREE.Mesh | undefined)?.material as THREE.MeshBasicMaterial | undefined
      const danger = (resident.smoke_exposure ?? 0) > 5
      const crowded = mesh.userData.crowdHold || (resident.congestion ?? 0) > 55
      mesh.userData.exposed=danger;mesh.userData.crowded=crowded
      mesh.userData.behaviorState = resident.status
      mesh.userData.assisted = resident.assisted
      if (ringMaterial) { ringMaterial.color.setHex(selectedResidents.value.includes(resident.id) ? 0xffffff : danger ? 0xff4d2e : crowded ? 0xffc45d : resident.notification_state==='unnotified'?0x91a6b9:resident.notification_state==='sent'?0xe4b05f:resident.vulnerable ? 0xf3be62 : 0x8ed0c2); ringMaterial.opacity = selectedResidents.value.includes(resident.id) ? 1 : .75 }
      mesh.scale.setScalar(1)
      if (indoorView.value && resident.height === undefined && resident.indoor_stage && resident.indoor_stage !== 'outdoor') {
        const home = props.simulation?.world?.objects.find(o => o.id === resident.building_id)
        if (home) {
          const index = Number(resident.id.split('-').pop()) - 1
          const onStairs = ['stairs','exit_queue'].includes(resident.indoor_stage)
          mesh.position.set(home.x - 50 + (onStairs ? home.width * .38 : ((index % 5) - 2) * home.width / 6), Math.max(.18, ((resident.current_floor ?? resident.floor ?? 1) - 1) * 3.2+.18), home.y - 50 + ((Math.floor(index / 5) % 2) - .5) * home.depth * .6)
          mesh.userData.targetPosition=mesh.position.clone(); mesh.visible = true
        }
      }
      mesh.visible = mesh.visible && !(viewMode.value === 'resident' && activeResident.value?.id === resident.id)
      mesh.visible = mesh.visible && !['loading', 'boarding', 'onboard', 'handing_over'].includes(resident.medical_transfer?.phase ?? '')
      if(indoorView.value)mesh.visible=mesh.visible&&indoorActorVisible(resident)
      updateResidentTrail(resident, mesh.position, reconciled, trace)
    }
  }
  for (const helper of displayedHelpers.value) {
    const mesh = helperMeshes.get(helperIdentity(helper))
    if (mesh) updateHelperLink(helper, mesh)
  }
  updateStairHeat()
  rebuildBlockages()
  rebuildRoadNetwork()
  rebuildResidentRoutes()
  renderDirty = true
}

function rebuildBlockages(): void {
  if (!blockageLayer) return
  blockageLayer.visible=!mapEffects&&!indoorView.value
  if(mapEffects)return
  const signature = JSON.stringify((props.simulation?.environment.blockages ?? []).map(b=>[b.x,b.y,b.target,b.road_edge_id,props.simulation?.road_network?.edges.find(e=>e.id===b.road_edge_id)?.width_meters]))
  if(signature===blockageSignature)return
  blockageSignature=signature
  for (const child of [...blockageLayer.children]) {
    blockageLayer.remove(child)
    child.traverse((object) => {
      const mesh = object as THREE.Mesh; mesh.geometry?.dispose()
      const materials = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []
      materials.forEach((item) => item.dispose())
    })
  }
  for (const blockage of props.simulation?.environment.blockages ?? []) {
    const edge=props.simulation?.road_network?.edges.find(e=>e.id===blockage.road_edge_id || !blockage.road_edge_id && e.name===blockage.target)
    const group = createRoadBarrier(edge?.width_meters ?? 4)
    if(edge)group.rotation.y=Math.atan2(edge.end.x-edge.start.x,edge.end.y-edge.start.y)
    group.position.copy(worldPoint(blockage.x, blockage.y)); blockageLayer.add(group)
  }
}

function disposeLayer(layer: THREE.Group): void {
  for (const child of [...layer.children]) {
    layer.remove(child)
    child.traverse((object) => {
      const mesh = object as THREE.Mesh
      mesh.geometry?.dispose()
      const materials = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []
      materials.forEach((item) => item.dispose())
    })
  }
}

function rebuildRoadNetwork(): void {
  if (!roadNetworkLayer) return
  const edges = props.simulation?.road_network?.edges ?? []
  const rebuilt = roadVisuals.update(edges, edge => roadDetail(edge as RoadEdgeState))
  roadHeatMesh = roadVisuals.heat
  if(customView.value)for(const edge of edges)if(edge.status==='blocked'){
    const mesh=roadVisuals.meshes.get(edge.id)
    if(mesh){mesh.material.opacity=.07;mesh.material.emissiveIntensity=.08}
  }
  if (rebuilt) {
    interactiveMeshes.splice(0, interactiveMeshes.length, ...interactiveMeshes.filter(object => !roadInteractiveMeshes.has(object)))
    roadInteractiveMeshes.clear()
    for (const mesh of roadVisuals.meshes.values()) { interactiveMeshes.push(mesh); roadInteractiveMeshes.add(mesh) }
  }
  const focused = selected.value?.roadEdgeId && roadVisuals.meshes.get(selected.value.roadEdgeId)
  if (focused) Object.assign(selected.value!, focused.userData.selection)
}

function rebuildResidentRoutes(): void {
  if (!residentRouteLayer) return
  const ids = [...new Set([...(props.routePreview ?? []).map(p => p.id), ...selectedResidents.value, ...(selected.value?.residentId ? [selected.value.residentId] : [])])]
  const routes = ids.map(id => props.routePreview?.find(p => p.id === id) ?? props.simulation?.residents.find(p => p.id === id))
  const signature = JSON.stringify([Boolean(props.routePreview?.length), routes.map(p => [p?.id, p?.exit, p && 'route_kind' in p ? p.route_kind : null, p?.walk_path ?? p?.route_points])])
  if (signature === residentRouteSignature) return
  residentRouteSignature = signature
  disposeLayer(residentRouteLayer)
  for (const resident of routes) {
    const path = resident?.walk_path ?? resident?.route_points
    if (!resident || !path || path.length < 2) continue
    const points = path.map((point) => {const p=worldPoint(point.x, point.y, point.height??0);p.y+=.12;return p})
    const robotPreview = 'route_kind' in resident && resident.route_kind === 'robot'
    residentRouteLayer.add(createRouteGuide(points,props.routePreview?.length ? robotPreview ? 0xd1b0ff : resident.exit === 'north' ? 0x85ddff : 0xffd789 : 0x8fe8da,robotPreview))
  }
}

function rebuildRoute(): void {
  if (!scene) return
  const signature = JSON.stringify([Boolean(props.robotRoutePreview?.length), latestRoutePoints.value])
  if (signature === robotRouteSignature) return
  robotRouteSignature = signature
  if (routeLine) { scene.remove(routeLine); routeLine.geometry.dispose(); (routeLine.material as THREE.Material).dispose() }
  const eventPoints = latestRoutePoints.value.map((point) => {const p=worldPoint(point.x, point.y, point.height??0);p.y+=.18;return p})
  if (eventPoints.length < 2) { routeLine = null; return }
  const geometry = new THREE.BufferGeometry().setFromPoints(eventPoints); const routeMaterial = new THREE.LineDashedMaterial({ color: props.robotRoutePreview?.length ? 0xffd789 : 0x56e2d2, dashSize: 1.4, gapSize: .85, transparent: true, opacity: .9 })
  routeLine = new THREE.Line(geometry, routeMaterial); routeLine.computeLineDistances(); scene.add(routeLine)
}

function setView(mode: typeof viewMode.value): void {
  // Pin the person being followed. Otherwise the moving-person fallback changes
  // targets (or disappears) at arrival, hiding the result of the user's decision.
  if(indoorView.value&&(mode==='robot'||mode==='rescue'||mode==='resident'&&activeResident.value?.indoor_stage==='outdoor'))toggleIndoor(true)
  if (mode === 'resident') selectedResident.value = activeResident.value?.id ?? props.simulation?.residents[0]?.id ?? ''
  if(mode==='resident' && activeResident.value?.indoor_stage && activeResident.value.indoor_stage!=='outdoor' && !indoorView.value)showIndoor()
  viewMode.value = mode; controls.enabled = mode === 'director'
  normalLens()
  if (mode === 'director') {
    if (indoorView.value && visibleIndoorFloor.value) { focusIndoorFloor(visibleIndoorFloor.value, visibleIndoorBuilding.value); return }
    const origin = props.simulation?.world?.fire_source?.ignition_position ?? props.simulation?.world?.fire_origin
    if(!frameCommunityOverview()){
      targetLookAt.copy(origin ? worldPoint(origin.x, origin.y, origin.height) : new THREE.Vector3())
      targetCameraPosition.copy(targetLookAt).add(new THREE.Vector3(42, 48, 48))
    }
  }
  if (mode === 'rescue') { targetCameraPosition.set(-58, 32, 54); targetLookAt.set(4, 0, 0) }
  updateEntities(); renderDirty = true
}

function cycleResident(direction: number): void {
  const residents = props.simulation?.residents ?? []
  if (!residents.length) return
  const current = Math.max(0, residents.findIndex((resident) => resident.id === activeResident.value?.id))
  const next = residents[(current + direction + residents.length) % residents.length]!
  selectedResident.value = next.id; selected.value = { title: next.label, type: next.vulnerable ? '重点关照人员' : '参演居民智能体', detail: next.behavior ?? '等待指令', residentId: next.id, x: next.x, y: next.y }
  updateEntities(); renderDirty = true
}

function onPointerDown(event: PointerEvent): void {
  pointerStart.set(event.clientX, event.clientY)
  if(props.interactive && toolMode.value==='residents' && event.button===0) { renderer.domElement.setPointerCapture(event.pointerId); const r=renderer.domElement.getBoundingClientRect(); marquee.value={left:event.clientX-r.left,top:event.clientY-r.top,width:0,height:0} }
}
function onPointerMove(event: PointerEvent): void {
  if(!marquee.value)return
  const r=renderer.domElement.getBoundingClientRect()
  marquee.value={left:Math.min(pointerStart.x,event.clientX)-r.left,top:Math.min(pointerStart.y,event.clientY)-r.top,width:Math.abs(pointerStart.x-event.clientX),height:Math.abs(pointerStart.y-event.clientY)}
}
function cancelMarquee(): void { marquee.value=null }

function isVisibleTarget(object:THREE.Object3D):boolean {
  if(object===fireCore&&(props.simulation?.environment.indoor||!showFireSource.value))return false
  let ancestor:THREE.Object3D|null=object
  while(ancestor){if(!ancestor.visible)return false;ancestor=ancestor.parent}
  return true
}
function onPointerUp(event: PointerEvent): void {
  if (!renderer || isDraggingEvent.value) return
  if(props.mapEditing){
    if(event.isPrimary&&event.button===0&&Math.hypot(pointerStart.x-event.clientX,pointerStart.y-event.clientY)<=5)
      emit('mapPress',event.clientX,event.clientY)
    return
  }
  const box=marquee.value;marquee.value=null
  if(renderer.domElement.hasPointerCapture(event.pointerId))renderer.domElement.releasePointerCapture(event.pointerId)
  if(box && box.width>6 && box.height>6){
    const rect=renderer.domElement.getBoundingClientRect()
    const ids=[...residentMeshes].filter(([id,mesh])=>{if(!mesh.visible||props.simulation?.residents.find(p=>p.id===id)?.status==='evacuated')return false; const p=mesh.position.clone().project(camera), x=(p.x+1)*rect.width/2,y=(1-p.y)*rect.height/2;return p.z>=-1&&p.z<=1&&x>=box.left&&x<=box.left+box.width&&y>=box.top&&y<=box.top+box.height}).map(([id])=>id)
    selectedResidents.value=ids;emit('selection',ids);updateEntities();flashNotice('已框选 '+ids.length+' 人，点击出口或预览路线');return
  }
  if (pointerStart.distanceTo(new THREE.Vector2(event.clientX, event.clientY)) > 5) return
  const bounds = renderer.domElement.getBoundingClientRect(); pointer.x = ((event.clientX - bounds.left) / bounds.width) * 2 - 1; pointer.y = -((event.clientY - bounds.top) / bounds.height) * 2 + 1
  raycaster.setFromCamera(pointer, camera)
  if(props.facilityIds?.length){
    const match=raycaster.intersectObjects(interactiveMeshes,true).find(item=>
      isVisibleTarget(item.object)&&item.object.userData.selection?.objectId)
    const id=match?.object.userData.selection?.objectId
    if(id&&props.facilityIds.includes(id))emit('fireSourcePick',id)
    else flashNotice('请选择与当前隐患类型相符的设施。')
    return
  }
  if(props.groundSelection){
    const point=raycaster.intersectObject(groundPlane)[0]?.point
    if(point){emit('groundPick',[Number((point.x+50).toFixed(2)),Number((point.z+50).toFixed(2))])}
    return
  }
  const hits = raycaster.intersectObjects(interactiveMeshes, true)
  // Hidden LODs, floors and indoor residents must not intercept a spatial action.
  const visibleHits = hits.filter(candidate => isVisibleTarget(candidate.object))
  const hit = visibleHits[0]
  if(props.roomSelection){const room=visibleHits.find(candidate=>candidate.object.userData.selection?.fireRoom)?.object.userData.selection?.fireRoom;if(room)emit('fireRoomPick',room);else flashNotice('请选择当前楼层的厨房台面，或使用右侧房间列表。');return}
  if (props.fireSourceSelection?.enabled) {
    const id = hit?.object.userData.selection?.objectId as string | undefined
    if (id && props.fireSourceSelection.eligibleIds.includes(id)) emit('fireSourcePick', id)
    else flashNotice('请选择高亮的充电棚；楼栋与空地不能设为本案例火源。')
    return
  }
  if (hit?.object.userData.selection?.action === 'indoor-door') { emit('inspectIndoor', hit.object.userData.selection.doorId); return }
  if (hit?.object.userData.selection?.action === 'indoor-device') { emit('inspectDevice', hit.object.userData.selection.deviceId); return }
  if (hit?.object.userData.selection?.zoneId && toolMode.value==='inspect') {
    emit('indoorZone',hit.object.userData.selection.zoneId);return
  }
  if (props.interactive === false) return
   const roadHit = hit?.object.userData.selection?.roadEdgeId ? hit : undefined
  const groundHit = groundPlane.visible?raycaster.intersectObject(groundPlane)[0]:undefined
  const selection = (hit?.object.userData.crowd?.selection(hit.instanceId) ?? hit?.object.userData.selection) as typeof selected.value
  const roadSelection = roadHit?.object.userData.selection as typeof selected.value
  const point = groundHit?.point
  const x = point ? Math.max(0, Math.min(100, Number((point.x + 50).toFixed(1)))) : undefined
  const y = point ? Math.max(0, Math.min(100, Number((point.z + 50).toFixed(1)))) : undefined
  if (props.interactive && toolMode.value === 'block') {
    if (!roadSelection?.roadEdgeId) { flashNotice('未选择道路：请点击有颜色高亮的真实道路路段'); return }
    selected.value = roadSelection
    emit('previewAction', { kind: 'road', edgeId: roadSelection.roadEdgeId })
    flashNotice(`正在预演封锁 ${roadSelection.title} 后的拥堵与改道`)
    return
  }
  if (props.interactive && toolMode.value === 'robot' && x !== undefined && y !== undefined) {
    const target = selection?.title ?? `空间目标 ${x},${y}`
    selected.value = selection ?? { title: target, type: '机器人空间目标', detail: `坐标 ${x}, ${y}`, x, y }
    emit('previewAction', { kind: 'robot', x, y, target }); flashNotice('正在计算 A* 风险路径，尚未加入任务队列'); return
  }
  if (props.interactive && toolMode.value === 'residents') {
    if(selection && /出口|集合点/.test(selection.type+' '+selection.title) && /北|南/.test(selection.title) && selectedResidents.value.length){ commandSelectedResidents(/北/.test(selection.title)?'north':'south','evacuate');return }
    if (!selection?.residentId) { flashNotice('拖动框选居民，或点击北／南出口预览所选人员路线'); return }
    selectedResident.value = selection.residentId
    selectedResidents.value = selectedResidents.value.includes(selection.residentId) ? selectedResidents.value.filter((id) => id !== selection.residentId) : [...selectedResidents.value, selection.residentId]
    emit('selection', selectedResidents.value); selected.value = selection; updateEntities(); return
  }
  selected.value = selection ?? null
  if (selected.value?.residentId) selectedResident.value = selected.value.residentId
  updateEntities()
}

let noticeTimer: number | undefined
let cueTimer: number | undefined
function flashNotice(message: string): void {
  clearTimeout(noticeTimer)
  interactionNotice.value = message
  noticeTimer = window.setTimeout(() => { interactionNotice.value = '' }, 2600)
}
function setTool(tool: typeof toolMode.value): void {
  emit('cancelAction')
  toolMode.value = tool
  if(indoorView.value&&(tool==='robot'||tool==='block')){toggleIndoor(true);setView('director')}
  if (tool !== 'residents') selectedResidents.value = []
  controls.enabled = tool === 'inspect' && viewMode.value === 'director'
  flashNotice({ inspect: '浏览模式：点击对象查看服务端实时状态', block: '封锁工具：请点击有颜色的真实道路路段', robot: '指派工具：点击目标，A* 将按风险和封锁状态规划', residents: '居民工具：连续多选后下达分流或护送指令' }[tool])
  updateEntities()
}
function commandSelectedResidents(exit: 'north' | 'south', action: 'evacuate' | 'priority_assist'): void {
  if (!selectedResidents.value.length) { flashNotice('请先在三维场景中选择至少一名居民'); return }
  emit('previewAction', { kind: 'residents', residentIds: selectedResidents.value, exit, action })
  flashNotice('正在预演所选居民的连续路线、预计用时与拥堵影响')
  updateEntities()
}

function injectDefaultRoadBlock(): void {
  const edges = props.simulation?.road_network?.edges.filter((edge) => edge.status !== 'blocked') ?? []
  const edge = edges.find((item) => /南|消防通道/.test(item.name)) ?? edges[0]
  if (!edge) { flashNotice('当前道路图中没有可封锁路段'); return }
  selected.value = { title: edge.name, type: '真实道路路段', detail: roadDetail(edge), action: 'channel_blocked', roadEdgeId: edge.id, x: (edge.start.x + edge.end.x) / 2, y: (edge.start.y + edge.end.y) / 2 }
  emit('previewAction', { kind: 'road', edgeId: edge.id })
  flashNotice(`正在预演封锁 ${edge.name} 后的拥堵与改道`)
}

function injectDefaultHydrantFailure(): void {
  const environment = props.simulation?.environment
  if (environment?.hydrants) {
    const id = selected.value?.hydrantId ?? environment.primary_hydrant_id
    const source = environment.hydrants.find(item=>item.id===id)
    if (!source || source.state !== 'available') {
      flashNotice('该水源已经失效或未配置；请点选另一处具体消火栓后操作。')
      return
    }
    emit('inject', 'hydrant_failure', {hydrant_id:source.id, target:source.name})
    return
  }
  emit('inject', 'hydrant_failure', {x:89,y:47,target:'东侧消火栓'})
}

function dragEvent(event: DragEvent, eventType: string): void { isDraggingEvent.value = true; event.dataTransfer?.setData('application/x-drill-event', eventType); if (event.dataTransfer) event.dataTransfer.effectAllowed = 'copy' }
function endDrag(): void { isDraggingEvent.value = false }
function dropEvent(event: DragEvent): void {
  isDraggingEvent.value = false
  const type = event.dataTransfer?.getData('application/x-drill-event')
  if (!['channel_blocked', 'hydrant_failure', 'resident_missing'].includes(type ?? '') || !renderer) return
  const bounds = renderer.domElement.getBoundingClientRect(); pointer.x = ((event.clientX - bounds.left) / bounds.width) * 2 - 1; pointer.y = -((event.clientY - bounds.top) / bounds.height) * 2 + 1; raycaster.setFromCamera(pointer, camera)
  const targetHits = raycaster.intersectObjects(interactiveMeshes, true).filter(hit=>isVisibleTarget(hit.object))
  const targetHit = targetHits[0]
  const roadHit = targetHit?.object.userData.selection?.roadEdgeId ? targetHit : undefined
  const groundHit = groundPlane.visible?raycaster.intersectObject(groundPlane)[0]:undefined
  const point = groundHit?.point
  const selection = targetHit?.object.userData.selection
  const x = selection?.x ?? (point ? Math.max(0,Math.min(100,point.x+50)):undefined)
  const y = selection?.y ?? (point ? Math.max(0,Math.min(100,point.z+50)):undefined)
  const roadSelection = roadHit?.object.userData.selection
  const target = type === 'channel_blocked' ? roadSelection?.title ?? '' : selection?.title ?? ''
  const valid = type === 'channel_blocked' ? Boolean(roadSelection?.roadEdgeId) : type === 'hydrant_failure' ? /消火栓/.test(target) : /居民|人员|3 号楼/.test(target)
  if (!valid) { flashNotice('投放位置不匹配，请拖到对应道路、消火栓或居民对象。'); return }
  if (type === 'channel_blocked' && roadSelection?.roadEdgeId) {
    selected.value = roadSelection
    emit('previewAction', { kind: 'road', edgeId: roadSelection.roadEdgeId })
  } else emit('inject', type as 'hydrant_failure' | 'resident_missing', { x, y, target, hydrant_id: type==='hydrant_failure'?selection?.hydrantId:undefined })
}
function runSelectedAction(): void {
  if (selected.value?.action === 'robot') emit('robotCommand', 'step')
  if (selected.value?.action === 'channel_blocked' && selected.value.roadEdgeId) emit('previewAction', { kind: 'road', edgeId: selected.value.roadEdgeId })
  else if (selected.value?.action && selected.value.action !== 'robot') emit('inject', selected.value.action as 'hydrant_failure', { x: selected.value.x, y: selected.value.y, target: selected.value.title, hydrant_id:selected.value.hydrantId })
}

function selectAccessibleObject(event: Event): void {
  const key = (event.target as HTMLSelectElement).value
  if (!key) { selected.value = null; return }
  setTool('inspect')
  if (!key.startsWith('resident-')) setView('director')
  if (key.startsWith('vehicle:')) {
    const vehicle = props.simulation?.vehicles?.find(v => v.id === key.slice(8))
    if (vehicle) { inspectResponse('vehicle:'+vehicle.id); selected.value = { title: vehicle.name, type: '可调度应急车辆', detail: vehicle.reason, vehicleId: vehicle.id, x: vehicle.x, y: vehicle.y } }
    return
  }
  if (key.startsWith('object:')) {
    const object = props.simulation?.world?.objects.find(o => o.id === key.slice(7))
    if (object) { selected.value = interactiveMeshes.find(mesh=>mesh.userData.selection?.title===object.name)?.userData.selection ?? { title: object.name, type: '社区对象', detail: '与场次冻结地图一致 · 可指派机器人到此接入点', x: object.entry.x, y: object.entry.y }; focusPoint(object.x, object.y) }
    return
  }
  if (key.startsWith('assembly:')) {
    const node=assemblyNodes.value.find(item=>item.id===key)
    if(node) { selected.value={title:node.name,type:'集合点',detail:'到达和清点人数随服务端状态更新；选派路线不等于已经到达。',x:node.x,y:node.y};focusPoint(node.x,node.y) }
    return
  }
  if (key === 'robot') { selected.value = { title: '巡检广播机器人 R-01', type: '具身智能体', detail: props.robot?.reason ?? '等待演练开始', action: 'robot' }; setView('robot'); return }
  if (key === 'building-3') { selected.value = { title: '3 号楼', type: '7 层老旧住宅', detail: '重点疏散楼栋 · 3 名重点人员 · 当前受烟气影响', x: 77, y: 30 }; return }
  if (key === 'east-hydrant') { selected.value = { title: '东侧消火栓', type: '消防水源', detail: '可在演练中注入压力异常', action: 'hydrant_failure', x: 89, y: 47 }; return }
  if (key === 'south-exit') { selected.value = { title: '南门出口', type: '安全出口', detail: '初始通行受限，可注入通道堵塞', action: 'channel_blocked', x: 50, y: 100 }; return }
  if (key.startsWith('road:')) {
    const edge = props.simulation?.road_network?.edges.find((item) => item.id === key.slice(5))
    if (edge) {focusPoint((edge.start.x+edge.end.x)/2,(edge.start.y+edge.end.y)/2);selected.value = { title: edge.name, type: '真实道路路段', detail: roadDetail(edge), action: edge.status === 'blocked' ? undefined : 'channel_blocked', roadEdgeId: edge.id, x: (edge.start.x + edge.end.x) / 2, y: (edge.start.y + edge.end.y) / 2 }}
    return
  }
  const resident = props.simulation?.residents.find((item) => item.id === key)
  if (resident) { selectedResident.value = resident.id; selected.value = { title: resident.label, type: resident.vulnerable ? '重点关照人员' : '参演居民智能体', detail: resident.behavior ?? '等待指令', residentId: resident.id, x: resident.x, y: resident.y }; setView('resident') }
}

function onVisibilityChange(): void { pageVisible = !document.hidden; renderDirty = true }
function onSceneKeydown(event: KeyboardEvent): void {
  if (event.target !== event.currentTarget || !camera || !controls) return
  if (event.key === 'Escape') { selected.value = null; emit('cancelAction'); return }
  if (event.key === 'Home') { event.preventDefault(); setView('director'); return }
  if (!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','+','=','-','_'].includes(event.key)) return
  communityOverview=false
  event.preventDefault()
  const offset = camera.position.clone().sub(controls.target)
  const orbit = new THREE.Spherical().setFromVector3(offset)
  if (event.key === 'ArrowLeft') orbit.theta -= .12
  if (event.key === 'ArrowRight') orbit.theta += .12
  if (event.key === 'ArrowUp') orbit.phi = Math.max(.12, orbit.phi - .08)
  if (event.key === 'ArrowDown') orbit.phi = Math.min(controls.maxPolarAngle, orbit.phi + .08)
  if (['+','='].includes(event.key)) orbit.radius = Math.max(controls.minDistance, orbit.radius * .9)
  if (['-','_'].includes(event.key)) orbit.radius = Math.min(controls.maxDistance, orbit.radius / .9)
  camera.position.copy(controls.target).add(offset.setFromSpherical(orbit))
  targetCameraPosition.copy(camera.position); targetLookAt.copy(controls.target)
  controls.update(); renderDirty = true
}
function updateMotionPreference(): void { reducedMotion = motionPreference.matches || document.documentElement.dataset.reduceMotion === 'true'; renderDirty = true }
const preferenceObserver = new MutationObserver(updateMotionPreference)
let contextRestoreTimer: ReturnType<typeof setTimeout> | undefined
const recoveringContext = ref(false)
function onContextLost(event: Event): void {
  frameFence = null
  event.preventDefault(); recoveringContext.value = true
  renderError.value = '正在恢复图形连接，演练数据仍由服务端保存。恢复后将显示最新位置。'
  clearTimeout(contextRestoreTimer)
  contextRestoreTimer = setTimeout(() => { if (!destroyed) renderer?.forceContextRestore() }, 350)
}
function onContextRestored(): void { recoveringContext.value = false; renderError.value = ''; refreshEnvironment(); resize(); updateEntities(); renderDirty = true }

// Live messages replace the affected state branches; avoid traversing every route
// and frozen model twice for each population tick.
watch(() => [props.patrolEvidence, props.placementPoints, props.robot, props.simulation, props.highContrast, props.status, props.elapsedSeconds], () => { void nextTick(updateEntities) })
watch(() => props.fireSourceSelection, () => updateEntities(), { deep: true })
watch(()=>props.buildingSignals,()=>{updateEntities();renderDirty=true})
watch(()=>props.simulation?.environment.indoor?.source_zone_id,()=>{if(roomInspection.value&&scene)focusKitchen()})
watch(()=>props.indoorFloor,value=>{if(value!==undefined&&scene)focusIndoorFloor(value)})
let syncingResidentView = false
watch(()=>[viewMode.value,activeResident.value?.id,activeResident.value?.current_floor,activeResident.value?.building_id,activeResident.value?.indoor_stage],()=>{
  const person=activeResident.value
  if(!scene||viewMode.value!=='resident'||!person)return
  if(person.indoor_stage==='outdoor'){
    if(indoorView.value){toggleIndoor(true);viewMode.value='resident';controls.enabled=false}
    return
  }
  const floor=Math.max(1,Math.ceil((person.current_floor??person.floor??1)-.00001))
  if(!indoorView.value||floor!==visibleIndoorFloor.value||person.building_id!==visibleIndoorBuilding.value){
    if (syncingResidentView) return
    syncingResidentView = true
    focusIndoorFloor(floor,person.building_id)
    viewMode.value='resident';controls.enabled=false
    queueMicrotask(() => { syncingResidentView = false })
  }
})
watch(()=>props.mapEditing,editing=>{
  if(editing)void nextTick(()=>{mapHome();if(renderError.value)emit('mapFallback')})
})
watch(()=>props.mapFlat,()=>{renderDirty=true;projectionDirty=true})
watch(quality,applyQuality)
watch(() => props.elapsedSeconds,value=>{visualSeconds=value;renderDirty=true},{immediate:true})
let lastCueSequence=0
watch(() => props.events?.[0]?.sequence, () => {
  const event=props.events?.find(e=>['hazard.detected','fire.ignited','hazard.resolved'].includes(e.event_type)&&e.sequence>lastCueSequence)
    ??props.events?.[0]
  lastCueSequence=props.events?.[0]?.sequence??0
  if (!event || !scene || event.event_type==='patrol.sampled')return
  directorCue.value = event.message
  const xy=event.payload?.target_xy_m??event.payload?.origin
  const target=xy?.length?worldPoint(xy[0]!,xy[1]!,xy[2]):event.payload?.x!==undefined&&event.payload?.y!==undefined?worldPoint(event.payload.x,event.payload.y):null
  if (target && !userOrbiting && viewMode.value==='director' && !props.compact && !indoorView.value && props.cameraEnabled !== false) { normalLens(); targetLookAt.copy(target); targetCameraPosition.copy(target).add(new THREE.Vector3(18, 24, 22)); renderDirty = true }
  clearTimeout(cueTimer)
  cueTimer = window.setTimeout(() => { directorCue.value = '' }, 4200)
})
onMounted(() => {
  motionPreference.addEventListener('change', updateMotionPreference)
  preferenceObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-reduce-motion'] })
  try { buildScene(); applyQuality() }
  catch { if(props.mapEditing)emit('mapFallback');renderError.value = '当前浏览器无法初始化三维渲染，请检查硬件加速设置后重新进入演练中心。' }
})
onBeforeUnmount(() => {
  mapProjection.clear()
  signElements.clear()
  mapEffects?.dispose()
  blackedOut.clear()
  clearTimeout(noticeTimer)
  clearTimeout(cueTimer)
  document.removeEventListener('pointerdown', prioritizeInput, true)
  document.removeEventListener('input', prioritizeInput, true)
  if (frameFence) (renderer.getContext() as WebGL2RenderingContext).deleteSync(frameFence)
  if (renderer && scene) releaseLighting(renderer, scene)
  patrolCoverage.dispose()
  patrolActors.clear();extraFires.length=0;placementPins.length=0
  clearPassageFocus()
  indoorFireVisuals?.dispose();indoorTargets.clear()
  studioEnvironment?.dispose(); studioEnvironment=undefined;communityContext.clear();stairSurfaces.length=0
  vehicleVisuals?.dispose(); vehicleVisuals = null
  rescueVisuals?.dispose(); rescueVisuals = null
  destroyed = true
  clearTimeout(contextRestoreTimer)
  motionPreference.removeEventListener('change', updateMotionPreference); preferenceObserver.disconnect()
  communitySite?.dispose();communitySite=null;hydrantModels.length=0
  pendingDetails.clear()
  cancelAnimationFrame(animationFrame); resizeObserver?.disconnect(); document.removeEventListener('visibilitychange', onVisibilityChange)
  if (renderer) { renderer.domElement.removeEventListener('pointerdown', onPointerDown); renderer.domElement.removeEventListener('pointerup', onPointerUp); renderer.domElement.removeEventListener('pointermove', onPointerMove); renderer.domElement.removeEventListener('pointercancel', cancelMarquee); renderer.domElement.removeEventListener('webglcontextlost', onContextLost); renderer.domElement.removeEventListener('webglcontextrestored', onContextRestored) }
  controls?.dispose()
  window.clearTimeout(exteriorTimer)
  exteriorJobs.length=0
  library.dispose()
  actorAssets.dispose()
  actorMotion.clear()
  roadVisuals.dispose()
  buildingReleaseVisuals.dispose()
  assemblyModels.clear()
  exitModels.length=0;gateChoices.value=[];incompatibleGates.value.clear();pendingGates.value.clear()
  scene?.traverse((object) => {
    const mesh = object as THREE.Mesh
    mesh.geometry?.dispose()
    const materials = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []
    for (const item of materials) {
      const textured = item as THREE.MeshStandardMaterial
      textured.map?.dispose(); textured.bumpMap?.dispose(); textured.normalMap?.dispose(); textured.roughnessMap?.dispose()
      item.dispose()
    }
  })
  courtyardShading?.dispose()
  sceneMaterials.dispose()
  renderer?.renderLists.dispose(); renderer?.dispose(); renderer?.forceContextLoss(); renderer?.domElement.remove()
})
watch(() => [props.routePreview, props.robotRoutePreview], () => updateEntities(), { deep: true })
</script>

<style scoped>
.scene-signs{position:absolute;inset:0;z-index:1;overflow:hidden;pointer-events:none;user-select:none}
.scene-signs :deep(span){position:absolute;top:0;left:0;box-sizing:border-box;height:26px;line-height:24px;overflow:hidden;text-align:center;white-space:nowrap;border:1px solid #9acabd;border-radius:6px;background:#0a2d26f2;box-shadow:0 1px 4px #001d1959;color:#f6fcf8;font-size:14px;font-weight:600;letter-spacing:0}
.twin-stage--compact .scene-signs :deep(span){height:22px;line-height:20px;font-size:13px}
.compact-scene-views{position:absolute;top:10px;right:12px;z-index:6;box-shadow:0 2px 8px #041b164d}

.robot-execution { margin-block: 16px; padding-block: 14px; border-block: 1px solid var(--border-default); font-size: 14px; line-height: 1.6; }
.robot-execution__state { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 6px 12px; }
.patrol-follow{position:absolute;left:18px;top:88px;z-index:6;display:grid;gap:5px;padding:12px 16px;border-radius:10px;background:rgba(11,35,36,.91);color:#e6fffa;font-size:14px;line-height:1.45;font-variant-numeric:tabular-nums}
.patrol-follow button{color:#93edcd;border:1px solid #558d82;padding:6px;background:transparent;border-radius:6px;cursor:pointer}
.robot-execution__state strong { font-size: 16px; }
.robot-execution p { margin-block: 10px; overflow-wrap: anywhere; }
.robot-execution progress { display: block; width: 100%; height: 6px; margin-block: 12px; border: 0; appearance: none; accent-color: var(--action-primary); }
.robot-execution progress::-webkit-progress-bar { background: var(--border-default); border-radius: 4px; }
.robot-execution progress::-webkit-progress-value { background: var(--text-primary); border-radius: 4px; }
.robot-execution progress::-moz-progress-bar { background: var(--text-primary); border-radius: 4px; }
@media (max-width: 760px) {
  .twin-stage--object-open .spatial-tool-rack,
  .twin-stage--resident-view .spatial-tool-rack { display: none; }
  .twin-stage--resident-view .resident-pov-hud {
    max-height: calc(100dvh - 230px);
    overflow-y: auto;
    overscroll-behavior: contain;
    box-sizing: border-box;
  }
}
.resident-pov-hud > .resident-escort-feedback {
  margin: 12px 0 0;
  padding-top: 12px;
  border-top: 1px solid rgba(112,153,144,.35);
  color: #c5e4d9;
  font-size: 16px;
  line-height: 1.6;
  white-space: normal;
  overflow-wrap: anywhere;
}
</style>

<template>
  <section class="twin-stage" :class="{ 'twin-stage--map-editing':mapEditing, 'twin-stage--compact': compact, 'twin-stage--indoor': indoorView, 'twin-stage--object-open': inspectorOpen, 'twin-stage--resident-view': viewMode === 'resident' }" :data-status="status" :data-models="modelResourceStatus" :data-clearance-fallback="incompatibleGates.size">
    <div class="twin-stage__viewport" ref="host" role="application" aria-label="安巷社区三维消防演练沙盘。方向键旋转，加减键缩放，Home 返回鸟瞰；按 Tab 使用对象导航与操作工具。" tabindex="0" @keydown="onSceneKeydown" @dragover.prevent @drop="dropEvent">
      <div ref="signLayer" aria-hidden="true" class="scene-signs"></div>
      <span v-if="firstFrame && !renderError" class="scene-starting" role="status">正在绘制三维沙盘…</span>
      <span v-else-if="loadingExterior && !indoorView && !renderError" class="scene-textures" role="status">正在加载楼栋和绿化贴图…</span>
      <div v-if="viewMode==='robot'&&survey&&currentPatrolCar" class="patrol-follow" aria-label="跟车巡检">
        <strong>{{followedCar}} · {{currentPatrolCar.speed_mps?.toFixed(1)??'—'}} m/s</strong>
        <span>覆盖 {{survey.covered_m2}} m² · {{survey.eligible_m2?(100*survey.covered_m2/survey.eligible_m2).toFixed(1)+'%':'—'}}</span>
        <span v-if="survey.sensor_active">连续命中 {{currentPatrolCar.last_sample?.consecutive_hits??0}} / {{survey.required_hits}} · {{Math.max(0,survey.deadline_s-elapsedSeconds)}} s</span>
        <button type="button" @click="patrolView('director')">退出跟车</button>
      </div>
      <ResponseViewSelect v-if="compact && !indoorView && simulation?.vehicles?.length" class="compact-scene-views" :vehicles="simulation.vehicles" :patrol-ids="survey?.vehicles?.map(v=>v.robot_id)" :gates="gateChoices" @pick="inspectResponse"/>
      <div v-if="marquee" class="spatial-marquee" :style="{left:marquee.left+'px',top:marquee.top+'px',width:marquee.width+'px',height:marquee.height+'px'}"></div>
      <div v-if="worldLabel" class="twin-world-label"><span>平行世界</span><strong>{{ worldLabel }}</strong></div>
      <div v-if="!compact" class="twin-stage__topline">
        <div class="twin-sensor"><span>火场温度</span><strong>{{ simulation?.sensors.temperature ?? 0 }}<small>℃</small></strong></div>
        <div class="twin-sensor"><span>烟气浓度</span><strong>{{ simulation?.sensors.smoke_ppm ?? 0 }}<small>ppm</small></strong></div>
        <div class="twin-sensor"><span>现场能见度</span><strong>{{ simulation?.environment.visibility ?? 100 }}<small>%</small></strong></div>
        <div class="twin-sensor twin-sensor--clock"><span>演练时刻</span><strong>{{ clockLabel }}</strong></div>
      </div>

      <div v-if="!compact" ref="sceneUtilities" class="scene-utilities" role="group" aria-label="现场显示与车辆工具" :data-expanded="sceneToolsExpanded">
        <button class="scene-utilities-toggle" type="button" aria-label="现场工具" :aria-expanded="sceneToolsExpanded" :aria-controls="sceneToolsId" @click="sceneToolsExpanded=!sceneToolsExpanded"><AppIcon name="eye" :size="18" />{{sceneToolsExpanded?'收起工具':'现场工具'}}<AppIcon name="chevron" :size="16" /></button>
        <div :id="sceneToolsId" class="scene-utilities-content">
        <ResponseViewSelect v-if="simulation?.vehicles?.length||gateChoices.length" :vehicles="simulation?.vehicles" :patrol-ids="survey?.vehicles?.map(v=>v.robot_id)" :gates="gateChoices" @pick="inspectResponse"/>
        <a class="scene-tour" href="/tour" target="_blank" rel="noopener" title="在新标签页打开小区三维漫游" aria-label="小区三维漫游"><AppIcon name="compass" :size="18" />三维漫游</a>
        <label v-if="displayToolsOpen" class="scene-quality">画面品质<select v-model="quality" aria-label="三维画质"><option value="high">精细</option><option value="medium">均衡</option><option value="low">流畅</option></select><small role="status" :title="actorAssetLabel">{{ modelResourceStatus === 'loading' ? '模型加载中' : modelResourceStatus === 'fallback' ? '轻量模型' : status === 'running' && fps ? fps + ' fps' : '静止省电' }}</small></label>
        <button type="button" :disabled="!indoorBuildings.length" :title="indoorBuildings.length ? '显示楼内通道、楼梯与居民位置' : '当前场次没有可观察的室内通道，请检查场景配置或新建连续空间演练'" :aria-pressed="indoorView" :aria-label="indoorView?'恢复建筑外观':'查看楼内透视'" @click="showIndoor"><AppIcon name="building" :size="18" />{{ indoorView ? '建筑外观' : '楼内透视' }}</button>
        <button v-if="simulation?.environment.indoor" type="button" aria-label="楼内烟气与门控" @click="emit('inspectIndoor')"><AppIcon name="fire" :size="18"/>烟气与门控</button>
        <button v-if="simulation?.environment.indoor && indoorView" type="button" :aria-pressed="roomInspection" @click="roomInspection ? focusIndoorFloor(visibleIndoorFloor??1,visibleIndoorBuilding) : focusKitchen()"><AppIcon name="eye" :size="18"/>{{roomInspection ? '楼层全景' : '厨房近景'}}</button>
        <div v-if="indoorView && indoorBuildings.length" class="scene-floor-controls">
          <select aria-label="观察楼栋" :value="visibleIndoorBuilding" @change="focusIndoorFloor(visibleIndoorFloor??1,($event.target as HTMLSelectElement).value)"><option v-for="building in indoorBuildings" :key="building.id" :value="building.id">{{building.name}}</option></select>
          <select aria-label="透视楼层" :value="visibleIndoorFloor" @change="focusIndoorFloor(Number(($event.target as HTMLSelectElement).value),visibleIndoorBuilding)"><option v-for="floor in indoorFloors" :key="floor" :value="floor">{{floor}} 层</option></select>
        </div>
        <button type="button" :disabled="!simulation?.vehicles?.length" @click="emit('dispatchVehicle', simulation?.vehicles?.[0]?.id ?? '')"><AppIcon name="truck" :size="18" />车辆调度</button>
        <button type="button" :aria-expanded="displayToolsOpen" @click="displayToolsOpen=!displayToolsOpen"><AppIcon name="settings" :size="18"/>画面设置</button>
        </div>
      </div>
      <nav v-if="!compact" class="twin-views" aria-label="沙盘视角">
        <button type="button" title="总控鸟瞰" aria-label="总控鸟瞰" :data-active="viewMode === 'director'" :aria-pressed="viewMode === 'director'" @click="setView('director')"><AppIcon name="eye" />总控鸟瞰</button>
        <button type="button" title="机器人跟随" aria-label="机器人跟随" :data-active="viewMode === 'robot'" :aria-pressed="viewMode === 'robot'" @click="setView('robot')"><AppIcon name="robot" />机器人跟随</button>
        <button type="button" title="居民第一视角" aria-label="居民第一视角" :data-active="viewMode === 'resident'" :aria-pressed="viewMode === 'resident'" @click="setView('resident')"><AppIcon name="person" />居民第一视角</button>
        <button type="button" title="救援视角" aria-label="救援视角" :data-active="viewMode === 'rescue'" :aria-pressed="viewMode === 'rescue'" @click="setView('rescue')"><AppIcon name="rescue" />救援视角</button>
        <button v-if="modelResourceStatus === 'fallback' || retryingModels" type="button" class="twin-model-retry" :disabled="retryingModels" aria-label="重试人物机器人与车辆精细模型" @click="retryActorModels"><AppIcon name="refresh" /><span>{{ retryingModels ? '正在重试模型' : '重试精细模型' }}</span></button>
      </nav>

      <label v-if="!compact && viewMode !== 'resident' && !inspectorOpen" class="twin-object-nav">对象导航<select aria-label="选择沙盘对象" @change="selectAccessibleObject"><option value="">选择建筑、设施或人员</option><option v-for="item in accessibleObjects" :key="item.key" :value="item.key">{{ item.label }}</option></select></label>

      <aside v-if="viewMode === 'resident' && activeResident && !compact" class="resident-pov-hud" aria-live="polite">
        <header><div><span>第一视角跟随</span><strong>{{ activeResident.label }}</strong></div><div class="resident-pov-switch"><button type="button" aria-label="上一位居民" @click="cycleResident(-1)"><AppIcon name="chevron" /></button><button type="button" aria-label="下一位居民" @click="cycleResident(1)"><AppIcon name="chevron" /></button><button type="button" aria-label="返回总控鸟瞰" title="返回总控鸟瞰" @click="setView('director')"><AppIcon name="close" /></button></div></header>
        <p>{{ activeResident.last_location ?? '正在定位连续空间位置' }}</p>
        <div class="resident-pov-grid"><span>当前行为<strong>{{ activeResident.behavior ?? '等待指令' }}</strong></span><span>目标出口<strong>{{ activeResident.exit === 'north' ? '北侧集合点' : activeResident.exit === 'south' ? '南侧集合点' : '未分配' }}</strong></span><span>排队累计<strong>{{ Math.round(activeResident.queue_seconds ?? 0) }} 秒</strong></span><span>护送状态<strong>{{ escortStatusLabel }}</strong></span></div>
        <p v-if="activeHelper?.behavior" role="status" class="resident-escort-feedback">{{ activeHelper.responsible }} · {{ activeHelper.behavior }}</p>
        <div class="resident-pov-exposure"><span>累计烟气暴露<strong>{{ (activeResident.smoke_exposure ?? 0).toFixed(1) }} 规则量</strong></span><i aria-hidden="true"><b :style="{ width: povExposureLevel + '%' }"></b></i></div>
        <button v-if="interactive" class="resident-pov-command" type="button" @click="selectCurrentResident"><AppIcon name="route" :size="17" />指挥此居民</button>
      </aside>

      <div v-if="!compact" class="scene-spatial-controls">
      <nav class="spatial-tool-rack" aria-label="空间直接操作工具">
        <header><span>空间操作</span><small>选工具，再点三维现场</small></header>
        <button type="button" aria-label="观察对象" :aria-pressed="toolMode === 'inspect'" :data-active="toolMode === 'inspect'" @click="setTool('inspect')"><AppIcon name="inspect" /><span>观察对象</span></button>
        <button type="button" aria-label="封锁道路" :aria-pressed="toolMode === 'block'" :data-active="toolMode === 'block'" :disabled="!interactive" @click="setTool('block')"><AppIcon name="block" /><span>封锁道路</span></button>
        <button type="button" aria-label="指派机器人" :aria-pressed="toolMode === 'robot'" :data-active="toolMode === 'robot'" :disabled="!interactive" @click="setTool('robot')"><AppIcon name="robot" /><span>指派机器人</span></button>
        <button type="button" aria-label="选择居民" :aria-pressed="toolMode === 'residents'" :data-active="toolMode === 'residents'" :disabled="!interactive" @click="setTool('residents')"><AppIcon name="users" /><span>选择居民</span></button>
        <p class="spatial-guidance"><AppIcon name="target" /><span>{{ toolHelp }}</span></p>
        <div v-if="toolMode === 'residents'" class="resident-command-inline">
          <header><span>已选 {{ selectedResidents.length }} 人</span><small>点击人物可连续多选</small></header>
          <button type="button" :disabled="!selectedResidents.length" @click="commandSelectedResidents('north', 'evacuate')"><AppIcon name="route" /><span>向北门分流</span></button>
          <button type="button" :disabled="!selectedResidents.length" @click="commandSelectedResidents('south', 'evacuate')"><AppIcon name="route" /><span>向南门分流</span></button>
          <button type="button" :disabled="!selectedResidents.length" @click="commandSelectedResidents('north', 'priority_assist')"><AppIcon name="rescue" /><span>重点人员护送</span></button>
        </div>
        <details class="spatial-event-group">
          <summary><AppIcon name="pulse" /><span>导演事件</span><AppIcon name="chevron" /></summary>
          <small>可点击注入，也可拖到目标位置</small>
          <button type="button" draggable="true" :disabled="!interactive" @dragstart="dragEvent($event, 'channel_blocked')" @dragend="endDrag" @click="injectDefaultRoadBlock"><AppIcon name="block" /><span>通道堵塞</span></button>
          <button type="button" draggable="true" :disabled="!interactive" @dragstart="dragEvent($event, 'hydrant_failure')" @dragend="endDrag" @click="injectDefaultHydrantFailure"><AppIcon name="water" /><span>水源失效</span></button>
          <button type="button" draggable="true" :disabled="!interactive" @dragstart="dragEvent($event, 'resident_missing')" @dragend="endDrag" @click="emit('inject', 'resident_missing', { x: 77, y: 30, target: '3 号楼重点人员' })"><AppIcon name="person" /><span>人员失联</span></button>
        </details>
      </nav>
      <div class="scene-spatial-footer">
        <div class="twin-stage__legend">
          <span><i class="legend-dot legend-dot--resident"></i>普通居民</span><span><i class="legend-dot legend-dot--vulnerable"></i>重点人员</span><span><i class="legend-dot legend-dot--danger"></i>暴露轨迹</span><span><i class="legend-dot legend-dot--robot"></i>A* 路线</span>
          <span v-if="!indoorView" class="risk-scale"><small>烟气与人群密度风险</small><small>低</small><i></i><small>高</small></span>
          <span v-if="stairCongestion.count" class="stair-density">楼梯通行与排队 {{ stairCongestion.count }} 人 · 密度 {{ stairCongestion.density }}%</span><span>拖动旋转 · 滚轮缩放 · 点击空间直接操作</span>
        </div>
      </div>
      </div>

      <aside v-if="(operationBusy || operationPreview) && !compact" class="spatial-action-preview spatial-action-preview--immersive" data-ui-theme="immersive" aria-label="空间操作预演">
        <header><div><span>{{ operationPreview?.kind === 'road' ? '道路影响预演' : operationPreview?.kind === 'robot' ? '机器人路径预演' : operationPreview?.kind === 'vehicle' ? '车辆到场预演' : '居民疏散预演' }}<template v-if="operationPreview?.expected_sequence !== undefined"> · 现场版本 {{ operationPreview.expected_sequence }}</template></span><strong>{{ operationPreview?.title ?? (operationPreview?.kind === 'residents' ? `${operationPreview.residents?.length ?? 0} 名居民 → ${operationPreview.exit === 'north' ? '北侧' : '南侧'}集合点` : '正在计算空间影响') }}</strong></div><button type="button" aria-label="取消本次预演" @click="emit('cancelAction')"><AppIcon name="close" :size="17" /></button></header>
        <div v-if="operationBusy" class="spatial-action-loading"><i></i><span>正在用当前路网和实时人员状态计算…</span></div>
        <template v-else-if="operationPreview">
          <div class="spatial-action-metrics">
            <div v-if="operationPreview.planned_duration_seconds !== undefined"><span>预计用时</span><strong>{{ operationPreview.planned_duration_seconds ?? '不可达' }}<small v-if="operationPreview.planned_duration_seconds"> 秒</small></strong></div>
            <div v-if="operationPreview.route_distance !== undefined"><span>路线长度</span><strong>{{ operationPreview.route_distance }}<small> 单位</small></strong></div>
            <div v-if="operationPreview.risk_score !== undefined"><span>路径风险</span><strong>{{ operationPreview.risk_score }}</strong></div>
            <div v-if="operationPreview.queue_position !== undefined"><span>队列位置</span><strong>第 {{ operationPreview.queue_position }} 项</strong></div>
            <div v-if="operationPreview.width_meters !== undefined"><span>道路宽度</span><strong>{{ operationPreview.width_meters }}<small> 米</small></strong></div>
            <div v-if="operationPreview.affected_residents !== undefined"><span>需改道居民</span><strong>{{ operationPreview.affected_residents }}<small> 人</small></strong></div>
            <div v-if="operationPreview.affected_robot_tasks !== undefined"><span>受影响任务</span><strong>{{ operationPreview.affected_robot_tasks }}<small> 项</small></strong></div>
          </div>
          <div v-if="operationPreview.impact" class="spatial-impact"><span>确认后 30 秒影响</span><div><p>拥堵人数<strong>{{ operationPreview.impact.congested_before }} → {{ operationPreview.impact.congested_after }}</strong></p><p>烟气暴露<strong>{{ operationPreview.impact.smoke_exposed_before }} → {{ operationPreview.impact.smoke_exposed_after }}</strong></p></div></div>
          <div v-if="operationPreview.score_impact" class="spatial-score-impact"><span>预计过程评分</span><strong>{{ operationPreview.score_impact.before }} → {{ operationPreview.score_impact.after }} <b>({{ operationPreview.score_impact.delta > 0 ? '+' : '' }}{{ operationPreview.score_impact.delta }})</b></strong><small>{{ operationPreview.score_impact.note }}</small></div>
          <p class="spatial-action-note">{{ operationPreview.notice }}</p>
          <p v-if="operationPreview.kind==='vehicle'&&operationPreview.water_source" class="spatial-action-note">已选供水：{{operationPreview.water_source.name}}<template v-if="operationPreview.hose_length!==undefined"> · 水带 {{operationPreview.hose_length}} 米</template>。确认后使用此水源，失效时需重新部署。</p>
          <p class="spatial-evidence"><AppIcon name="award" :size="15" />{{ operationPreview.kind === 'vehicle' ? operationPreview.rescue_action ? '执行进度与完成结果写入事件证据；喷水效果进入火势、烟气与过程评分计算' : '到场后写入车辆到场证据；调度本身不额外加分' : '确认后将同步写入事件流、过程评分和复盘证据' }}</p>
          <div class="spatial-action-buttons"><button type="button" @click="emit('cancelAction')">重新选择</button><button type="button" :disabled="!operationPreview.can_apply || operationBusy" @click="emit('confirmAction')"><AppIcon name="check" :size="17" />{{ operationPreview.can_apply ? '确认执行' : '当前不可执行' }}</button></div>
        </template>
      </aside>

      <aside v-if="selected && inspectorOpen" class="twin-inspector">
        <button class="twin-inspector__close" type="button" aria-label="关闭对象详情" title="关闭" @click="selected = null"><AppIcon name="close" /></button>
        <span>{{ selected.type }}</span><strong>{{ selected.title }}</strong><p>{{ selected.action === 'robot' ? robot?.reason : selected.detail }}</p>
        <section v-if="selected.action === 'robot' && robot" class="robot-execution" aria-label="机器人实时执行状态">
          <div class="robot-execution__state"><strong>{{ robotStateLabel }}</strong><span>电量 {{ robot.battery }}%</span></div>
          <p v-if="currentRobotTask">{{ currentRobotTask.label }}</p>
          <progress :value="robotProgress" max="100" aria-label="当前路线完成进度" />
          <div class="robot-execution__state"><span>路线 {{ robotProgress }}%</span><span>{{ robotRemaining === null ? '等待任务反馈' : `预计 ${robotRemaining} 秒到达` }}</span></div>
          <p v-if="robot.state === 'arrived'">已到目标点。确认广播后才会产生广播完成证据。</p>
          <p v-else-if="robot.state === 'blocked'">先解除道路封锁，或重新规划路线。</p>
          <span>后续排队 {{ robot.task_queue?.filter(task => task.status === 'queued').length ?? 0 }} 项</span>
        </section>
        <p v-if="selected.residentId && activeResident?.household_label">{{activeResident.household_label}} · {{activeResident.profile_label}} · {{activeResident.notification_state==='confirmed'?'已回执收到通知':activeResident.notification_state==='sent'?'已尝试通知，待确认':'尚未通知'}}</p><dl v-if="selected.residentId && activeResident" class="resident-vitals"><div class="resident-vitals__behavior"><dt>行为</dt><dd>{{ activeResident.behavior ?? '等待指令' }}</dd></div><div v-if="activeResident.walking_speed!==undefined"><dt>基础步速</dt><dd>{{activeResident.walking_speed}} 米/秒</dd></div><div v-if="activeResident.preparation_seconds!==undefined"><dt>通知后准备</dt><dd>{{activeResident.preparation_seconds}} 秒</dd></div><div><dt>烟气暴露</dt><dd>{{ (activeResident.smoke_exposure ?? 0).toFixed(2) }}</dd></div><div><dt>拥堵指数</dt><dd>{{ activeResident.congestion ?? 0 }}</dd></div></dl>
        <button v-if="selected.vehicleId" type="button" @click="emit('dispatchVehicle', selected.vehicleId); selected = null">安排车辆 / 查看行程</button>
        <section v-if="assemblyCounts" class="assembly-attendance" aria-label="集合点到达与核验">
          <dl class="resident-vitals"><div><dt>真实到达</dt><dd>{{ assemblyCounts.arrived }} 人</dd></div><div><dt>已清点</dt><dd>{{ assemblyCounts.counted }} 人</dd></div><div><dt>分配此出口、尚未到达</dt><dd>{{ assemblyCounts.inbound }} 人</dd></div></dl>
          <p v-if="assemblyPending.length">待核验：{{ assemblyPending.map(person=>person.label).join('、') }}</p>
          <p v-else>{{ assemblyCounts.arrived ? '已到人员均已完成清点。' : '尚无居民到达，请先指挥居民疏散。' }}</p>
          <p>清点由参演端或训练教练提交，场景不会自动把“到达”改为“已清点”。</p>
        </section>
        <template v-if="selected.action === 'robot' && interactive">
          <button type="button" :disabled="robot?.state !== 'arrived' || operationBusy" @click="emit('robotCommand', 'broadcast')">{{ robot?.state === 'completed' ? '现场广播已完成' : robot?.state === 'arrived' ? '在此执行疏散广播' : '到达目标后可广播' }}</button>
          <button v-if="robot?.state === 'blocked'" type="button" :disabled="operationBusy" @click="emit('robotCommand', 'replan')">重新规划当前路线</button>
        </template>
        <button v-else-if="selected.action && interactive" type="button" @click="runSelectedAction">在此注入事件</button>
        <button v-if="selected.roadEdgeId && simulation?.road_network?.edges.find(e => e.id === selected?.roadEdgeId)?.status === 'blocked' && interactive" type="button" @click="emit('reopenRoad', selected.roadEdgeId)">解除此路段封锁</button>
        <button v-if="selected.residentId && interactive" type="button" @click="selectCurrentResident">指挥此居民</button>
        <button v-else-if="selected.action !== 'robot' && selected.x !== undefined && interactive" type="button" @click="pointRobotAtSelection">{{selected.fireRoom?'派机器人到楼栋入口':'派机器人到此处'}}</button>
        <button class="twin-inspector__assistant" type="button" @click="askAboutSelection"><AppIcon name="brain" :size="17" />问 AI 分析此对象</button>
        <p v-if="interactionNotice" role="status">{{ interactionNotice }}</p>
      </aside>

      <div v-if="isDraggingEvent" class="twin-drop-target">释放以注入演练事件</div>
      <div v-if="interactionNotice && !inspectorOpen" class="twin-interaction-notice" role="status">{{ interactionNotice }}</div>
      <div v-else-if="directorCue && !compact" class="director-cue" role="status"><span>自适应导演</span><strong>{{ directorCue }}</strong></div>
      <div v-if="renderError" class="twin-render-error" role="alert"><strong>{{ recoveringContext ? '正在恢复三维画面' : '三维画面暂不可用' }}</strong><p>{{ renderError }}</p></div>
    </div>
  </section>
</template>


<style scoped>
.scene-textures {position:absolute;z-index:3;bottom:18%;left:50%;transform:translateX(-50%);padding:6px 12px;background:#082720ed;color:#def6ea;border:1px solid #63897b;border-radius:8px;font-size:13px;white-space:nowrap;pointer-events:none}
.scene-starting {position:absolute;z-index:3;inset:0;display:grid;place-items:center;pointer-events:none;color:#d5f8ea;font-size:14px}

.compact-scene-views{position:absolute;top:10px;right:12px;z-index:6;box-shadow:0 2px 8px #041b164d}

.spatial-marquee{position:absolute;z-index:15;pointer-events:none;border:1px solid #b5eede;background:#a2e9d329}.indoor-toggle{position:absolute;left:16px;bottom:155px;z-index:12;padding:10px 14px;border:1px solid #628a7d;border-radius:8px;background:#16392fee;color:#e9f2e9;font-size:13px;cursor:pointer;min-height:40px}.spatial-action-preview{position:absolute;z-index:16;right:4.75rem;bottom:4.7rem;width:min(25rem,calc(100% - 19rem));border:1px solid #5c8179;border-radius:.85rem;background:#edf1e9;color:#172c28;padding:1rem;box-shadow:0 22px 52px rgba(0,0,0,.34)}.spatial-action-preview header{display:flex;align-items:start;justify-content:space-between;gap:1rem;border-bottom:1px solid #c6d1cb;padding-bottom:.7rem}.spatial-action-preview header span,.spatial-action-preview header strong{display:block}.spatial-action-preview header span{color:#58716b;font-size:.65rem}.spatial-action-preview header strong{margin-top:.2rem;font-size:.9rem;overflow-wrap:anywhere}.spatial-action-preview header button{display:grid;place-items:center;flex:0 0 auto;width:2rem;height:2rem;border:0;border-radius:.4rem;background:transparent;color:#46605a}.spatial-action-loading{display:flex;align-items:center;gap:.65rem;padding:1.3rem 0;color:#58716b;font-size:.75rem}.spatial-action-loading i{width:1rem;height:1rem;border:2px solid #a8bbb5;border-top-color:#1b6a60;border-radius:50%;animation:spatial-spin .75s linear infinite}.spatial-action-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.4rem;margin-top:.75rem}.spatial-action-metrics>div{min-width:0;border:1px solid #d1d9d5;border-radius:.5rem;background:#f9faf6;padding:.55rem}.spatial-action-metrics span,.spatial-action-metrics strong{display:block}.spatial-action-metrics span{color:#71827e;font-size:.58rem}.spatial-action-metrics strong{margin-top:.18rem;font-size:.76rem;font-variant-numeric:tabular-nums}.spatial-action-metrics small{font-size:.58rem;font-weight:500}.spatial-impact{margin-top:.7rem;border-top:1px solid #c6d1cb;padding-top:.65rem}.spatial-impact>span{color:#9a4b36;font-size:.62rem;font-weight:700}.spatial-impact>div{display:grid;grid-template-columns:1fr 1fr;gap:.45rem;margin-top:.4rem}.spatial-impact p{display:flex;justify-content:space-between;gap:.4rem;margin:0;border-radius:.45rem;background:#e0e8e1;padding:.5rem;color:#58716b;font-size:.62rem}.spatial-impact p strong{color:#183b34;font-variant-numeric:tabular-nums}.spatial-action-note{margin:.7rem 0 0;color:#536b65;font-size:.67rem;line-height:1.55}.spatial-evidence{display:flex;align-items:center;gap:.4rem;margin:.55rem 0 0;color:#736025;font-size:.62rem}.spatial-action-buttons{display:grid;grid-template-columns:.7fr 1fr;gap:.5rem;margin-top:.8rem}.spatial-action-buttons button{display:flex;align-items:center;justify-content:center;gap:.35rem;min-height:2.5rem;border:1px solid #91a39e;border-radius:.55rem;background:transparent;color:#284b44;font-size:.7rem;font-weight:700}.spatial-action-buttons button:last-child{border-color:#1d685e;background:#1d685e;color:#fff}.spatial-action-buttons button:disabled{opacity:.45;cursor:not-allowed}@keyframes spatial-spin{to{transform:rotate(360deg)}}@media(prefers-reduced-motion:reduce){.spatial-action-loading i{animation:none}}@media(max-width:900px){.spatial-action-preview{right:4rem;bottom:3.3rem;width:min(23rem,calc(100% - 15rem))}}@media(max-width:700px){.indoor-toggle{bottom:12px;left:12px}.spatial-action-preview{position:fixed;z-index:120;right:.55rem;bottom:4.4rem;left:.55rem;width:auto;max-height:calc(100dvh - 9rem);overflow:auto;padding:.85rem}.spatial-action-metrics{grid-template-columns:repeat(2,minmax(0,1fr))}}
.resident-pov-hud{position:absolute;z-index:11;right:1rem;bottom:1rem;width:min(27rem,calc(100% - 2rem));padding:.85rem 1rem;border:1px solid rgba(111,193,181,.42);border-radius:.7rem;background:rgba(5,25,23,.9);color:#edf8f4;box-shadow:0 18px 42px rgba(0,0,0,.32),inset 0 1px rgba(255,255,255,.06);backdrop-filter:blur(12px)}.resident-pov-hud header{display:flex;align-items:center;justify-content:space-between;gap:1rem}.resident-pov-hud header span,.resident-pov-hud header strong{display:block}.resident-pov-hud header span{color:#73cdbf;font-size:.6rem;letter-spacing:.1em}.resident-pov-hud header strong{margin-top:.18rem;font-size:.9rem}.resident-pov-hud>p{margin:.55rem 0 .7rem;color:#9eb6b0;font-size:.66rem}.resident-pov-switch{display:flex;gap:.25rem}.resident-pov-switch button{display:grid;place-items:center;width:2rem;height:2rem;border:1px solid #426c64;border-radius:.35rem;background:#103c36;color:#a8e2d7}.resident-pov-switch button:last-child svg{transform:rotate(180deg)}.resident-pov-grid{display:grid;grid-template-columns:1fr 1fr;gap:.4rem}.resident-pov-grid>span{min-width:0;padding:.46rem .55rem;border:1px solid rgba(112,153,144,.22);background:rgba(29,68,62,.45);color:#789a92;font-size:.57rem}.resident-pov-grid strong{display:block;margin-top:.18rem;overflow:hidden;color:#eaf4f0;font-size:.66rem;text-overflow:ellipsis;white-space:nowrap}.resident-pov-exposure{margin-top:.65rem}.resident-pov-exposure>span{display:flex;justify-content:space-between;color:#95aba6;font-size:.6rem}.resident-pov-exposure>span strong{color:#ff826b;font-variant-numeric:tabular-nums}.resident-pov-exposure>i{display:block;height:.28rem;margin-top:.3rem;overflow:hidden;border-radius:1rem;background:#263f3a}.resident-pov-exposure b{display:block;height:100%;border-radius:inherit;background:linear-gradient(90deg,#58c9a4,#e8b64a 55%,#ff5640)}.risk-scale{display:grid!important;grid-template-columns:auto auto minmax(44px,1fr) auto;align-items:center;gap:8px!important;min-width:0}.risk-scale>i{width:100%;height:4px;border-radius:4px;background:linear-gradient(90deg,#6ac7ad,#dfba68 55%,#e87858)}.risk-scale small{color:#a8bbb6;font-size:.55rem}.risk-scale small:last-child{text-align:right}.stair-density{padding:.18rem .35rem;border:1px solid rgba(255,180,61,.45);border-radius:.25rem;color:#ffd07a!important;background:rgba(118,68,15,.3)}
@media(max-width:700px){.resident-pov-hud{right:.55rem;bottom:9rem;width:calc(100% - 1.1rem);padding:.72rem}.resident-pov-grid{grid-template-columns:1fr 1fr}.resident-pov-hud>p{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.spatial-action-preview.spatial-action-preview--immersive{z-index:16;box-sizing:border-box;border:1px solid #4d7461;border-radius:7px;background:#08261e;color:#e5eee7;padding:20px;box-shadow:0 16px 38px #0005}
.spatial-action-preview--immersive header{border-color:#365948}.spatial-action-preview--immersive header strong{font-size:20px}.spatial-action-preview--immersive header span,.spatial-action-preview--immersive header button{color:#abc6b6}
.spatial-action-preview--immersive .spatial-action-metrics>div{background:#10392b;border-color:#39654e;border-radius:5px;padding:10px}.spatial-action-preview--immersive .spatial-action-metrics span{color:#b2cabc;font-size:11px}.spatial-action-preview--immersive .spatial-action-metrics strong{font-size:18px;color:#95eac0}.spatial-action-preview--immersive .spatial-action-metrics small{font-size:11px}
.spatial-action-preview--immersive .spatial-impact{border-color:#365948}.spatial-action-preview--immersive .spatial-impact>span{color:#eeb28a;font-size:12px}.spatial-action-preview--immersive .spatial-impact p{background:#163d2e;color:#b6cfbf;font-size:11px}.spatial-action-preview--immersive .spatial-impact p strong{color:#dceee2}
.spatial-score-impact{display:grid;grid-template-columns:1fr auto;gap:4px 12px;margin-top:12px;border-top:1px solid #c6d1cb;padding-top:12px}.spatial-score-impact>span{color:#58716b;font-size:13px}.spatial-score-impact>strong{font-size:16px;font-variant-numeric:tabular-nums}.spatial-score-impact>strong b{color:#9a4b36}.spatial-score-impact>small{grid-column:1/-1;color:#536b65;font-size:13px;line-height:1.55}.spatial-action-preview--immersive .spatial-action-note{color:#b8cfc0;font-size:14px;line-height:1.7}.spatial-action-preview--immersive .spatial-evidence{color:#d5c593;font-size:13px}.spatial-action-preview--immersive .spatial-action-buttons button{color:#deeee4;border-color:#5b866c;border-radius:5px;min-height:48px;font-size:14px}.spatial-action-preview--immersive .spatial-action-buttons button:last-child{background:#73dbab;color:#082a1b;border-color:#73dbab}.spatial-action-preview--immersive .spatial-score-impact{border-color:#365948}.spatial-action-preview--immersive .spatial-score-impact>span,.spatial-action-preview--immersive .spatial-score-impact>small{color:#b8cfc0}.spatial-action-preview--immersive .spatial-score-impact>strong{color:#e5eee7}.spatial-action-preview--immersive .spatial-score-impact>strong b{color:#f1c39f}
@media(max-width:760px){.spatial-action-preview.spatial-action-preview--immersive{padding:14px}}
</style>
