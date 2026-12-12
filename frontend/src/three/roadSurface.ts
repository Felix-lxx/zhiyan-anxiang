/** Display metres shared by pavement, risk projection and vehicle anchoring. */
export const ROAD_SURFACE_Y = .008
export const ROAD_RISK_Y = .022
export const VEHICLE_GROUND_Y = ROAD_SURFACE_Y + .006

export function roadWidth(width:number) { return Math.max(.1,Number.isFinite(width)?width:.1) }

type Segment={start:{x:number;y:number};end:{x:number;y:number};width_meters:number}

export function roadDistance(p:{x:number;y:number},edge:Segment) {
  const {start:a,end:b}=edge
  const dx=b.x-a.x,dy=b.y-a.y
  const t=Math.max(0,Math.min(1,((p.x-a.x)*dx+(p.y-a.y)*dy)/(dx*dx+dy*dy||1)))
  return Math.hypot(p.x-a.x-t*dx,p.y-a.y-t*dy)
}

/** Find clear paint on each side independently. A shallow merge may have
 * a long overlap on one side, and an uninterrupted kerb on the other. */
export function markingSpan(edge:Segment,edges:Segment[],offset:number) {
  const dx=edge.end.x-edge.start.x,dy=edge.end.y-edge.start.y
  const length=Math.hypot(dx,dy)
  const count=Math.max(1,Math.ceil(length/.24))
  const inset=Math.min(length*.23,edge.width_meters*.65)
  const step=(length-2*inset)/count
  const point={x:0,y:0}
  let start=0,run=0,best=0
  for(let i=0;i<count;i++) {
    const t=inset+(i+.5)*step
    point.x=edge.start.x+(t*dx+offset*dy)/length
    point.y=edge.start.y+(t*dy-offset*dx)/length
    if(edges.some(o=>o!==edge && roadDistance(point,o)<o.width_meters/2+.4))run=0
    else run++
    if(run>best){best=run;start=i+1-run}
  }
  return {length:best*step,center:inset+(start+best/2)*step-length/2}
}
