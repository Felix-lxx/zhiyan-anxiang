import * as THREE from 'three'
import { convexHull, subtractPolygon, unionPolygons, alignPlanarTexture, type PlanPoint } from './planarGeometry'
import type { Passage, FloorRect } from './indoorGeometry'

export interface FloorPassage extends Passage {start_node_id?:string;end_node_id?:string}

/** Rail ends must not occupy a real lateral corridor into a stair landing. */
export function sideEntryClearance(edge:FloorPassage,atStart:boolean,passages:FloorPassage[]):number {
  const p=atStart?edge.start:edge.end,id=atStart?edge.start_node_id:edge.end_node_id
  const run=Math.hypot(edge.end.x-edge.start.x,edge.end.y-edge.start.y)
  if(run<.01)return 0
  let clearance=0
  for(const other of passages){
    if(other.kind==='stairs')continue
    const meetsStart=id?other.start_node_id===id:other.start.x===p.x&&other.start.y===p.y&&other.start.height===p.height
    const meetsEnd=id?other.end_node_id===id:other.end.x===p.x&&other.end.y===p.y&&other.end.height===p.height
    if(!meetsStart&&!meetsEnd)continue
    const next=meetsStart?other.end:other.start,length=Math.hypot(next.x-p.x,next.y-p.y)
    if(Math.abs(next.height-p.height)>=.005||length<=.01)continue
    const sine=Math.abs((next.x-p.x)*(edge.end.y-edge.start.y)-(next.y-p.y)*(edge.end.x-edge.start.x))/(length*run)
    if(sine<=.3)continue
    const cosine=Math.abs((next.x-p.x)*(edge.end.x-edge.start.x)+(next.y-p.y)*(edge.end.y-edge.start.y))/(length*run)
    // Reserve the complete crossing envelope, not just its centre line. Oblique
    // approaches need extra run before a guard can safely return to the stair edge.
    clearance=Math.max(clearance,(Math.max(.64,other.width_meters)/2+(edge.width_meters/2+.06)*cosine)/sine+.04)
  }
  return clearance
}

function strip(a:PlanPoint,b:PlanPoint,width:number):PlanPoint[] {
  const dx=b.x-a.x,dy=b.y-a.y,length=Math.hypot(dx,dy)
  if(length<1e-5)return []
  const nx=-dy/length*width/2,ny=dx/length*width/2
  return [{x:a.x+nx,y:a.y+ny},{x:a.x-nx,y:a.y-ny},{x:b.x-nx,y:b.y-ny},{x:b.x+nx,y:b.y+ny}]
}

/** Fill only real horizontal connections and shared landings, never a lower stairwell. */
export function floorConnectionPolygons(passages:FloorPassage[],height:number,finished:FloorRect[]):PlanPoint[][] {
  const polygons:PlanPoint[][]=[],mouths=new Map<string,PlanPoint[]>(),voids:PlanPoint[][]=[]
  for(const edge of passages){
    const {start:a,end:b}=edge,width=edge.width_meters,dx=b.x-a.x,dy=b.y-a.y,length=Math.hypot(dx,dy)
    if(![a.x,a.y,a.height,b.x,b.y,b.height,width].every(Number.isFinite)||width<=0||length<1e-5)continue
    if(Math.abs(a.height-height)<.005&&Math.abs(b.height-height)<.005)polygons.push(strip(a,b,width))
    for(const [p,id] of [[a,edge.start_node_id],[b,edge.end_node_id]] as const){
      if(Math.abs(p.height-height)>.005)continue
      const key=id?`id:${id}`:`xy:${p.x.toFixed(5)}:${p.y.toFixed(5)}:${height}`
      const tips=mouths.get(key)??[]
      tips.push({x:p.x-dy/length*width/2,y:p.y+dx/length*width/2},{x:p.x+dy/length*width/2,y:p.y-dx/length*width/2})
      mouths.set(key,tips)
    }
    if(edge.kind==='stairs'&&Math.abs(a.height-b.height)>.05){
      const [low,high]=a.height<b.height?[a,b]:[b,a],ux=(high.x-low.x)/length,uy=(high.y-low.y)/length
      if(height>low.height+.05&&height<=high.height+.005){
        // The authored flight has a 24cm landing. Keep that landing, but never
        // cover descending treads with an upper-floor connector or junction cap.
        voids.push(strip({x:low.x-ux*.12,y:low.y-uy*.12},{x:high.x-ux*.12,y:high.y-uy*.12},width+.07))
      }
    }
  }
  for(const tips of mouths.values())if(tips.length>=4){const hull=convexHull(tips);if(hull.length>=3)polygons.push(hull)}
  let result=unionPolygons(polygons)
  for(const zone of finished){
    if(![zone.x,zone.y,zone.width,zone.depth].every(Number.isFinite)||zone.width<=0||zone.depth<=0)continue
    const {x,y,width,depth}=zone
    const cutter=[{x:x-width/2,y:y-depth/2},{x:x+width/2,y:y-depth/2},{x:x+width/2,y:y+depth/2},{x:x-width/2,y:y+depth/2}]
    result=result.flatMap(polygon=>subtractPolygon(polygon,cutter))
  }
  for(const shaft of voids)result=result.flatMap(polygon=>subtractPolygon(polygon,shaft))
  return result
}

export function createFloorConnections(polygons:PlanPoint[][],height:number,material:THREE.Material,metersPerRepeat=3):THREE.Mesh {
  const shapes=polygons.map(polygon=>new THREE.Shape(polygon.map(p=>new THREE.Vector2(p.x,-p.y))))
  const geometry=new THREE.ExtrudeGeometry(shapes,{depth:.12,bevelEnabled:false,steps:1})
  geometry.rotateX(-Math.PI/2)
  const mesh=new THREE.Mesh(geometry,material);mesh.name='continuous-floor-connections'
  mesh.position.y=height-.12;mesh.receiveShadow=true;alignPlanarTexture(mesh,metersPerRepeat)
  return mesh
}
