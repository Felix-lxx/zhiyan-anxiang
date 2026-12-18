import * as THREE from 'three'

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
