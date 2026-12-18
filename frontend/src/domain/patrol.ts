export type PointM = [number, number]
export interface SurveyObject {id:string;name:string;type:string;x:number;y:number;width:number;depth:number}
export interface SurveySite {
  bounds_m:PointM
  objects:SurveyObject[]
  nodes: Array<{id:string;name:string;x:number;y:number;is_exit:boolean}>
  edges: Array<{id:string;name:string;start_node_id:string;end_node_id:string;status:string;width_meters:number}>
}
export interface SurveySample {
  at:number;sequence:number;sensor_xy_m:PointM;radius_m:number;fov_deg:number;heading_deg:number
  visible_polygon_xy_m?:PointM[];target_xy_m?:PointM;first_intersection_xy_m?:PointM|null
  first_blocker_id?:string|null;consecutive_hits?:number;required_hits:number;distance_m?:number;reason?:string
}
export interface SurveyProjection {
  bounds_m:PointM;state:'ready'|'surveying'|'detected'|'resolved'|'ignited'|'undetermined'
  deadline_s:number;covered_m2:number;eligible_m2:number|null;coverage:Array<[number,number]>
  sensor_xy_m:PointM;heading_deg:number;target_xy_m:PointM|null;route:Array<{xy:PointM;at:number;node_id:string}>
  route_revision:number;detected_s:number|null;ignited_s:number|null;last_sample:SurveySample|null;samples:SurveySample[]
  objects?:SurveyObject[]
}

export const surveyLabels = {ready:'等待开演',surveying:'正在巡检',detected:'已发现，等待核验',
  resolved:'已人工核验',ignited:'超时起火',undetermined:'提前结束，结果未定'} satisfies Record<SurveyProjection['state'],string>
