export type PointM = [number, number]
export interface SurveyObject {floors?:number;rooms?:Array<{key:string;label:string;x?:number;y?:number}>;id:string;name:string;type:string;x:number;y:number;width:number;depth:number;entry?:{x:number;y:number}}
export interface SiteApproach {
  id:string;kind:string;width_meters:number;start_node_id?:string;end_node_id?:string
  start:{x:number;y:number;height:number};end:{x:number;y:number;height:number}
}
export interface SurveySite {
  bounds_m:PointM
  walkways?:SiteApproach[]
  objects:SurveyObject[]
  nodes: Array<{id:string;name:string;x:number;y:number;is_exit:boolean}>
  edges: Array<{id:string;name:string;start_node_id:string;end_node_id:string;status:string;width_meters:number}>
}
export type Obstacle={left:number;right:number;top:number;bottom:number;height:number}
export type SurveyFrame={xy:PointM;at:number;node_id:string;edge_id?:string}
export interface SurveyVehicle {
  robot_id:string;sensor_xy_m:PointM;heading_deg:number;speed_mps?:number;automatic?:boolean;route_notice?:string|null
  route:SurveyFrame[];route_revision:number;last_sample:SurveySample|null;visible_polygon_xy_m?:PointM[]
}
export interface SurveySample {
  robot_id?:string;hazard_id?:string;counting?:boolean;accuracy?:string;signal_source?:string;hit?:boolean;observations?:SurveySample[]
  at:number;sequence:number;sensor_xy_m:PointM;radius_m:number;fov_deg:number;heading_deg:number
  visible_polygon_xy_m?:PointM[];target_xy_m?:PointM;first_intersection_xy_m?:PointM|null
  first_blocker_id?:string|null;consecutive_hits?:number;required_hits:number;distance_m?:number;reason?:string
}
export interface SurveyProjection {
  vehicles?:SurveyVehicle[];solids?:Obstacle[];vehicle_occlusion?:boolean;coverage_age?:Array<Array<[number,number]>>
  hazards?:Array<{id:string;type?:string;target_xy_m:PointM|null;state:SurveyProjection['state'];deadline_s:number;detected_s:number|null;ignited_s:number|null;response_due_s?:number|null;accuracy?:string}>
  radius_m?:number;fov_deg?:number;required_hits?:number;speed_mps?:number;sample_period_s?:number;route_notice?:string|null
  response_due_s?:number|null;strategy?:string;automatic?:boolean;sensor_active?:boolean;accuracy?:string;blind_m2?:number
  bounds_m:PointM;state:'ready'|'surveying'|'detected'|'resolved'|'ignited'|'undetermined'
  deadline_s:number;covered_m2:number;eligible_m2:number|null;coverage:Array<[number,number]>
  sensor_xy_m:PointM;heading_deg:number;target_xy_m:PointM|null;route:Array<{xy:PointM;at:number;node_id:string}>
  route_revision:number;detected_s:number|null;ignited_s:number|null;last_sample:SurveySample|null;samples:SurveySample[]
  objects?:SurveyObject[]
}

export const surveyLabels = {ready:'等待开演',surveying:'正在巡检',detected:'已发现，等待核验',
  resolved:'已人工核验',ignited:'超时起火',undetermined:'提前结束，结果未定'} satisfies Record<SurveyProjection['state'],string>

export interface InstructorEvidence extends SurveyProjection {drill_id:string;at_seconds:number}
export function observationAt(sample:SurveySample,hazardId?:string){
  const match=sample.observations?.find(item=>item.hazard_id===hazardId)
  return match?{...sample,...match}:sample
}

/** Private readings never replace live vehicle positions, roads or timestamps. */
export function attachEvidence(current:SurveyProjection|undefined,report:InstructorEvidence|null,
  drillId:string,at:number,hazardId?:string):SurveyProjection|null{
  if(!current||!report||report.drill_id!==drillId||report.at_seconds!==at||
     report.last_sample?.sequence!==current.last_sample?.sequence||report.state!==current.state||
     report.route_revision!==current.route_revision)return null
  const vehicles=current.vehicles?.map(car=>{
    const sample=report.vehicles?.find(item=>item.robot_id===car.robot_id)?.last_sample
    return sample&&sample.sequence===car.last_sample?.sequence?{...car,last_sample:observationAt(sample,hazardId)}:car
  })
  return {...current,vehicles,hazards:report.hazards,samples:report.samples,target_xy_m:report.target_xy_m,
    last_sample:report.last_sample?observationAt(report.last_sample,hazardId):null}
}

export const reasonLabels:Record<string,string>={
  hit:'命中',occluded:'视线被遮挡',out_of_range:'超出量程',out_of_view:'超出视场',signal_missing:'信号中断',latent:'潜伏期'
}
export const hazardLabels:Record<string,string>={
  electrical:'电气故障',battery:'电池异常',debris:'杂物堆积',charging_shed:'车棚报警',kitchen:'室内厨房'
}

/** A map-only viewport for setup. Zero effects, no actors, no sensor observations.
 * The camera anchor is the centre of the map, never a synthetic ignition.
 */
export function surveyMapView(site:SurveySite,start_time:string,closures:string[]){
  const byId=new Map(site.nodes.map(node=>[node.id,node]))
  const xy=(node:{x:number;y:number})=>({x:node.x,y:node.y})
  const objects=site.objects.map(o=>{
    const distance=(p:{x:number;y:number})=>(o.x-p.x)**2+(o.y-p.y)**2
    const nearest=site.nodes.reduce<{x:number;y:number}>((a,b)=>distance(a)<distance(b)?a:b,site.nodes[0]??o)
    return {...o,floors:o.floors??1,entry:o.entry??xy(nearest)}
  })
  const edges=site.edges.flatMap(e=>{
    const a=byId.get(e.start_node_id),b=byId.get(e.end_node_id)
    return a&&b?[{...e,start:xy(a),end:xy(b),status:closures.includes(e.id)?'blocked':e.status,
      blocked_by_event:false,risk_score:0}]:[]
  })
  return {map_only:true,world:{objects,parameters:{start_time},fire_origin:{x:site.bounds_m[0]/2,y:site.bounds_m[1]/2}},
    road_network:{nodes:site.nodes,edges},residents:[],environment:{},fire:{intensity:0,smoke_radius:0},sensors:{},
    summary:{total:0,evacuated:0,moving:0,vulnerable:0}}
}
