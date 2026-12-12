import { ShapeUtils, Vector2 } from 'three'
import { polygonArea, type PlanPoint } from './planarGeometry'
import type { VisualRoad } from './roadVisuals'

const key=(p:PlanPoint)=>Math.round(p.x*1e5)+','+Math.round(p.y*1e5)
const point=(p:PlanPoint)=>new Vector2(p.x,p.y)

/** The union contains T-junctions where one face ends at the middle of
 * another face's edge. Split there before cancelling opposite segments. */
function boundaries(faces:PlanPoint[][]) {
  const vertices=new Map(faces.flat().map(p=>[key(p),point(p)]))
  const segments=new Map<string,[Vector2,Vector2]>()
  for (const face of faces) for (let i=0;i<face.length;i++) {
    const a=point(face[i]!),b=point(face[(i+1)%face.length]!)
    const axis=b.clone().sub(a)
    const length=axis.length()
    if (length<1e-5) continue
    axis.normalize()
    const stops=[{p:a,t:0},{p:b,t:length}]
    for (const p of vertices.values()) {
      const x=p.x-a.x,y=p.y-a.y
      const t=x*axis.x+y*axis.y
      if (t>1e-5 && t<length-1e-5 && Math.abs(x*axis.y-y*axis.x)<1e-5) stops.push({p,t})
    }
    stops.sort((l,r)=>l.t-r.t)
    for(let j=1;j<stops.length;j++) {
      const p=stops[j-1]!.p,q=stops[j]!.p
      const u=key(p),v=key(q)
      if(u!==v && !segments.delete(v+'>'+u))segments.set(u+'>'+v,[p,q])
    }
  }
  const links=new Map<string,Vector2>()
  for(const [a,b] of segments.values()){
    if(links.has(key(a)))return [] // Point contacts need the original triangulation.
    links.set(key(a),b)
  }
  const loops:Vector2[][]=[]
  while(links.size) {
    const start=links.keys().next().value!
    const loop:Vector2[]=[]
    let next=start
    do {
      const p=links.get(next)
      if(!p)return []
      loop.push(p)
      links.delete(next)
      next=key(p)
    } while(next!==start)
    const corners=loop.filter((p,i)=>{
      const a=loop[(i+loop.length-1)%loop.length]!,b=loop[(i+1)%loop.length]!
      return Math.abs(p.clone().sub(a).normalize().cross(b.clone().sub(p).normalize()))>1e-5
    })
    if(corners.length>=3)loops.push(corners)
  }
  return loops
}

function inside(p:Vector2,loop:Vector2[]) {
  let hit=false
  for(let i=0;i<loop.length;i++){
    const a=loop[i]!,b=loop[(i+1)%loop.length]!
    if((a.y>p.y)!==(b.y>p.y) && p.x<(b.x-a.x)*(p.y-a.y)/(b.y-a.y)+a.x)hit=!hit
  }
  return hit
}

/** Only round bends near shared nodes. A dead end keeps its full width
 * and an unconnected crossing remains just the union of the two strips. */
export function roadContours(faces:PlanPoint[][],edges:VisualRoad[]) {
  const nodes=new Map<string,{p:Vector2;reach:number;count:number}>()
  for(const edge of edges)for(const p of [edge.start,edge.end]){
    const id=p.id??key(p)
    const node=nodes.get(id)??{p:point(p),reach:0,count:0}
    node.count++
    node.reach=Math.max(node.reach,edge.width_meters*1.12)
    nodes.set(id,node)
  }
  const bends=[...nodes.values()].filter(n=>n.count>1)
  const loops=boundaries(faces).map(loop=>loop.flatMap((p,i)=>{
    if(!bends.some(n=>n.p.distanceTo(p)<=n.reach))return [p]
    const left=loop[(i+loop.length-1)%loop.length]!.clone().sub(p)
    const right=loop[(i+1)%loop.length]!.clone().sub(p)
    const cut=Math.min(2.65,left.length()*.41,right.length()*.41)
    if(cut<.08)return [p]
    left.setLength(cut)
    right.setLength(cut)
    const steps=Math.max(3,Math.ceil(cut*4))
    return Array.from({length:steps+1},(_,j)=>{
      const t=j/steps
      return p.clone().addScaledVector(left,(1-t)**2).addScaledVector(right,t*t)
    })
  }))
  const triangles:Vector2[][]=[]
  const holes=loops.filter(loop=>polygonArea(loop)<0)
  for(const outer of loops.filter(loop=>polygonArea(loop)>0)){
    const islands=holes.filter(hole=>inside(hole[0]!,outer))
    const points=outer.concat(...islands)
    for (const indices of ShapeUtils.triangulateShape(outer,islands)) {
      triangles.push(indices.map(i=>points[i]!))
    }
  }
  // A degenerate custom layout must never drop the original asphalt deck.
  const expected=loops.reduce((a,loop)=>a+polygonArea(loop),0)
  const actual=triangles.reduce((a,tri)=>a+polygonArea(tri),0)
  if(!triangles.length||Math.abs(expected-actual)>.001)return {loops:[],triangles:faces}
  return {loops,triangles}
}
