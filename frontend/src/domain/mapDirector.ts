import type { SiteApproach, SurveyObject, SurveySite } from './patrol'
import type { Simulation } from './drill'

export interface XY { x:number; y:number }
export interface FireSample {
  hazard_id:string;origin:[number,number,number];intensity:number;smoke_radius:number
  flame_radius?:number;burn_radius?:number;burn_center?:[number,number,number];heat_seconds?:number
}
export interface MapHit extends XY {
  object_id?:string | null;floor?:number
  kind?:MapKind;break_type?:'power'|'road'
}
export interface MapView {
  gardens():Array<XY & {width:number;depth:number}>
  project(point:MapHit, height?:number):XY | null
  pick(clientX:number,clientY:number,groundOnly:boolean,tree?:boolean):MapHit | null
  home():void
  focus(point:MapHit):void
  zoom(scale:number):void
  observe(callback:()=>void):()=>void
  available():boolean
}

export const palette = {
  fire:{name:'起火',icon:'fire',color:'#cc481e'},
  elder:{name:'放老人',icon:'elder',color:'#1465ac'},
  block:{name:'封路',icon:'block',color:'#bb3448'},
  reopen:{name:'复通',icon:'route',color:'#007e63'},
  explosion:{name:'爆炸',icon:'burst',color:'#cf4321'},
  burnout:{name:'烧断',icon:'bolt',color:'#aa5b05'},
  collapse:{name:'楼栋坍塌',icon:'collapse',color:'#87523f'},
  tree_fire:{name:'树木着火',icon:'tree',color:'#b44913'},
  stampede:{name:'人群踩踏',icon:'people',color:'#824b9a'},
}
export const incidents = ['explosion','burnout','collapse','tree_fire','stampede'] as const
export type MapKind = keyof typeof palette
export interface Placement extends MapHit {
  kind:MapKind
  fire_type?:'debris'|'electrical'|'kitchen'|'charging'|'other'
  floor:number
  room_key:string|null
  count:number
  age:number
  needs_escort:boolean
  edge_ids:string[]
  at_s:number
  radius_m:number
  intensity:number
  break_type:'road'|'power'
}
export interface Incident extends MapHit {
  id:string
  kind:MapKind
  title:string
  location:string
  floor:number
  room_key:string|null
  origin:[number,number,number]
  radius_m:number
  affected_ids:string[]
  edge_ids:string[]
  task_id:string
  at_s:number
  break_type:'road'|'power'
  resolved:boolean
}
export interface EscapeRoute { building_id:string|null; exit_node_id:string; via_node_ids:string[] }
export interface InspectionTask { title:string; object_id:string|null; deadline_seconds:number }
export interface Layout {
  fire_source_type:'custom'
  placements:Placement[]
  escape_routes?:EscapeRoute[]
  inspection_tasks?:InspectionTask[]
  start_time:string
  wind_direction:string
  resident_count:number
  duty_staff_count:number
  auto_evacuate:boolean
  hydrant_status:'available'|'faulty'
  south_lane_status:'open'|'restricted'|'blocked'
  stair_width:number
}
export const newLayout=():Layout=>({
  fire_source_type:'custom',placements:[],escape_routes:[],inspection_tasks:[],start_time:'15:00',wind_direction:'微风',
  resident_count:12,duty_staff_count:4,auto_evacuate:true,hydrant_status:'available',
  south_lane_status:'open',stair_width:1.2,
})
export const makePlacement=(kind:MapKind):Placement=>({
  kind,x:0,y:0,object_id:null,floor:1,room_key:null,count:1,age:75,needs_escort:true,
  edge_ids:[],at_s:0,radius_m:8,intensity:18,break_type:'road',
})
export const isRoad=(p:Placement)=>p.kind==='block'||p.kind==='reopen'||(p.kind==='burnout'&&p.break_type==='road')
export const areaKind=(k:MapKind)=>['explosion','collapse','stampede'].includes(k)
export const fireKind=(k:MapKind)=>['explosion','tree_fire','fire'].includes(k)
export const canEnter=(p:Placement)=>p.kind==='fire'||p.kind==='elder'
export const roundM=(x:number)=>Math.round(x*10)/10
export const clock=(s:number)=>[Math.floor(s/60),s%60].map(n=>String(n).padStart(2,'0')).join(':')
export function title(p:Placement) {
  if(p.kind==='elder')return p.count+' 位老人'
  if(p.kind==='burnout')return p.break_type==='power'?'线路烧断':'道路烧断'
  if(p.kind==='block'||p.kind==='reopen')return palette[p.kind].name+' · '+p.edge_ids.length+' 段'
  return palette[p.kind].name
}
export function address(p:Placement,site:SurveySite) {
  if(p.edge_ids.length) {
    const edge=site.edges.find(e=>p.edge_ids.includes(e.id))
    return edge ? edge.name+(p.edge_ids.length>1?' 等':'') : '未匹配路段'
  }
  const obj=site.objects.find(o=>o.id===p.object_id)
  if(!obj)return '室外 ('+roundM(p.x)+', '+roundM(p.y)+')'
  if(!canEnter(p)||obj.type!=='building')return obj.name
  return obj.name+' '+p.floor+' 层 · '+(obj.rooms?.find(r=>r.key===p.room_key)?.label??'走廊')
}
export function atObject(point:XY,objects:SurveyObject[]) {
  return objects.find(o=>Math.abs(point.x-o.x)<=Math.max(o.width/2,.65)&&Math.abs(point.y-o.y)<=Math.max(o.depth/2,.65))
}
export function roomOrigin(p:Placement,site:SurveySite):[number,number,number] {
  const room=p.room_key?site.objects.find(o=>o.id===p.object_id)?.rooms?.find(r=>r.key===p.room_key):null
  return [room?.x??p.x,room?.y??p.y,0]
}

export function canStand(x:number,y:number,objects:SurveyObject[]) {
  return x>=0 && y>=0 && x<=100 && y<=100 && !objects.some(o=>o.type==='building' &&
    Math.abs(x-o.x)<=o.width*.5+.22 && Math.abs(y-o.y)<=o.depth*.5+.22)
}

/** Match the outdoor standing grid used when freezing a scene. A group clicked
 * near a corner or wall must stay on the map, including in the local preview. */
export function previewPeople(items:Placement[],site:SurveySite) {
  const taken=new Map<number,XY[]>()
  const gap=.48
  const key=(x:number,y:number)=>Math.floor(x/gap)*256+Math.floor(y/gap)
  function clear(p:XY) {
    const cell=key(p.x,p.y)
    for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++)
      if(taken.get(cell+i*256+j)?.some(q=>(q.x-p.x)**2+(q.y-p.y)**2<=gap**2))return false
    return true
  }
  let count=0
  return items.filter(p=>p.kind==='elder'&&!p.object_id).flatMap(p=>
    Array.from({length:p.count},(_,i)=>{
      let at:XY={x:p.x,y:p.y}
      for(let k=i;k<i+Math.min(1800,100+3*count);k++){
        const theta=k*Math.PI*(3-Math.sqrt(5)),radius=.57*Math.sqrt(k)
        const x=Number((p.x+Math.cos(theta)*radius).toFixed(3))
        const y=Number((p.y+Math.sin(theta)*radius).toFixed(3))
        if(clear({x,y})&&canStand(x,y,site.objects)){at={x,y};break}
      }
      const cell=key(at.x,at.y)
      const occupied=taken.get(cell)??[]
      occupied.push(at);taken.set(cell,occupied)
      return {...at,id:'preview-'+count,label:'老人 '+(++count),height:0,traits:['elder'],
        status:'waiting',indoor_stage:'outdoor',age:p.age,vulnerable:p.needs_escort}
    }))
}
export function roadSegments(site:SurveySite) {
  const nodes=new Map(site.nodes.map(n=>[n.id,n]))
  return site.edges.flatMap(e=>{
    const a=nodes.get(e.start_node_id),b=nodes.get(e.end_node_id)
    if(!a||!b)return []
    const dx=b.x-a.x,dy=b.y-a.y
    return [{...e,a,b,dx,dy,length2:dx*dx+dy*dy||1}]
  })
}
export type Segment=ReturnType<typeof roadSegments>[number]

/** Resample even a fast mouse stroke. Snap each sample to one centreline
 * so a tap at a junction doesn't close every connecting street. */
export function roadStroke(roads:Segment[],a:XY,b:XY,selected:Set<string>) {
  const samples=Math.max(1,Math.ceil(Math.hypot(a.x-b.x,a.y-b.y)/.65))
  let last:XY|undefined
  for(let i=0;i<=samples;i++){
    const x=a.x+(b.x-a.x)*i/samples,y=a.y+(b.y-a.y)*i/samples
    let best=Infinity,hit:Segment|undefined,spot:XY|undefined
    for(const e of roads){
      const t=Math.min(1,Math.max(0,((x-e.a.x)*e.dx+(y-e.a.y)*e.dy)/e.length2))
      const sx=e.a.x+e.dx*t,sy=e.a.y+e.dy*t
      const d=(x-sx)**2+(y-sy)**2
      if(d<best&&d<=(Math.max(1.7,e.width_meters/2+.65))**2) {
        best=d;hit=e;spot={x:roundM(sx),y:roundM(sy)}
      }
    }
    if(hit){selected.add(hit.id);last=spot}
  }
  return last
}

// Rebuild the same picker from the frozen drill, never the mutable community.
export interface DirectorSimulation extends Simulation {
  world?:{
    ignition_mode?:string
    scenario_contract?:{code:string}
    objects:SurveyObject[]
    map_incidents?:Incident[]
    map_schedule?:Array<{id:string;placement:Placement}>
  }
  spatial_network?:{nodes:Array<{name:string;floor:number;room_key?:string;building_id?:string}>;edges?:SiteApproach[]}
}
export function liveSite(sim:DirectorSimulation):SurveySite {
  const rooms=new Map<string,NonNullable<SurveyObject['rooms']>>()
  for(const n of sim.spatial_network?.nodes??[]){
    if(!n.room_key||n.floor!==1||!n.building_id)continue
    const list=rooms.get(n.building_id)??[]
    if(!list.some(r=>r.key===n.room_key))list.push({key:n.room_key,label:n.name.split('层').pop()||n.name})
    rooms.set(n.building_id,list)
  }
  const nodes=sim.road_network?.nodes??[]
  const id=(point:XY)=>nodes.find(n=>n.x===point.x&&n.y===point.y)?.id??''
  const walkways=sim.spatial_network?.edges?.filter(e=>e.id.startsWith('space:')&&
    (e.kind==='outdoor'||(e.kind==='assembly'&&/^assembly:(north|south)$/.test(e.end_node_id??''))))
  return {bounds_m:[100,100],nodes,walkways,objects:(sim.world?.objects??[]).map(o=>({...o,rooms:rooms.get(o.id)})),
    edges:(sim.road_network?.edges??[]).map(e=>({...e,start_node_id:e.start_node_id??id(e.start),end_node_id:e.end_node_id??id(e.end)}))}
}
