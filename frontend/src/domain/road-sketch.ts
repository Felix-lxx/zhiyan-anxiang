import type { RoadNode, RoadEdge, RoadEdgeStatus } from './map'

export interface Point { x:number; y:number }
export interface RoadGraph { nodes:RoadNode[]; edges:RoadEdge[] }
export interface RoadVersion extends RoadGraph { revision:string }
export interface RoadStyle { name:string; width_meters:number; status:RoadEdgeStatus }
export const distance = (a:Point,b:Point) => Math.hypot(a.x-b.x,a.y-b.y)
const clamp = (n:number) => Math.min(100,Math.max(0,n))
const point = (x:number,y:number):Point => ({ x:clamp(Math.round(x*1e6)/1e6), y:clamp(Math.round(y*1e6)/1e6) })
const along = (a:Point,b:Point,t:number) => point(a.x+t*(b.x-a.x), a.y+t*(b.y-a.y))
const epsilon = 1e-4
const junctionClearance = .4

function newId() {
  // Browsers on an HTTP classroom network may offer getRandomValues but not randomUUID.
  if (crypto.randomUUID) return crypto.randomUUID()
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 15) | 64
  bytes[8] = (bytes[8] & 63) | 128
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-')
}

export function copyGraph(graph:RoadGraph):RoadGraph {
  return {
    nodes:graph.nodes.map(({id,name,x,y,is_exit})=>({id,name,x,y,is_exit})),
    edges:graph.edges.map(({id,name,start_node_id,end_node_id,width_meters,status})=>({id,name,start_node_id,end_node_id,width_meters,status})),
  }
}
export function projectPoint(p:Point,a:Point,b:Point) {
  const dx=b.x-a.x, dy=b.y-a.y
  return along(a,b,Math.max(0,Math.min(1,((p.x-a.x)*dx+(p.y-a.y)*dy)/(dx*dx+dy*dy||1))))
}
function intersection(a:Point,b:Point,c:Point,d:Point) {
  const x=b.x-a.x,y=b.y-a.y,u=d.x-c.x,v=d.y-c.y
  const det=x*v-y*u
  if(Math.abs(det)<1e-8)return null
  const s=((c.x-a.x)*v-(c.y-a.y)*u)/det
  const t=((c.x-a.x)*y-(c.y-a.y)*x)/det
  return s>=-1e-7&&s<=1+1e-7&&t>=-1e-7&&t<=1+1e-7?along(a,b,s):null
}
export function simplifyStroke(points:Point[], tolerance=.85):Point[] {
  if(points.length<3)return points.slice()
  const keep=new Set([0,points.length-1]), pending=[[0,points.length-1]]
  while(pending.length) {
    const [lo,hi]=pending.pop()!
    let far=tolerance, cut=-1
    for(let i=lo+1;i<hi;i++){
      const d=distance(points[i],projectPoint(points[i],points[lo],points[hi]))
      if(d>far){cut=i;far=d}
    }
    if(cut>=0){keep.add(cut); pending.push([lo,cut],[cut,hi])}
  }
  return [...keep].sort((a,b)=>a-b).map(i=>points[i])
}
function nearestStreet(graph:RoadGraph, p:Point, radius:number) {
  let best=radius, target:Point|undefined
  const byId=new Map(graph.nodes.map(n=>[n.id,n]))
  for(const e of graph.edges){
    const a=byId.get(e.start_node_id),b=byId.get(e.end_node_id)
    if(!a||!b)continue
    const foot=projectPoint(p,a,b),d=distance(p,foot)
    if(d<best){best=d;target=foot}
  }
  return target
}
export function snapRoadPoint(graph:RoadGraph, p:Point, radius=1.8):Point {
  if (radius <= 0) return {x:clamp(p.x), y:clamp(p.y)}
  let best=radius, target:Point|undefined
  for(const n of graph.nodes){
    const d=distance(p,n)
    if(d<=best){best=d;target=n}
  }
  if(target)return point(target.x,target.y)
  // The perpendicular projection can be almost on an endpoint even when
  // the pointer itself was just outside its snap radius.
  const snapped=nearestStreet(graph,p,radius)??point(Math.round(p.x*2)/2,Math.round(p.y*2)/2)
  const close=graph.nodes.find(n=>distance(n,snapped)<Math.min(radius,junctionClearance))
  return close?point(close.x,close.y):snapped
}

function nodeAt(graph:RoadGraph, p:Point) {
  const existing=graph.nodes.find(n=>distance(n,p)<epsilon)
  if(existing)return existing
  let number=graph.nodes.length+1
  while(graph.nodes.some(n=>n.name==='路口 '+number))number++
  const node:RoadNode={id:newId(),name:'路口 '+number, ...point(p.x,p.y),is_exit:false}
  graph.nodes.push(node)
  return node
}
// Split the original street in place. Preserve its first ID, width and traffic status.
function splitAt(graph:RoadGraph, edge:RoadEdge, node:RoadNode) {
  if(edge.start_node_id===node.id||edge.end_node_id===node.id)return
  graph.edges.push({...edge,id:newId(),start_node_id:node.id})
  edge.end_node_id=node.id
}
export function placeJunction(graph:RoadGraph,p:Point,radius=1.8) {
  const node=nodeAt(graph,snapRoadPoint(graph,p,radius))
  const dict=new Map(graph.nodes.map(n=>[n.id,n]))
  for(const edge of graph.edges.slice()){
    const a=dict.get(edge.start_node_id)!,b=dict.get(edge.end_node_id)!
    if(distance(node,projectPoint(node,a,b))<epsilon)splitAt(graph,edge,node)
  }
  return node
}

// If a stroke just clips an existing junction, route through it instead of
// cutting a second tiny road next to it. Only the new stroke may bend.
function strokeBends(graph:RoadGraph, a:RoadNode, b:RoadNode) {
  const bends=graph.nodes.filter(n=>{
    const foot=projectPoint(n,a,b),offset=distance(n,foot)
    return offset>epsilon && offset<junctionClearance &&
      distance(a,foot)>=junctionClearance && distance(b,foot)>=junctionClearance
  })
  bends.sort((l,r)=>distance(a,projectPoint(l,a,b))-distance(a,projectPoint(r,a,b)))
  return [a,...bends,b]
}

function segmentCuts(graph:RoadGraph, a:RoadNode,b:RoadNode) {
  const dict=new Map(graph.nodes.map(n=>[n.id,n]))
  const shared:RoadEdge[]=[]
  const onSegment=(n:RoadNode)=>distance(n,projectPoint(n,a,b))<epsilon
  // Every geometric crossing is also a routable junction, including T junctions.
  for(const edge of graph.edges.slice()){
    const c=dict.get(edge.start_node_id)!,d=dict.get(edge.end_node_id)!
    if(onSegment(c)&&onSegment(d)){shared.push(edge);continue}
    const cross=intersection(a,b,c,d)
    if(cross)splitAt(graph,edge,nodeAt(graph,cross))
  }
  const cuts=graph.nodes.filter(onSegment).sort((l,r)=>distance(l,a)-distance(r,a))
  // A hand-entered graph can contain a spare node or a crossing inside an
  // existing street. Split the shared length from its end so each original
  // edge keeps its ID and traffic rules, even when retraced backwards.
  if(shared.length){
    const indices=new Map(cuts.map((n,i)=>[n.id,i]))
    for(const edge of shared){
      const from=indices.get(edge.start_node_id)!,to=indices.get(edge.end_node_id)!
      const step=Math.sign(to-from)
      for(let i=to-step;i!==from;i-=step)splitAt(graph,edge,cuts[i])
    }
  }
  return cuts
}

function join(graph:RoadGraph, a:RoadNode,b:RoadNode,style:RoadStyle, originalId?:string) {
  if(a.id===b.id)return 0
  const bends=strokeBends(graph,a,b)
  const cuts=[a]
  for(let i=1;i<bends.length;i++)
    cuts.push(...segmentCuts(graph,bends[i-1],bends[i]).slice(1))
  let count=0
  for(let i=1;i<cuts.length;i++){
    const from=cuts[i-1], to=cuts[i]
    if(graph.edges.some(e=>e.start_node_id===from.id&&e.end_node_id===to.id||e.start_node_id===to.id&&e.end_node_id===from.id)){
      if(originalId)throw new Error('移动后道路会重叠，请换个位置。')
      continue
    }
    // Add access nodes when drawing a long street. Moving an existing endpoint
    // must keep its incident links intact unless a crossing actually changed.
    const parts=originalId?1:Math.ceil(distance(from,to)/15)
    let last=from
    for(let j=1;j<=parts;j++){
      const end=j===parts?to:nodeAt(graph,along(from,to,j/parts))
      graph.edges.push({name:style.name,width_meters:style.width_meters,status:style.status,
        id:count===0&&originalId?originalId:newId(), start_node_id:last.id,end_node_id:end.id})
      last=end
      count++
    }
  }
  return count
}
export function sketchRoad(source:RoadGraph,points:Point[],style:RoadStyle) {
  if(points.length<2)throw new Error('请在地图上选择两个不同位置。')
  if(points.length>96)throw new Error('转折点过多，请分段绘制。')
  const graph=copyGraph(source)
  const first=placeJunction(graph,points[0])
  let last=first, added=0
  for(let i=1;i<points.length;i++) {
    const current=placeJunction(graph,points[i],i===points.length-1?1.8:.6)
    added+=join(graph,last,current,style)
    last=current
  }
  if(!added)throw new Error(last.id===first.id?'请把终点移远一点。':'这里已有道路，请选择其他位置。')
  return {graph,last,added}
}

export function moveJunction(source:RoadGraph,id:string,target:Point):RoadGraph {
  const graph=copyGraph(source), node=graph.nodes.find(n=>n.id===id)
  if(!node)throw new Error('路口已变化，请重新选择。')
  const links=graph.edges.filter(e=>e.start_node_id===id||e.end_node_id===id)
  graph.edges=graph.edges.filter(e=>!links.includes(e))
  // Snap against other streets only. The old incident roads must not pull
  // a dragged node back to its former position.
  const position=nearestStreet(graph,target,junctionClearance)??snapRoadPoint(graph,target,0)
  if(graph.nodes.some(n=>n.id!==id&&distance(n,position)<junctionClearance))throw new Error('路口过近，请移开一点或用连线连接。')
  Object.assign(node,position)
  const junction=placeJunction(graph,node,0)
  for(const edge of links) {
    const other=graph.nodes.find(n=>n.id===(edge.start_node_id===id?edge.end_node_id:edge.start_node_id))!
    if(!join(graph,edge.start_node_id===id?junction:other,edge.start_node_id===id?other:junction,edge,edge.id))
      throw new Error('移动后道路会重叠，请换个位置。')
  }
  return graph
}

// Preview uses the same graph and avoids closures. No straight fallback across a gap.
export function shortestPath(graph:RoadGraph, from:string,to:string,blocked:Set<string>=new Set()) {
  const nodes=new Map(graph.nodes.map(n=>[n.id,n]))
  const adj=new Map(graph.nodes.map(n=>[n.id,[] as string[]]))
  for(const edge of graph.edges){
    if(edge.status==='blocked'||blocked.has(edge.id))continue
    const start=adj.get(edge.start_node_id),end=adj.get(edge.end_node_id)
    if(!start||!end)continue
    start.push(edge.end_node_id)
    end.push(edge.start_node_id)
  }
  if(!nodes.has(from)||!nodes.has(to))return []
  const costs=new Map([[from,0]]),previous=new Map<string,string>(),pending=new Set([from])
  while(pending.size){
    const id=[...pending].reduce((a,b)=>costs.get(a)!<=costs.get(b)!?a:b)
    pending.delete(id)
    if(id===to)break
    for(const next of adj.get(id)??[]){
      const cost=costs.get(id)!+distance(nodes.get(id)!,nodes.get(next)!)
      if(cost<(costs.get(next)??Infinity)){ costs.set(next,cost); previous.set(next,id); pending.add(next) }
    }
  }
  if(!costs.has(to))return []
  const path=[nodes.get(to)!]
  while(path[0].id!==from)path.unshift(nodes.get(previous.get(path[0].id)!)!)
  return path
}
