import * as THREE from 'three'
import {ROAD_SURFACE_Y} from './roadSurface'

interface Point {x:number;y:number}
interface Road {start:Point;end:Point;width_meters:number}
interface Solid extends Point {width:number;depth:number}

function orientedRect(center:Point, right:Point, forward:Point, halfWidth:number, halfDepth:number) {
  return [[-1,-1],[1,-1],[1,1],[-1,1]].map(([sx,sy])=>({
    x:center.x+sx!*right.x*halfWidth+sy!*forward.x*halfDepth,
    y:center.y+sx!*right.y*halfWidth+sy!*forward.y*halfDepth,
  }))
}

function intersects(left:Point[], right:Point[]) {
  for (const polygon of [left,right]) for (const index of [0,1]) {
    const a=polygon[index]!,b=polygon[index+1]!, dx=b.x-a.x,dy=b.y-a.y
    const projection=(shape:Point[])=>shape.map(point=>point.x*dy-point.y*dx)
    const first=projection(left),second=projection(right)
    if (Math.max(...first)<Math.min(...second)||Math.max(...second)<Math.min(...first)) return false
  }
  return true
}

export function fitDetailedExit(model:THREE.Group, marker:THREE.Group, roads:Road[], solids:Solid[]) {
  model.scale.x=marker.userData.clearOpening/8.2
  model.updateMatrixWorld(true)
  const angle=marker.rotation.y, right={x:Math.cos(angle),y:-Math.sin(angle)}, forward={x:Math.sin(angle),y:Math.cos(angle)}
  const ground=roads.flatMap(road=>{
    const length=Math.hypot(road.end.x-road.start.x,road.end.y-road.start.y)
    if(length<.001)return []
    const direction={x:(road.end.x-road.start.x)/length,y:(road.end.y-road.start.y)/length}
    return [orientedRect({x:(road.start.x+road.end.x)/2,y:(road.start.y+road.end.y)/2},
      {x:direction.y,y:-direction.x},direction,road.width_meters/2+.15,length/2+.15)]
  })
  const buildings=solids.map(solid=>orientedRect(solid,{x:1,y:0},{x:0,y:1},solid.width/2+.1,solid.depth/2+.1))
  let safe=true
  model.traverse(part=>{
    if(!safe || !(part instanceof THREE.Mesh))return
    const bounds=new THREE.Box3().setFromObject(part,true)
    if(bounds.isEmpty())return
    const centre=bounds.getCenter(new THREE.Vector3()), extent=bounds.getSize(new THREE.Vector3())
    const position={x:marker.position.x+50+right.x*centre.x+forward.x*centre.z,
      y:marker.position.z+50+right.y*centre.x+forward.y*centre.z}
    const shape=orientedRect(position,right,forward,extent.x/2,extent.z/2)
    // gltfpack keeps the semantic tag on the parent of a quantized mesh.
    let owner:THREE.Object3D|null=part
    while(owner && owner!==model && owner.userData.road_surface!==true)owner=owner.parent
    const onRoad=owner?.userData.road_surface===true && bounds.min.y>=-.001 && bounds.max.y<=.055
    safe=!buildings.some(building=>intersects(shape,building)) &&
      (onRoad || bounds.min.y>=marker.userData.clearHeight-.002 || !ground.some(lane=>intersects(shape,lane)))
  })
  return safe
}

function distanceToRoad(p:Point,road:Road){
  const dx=road.end.x-road.start.x,dy=road.end.y-road.start.y,length=dx*dx+dy*dy
  const t=length>1e-8?Math.max(0,Math.min(1,((p.x-road.start.x)*dx+(p.y-road.start.y)*dy)/length)):0
  return Math.hypot(p.x-road.start.x-dx*t,p.y-road.start.y-dy*t)
}

/** Wayfinding is outside the carriageway; a narrow decorative arch is not a gate. */
export function createExitMarker(anchor:Point,roads:Road[],solids:Solid[]=[]){
  const group=new THREE.Group();group.name='clearance-aware-exit'
  const incident=roads.filter(r=>Math.min(Math.hypot(r.start.x-anchor.x,r.start.y-anchor.y),Math.hypot(r.end.x-anchor.x,r.end.y-anchor.y))<.05)
    .sort((a,b)=>b.width_meters-a.width_meters)
  const road=incident[0],other=road?(Math.hypot(road.start.x-anchor.x,road.start.y-anchor.y)<.05?road.end:road.start):undefined
  const length=other?Math.hypot(other.x-anchor.x,other.y-anchor.y):0
  const dx=length>.001?(other!.x-anchor.x)/length:0,dy=length>.001?(other!.y-anchor.y)/length:1
  const width=road?.width_meters??10,halfOpening=Math.max(width/2+.55,4.1),postHalf=.125
  const paint=new THREE.MeshStandardMaterial({color:0x70a393,roughness:.65,emissive:0x194c42,emissiveIntensity:.25})
  const safe=(p:Point)=>roads.every(r=>distanceToRoad(p,r)>r.width_meters/2+.45)&&
    solids.every(s=>Math.abs(p.x-s.x)>s.width/2+.35||Math.abs(p.y-s.y)>s.depth/2+.35)
  const positions=[-1,1].map(side=>({x:anchor.x+side*dy*(halfOpening+postHalf),y:anchor.y-side*dx*(halfOpening+postHalf)}))
  const portal=Boolean(road)&&positions.every(safe)
  if(portal){
    for(const side of [-1,1]){
      const post=new THREE.Mesh(new THREE.BoxGeometry(.25,5.35,.25),paint)
      post.name='exit-roadside-post';post.position.set(side*(halfOpening+postHalf),5.35/2,0);post.castShadow=true;group.add(post)
    }
    const beam=new THREE.Mesh(new THREE.BoxGeometry((halfOpening+.25)*2,.22,.25),paint)
    beam.name='exit-overhead-beam';beam.position.y=5.35;beam.castShadow=true;group.add(beam)
  }
  const threshold=new THREE.Mesh(new THREE.PlaneGeometry(width,.24),new THREE.MeshBasicMaterial({color:0xb5d6c1,transparent:true,opacity:.65,depthWrite:false}))
  threshold.name='exit-painted-threshold';threshold.rotation.x=-Math.PI/2;threshold.position.y=ROAD_SURFACE_Y+.003;group.add(threshold)
  group.position.set(anchor.x-50,0,anchor.y-50);group.rotation.y=Math.atan2(dx,dy)
  group.userData.clearOpening=halfOpening*2;group.userData.clearHeight=5.24;group.userData.portal=portal
  return {group,materials:[paint]}
}
