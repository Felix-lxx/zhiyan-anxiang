import type { MapObjectType, RoadNode } from './map'
import type { MapKind, Placement } from './mapDirector'
import { distance, shortestPath, type RoadGraph } from './road-sketch'
import type { SurveyObject, SurveySite } from './patrol'

export const steps = ['社区地图','人员与疏散','火情与封路','任务与突发','校验与发布'] as const
export type Tool = MapObjectType | Exclude<MapKind,'reopen'> | 'junction' | 'brush' | 'connect' | 'escape' | 'gate'
export const tools:Record<Tool, [string,string,string]> = {
  building:['住宅楼','building','#35627a'], charging_shed:['充电棚','bolt','#995f12'],
  micro_fire_station:['消防站','truck','#a63e32'], fire_hydrant:['消火栓','hydrant','#b64036'],
  road:['道路标记','route','#47685c'], fire_lane:['消防通道','truck','#956125'],
  junction:['连放路口','junction','#2f655a'],brush:['画道路','pencil','#28554f'],connect:['连接两点','route','#28554f'],
  elder:['老人','elder','#296496'],exit:['出口标记','door','#186345'],gate:['疏散出口','door','#156651'],
  assembly_point:['集合点','people','#725487'],escape:['疏散路线','route','#24736a'],
  fire:['起火点','fire','#b13b24'],block:['封路','block','#a23836'],explosion:['爆炸','burst','#ba4822'],
  tree_fire:['树木起火','tree','#8b5019'],collapse:['楼栋坍塌','collapse','#8d5332'],
  stampede:['人群踩踏','people','#703b74'],burnout:['线路烧断','bolt','#a14637'],
}
export const shelves:{title:string; items:Tool[]}[][] = [
  [{title:'建筑与设施',items:['building','charging_shed','fire_hydrant','micro_fire_station']},
   {title:'道路',items:['junction','brush','connect','fire_lane']}],
  [{title:'人员与出口',items:['elder','gate','assembly_point','escape']}],
  [{title:'起始险情',items:['fire','block']}],
  [{title:'定时事件',items:['fire','explosion','burnout','tree_fire','collapse','stampede']}],
  [],
]
export const fireNames={debris:'路面堆积物起火',electrical:'电路起火',kitchen:'厨房起火',charging:'充电棚起火',other:'其他起火'}
export function placementName(p:Placement) {
  if(p.kind==='elder')return p.count+' 位老人'
  if(p.kind==='fire'&&p.fire_type)return fireNames[p.fire_type]
  if(p.kind==='burnout'&&p.break_type==='road')return '道路烧断'
  return p.kind==='reopen'?'复通':tools[p.kind][0]
}
export function roadExits(graph:RoadGraph) {
  const linked=new Set(graph.edges.flatMap(e=>[e.start_node_id,e.end_node_id]))
  const exits=graph.nodes.filter(n=>n.is_exit&&linked.has(n.id)).sort((a,b)=>a.y-b.y||a.x-b.x)
  return exits.length>2?[exits[0],exits[exits.length-1]]:exits
}
export function routeLine(graph:RoadGraph, ids:string[], blocked:Set<string>):RoadNode[] {
  const path:RoadNode[]=[]
  for(let i=1;i<ids.length;i++){
    const leg=shortestPath(graph,ids[i-1],ids[i],blocked)
    if(!leg.length)return []
    path.push(...(i===1?leg:leg.slice(1)))
  }
  return path
}
export function buildingOnRoad(building:SurveyObject, graph:RoadGraph) {
  const nodes=new Map(graph.nodes.map(n=>[n.id,n]))
  return graph.edges.find(e=>{
    const a=nodes.get(e.start_node_id),b=nodes.get(e.end_node_id)
    if(!a||!b)return false
    let near=0,far=1
    for(const axis of ['x','y'] as const){
      const half=((axis==='x'?building.width:building.depth)+e.width_meters)/2-.00001
      const d=b[axis]-a[axis], offset=building[axis]-a[axis]
      if(!d){ if(Math.abs(offset)>half)return false; continue }
      const lo=(offset-half)/d,hi=(offset+half)/d
      near=Math.max(near,Math.min(lo,hi));far=Math.min(far,Math.max(lo,hi))
      if(near>far)return false
    }
    return true
  })
}
export function nearbyNode(nodes:RoadNode[], p:{x:number;y:number}, radius=3) {
  return nodes.filter(n=>distance(n,p)<=radius).sort((a,b)=>distance(a,p)-distance(b,p))[0]
}


// Walk only the access segments supplied by the simulator. A disconnected door
// must never be drawn as a straight shortcut to a road or assembly point.
export function walkingPreview(site:SurveySite, graph:RoadGraph, homeId:string|null, ids:string[], closed:Set<string>) {
  const paths:string[]=[]
  const walk=site.walkways??[]
  const byStart=new Map(walk.filter(e=>e.start_node_id).map(e=>[e.start_node_id,e]))
  const junctions=new Set(site.nodes.map(n=>n.id))
  const gates=new Set(site.nodes.filter(n=>n.is_exit).map(n=>n.id))
  const homes=site.objects.filter(o=>o.type==='building'&&(!homeId||o.id===homeId))
  const chain=(id:string|undefined)=>{
    const points:{x:number;y:number}[]=[]
    const visited=new Set<string>()
    while(id&&!visited.has(id)){
      visited.add(id)
      const edge=byStart.get(id)
      if(!edge)break
      if(!points.length)points.push(edge.start)
      points.push(edge.end)
      id=edge.end_node_id
      if(id&&junctions.has(id))break
    }
    return {points,id}
  }
  const destination=ids[ids.length-1]
  const arrival=gates.has(destination)?chain(destination).points.slice(1):[]
  let blocked=false
  for(const home of homes){
    const door=walk.find(e=>e.kind==='outdoor'&&Math.abs(e.start.x-home.x)<.001&&Math.abs(e.start.y-home.y-home.depth/2-.3)<.001)
    const access=chain(door?.start_node_id)
    if(!access.id||!junctions.has(access.id))continue
    const road=routeLine(graph,[access.id,...ids],closed)
    if(!road.length){blocked=true;continue}
    const points=[...access.points,...road.slice(1),...arrival]
    paths.push(points.map(p=>p.x+','+p.y).join(' '))
  }
  return {paths,blocked}
}
