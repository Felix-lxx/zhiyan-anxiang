import * as THREE from 'three'

export interface StairSurface {
  start: THREE.Vector3
  end: THREE.Vector3
  width: number
  steps: number
  startLandingClearance?:number
  endLandingClearance?:number
}

/** Display treads and foot support derive from the same frozen endpoints. */
export function stairSurface(start: THREE.Vector3, end: THREE.Vector3, width: number): StairSurface {
  const [low, high] = start.y <= end.y ? [start, end] : [end, start]
  return { start: low.clone(), end: high.clone(), width, steps: Math.max(1, Math.ceil((high.y-low.y)/.18)) }
}

export function stairHeight(surface: StairSurface, x: number, z: number, reference: number): number | undefined {
  const dx=surface.end.x-surface.start.x, dz=surface.end.z-surface.start.z
  const length=Math.hypot(dx,dz)
  if(length<.001)return
  const px=x-surface.start.x, pz=z-surface.start.z
  const along=(px*dx+pz*dz)/(length*length)
  const lateral=Math.abs(px*dz-pz*dx)/length
  if(along<-.12/length||along>1+.12/length||lateral>surface.width/2)return
  const index=along>=1-1e-6?surface.steps:Math.max(0,Math.floor(along*surface.steps))
  const height=surface.start.y+(surface.end.y-surface.start.y)*index/surface.steps
  return Math.abs(height-reference)<=.55?height:undefined
}

export function createStairFlight(surface: StairSurface, storeyTop?:number) {
  const root=new THREE.Group();root.name='continuous-stair-flight'
  const {start,end,width,steps}=surface, rise=end.y-start.y
  const run=Math.hypot(end.x-start.x,end.z-start.z), depth=run/steps, riser=rise/steps
  root.position.copy(start);root.rotation.y=Math.atan2(end.x-start.x,end.z-start.z)
  const concrete=new THREE.MeshStandardMaterial({color:0xafbbb1,roughness:.88})
  const steel=new THREE.MeshStandardMaterial({color:0x3e5748,roughness:.46,metalness:.5})
  const rubber=new THREE.MeshStandardMaterial({color:0x46564b,roughness:.95})
  function batch(name:string,geometry:THREE.BufferGeometry,material:THREE.Material,count:number){
    const mesh=new THREE.InstancedMesh(geometry,material,count);mesh.name=name;mesh.receiveShadow=true;mesh.castShadow=true;root.add(mesh);return mesh
  }
  const treads=batch('solid-stair-treads',new THREE.BoxGeometry(width,riser+.16,depth+.002),concrete,steps)
  const nosings=batch('anti-slip-nosings',new THREE.BoxGeometry(width-.06,.008,Math.min(.035,depth*.2)),rubber,steps)
  const heat=new THREE.InstancedMesh(new THREE.PlaneGeometry(Math.max(.1,width-.12),Math.max(.01,depth-.02)),new THREE.MeshBasicMaterial({color:0x54d4a4,transparent:true,opacity:0,depthWrite:false,side:THREE.DoubleSide}),steps)
  heat.name='stair-density-treads';heat.frustumCulled=false;root.add(heat)
  const transform=new THREE.Object3D()
  for(let i=0;i<steps;i++){
    const top=i*riser
    if(storeyTop!==undefined){
      // The lower flight receives less daylight through the cutaway.
      const light=THREE.MathUtils.clamp(1-(storeyTop-start.y-top)*.24,.30,1)
      treads.setColorAt(i,new THREE.Color(light,light,light))
    }
    transform.position.set(0,top-(riser+.16)/2,(i+.5)*depth);transform.rotation.set(0,0,0);transform.updateMatrix();treads.setMatrixAt(i,transform.matrix)
    transform.position.set(0,top+.006,(i+.04)*depth);transform.updateMatrix();nosings.setMatrixAt(i,transform.matrix)
    transform.position.set(0,top+.012,(i+.5)*depth);transform.rotation.x=-Math.PI/2;transform.updateMatrix();heat.setMatrixAt(i,transform.matrix)
  }
  const slab=new THREE.Mesh(new THREE.BoxGeometry(width,.1,Math.hypot(run,rise)),concrete)
  slab.position.set(0,rise/2-.28,run/2);slab.rotation.x=-Math.atan2(rise,run);slab.receiveShadow=true;root.add(slab)
  for(const [z,y] of [[0,0],[run,rise]]){
    const landing=new THREE.Mesh(new THREE.BoxGeometry(width,.12,.24),concrete);landing.position.set(0,y-.06,z);landing.receiveShadow=true;root.add(landing)
  }
  if(rise>.35)for(const side of [-1,1]){
    const x=side*(width/2+.06)
    const from=Math.min(run,Math.max(0,surface.startLandingClearance??0)),to=Math.max(0,run-Math.max(0,surface.endLandingClearance??0))
    if(to-from<.1)continue
    const slopeLength=Math.hypot(to-from,rise*(to-from)/run)
    // Side stringers anchor the guards outside the declared clear stair width.
    // Apply the same entry cuts to every guard part, including the infill.
    const stringer=new THREE.Mesh(new THREE.BoxGeometry(.12,.14,slopeLength),steel)
    stringer.name='stair-side-stringer';stringer.position.set(x,rise*(from+to)/run/2-.12,(from+to)/2)
    stringer.rotation.x=-Math.atan2(rise,run);stringer.castShadow=true;stringer.receiveShadow=true;root.add(stringer)
    const rail=new THREE.Mesh(new THREE.CylinderGeometry(.025,.025,slopeLength,12),steel)
    rail.name='stair-handrail'
    rail.position.set(x,rise*(from+to)/run/2+.95,(from+to)/2);rail.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),new THREE.Vector3(0,rise,run).normalize());root.add(rail)
    for(const z of [from,to]){
      const cap=new THREE.Mesh(new THREE.SphereGeometry(.025,10,6),steel)
      cap.name='stair-handrail-end';cap.position.set(x,rise*z/run+.95,z);root.add(cap)
    }
    const count=Math.max(2,Math.ceil((to-from)/.8))
    for(let i=0;i<=count;i++){
      const z=from+(to-from)*i/count,support=rise*z/run-.12,height=1.07
      const post=new THREE.Mesh(new THREE.CylinderGeometry(.018,.018,height,8),steel);post.name='stair-guard-post';post.position.set(x,support+height/2,z);root.add(post)
    }
    const perSpan=Math.max(1,Math.ceil((to-from)/count/.13)-1)
    const infill=batch('stair-guard-infill',new THREE.CylinderGeometry(.009,.009,1.07,6),steel,count*perSpan)
    transform.rotation.set(0,0,0)
    for(let span=0;span<count;span++)for(let i=0;i<perSpan;i++){
      const z=from+(to-from)/count*(span+(i+1)/(perSpan+1))
      transform.position.set(x,rise*z/run-.12+1.07/2,z);transform.updateMatrix()
      infill.setMatrixAt(span*perSpan+i,transform.matrix)
    }
  }
  return {group:root,heat}
}
