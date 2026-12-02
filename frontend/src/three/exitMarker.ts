import * as THREE from 'three'
import {ROAD_SURFACE_Y} from './roadSurface'

interface Point {x:number;y:number}
interface Road {start:Point;end:Point;width_meters:number}
interface Solid extends Point {width:number;depth:number}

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
