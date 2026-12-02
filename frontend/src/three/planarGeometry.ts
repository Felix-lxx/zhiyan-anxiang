import * as THREE from 'three'

export interface PlanPoint {x:number;y:number}
const EPSILON=1e-8
const cross=(a:PlanPoint,b:PlanPoint,p:PlanPoint)=>(b.x-a.x)*(p.y-a.y)-(b.y-a.y)*(p.x-a.x)
export const polygonArea=(polygon:PlanPoint[])=>polygon.reduce((sum,a,i)=>{const b=polygon[(i+1)%polygon.length]!;return sum+a.x*b.y-b.x*a.y},0)/2

function clip(polygon:PlanPoint[],a:PlanPoint,b:PlanPoint,inside:boolean):PlanPoint[] {
  const result:PlanPoint[]=[],sign=inside?1:-1
  for(let i=0;i<polygon.length;i++){
    const p=polygon[i]!,q=polygon[(i+1)%polygon.length]!,dp=cross(a,b,p)*sign,dq=cross(a,b,q)*sign
    if(dp>=-EPSILON)result.push(p)
    if((dp>EPSILON&&dq<-EPSILON)||(dp<-EPSILON&&dq>EPSILON)){
      const t=dp/(dp-dq);result.push({x:p.x+(q.x-p.x)*t,y:p.y+(q.y-p.y)*t})
    }
  }
  return result
}

/** Subtract a convex footprint without filling its void or joining separate surfaces. */
export function subtractPolygon(polygon:PlanPoint[],cutter:PlanPoint[]):PlanPoint[][] {
  const outside:PlanPoint[][]=[],boundary=polygonArea(cutter)<0?[...cutter].reverse():cutter
  let remaining=polygon
  for(let i=0;i<boundary.length&&remaining.length>=3;i++){
    const a=boundary[i]!,b=boundary[(i+1)%boundary.length]!,piece=clip(remaining,a,b,false)
    if(piece.length>=3&&Math.abs(polygonArea(piece))>EPSILON)outside.push(piece)
    remaining=clip(remaining,a,b,true)
  }
  return outside
}

/** Partition the union into convex, non-overlapping faces for a seam-free deck. */
export function unionPolygons(footprints:PlanPoint[][]):PlanPoint[][] {
  const accepted:Array<{polygon:PlanPoint[];minX:number;maxX:number;minY:number;maxY:number}>=[],result:PlanPoint[][]=[]
  for(const original of footprints){
    if(original.length<3||original.some(p=>!Number.isFinite(p.x)||!Number.isFinite(p.y))||Math.abs(polygonArea(original))<=EPSILON)continue
    const polygon=polygonArea(original)<0?[...original].reverse():original
    const bounds={minX:Math.min(...polygon.map(p=>p.x)),maxX:Math.max(...polygon.map(p=>p.x)),
      minY:Math.min(...polygon.map(p=>p.y)),maxY:Math.max(...polygon.map(p=>p.y))}
    let pieces=[polygon]
    for(const previous of accepted){
      if(bounds.maxX<=previous.minX||bounds.minX>=previous.maxX||bounds.maxY<=previous.minY||bounds.minY>=previous.maxY)continue
      pieces=pieces.flatMap(piece=>subtractPolygon(piece,previous.polygon))
      if(!pieces.length)break
    }
    result.push(...pieces);accepted.push({polygon,...bounds})
  }
  return result
}

export function convexHull(points:PlanPoint[]):PlanPoint[] {
  const sorted=[...new Map(points.map(p=>[`${p.x}:${p.y}`,p])).values()].sort((a,b)=>a.x-b.x||a.y-b.y)
  const half=(values:PlanPoint[])=>{const result:PlanPoint[]=[];for(const p of values){while(result.length>1&&cross(result[result.length-2]!,result[result.length-1]!,p)<=EPSILON)result.pop();result.push(p)}return result}
  return [...half(sorted).slice(0,-1),...half([...sorted].reverse()).slice(0,-1)]
}

/** Shared finish scale, independent of each cut slab's size and rotation. */
export function alignPlanarTexture(mesh:THREE.Mesh,metersPerRepeat=3){
  mesh.updateWorldMatrix(true,false)
  const positions=mesh.geometry.getAttribute('position'),uv=new Float32Array(positions.count*2),point=new THREE.Vector3()
  for(let i=0;i<positions.count;i++){
    point.fromBufferAttribute(positions,i).applyMatrix4(mesh.matrixWorld)
    uv[i*2]=point.x/metersPerRepeat;uv[i*2+1]=point.z/metersPerRepeat
  }
  mesh.geometry.setAttribute('uv',new THREE.BufferAttribute(uv,2))
}
