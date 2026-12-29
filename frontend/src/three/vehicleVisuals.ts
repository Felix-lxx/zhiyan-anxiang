import * as THREE from 'three'
import type { Vehicle } from '../domain/drill'
import { loadBlenderAsset } from './blenderAssets'
import { BlenderVehicle } from './blenderVehicle'
import { fitVehicleModel, poseVehicleWheels, poseAmbulanceRearDoors } from './vehicleModel'
import { vehicleShadow } from './sceneDetail'
import { VEHICLE_GROUND_Y } from './roadSurface'
import { ActorMotion } from './actorMotion'
import { routeHeading } from './routeHeading'
import { createFiretruckEquipment, createWaterMonitor } from './firetruckEquipment'
import { collectResponseLenses, setResponseLighting } from './responseLighting'
import { createFallbackVehicle } from './vehicleFallback'

function dispose(root: THREE.Object3D) {
  root.traverse(object => {
    const mesh = object as THREE.Mesh
    mesh.geometry?.dispose()
    if (mesh.material) for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
      for (const value of Object.values(material)) if (value instanceof THREE.Texture) value.dispose()
      material.dispose()
    }
  })
  root.removeFromParent()
}

/** Presents confirmed vehicle positions. Loading and animation never advance the simulation. */
export class VehicleVisuals {
  readonly layer = new THREE.Group()
  private models = new Map<string, THREE.Group>()
  private trucks = new Map<THREE.Group, BlenderVehicle>()
  private motion = new ActorMotion(true)
  private requests = new Set<AbortController>()
  private disposed = false
  constructor(
    private register: (object: THREE.Object3D) => void,
    private dirty: () => void,
    private requestDetail: (root: THREE.Group, load: () => void) => void = (_, load) => load(),
  ) {}

  update(vehicles: Vehicle[], elapsed: number, running: boolean) {
    const present = new Set(vehicles.map(vehicle => vehicle.id))
    for (const [id, root] of this.models) root.visible = present.has(id)
    for (const vehicle of vehicles) {
      let root = this.models.get(vehicle.id)
      if (!root) {
        root = this.create(vehicle); this.models.set(vehicle.id, root); this.layer.add(root)
        const model = root
        model.userData.assetStatus = 'deferred'
        this.requestDetail(model, () => { void this.load(model, model.userData.vehicle ?? vehicle) })
      }
      root.visible = true;root.userData.vehicle=vehicle
      const modelNotice=root.userData.assetStatus==='fallback'?'车辆使用轻量模型。':''
      const detail = modelNotice+(vehicle.service ? `${vehicle.service.label} · 剩余 ${vehicle.service.remaining_seconds} 秒。${vehicle.service.reason}` : `${vehicle.reason}${vehicle.passenger ? ` 车内人员：${vehicle.passenger.label}。` : ''}${vehicle.remaining_seconds === null ? '' : ` 剩余 ${vehicle.remaining_seconds} 秒。`}`)
      root.traverse(object => { object.userData.selection = { title: vehicle.name, type: '可调度应急车辆', detail, vehicleId: vehicle.id, x: vehicle.x, y: vehicle.y } })
      root.userData.moving = vehicle.state === 'moving'
      setResponseLighting(root.userData.beacon,root.userData.lenses??null,vehicle,running,false,0)
      const position = new THREE.Vector3(vehicle.x - 50, VEHICLE_GROUND_Y, vehicle.y - 50)
      const route = vehicle.route_points.map(point => new THREE.Vector3(point.x - 50, VEHICLE_GROUND_Y, point.y - 50))
      const reconciled=this.motion.accept(root, position, route, elapsed, running, performance.now(),
        (vehicle.motion_trace??[]).map(point=>Object.assign(
          new THREE.Vector3(point.x-50,VEHICLE_GROUND_Y,point.y-50), { at_seconds: point.at_seconds })))
      const heading = Number.isFinite(vehicle.heading_radians) ? vehicle.heading_radians : routeHeading(position, route)
      if (reconciled && heading !== undefined) {
        root.rotation.y = heading
        root.userData.heading = root.rotation.y
        poseVehicleWheels(root.userData.wheels ?? [], 0, 0)
      }
      if (!running && vehicle.kind === 'ambulance') {
        const doorTarget = vehicle.service?.action === 'load' && vehicle.service.remaining_seconds <= 12 ? 1 : 0
        root.userData.rearDoorOpen = doorTarget
        poseAmbulanceRearDoors(root.userData.body, doorTarget)
      }
    }
    this.dirty()
  }

  get failedCount(){return [...this.models.values()].filter(root=>root.visible&&root.userData.assetStatus==='fallback').length}
  get loadingCount(){return [...this.models.values()].filter(root=>root.visible&&root.userData.assetStatus==='loading').length}
  serviceAnchors(id:string,target:THREE.Vector3) {
    const root=this.models.get(id)
    const equipment=root?.userData.fireEquipment as Pick<ReturnType<typeof createFiretruckEquipment>,'pump'|'monitor'>|undefined
    if(!equipment)return undefined
    equipment.monitor.aim(target)
    return {
      pump:equipment.pump.getWorldPosition(new THREE.Vector3()),
      muzzle:equipment.monitor.muzzle.getWorldPosition(new THREE.Vector3())
    }
  }
  async retryFailed(){
    if(this.disposed)return
    await Promise.allSettled([...this.models.values()].filter(root=>root.visible&&root.userData.assetStatus==='fallback').map(root=>this.load(root,root.userData.vehicle)))
  }

  step(delta: number, running: boolean, time: number, effects: boolean) {
    for (const root of this.models.values()) {
      if (!root.visible) continue
      const distance=this.motion.step(root,delta,running)
      const turn=Math.atan2(Math.sin(root.rotation.y-(root.userData.heading??root.rotation.y)),Math.cos(root.rotation.y-(root.userData.heading??root.rotation.y)))
      root.userData.heading=root.rotation.y
      if(running){
        const target=distance>.0001?THREE.MathUtils.clamp(Math.atan(2.8*turn/distance),-.45,.45):0
        root.userData.steering=THREE.MathUtils.damp(root.userData.steering??0,target,12,delta)
        poseVehicleWheels(root.userData.wheels??[],distance,root.userData.steering)
      }
      const rig = this.trucks.get(root)
      if (rig) {
        const vehicle = root.userData.vehicle as Vehicle
        const service = vehicle.service
        // The server owns movement and service time, including when seeking a replay.
        const spraying = service?.action === 'spray' && service.status === 'executing' && vehicle.state !== 'moving'
        // Deploy the stabilisers. The studio's later ladder sweep points at a
        // fixed demo building and must not steer a road vehicle's water jet.
        rig.seek(spraying ? 24 : 0)
        rig.drive(root.userData.walkedDistance ?? 0, root.userData.steering ?? 0, time, false, running && effects && (vehicle.state==='moving'||spraying))
      }
      if (root.userData.vehicle?.kind === 'ambulance') {
        const service = (root.userData.vehicle as Vehicle).service
        const target = service?.action === 'load' && service.remaining_seconds <= 12 ? 1 : 0
        const openness = running ? THREE.MathUtils.damp(root.userData.rearDoorOpen ?? 0, target, 5, delta) : target
        root.userData.rearDoorOpen = openness
        poseAmbulanceRearDoors(root.userData.body, openness)
      }
      const beacon = root.userData.beacon as THREE.Mesh | undefined
      setResponseLighting(beacon,root.userData.lenses??null,root.userData.vehicle,running,effects,time)
      if (beacon?.visible) (beacon.material as THREE.MeshBasicMaterial).opacity = effects ? .55 + Math.sin(time * 8) ** 2 * .45 : .8
    }
  }

  private create(vehicle: Vehicle) {
    const root = new THREE.Group()
    root.name = vehicle.id
    const firetruck = vehicle.kind === 'firetruck'
    const {body,wheels,roofHeight,length} = createFallbackVehicle(firetruck)
    const beacon = new THREE.Mesh(new THREE.BoxGeometry(1.4, .16, .32), new THREE.MeshBasicMaterial({ color: 0x60c8ff, transparent: true }))
    beacon.position.set(0, roofHeight+.08, -length / 2 + 1)
    root.add(body, beacon, vehicleShadow(firetruck?2.36:2.06,length)); root.userData.body = body; root.userData.beacon = beacon;root.userData.wheels=wheels;root.userData.assetStatus='loading'
    if(firetruck){const equipment=createFiretruckEquipment(roofHeight);root.add(equipment.group);root.userData.fireEquipment=equipment}
    this.register(root)
    return root
  }

  private async load(root: THREE.Group, vehicle: Vehicle) {
    const controller = new AbortController(); this.requests.add(controller)
    const timeout = setTimeout(() => controller.abort(), 15000)
    let candidate:THREE.Group|undefined
    root.userData.assetStatus='loading';this.dirty()
    try {
      if(vehicle.kind==='firetruck'){
        const asset=await loadBlenderAsset('truck',controller.signal)
        candidate=asset.scene
        if(this.disposed){dispose(candidate);return}
        const rig=new BlenderVehicle(asset,true,true,[6.2,Math.min(2.45,vehicle.minimum_width-.2)])
        const monitor=createWaterMonitor()
        // Bridge the ladder rails so the monitor remains seated when slewing.
        const saddle=new THREE.Group()
        saddle.name='monitor-saddle'
        const steel=new THREE.MeshStandardMaterial({color:0x465150,metalness:.72,roughness:.37})
        const plate=new THREE.Mesh(new THREE.BoxGeometry(.78,.09,1.16),steel)
        plate.position.set(.4,3.805,0)
        saddle.add(plate)
        for (const z of [-.41,.41]) {
          const shoe=new THREE.Mesh(new THREE.BoxGeometry(.64,.22,.13),steel)
          shoe.position.set(.4,3.68,z)
          saddle.add(shoe)
        }
        rig.body.add(saddle)
        monitor.group.position.set(.4,3.85,.12)
        monitor.group.scale.setScalar(1/rig.body.scale.x)
        rig.body.add(monitor.group)
        rig.body.traverse(node=>{node.userData.selection=root.userData.selection})
        dispose(root.userData.body)
        dispose(root.userData.fireEquipment.group)
        root.userData.fireEquipment={pump:rig.pump,monitor}
        root.add(rig.body)
        this.trucks.set(root,rig)
        Object.assign(root.userData,{body:rig.body,wheels:[],assetStatus:'ready'})
        dispose(root.userData.beacon); delete root.userData.beacon
        this.dirty()
        return
      }
      const {scene} = await loadBlenderAsset('ambulance', controller.signal)
      candidate = scene
      if (this.disposed) { dispose(scene); return }
      const wheels=fitVehicleModel(scene,5.2,Math.min(2.3,vehicle.minimum_width-.2))
      scene.traverse(object => {
        object.userData.selection = root.userData.selection
        if ((object as THREE.Mesh).isMesh) { object.castShadow = true; object.receiveShadow = true }
      })
      const lenses=collectResponseLenses(scene)

      dispose(root.userData.body); root.add(scene); root.userData.body = scene;candidate=undefined
      root.userData.wheels=wheels;root.userData.assetStatus='ready'
      dispose(root.userData.beacon); delete root.userData.beacon
      root.userData.lenses=lenses
      poseAmbulanceRearDoors(scene, root.userData.rearDoorOpen ?? 0)
      this.dirty()
    } catch { if(candidate)dispose(candidate);if(!this.disposed){root.userData.assetStatus='fallback';this.dirty()} }
    finally { clearTimeout(timeout);controller.abort();this.requests.delete(controller) }
  }

  dispose() {
    this.disposed = true
    for (const request of this.requests) request.abort()
    for (const rig of this.trucks.values()) rig.dispose()
    this.trucks.clear()
    this.motion.clear(); dispose(this.layer); this.models.clear()
  }
}
