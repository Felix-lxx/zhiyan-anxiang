import * as THREE from 'three'

/** The map footprint is the whole asset envelope, including roof and façade details. */
export function fitStaticFootprint(model:THREE.Object3D,width:number,depth:number){
  if(!Number.isFinite(width)||!Number.isFinite(depth)||width<=0||depth<=0)return
  model.updateWorldMatrix(true,true)
  const bounds=new THREE.Box3().setFromObject(model),size=bounds.getSize(new THREE.Vector3())
  if(size.x<1e-5||size.z<1e-5)return
  // Call on the unplaced model. Keep authored height and doorway centre stable.
  model.scale.x*=Math.min(1,width/(2*Math.max(Math.abs(bounds.min.x),Math.abs(bounds.max.x))))
  model.scale.z*=Math.min(1,depth/(2*Math.max(Math.abs(bounds.min.z),Math.abs(bounds.max.z))))
  model.updateWorldMatrix(true,true)
}
