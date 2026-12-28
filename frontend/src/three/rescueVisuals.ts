import * as THREE from 'three'
import type { RescueAction, Vehicle } from '../domain/drill'
import { ActorMotion } from './actorMotion'
import { createStretcher, poseStretcher } from './stretcherModel'
import { routeHeading } from './routeHeading'
import { IncidentClock } from './visualClock'
import { WaterJet } from './waterJet'
import { VEHICLE_GROUND_Y } from './roadSurface'
import { supplyHoseCurve, HOSE_RADIUS } from './supplyHose'

export interface RescueResident {
  id: string; label: string; x: number; y: number; behavior?: string
  medical_transfer?: { phase: 'pickup' | 'loading' | 'boarding' | 'onboard' | 'handing_over' | 'delivered'; vehicle_id: string }
}
const point = (p: { x: number; y: number }, height = VEHICLE_GROUND_Y) => new THREE.Vector3(p.x - 50, height, p.y - 50)

/** Small, reusable scene effects driven exclusively by confirmed rescue actions. */
export class RescueVisuals {
  readonly layer = new THREE.Group()
  private water = new Map<string, {
    id: string; root: THREE.Group; jet: WaterJet; start: THREE.Vector3; end: THREE.Vector3
    hose: THREE.Mesh<THREE.TubeGeometry>; inlet: THREE.Mesh; source: THREE.Vector3; path: THREE.Vector3[]
  }>()
  private stretchers = new Map<string, THREE.Group>()
  private motion = new ActorMotion()
  private elapsed = 0
  private clock = new IncidentClock()
  constructor(private register: (object: THREE.Object3D) => void,
    private anchors?: (id:string,target:THREE.Vector3)=>{pump:THREE.Vector3;muzzle:THREE.Vector3}|undefined,
    private impact?: (action:RescueAction)=>THREE.Vector3|undefined) {}

  private hoseGeometry(source: THREE.Vector3, pump: THREE.Vector3, path: THREE.Vector3[]) {
    const curve = supplyHoseCurve(source,pump,path)
    const segments = Math.max(48, Math.min(512, Math.ceil(curve.getLength() / .08)))
    return new THREE.TubeGeometry(curve,segments,HOSE_RADIUS,8,false)
  }

  update(vehicles: Vehicle[], residents: RescueResident[], elapsed: number, running: boolean) {
    this.elapsed = elapsed
    this.clock.at(elapsed, running, performance.now())
    for (const item of this.water.values()) item.root.visible = false
    for (const root of this.stretchers.values()) root.visible = false
    for (const vehicle of vehicles) {
      const action = vehicle.service
      if (action?.action === 'spray' && action.target && action.water_source && action.remaining_seconds > 0 &&
        (!action.status || action.status==='executing') && vehicle.state!=='moving') {
        let item = this.water.get(vehicle.id)
        const end = this.impact?.(action) ?? point(action.target, (action.target.height??0)+.18)
        const anchor = this.anchors?.(vehicle.id,end)
        if (item?.id !== action.action_id) {
          if (item) this.release(item.root)
          const root = new THREE.Group()
          const source = action.connection_position ? point(action.connection_position, action.connection_position.height ?? .65) : point(action.water_source,.65)
          const pump = anchor?.pump ?? (action.hose_points?.length ? point(action.hose_points[action.hose_points.length-1]!, .83+VEHICLE_GROUND_Y) : point(vehicle, .3))
          const path = (action.hose_points ?? []).map(p => point(p))
          const hose = new THREE.Mesh(this.hoseGeometry(source,pump,path), new THREE.MeshStandardMaterial({ color: 0xc9ac65, roughness: .85 }))
          hose.name='confirmed-supply-hose'
          const inlet = new THREE.Mesh(new THREE.SphereGeometry(.095,10,8),new THREE.MeshStandardMaterial({color:0xa3b7b6,metalness:.85,roughness:.25}))
          const coupling=inlet.clone()
          inlet.position.copy(pump)
          coupling.position.copy(source)
          root.add(hose,inlet,coupling)
          this.layer.add(root)
          item = { id:action.action_id, root, jet:new WaterJet(root), start:point(vehicle,2.4), end, hose, inlet, source, path }
          this.water.set(vehicle.id,item)
        }
        item.end.copy(end)
        item.start.copy(anchor?.muzzle ?? point(vehicle,2.4))
        item.jet.pose(item.start,item.end,elapsed)
        item.root.visible = true
      }
      if (!action || !['load', 'handover'].includes(action.action)) continue
      const person = residents.find(p => p.id === action.resident_id)
      const routePoints = action.action === 'load' ? action.pickup_points : action.position ? [{ x: vehicle.x, y: vehicle.y }, action.position] : []
      if (!person || !routePoints?.length) continue
      let root = this.stretchers.get(vehicle.id)
      if (!root) { root = createStretcher(); this.stretchers.set(vehicle.id, root); this.layer.add(root); this.register(root) }
      const newAction = root.userData.actionId !== action.action_id
      if (newAction) this.motion.forget(root)
      root.userData.actionId = action.action_id
      root.visible = true
      const approaching = person.medical_transfer?.phase === 'pickup'
      root.userData.patient.visible = !approaching
      const boarding=person.medical_transfer?.phase==='boarding'&&action.loading_position&&action.boarding_position
      let position = point(boarding?action.loading_position!:person), route = routePoints.map(p => point(p))
      if (approaching) {
        route = [...route].reverse()
        const distance = route.slice(1).reduce((sum, p, i) => sum + p.distanceTo(route[i]!), 0)
        let remaining = distance * THREE.MathUtils.clamp((elapsed - action.starts_at_seconds) / Math.max(1, action.approach_seconds ?? 1), 0, 1)
        position = route[route.length - 1]!.clone()
        for (let i = 1; i < route.length; i++) {
          const length = route[i]!.distanceTo(route[i - 1]!)
          if (remaining <= length) { position = route[i - 1]!.clone().lerp(route[i]!, remaining / Math.max(.001, length)); break }
          remaining -= length
        }
      }
      this.motion.accept(root, position, route, elapsed, running)
      if (newAction || !running) {
        const heading = routeHeading(position, route)
        if (heading !== undefined) root.rotation.y = heading
      }
      const carriage=root.userData.carriage as THREE.Group
      carriage.position.set(0,0,0)
      if(boarding){
        root.rotation.y=routeHeading(position,route)??root.rotation.y
        const fraction=THREE.MathUtils.clamp((elapsed-action.ends_at_seconds+8)/8,0,1)
        root.updateMatrixWorld(true)
        carriage.position.copy(root.worldToLocal(point(person)));carriage.position.y=fraction*.14
        root.userData.boarding=fraction
      }else root.userData.boarding=0
      root.traverse(object => { object.userData.selection = { title: `${person.label} · 担架接运`, type: '人员接运', detail: action.reason, residentId: person.id, x: position.x + 50, y: position.z + 50 } })
    }
    for (const [id, item] of this.water) {
      if (!item.root.visible) { this.release(item.root); this.water.delete(id) }
    }
  }

  step(delta: number, running: boolean, _seconds: number, effects: boolean) {
    const time = this.clock.at(this.elapsed, running, performance.now())
    for (const [id,item] of this.water) {
      if (!item.root.visible) continue
      // Vehicle motion is stepped first. A detailed model can also replace the
      // placeholder mid-action, changing both the outlet and hose connection.
      const anchors = this.anchors?.(id,item.end)
      if (anchors) {
        item.start.copy(anchors.muzzle)
        if (item.inlet.position.distanceToSquared(anchors.pump)>.0004) {
          item.inlet.position.copy(anchors.pump)
          item.hose.geometry.dispose()
          item.hose.geometry=this.hoseGeometry(item.source,anchors.pump,item.path)
        }
      }
      item.jet.pose(item.start,item.end,effects?time:0)
    }
    for (const root of this.stretchers.values()) if (root.visible) {
      const travelled = this.motion.step(root, delta, running)
      poseStretcher(root, travelled, time, effects)
    }
  }

  private release(root: THREE.Object3D) {
    root.traverse(object => {
      const mesh = object as THREE.Mesh
      mesh.geometry?.dispose()
      if (mesh.material) for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) material.dispose()
      if ((object as THREE.InstancedMesh).isInstancedMesh) (object as THREE.InstancedMesh).dispose()
    })
    root.removeFromParent()
  }
  dispose() { this.motion.clear(); this.release(this.layer); this.water.clear(); this.stretchers.clear() }
}
