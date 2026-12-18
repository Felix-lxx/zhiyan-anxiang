import type {ResponsibilityView} from './agent'

export interface GoalReview {
  version:number;fingerprint:string;at_seconds:number;event_sequence:number
  scope:{road_assumption?:string;road_constraints?:Array<{id:string;name:string;status:string}>;household_ids?:string[];priority_household_ids?:string[];floors:number[];forbidden_exits:string[];priority_assist:boolean;robot_broadcast:boolean;completion:string}
  contract:{household_ids?:string[];priority_household_ids?:string[];include_case_tasks:boolean;task_ids:string[];vehicle_suppression:boolean}
  summary:{total:number;priority:number;building_name:string;objective_label:string}
  warnings:string[];notice:string;responsibilities:ResponsibilityView
  model_notice?:string
  interpretation?:{building_id:string|null;exit_preference:'north'|'south'|'balanced';priority_assist:boolean}
}
