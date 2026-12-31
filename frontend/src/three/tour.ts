import * as T from 'three'
import { drawingRatio, usesSoftwareRendering } from './renderProfile'
import { releaseLighting } from './releaseLighting'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { loadBlenderAsset, releaseAsset, restoreTextures } from './blenderAssets'
import { TourNavigation } from './tourNavigation'
import { KitchenVolume } from './kitchenVolume'
import { EntryProjection } from './entryProjection'
import { ContactShading } from './contactShading'
import { BlenderVehicle } from './blenderVehicle'
import { LadderControl, RadarPulse } from './tourActions'

export type View = 'overview' | 'west' | 'truck' | 'patrol' | 'gate' | 'shed' | 'entry' | 'kitchen' | 'stove' | 'table' | 'studioTruck' | 'studioPatrol'
export const kitchenView = (view: View) => ['kitchen', 'stove', 'table'].includes(view)
export const studioView = (view: View) => view === 'studioTruck' || view === 'studioPatrol'
export const duration = (view: View) => kitchenView(view) ? 12 : view === 'studioPatrol' ? 20.625 : 40
const V = T.Vector3
const { smoothstep, clamp } = T.MathUtils

// Metres, Y up. Follow the centreline of the two shelters' 4.8 m loop.
const circuit = new T.CatmullRomCurve3([
  [-6, -9.35], [5, -9.35], [10.5, -8.8], [12.1, -5], [12.1, 4],
  [10.5, 7.75], [6, 8.45], [-6, 8.45], [-10.4, 7.9], [-12.05, 4],
  [-12.05, -4], [-10.8, -8.3],
].map(([x,z]) => new V(x, .01, z)), true)
circuit.arcLengthDivisions = 1000
const lap = circuit.getLength()

// Blender camera positions, forward vectors and horizontal field of view.
const cameras = {
  gate: [-43.1,1.9,-15.68, .6175,-.088,.7816, 44.5],
  shed: [-10.95,1.67,-.08, .9986,-.052,.0073, 50.69],
  entry: [10.84,2.13,40.8, -.1339,-.0574,-.9893, 40.34],
  kitchen: [.052,1.088,4.695, -.00426,0,-1, 71.12],
  stove: [-.032,1.541,2.004, .9493,-.1682,-.2655, 60.28],
  table: [1.03,1.51,.656, -.6791,-.1396,.7207, 69.39],
} as const

function sunlight(scene: T.Scene, size: number, strength: number) {
  const sun = new T.DirectionalLight(new T.Color(1,.89,.76), strength)
  sun.position.set(42.66,80.9,40.45)
  sun.castShadow = true
  sun.shadow.mapSize.setScalar(size > 40 ? 4096 : 2048)
  Object.assign(sun.shadow.camera, { left:-size, right:size, top:size, bottom:-size, near:1, far:210 })
  sun.shadow.normalBias = size > 40 ? .022 : .006
  sun.shadow.bias = -.00004
  sun.shadow.radius = 2
  scene.add(sun)
}

function lightKitchen(scene: T.Scene) {
  scene.add(new T.HemisphereLight(0xfff4e4, 0xc39775, .34))
  const bulb = new T.PointLight(0xffd8a5, 2.25, 9)
  bulb.position.set(.064,2.42,1.13)
  bulb.castShadow = true
  bulb.shadow.mapSize.setScalar(1024)
  bulb.shadow.camera.near = .06
  bulb.shadow.normalBias = .004
  bulb.shadow.bias = -.0003
  scene.add(bulb)
  const sky = new T.PointLight(0xc2dcff, 4.2, 7)
  sky.position.set(.5,1.96,.18)
  scene.add(sky)
  const fill = new T.PointLight(0xf3ecff, 2.45, 7)
  fill.position.set(.13,1.95,4.29)
  scene.add(fill)
  const flame = new T.PointLight(0xff802b, 1.1, 2)
  flame.position.set(1.345,1.23,1.659)
  scene.add(flame)
  return flame
}

export class Tour {
  private renderer = new T.WebGLRenderer({antialias:true, powerPreference:'high-performance'})
  private readonly software = usesSoftwareRendering(this.renderer)
  private readonly bufferSize = new T.Vector2()
  private shading?: ContactShading
  private outside = new T.Scene()
  private site = new T.Scene()
  private projection?: EntryProjection
  private sky = new T.Color(0x0d1e17)
  private bakedSky = new T.Color(0x03120c)
  private inside = new T.Scene()
  private studio = new T.Scene()
  private environment?: T.WebGLRenderTarget
  private flame = lightKitchen(this.inside)
  private camera: T.PerspectiveCamera | T.OrthographicCamera = new T.PerspectiveCamera()
  private controls: OrbitControls
  private abort = new AbortController()
  private observer: ResizeObserver
  private truck = new T.Group()
  private patrol = new T.Group()
  private west = new T.Group()
  private driving = false
  private readonly ladder = new LadderControl()
  private readonly radar = new RadarPulse()
  private readonly previousArm = new V()
  private automaticLadder = false
  get ladderStatus() { return this.ladder.status }
  get scanning() { return this.radar.group.visible }
  private get vehicleView() { return this.view==='truck'||this.view==='patrol' }

  toggleLadder(reduced:boolean) {
    if(!this.ready||this.view!=='truck'||this.free||this.automaticLadder)return
    this.ladder.toggle(reduced)
    this.seek(this.seconds)
  }

  emitRadar(reduced:boolean) {
    if(!this.ready||this.view!=='patrol'||this.free)return
    this.radar.start(this.patrolRig.sensorOrigin(),reduced)
    this.dirty=true
    this.progress(this.seconds)
  }
  private westRig!: BlenderVehicle
  private truckRig!: BlenderVehicle
  private patrolRig!: BlenderVehicle
  private kitchen?: KitchenVolume
  private kitchenRequest?: Promise<void>
  private studioRig?: BlenderVehicle
  private view: View = 'overview'
  private dirty = true
  private ready = false
  private frame = 0
  private last = 0
  private seconds = 0
  private follow = true
  private navigation: TourNavigation
  private free = false
  private homeOffset = new V()
  playing = false

  constructor(private host: HTMLElement, private progress: (t:number) => void, private textureStatus: (text:string)=>void,
    private onFree: (free:boolean)=>void) {
    const r = this.renderer
    if (!this.software && r.extensions.has('EXT_color_buffer_float') && !matchMedia('(pointer:coarse)').matches) {
      this.shading = new ContactShading()
    }
    r.shadowMap.enabled = !this.software
    r.shadowMap.type = T.PCFShadowMap
    r.toneMapping = T.AgXToneMapping
    host.appendChild(r.domElement)
    this.controls = new OrbitControls(this.camera, r.domElement)
    this.controls.enableDamping = true
    this.controls.dampingFactor = .12
    this.controls.addEventListener('change', () => { this.dirty = true })
    this.navigation = new TourNavigation(r.domElement,()=>this.freeCamera(),()=>{ this.dirty=true })
    if (!this.software) {
      const env = new RoomEnvironment()
      const pmrem = new T.PMREMGenerator(r)
      try {
        this.environment = pmrem.fromScene(env, .04)
        for (const scene of [this.outside, this.inside, this.studio]) scene.environment = this.environment.texture
      } finally {
        pmrem.dispose()
        env.dispose()
      }
    }
    this.outside.environmentIntensity = .095
    this.inside.environmentIntensity = .048
    this.studio.environmentIntensity = .49
    this.outside.background = this.sky
    this.outside.add(this.site,this.radar.group)
    this.inside.background = new T.Color(0xe9edf0)
    this.studio.background = new T.Color(0xe9ebe9)
    this.outside.add(new T.HemisphereLight(0xe0ebff, 0xc9bba4, .53), this.truck, this.patrol, this.west)
    sunlight(this.outside, 65, 3.35)
    sunlight(this.studio, 19, 2.1)
    const floor = new T.Mesh(new T.PlaneGeometry(300,300), new T.ShadowMaterial({opacity:.24}))
    floor.rotation.x = -Math.PI/2
    floor.receiveShadow = true
    this.studio.add(floor)
    this.observer = new ResizeObserver(() => this.resize())
    this.observer.observe(host)
    this.frame = requestAnimationFrame(this.tick)
  }

  async init(status: (label:string)=>void) {
    const signal = this.abort.signal
    const load = async (key:'court'|'truck'|'patrol'|'canopy') => {
      const asset = await loadBlenderAsset(key, signal)
      if (key === 'court' || key === 'canopy') this.site.add(asset.scene)
      else {
        const rig = new BlenderVehicle(asset,key==='truck',true)
        if (key==='truck') {
          this.truckRig = rig
          // Centres measured from the two 4 × 15 m yellow grids in the courtyard GLB.
          this.westRig = new BlenderVehicle({ scene:asset.scene.clone(true), animations:asset.animations },true,true)
          // Keep the full extension in the road corridor, clear of both cornices.
          // The south roof reaches z=32.16, the west roof reaches x=-31.45.
          this.truckRig.limitSlewForBay()
          this.westRig.limitSlewForBay()
          this.west.add(this.westRig.body)
          this.west.position.set(-42.4,.014,-23.4)
          this.west.rotation.y = Math.PI
        }
        else this.patrolRig = rig
        this[key].add(rig.body)
      }
      return asset.scene
    }
    status('正在载入小区、消防车与巡检车')
    const color = new T.TextureLoader().loadAsync(import.meta.env.BASE_URL+'assets/blender/renders/site.png')
      .then(texture => {
        if (signal.aborted) return texture.dispose()
        this.projection = new EntryProjection(texture)
        this.outside.add(this.projection.group)
      }).catch(() => { /* The full 3D scene is also the fallback for the entrance. */ })
    const [court,truck,patrol] = await Promise.all([load('court'),load('truck'),load('patrol'),load('canopy'),color])
    signal.throwIfAborted()
    status('正在准备机位')
    // The caller selects the requested camera, which can be an indoor view.
    void this.upgrade({court,truck,patrol})
  }

  private async upgrade(models: Record<string, T.Group>) {
    if (this.renderer.capabilities.maxTextureSize < 8192 || matchMedia('(pointer:coarse)').matches) return
    this.textureStatus('原贴图载入中')
    try {
      for (const [key,model] of Object.entries(models)) {
        await restoreTextures(model, key as 'court'|'truck'|'patrol'|'kitchen',this.abort.signal,()=>{this.dirty=true})
      }
      this.textureStatus('原贴图已载入')
    } catch {
      if (!this.abort.signal.aborted) this.textureStatus('部分贴图使用压缩版')
    }
  }

  private async openKitchen() {
    const asset = await loadBlenderAsset('kitchen',this.abort.signal)
    const kitchen = new KitchenVolume(asset.scene,this.inside)
    this.kitchen = kitchen
    await kitchen.load(this.abort.signal)
    this.abort.signal.throwIfAborted()
    void this.upgrade({kitchen: asset.scene})
  }

  async select(view: View, driving = false, automaticLadder = false) {
    this.setInteractive(false)
    this.driving = driving
    this.automaticLadder = automaticLadder
    this.radar.group.visible=false
    this.previousArm.set(0,0,0)
    if (kitchenView(view) && !this.kitchen) {
      this.kitchenRequest ??= this.openKitchen().catch(error => {this.kitchenRequest=undefined; throw error})
      await this.kitchenRequest
    }
    this.abort.signal.throwIfAborted()
    const previous = this.view
    this.view = view
    const studio = studioView(view), indoor = kitchenView(view)
    if (indoor !== kitchenView(previous) || studio || studioView(previous)) this.seconds = 0
    this.studioRig?.dispose()
    this.studioRig?.body.removeFromParent()
    this.studioRig = undefined
    if (studio) {
      const source = view==='studioTruck' ? this.truckRig : this.patrolRig
      const model = source.body.children[0]!.clone(true) as T.Group
      model.position.set(0,0,0)
      this.studioRig = new BlenderVehicle({scene:model, animations:[source.original]},view==='studioTruck',false)
      this.studio.add(this.studioRig.body)
    }
    this.renderer.toneMappingExposure = indoor ? .73 : studio ? .98 : .78
    this.follow = true
    this.free = false
    this.onFree(false)
    this.navigation.indoor = indoor
    // Orbit around the vehicle without detaching when the user drags or zooms.
    this.navigation.aerial = view==='overview' || this.vehicleView
    this.camera = view === 'overview' ? new T.OrthographicCamera(-1,1,1,-1,.1,500) : new T.PerspectiveCamera(42,1,.025,300)
    const c = this.controls
    c.object = this.camera
    c.enablePan = !this.vehicleView
    c.minDistance = this.vehicleView ? (view==='truck'?8:3.25) : indoor ? .08 : .35
    c.maxDistance = indoor ? 8 : view==='patrol' ? 15 : 180
    c.maxPolarAngle = indoor || view in cameras ? Math.PI : Math.PI*(this.vehicleView ? .462 : .495)
    c.minZoom = .55
    c.maxZoom = 28
    if (view === 'overview') {
      c.target.set(0,.15,0)
      this.camera.position.set(-103,85.47,103)
    } else if (view in cameras) {
      const [x,y,z,dx,dy,dz] = cameras[view as keyof typeof cameras]
      this.camera.position.set(x,y,z)
      c.target.copy(this.camera.position).addScaledVector(new V(dx,dy,dz),indoor ? 1.6 : 5)
    }
    this.ready = true
    this.setInteractive(true)
    this.resize()
    this.seek(this.seconds)
    c.update()
    this.progress(this.seconds)
  }

  setInteractive(enabled:boolean) {
    this.navigation.clear()
    this.navigation.enabled=enabled
    this.controls.enabled=enabled && this.navigation.aerial
  }

  freeCamera(street=false):T.PerspectiveCamera {
    if (!this.free) {
      this.follow=false
      this.free=true
      this.controls.enabled=false
      this.navigation.aerial=false
      if (this.camera instanceof T.OrthographicCamera) {
        const old=this.camera
        const eye=new T.PerspectiveCamera(48,old.right/old.top,.035,500)
        if (street) {
          // Stand on the clear lane between the two parking shelters.
          eye.position.set(-10.95,1.67,-.08)
          eye.lookAt(0,1.25,0)
        } else {
          const distance=old.top/old.zoom/Math.tan(eye.fov*Math.PI/360)
          eye.position.copy(this.controls.target).addScaledVector(old.getWorldDirection(new V()),-distance)
          eye.quaternion.copy(old.quaternion)
        }
        this.camera=eye
        this.controls.object=eye
      }
      this.onFree(true)
      this.dirty=true
    }
    return this.camera as T.PerspectiveCamera
  }

  private resize() {
    const w = this.host.clientWidth, h = this.host.clientHeight
    if (!w || !h) return
    const limit = Math.min(1.55, Math.max(1, Math.sqrt(2100000 / (w * h))))
    const ratio = drawingRatio(w, h, this.software ? 1 : limit, limit, this.software)
    this.renderer.getSize(this.bufferSize)
    if (w !== this.bufferSize.x || h !== this.bufferSize.y || ratio !== this.renderer.getPixelRatio()) {
      this.renderer.setDrawingBufferSize(w, h, ratio)
      this.renderer.domElement.style.width = w + 'px'
      this.renderer.domElement.style.height = h + 'px'
    }
    const aspect = w/h
    const camera = this.camera
    if (camera instanceof T.OrthographicCamera) {
      // The controls live in opposite corners and no longer reserve two toolbars.
      const width = Math.max(132, Math.max(87,72 * h / Math.max(h - 96, h*.76)) * aspect)
      camera.left = -width/2
      camera.right = width/2
      camera.top = width/2/aspect
      camera.bottom = -camera.top
    } else {
      camera.aspect = aspect
      const preset = cameras[this.view as keyof typeof cameras]
      if (this.free && this.view==='overview') camera.fov=48
      else if (preset && kitchenView(this.view)) {
        const width = Math.max(w,h*5/3)
        camera.fov = 360/Math.PI*Math.atan(Math.tan(preset[6]*Math.PI/360)*h/width)
        if (this.view==='kitchen') camera.setViewOffset(w,h,0,.023*width,w,h)
      } else if (preset) camera.fov = 360/Math.PI*Math.atan(Math.tan(preset[6]*Math.PI/360)/Math.min(1.78,aspect))
      else if (this.view==='patrol' && !this.free) camera.fov=clamp(58/aspect,50,78)
      else camera.fov = Math.max(42,Math.min(85,54/aspect))
      if (this.view==='truck' || this.view==='west' || this.view==='studioTruck') {
        camera.setViewOffset(w,h,0,Math.min(32,h*.04),w,h)
      }
    }
    camera.updateProjectionMatrix()
    if (this.ready && this.follow && ['truck','west','studioTruck'].includes(this.view)) this.seek(this.seconds)
    this.dirty = true
  }

  private track(target: T.Vector3, offset: T.Vector3) {
    if (!this.follow) return
    // The automatic boom is expressed in vehicle space. Carry the operator's
    // orbit and dolly relative to it through turns and changes in ladder height.
    const next=offset.clone()
    if(this.vehicleView && this.previousArm.lengthSq()>0) {
      const prior=new T.Spherical().setFromVector3(this.previousArm)
      const actual=new T.Spherical().setFromVector3(this.camera.position.clone().sub(this.controls.target))
      const auto=new T.Spherical().setFromVector3(offset)
      auto.theta+=actual.theta-prior.theta
      auto.phi=clamp(auto.phi+actual.phi-prior.phi,.12,this.controls.maxPolarAngle)
      auto.radius*=clamp(actual.radius/prior.radius,.55,2.6)
      next.setFromSpherical(auto)
    }
    this.previousArm.copy(offset)
    this.controls.target.copy(target)
    this.camera.position.copy(target).add(next)
  }

  private frameLadder(center: T.Vector3, rig: BlenderVehicle, offset: T.Vector3) {
    const tip = rig.basket?.getWorldPosition(new V()) ?? center
    const lift = smoothstep(tip.y, 3.5, 19.6)
    const target = center.clone().lerp(tip, .48*lift)
    target.y = Math.max(center.y + 1.65, (center.y + tip.y) * .49)
    // Fit the moving basket and the chassis between the upper and lower toolbars.
    const camera = this.camera as T.PerspectiveCamera
    const w = this.host.clientWidth, h = this.host.clientHeight
    const available = clamp(1 - (w <= 820 ? 340 : 242) / Math.max(1,h),.35,.82)
    const vertical = Math.tan(T.MathUtils.degToRad(camera.fov/2)) * available
    const horizontal = Math.tan(T.MathUtils.degToRad(camera.fov/2)) * camera.aspect * .90
    // Swing toward the street axis as the ladder lifts, exposing the gap to the roof.
    if (this.view !== 'studioTruck') {
      offset.applyAxisAngle(new V(0,1,0), 1.01*lift)
      offset.y += 6*lift
    }
    const back = offset.clone().normalize()
    const right = new V().crossVectors(camera.up,back).normalize()
    const up = new V().crossVectors(back,right)
    let distance = offset.length()
    function fit(point: T.Vector3, margin: number) {
      const delta = point.clone().sub(target)
      distance = Math.max(distance, delta.dot(back) + Math.max(
        (Math.abs(delta.dot(up)) + margin) / vertical,
        (Math.abs(delta.dot(right)) + margin) / horizontal,
      ))
    }
    fit(tip,1.75)
    for (const x of [-4.55,4.55]) {
      for (const z of [-1.65,1.65]) {
        const corner = new V(x,0,z).applyQuaternion(rig.body.getWorldQuaternion(new T.Quaternion())).add(center)
        fit(corner,.2)
        corner.y += 4.1
        fit(corner,.2)
      }
    }
    this.track(target,back.multiplyScalar(distance))
  }

  seek(seconds: number) {
    this.seconds = clamp(seconds,0,duration(this.view))
    this.dirty = true
    this.progress(this.seconds)
    if (!this.ready) return
    const t = this.seconds
    if (kitchenView(this.view)) {
      this.kitchen?.setTime(t)
      this.flame.intensity = 1.1 + .21*Math.sin(t*14) + .14*Math.cos(t*23)
      return
    }
    if (this.studioRig) {
      this.studioRig.seek(t)
      const truck = this.view==='studioTruck'
      const root = this.studioRig.body.getObjectByName(truck ? '消防车｜行驶中心' : '整车控制_｜_FP-U06')
      const target = root?.localToWorld(new V(truck ? -2.2355 : 0,0,0)) ?? new V()
      if (truck) {
        target.y = 0
        this.frameLadder(target,this.studioRig,this.homeOffset.set(-10,3,10))
      } else {
        target.y += 1.05
        this.track(target,this.homeOffset.set(-3.9,1.35,4.35))
      }
      return
    }
    // The two trucks stay on their respective grids during free exploration.
    // In the driving demo, reverse out of the south bay and return before deployment.
    const travel = this.driving ? smoothstep(t,0,8.5) - smoothstep(t,8.5,17) : 0
    const lateral = smoothstep(travel,0,.93)
    this.truck.position.set(23.4-11.5*travel,.014,42.4-4.25*lateral)
    const heading = travel === 0 ? 0 : Math.atan2(4.25 * (smoothstep(travel+.01,0,.93)-smoothstep(travel-.01,0,.93)),.23)
    this.truck.rotation.y = -Math.PI/2-heading
    this.truckRig.seek(this.view==='truck'&&this.automaticLadder ? Math.max(19,t) : this.ladder.time)
    this.westRig.seek(this.view==='west' ? Math.max(19,t) : 0)
    this.truckRig.drive(-12.45*travel, .4*Math.sin(2*Math.PI*travel),t,false,this.view==='truck'||this.view==='west')
    const u = t/40
    const tangent = circuit.getTangentAt(u)
    const ahead = circuit.getTangentAt((u+1.9/lap)%1)
    this.patrol.position.copy(circuit.getPointAt(u))
    this.patrol.rotation.y = Math.atan2(-tangent.x,-tangent.z)
    const turn = Math.atan2(tangent.z*ahead.x - tangent.x*ahead.z, tangent.dot(ahead))
    this.patrolRig.drive(u*lap,clamp(turn,-.52,.52),t,true)
    if (this.view === 'truck' || this.view === 'west') {
      const west = this.view === 'west'
      const target = (west ? this.west : this.truck).position
      if (!west&&!this.automaticLadder) this.homeOffset.set(-12.4,5.8,7.6)
      else this.homeOffset.set(10,3.4,11)
      if (west) this.homeOffset.applyAxisAngle(new V(0,1,0),-Math.PI/2)
      this.frameLadder(target,west ? this.westRig : this.truckRig,this.homeOffset)
    } else if (this.view === 'patrol') {
      // Follow the wheel track, rather than cutting across a shelter at bends.
      const trailing=circuit.getPointAt((u+1-7.3/lap)%1)
      const target=circuit.getPointAt((u+.96/lap)%1)
      const arm=trailing.sub(target)
      if(arm.length()<7.3)arm.setLength(7.3)
      trailing.add(target)
      target.y=.94
      trailing.y=4.35
      this.track(target,this.homeOffset.copy(trailing).sub(target))
    }
  }

  private render() {
    const scene = kitchenView(this.view) ? this.inside : studioView(this.view) ? this.studio : this.outside
    const projected = scene===this.outside && this.projection?.use(this.renderer,this.camera,this.site)
    const bakedKitchen = scene===this.inside && this.kitchen?.render(this.renderer,this.camera,this.view,this.follow)
    this.host.classList.toggle('projected',!!projected)
    this.host.classList.toggle('baked-kitchen',!!bakedKitchen)
    if (bakedKitchen) {this.dirty=false;return}
    this.outside.background = projected ? this.bakedSky : this.sky
    if(!projected && this.shading && scene !== this.studio) {
      const radius = this.view==='overview' ? 2.8 : scene===this.inside ? .32 : .85
      this.shading.render(this.renderer,scene,this.camera,radius)
    } else this.renderer.render(scene,this.camera)
    this.dirty = false
  }

  private tick = (time:number) => {
    this.frame = requestAnimationFrame(this.tick)
    const delta = Math.min(.3,(time-this.last)/1000)
    this.last = time
    if (!this.ready || document.hidden) return
    const lifting=this.ladder.step(delta)
    const scanning=this.radar.step(delta)
    if (this.playing) this.seek((this.seconds + delta) % duration(this.view))
    else if(lifting||scanning)this.seek(this.seconds)
    this.navigation.step(delta)
    if (!this.free) this.controls.update()
    if (this.dirty) this.render()
  }

  dispose() {
    this.abort.abort()
    cancelAnimationFrame(this.frame)
    this.observer.disconnect()
    releaseLighting(this.renderer, this.outside, this.inside, this.studio)
    this.navigation.dispose()
    this.controls.dispose()
    this.truckRig?.dispose()
    this.patrolRig?.dispose()
    this.westRig?.dispose()
    this.studioRig?.dispose()
    this.kitchen?.dispose()
    this.studioRig?.body.removeFromParent()
    this.radar.dispose()
    this.projection?.dispose()
    for (const scene of [this.outside,this.inside,this.studio]) {
      scene.traverse(o => { if (o instanceof T.Light) o.dispose() })
      releaseAsset(scene)
    }
    this.shading?.dispose()
    this.environment?.dispose()
    this.renderer.dispose()
    this.renderer.forceContextLoss()
    this.renderer.domElement.remove()
  }
}
