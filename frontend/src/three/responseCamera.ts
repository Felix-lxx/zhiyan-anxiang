import * as THREE from 'three'
import { flightTime, jetPosition } from './waterJet'

export type ResponseView = 'vehicle' | 'rear' | 'gate' | 'booth' | 'folded' | 'scan' | 'truck'
type XYZ = [number,number,number]
const layouts:Record<ResponseView,{focus:XYZ; offset:XYZ; fov:number; ratio:number}> = {
  vehicle:{focus:[0,1.31,0],offset:[-4.67,2.02,-5.52],fov:34,ratio:1.57},
  rear:{focus:[0,1.32,1.06],offset:[1.28,.91,5.98],fov:34,ratio:1.33},
  truck:{focus:[0,1.42,0],offset:[-5.8,2.6,-6.38],fov:34,ratio:1.62},
  gate:{focus:[.12,2.36,0],offset:[3.35,3.45,15.63],fov:34,ratio:1.86},
  booth:{focus:[6.02,1.33,.26],offset:[-1.44,1.02,5.12],fov:34,ratio:1.38},
  folded:{focus:[5.28,1.23,.91],offset:[-2.88,1.26,5.08],fov:36,ratio:1.46},
  scan:{focus:[0,0,-1.45],offset:[7.1,13.4,9.5],fov:43,ratio:1.62},
}

/** Offsets use each live asset's own heading. Looking at it must not move it. */
export function responseCamera(view:ResponseView, root:THREE.Object3D, aspect:number) {
  const layout=layouts[view]
  const orientation=root.getWorldQuaternion(new THREE.Quaternion())
  const target=new THREE.Vector3(...layout.focus).applyQuaternion(orientation).add(root.getWorldPosition(new THREE.Vector3()))
  const distanceScale=Math.max(1,layout.ratio/Math.max(.25,aspect))
  const position=new THREE.Vector3(...layout.offset).multiplyScalar(distanceScale).applyQuaternion(orientation).add(target)
  return {position,target,fov:layout.fov}
}

/** One composition for the truck, ballistic stream and impact, in scene metres.
 * Only evaluated on an explicit focus request. Never take over the orbit camera
 * on a simulation tick. Use both sides of the stream to avoid nearby buildings.
 */
export function sprayCamera(root:THREE.Object3D, muzzle:THREE.Vector3, impact:THREE.Vector3,
                            aspect:number, obstacles:THREE.Box3[] = []) {
  const fov=38
  const origin=root.getWorldPosition(new THREE.Vector3())
  const along=impact.clone().sub(origin).setY(0)
  if (along.lengthSq()<.01) along.set(0,0,1)
  along.normalize()
  const across=new THREE.Vector3(along.z,0,-along.x)
  const flight=flightTime(muzzle,impact)
  const stream=[0,.25,.5,.75,1].map(t=>jetPosition(new THREE.Vector3(),muzzle,impact,t,flight))
  const points=[...stream,impact.clone().add(new THREE.Vector3(0,2.3,0))]
  // Both vehicle representations share a 6.2 m footprint aligned to local Z.
  for (const x of [-1.25,1.25]) for (const y of [0,2.4]) for (const z of [-3.1,3.1])
    points.push(root.localToWorld(new THREE.Vector3(x,y,z)))
  const target=new THREE.Box3().setFromPoints(points).getCenter(new THREE.Vector3())
  const halfY=Math.tan(THREE.MathUtils.degToRad(fov/2)), halfX=halfY*Math.max(.25,aspect)
  const ray=new THREE.Ray(), hit=new THREE.Vector3()
  const sightlines=[...stream,origin.clone().add(new THREE.Vector3(0,1.3,0)),...points.slice(stream.length+1)]
  let position=new THREE.Vector3(), best=Infinity
  for (const elevation of [.36,.61,.92,1.24,1.46]) for (const side of [1,-1]) for (const skew of [-.18,.3,0]) {
    const back=across.clone().multiplyScalar(side).addScaledVector(along,skew).normalize()
      .multiplyScalar(Math.cos(elevation)).setY(Math.sin(elevation))
    const right=new THREE.Vector3(back.z,0,-back.x).normalize()
    const up=new THREE.Vector3().crossVectors(back,right)
    let distance=7
    for (const p of points) {
      const v=p.clone().sub(target)
      distance=Math.max(distance,v.dot(back)+Math.max(
        Math.abs(v.dot(right))/(halfX*.82), Math.abs(v.dot(up))/(halfY*.65)))
    }
    const eye=target.clone().addScaledVector(back,distance)
    let hidden=0
    for (const [i,point] of sightlines.entries()) {
      ray.origin.copy(eye)
      ray.direction.subVectors(point,eye).normalize()
      if (obstacles.some(box=>box.containsPoint(eye) ||
          (ray.intersectBox(box,hit) && hit.distanceTo(eye)<point.distanceTo(eye)-.15))) hidden+=i<=stream.length ? 10 : 1
    }
    if (hidden<best) {
      best=hidden
      position=eye
      if (!hidden) return {position,target,fov}
    }
  }
  return {position,target,fov}
}
