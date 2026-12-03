import * as THREE from 'three'

/** Normalize the bind pose before starting its mixer, without changing body proportions. */
export function fitActorHeight(body: THREE.Object3D, height: number) {
  if(!Number.isFinite(height)||height<=0)throw new Error('人物高度无效')
  body.updateMatrixWorld(true)
  body.traverse(child=>{if(child instanceof THREE.SkinnedMesh)child.computeBoundingBox()})
  const bounds=new THREE.Box3().setFromObject(body),size=bounds.getSize(new THREE.Vector3())
  if(!size.toArray().every(Number.isFinite)||size.y<.01)throw new Error('人物模型缺少有效几何')
  const factor=height/size.y,centre=bounds.getCenter(new THREE.Vector3())
  // The pre-fit bounds already include authored scale and translation. Multiplying
  // minY by the final root scale again double-applies that scale on imported rigs.
  body.position.sub(new THREE.Vector3(centre.x,bounds.min.y,centre.z)).multiplyScalar(factor)
  body.scale.multiplyScalar(factor)
  body.updateMatrixWorld(true)
}
