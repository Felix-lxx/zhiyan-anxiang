import { doorPortal } from './indoorGeometry'

export interface DoorwayNode {id:string;x:number;y:number;height:number;floor:number;building_id?:string;kind:string;width?:number;depth?:number;door_aperture_width?:number}
interface DoorwayEdge {id:string;start_node_id?:string;end_node_id?:string;width_meters:number}
export interface DwellingDoorways {id:string;label:string;building_id:string;floor:number;door_id:string;kitchen_door_id:string}

/** Keep the kitchen open to its vestibule in 3D. Both controls still exist in
 * the simulation. A plan with only one door must keep its sole entrance. */
export function renderedDoorways<T extends {id:string}>(doors:T[],dwellings:DwellingDoorways[]=[]){
  const ids=new Set(doors.map(door=>door.id))
  const partitions=new Set(dwellings
    .filter(unit=>unit.door_id!==unit.kitchen_door_id && ids.has(unit.door_id))
    .map(unit=>unit.kitchen_door_id))
  return doors.filter(door=>!partitions.has(door.id))
}

/** Room/occupant nodes are not proof of a physical door. Draw declared portals only. */
export function declaredDoorways(nodes:DoorwayNode[],edges:DoorwayEdge[],dwellings:DwellingDoorways[],representedIds:Set<string>){
  const lookup=new Map(nodes.map(node=>[node.id,node])),links=new Map(edges.map(edge=>[edge.id,edge]))
  const seen=new Set<string>(),result:Array<{id:string;label:string;kind:'kitchen'|'apartment_entry';buildingId:string;floor:number;height:number;x:number;y:number;width:number;rotation:number}>=[]
  for(const dwelling of dwellings)for(const [id,kind] of [[dwelling.kitchen_door_id,'kitchen'],[dwelling.door_id,'apartment_entry']] as const){
    if(representedIds.has(id))continue
    const edge=links.get(id),room=edge?.start_node_id?lookup.get(edge.start_node_id):undefined,other=edge?.end_node_id?lookup.get(edge.end_node_id):undefined
    if(!edge||!room||!other||!room.width||!room.depth||room.width<=0||room.depth<=0||!Number.isFinite(edge.width_meters)||edge.width_meters<=0||
      room.building_id!==dwelling.building_id||room.floor!==dwelling.floor||Math.abs(room.height-other.height)>.005)continue
    const portal=doorPortal({...room,width:room.width,depth:room.depth},other,room.door_aperture_width??edge.width_meters)
    if(![portal.x,portal.y,portal.width,portal.rotation,room.height].every(Number.isFinite))continue
    const key=[dwelling.building_id,dwelling.floor,...[room.height,portal.x,portal.y,Math.sin(portal.rotation*2),Math.cos(portal.rotation*2)].map(value=>Math.round(value*1e5))].join(':')
    if(seen.has(key))continue
    seen.add(key)
    result.push({id,label:dwelling.label+(kind==='kitchen'?'厨房门':'入户门'),kind,buildingId:dwelling.building_id,
      floor:dwelling.floor,height:room.height,x:portal.x,y:portal.y,width:portal.width,rotation:portal.rotation})
  }
  return result
}
