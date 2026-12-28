import type {CommunityTraining,DutyStaff} from './community'
import type { ExerciseTask } from './task'
import type { IndoorState } from './indoor'
import type { TrainingJourney } from './training'

export interface DrillIndex { id:string; name:string; status:string; created_at:string; elapsed_seconds:number; resident_count:number|null; score:Score|null }

export interface DrillEvent { id: string; sequence: number; event_type: string; actor: string; message: string; elapsed_seconds: number; payload?: { event_ids?: string[]; role?:string; task_id?:string; hazard_id?: string; x?: number; y?: number; target?: string; road_edge_id?: string; blocked_edge_id?: string; blocked_edge_name?: string; route_points?: Array<{ x: number; y: number }>; route_edge_ids?: string[]; severity?: string; impact?: { congested_before: number; congested_after: number; smoke_exposed_before: number; smoke_exposed_after: number; selected_count: number } } }

export type DrillTask = ExerciseTask

export interface Resident {
  fire_avoidance?:'retreating'|'waiting'|'escaping'
  walk_path?: Array<{x:number;y:number;height?:number}>
  assisted?:boolean; awaiting_escort?:boolean; rescue_holds?:string[]; map_group?:string; age?:number; needs_escort?:boolean; height?:number; indoor_stage?:string; building_id?:string; current_floor?:number; id: string; label: string; vulnerable: boolean; counted?: boolean; status: string; x: number; y: number; progress: number; exit?: 'north' | 'south'; behavior?: string; smoke_exposure?: number; congestion?: number; speed_factor?: number; route_points?: Array<{ x: number; y: number; height?: number }>; route_edge_ids?: string[]; route_reachable?: boolean; estimated_seconds?: number; remaining_seconds?: number }

export interface RoadEdge { id: string; name: string; start_node_id?:string;end_node_id?:string;start: { x: number; y: number }; end: { x: number; y: number }; width_meters: number; status: 'open' | 'restricted' | 'blocked'; blocked_by_event: boolean; risk_score: number; smoke_risk?: number; density_percent?: number; live_occupancy?: number; waiting_count?: number; capacity_persons?: number; flow_capacity_per_second?: number }

export interface Simulation { community?:CommunityTraining|null; fire: { intensity: number; smoke_radius: number; temperature: number; pedestrian_limits?:Array<{x:number;y:number;height:number;radius:number}>; sources?:Array<{hazard_id:string;origin:[number,number,number];intensity:number;smoke_radius:number}> }; environment: { response_staff?:DutyStaff[]; indoor?:IndoorState; south_lane: string; east_hydrant: string; visibility: number; blockages?: Array<{ x: number; y: number; target: string }> }; sensors: { temperature: number; smoke_ppm: number; alarm: boolean }; residents: Resident[]; road_network?: { nodes: Array<{ id: string; name: string; x: number; y: number; is_exit: boolean }>; edges: RoadEdge[] }; summary: { total: number; evacuated: number; moving: number; vulnerable: number; missing: number; smoke_exposed?: number; congested?: number; congested_edges?: number; critical_edge?: { id: string; name: string; density_percent: number; waiting_count: number } | null; north_load?: number; south_load?: number } }

export interface RobotTask { id: string; label: string; status: string; progress: number; route_edge_ids: string[]; route_points: Array<{ x: number; y: number }>; planned_duration_seconds: number; starts_at_seconds: number; ends_at_seconds: number }

export interface Robot { name: string; state: string; battery: number; x: number; y: number; current_task: string | null; route: string[]; reason: string; task_queue?: RobotTask[] }

export interface Score {
  metrics?: {response_roles?:string[];response_coverage?:number;max_queue_seconds?:number}
  total_score: number; details: Array<{ response?:{pending:string[];late:string[];on_time:string[];required:string[]}; event_ids?: string[]; name: string; score: number; max_score?: number; evidence: string; evidence_status?:'missing'|'recorded'|'not_recorded'; applicable?:boolean;scoring_version?:number;at_seconds?: number;time_basis?:'event'|'observation'|'occurrence'|'related_event';observed_at_seconds?:number;related_command_at_seconds?:number|null;affected_count?:number;occurrence_count?:number;occurrences?:Array<{resident_id:string;label:string;kind:string;at_seconds:number|null;location:string|null}> }>; recommendations: string[] }

export interface ParticipantMember { id: string; name: string; online: boolean; last_seen_at: string }

export interface Participant { role: string; name: string; ready: boolean; connected?: boolean; online_count?: number; registered_count?: number; members?: ParticipantMember[]; status?: string; last_action?: string | null; last_message?: string | null; last_seen_seconds?: number | null; action_count?: number }

export interface CommandOrigin { kind:'director'|'agent';plan_id:string|null;revision:number|null;step_id:string|null }
export interface CommandReceipt { vehicle_id?: string | null; id: string; kind: string; label: string; actor: string; origin?:CommandOrigin|null; submitted_at?: number; accepted_at: number; completed_at?: number | null; status: 'submitted' | 'accepted' | 'completed' | 'executing' | 'queued' | 'blocked' | 'paused' | 'superseded' | 'cancelled' | 'unfinished' | 'failed'; progress: number; reason: string; remaining_seconds: number | null; resident_ids: string[]; event_ids: string[]; score_before: number | null; score_after_acceptance: number | null; completed_count: number; selected_count: number; failure_code?: string | null }

export interface Drill {
  id: string
  scene_id?: string
  name: string
  status: string
  time_scale: number
  elapsed_seconds: number
  state_version?: string
  latest_event_sequence?: number
  engine_version?: number
  director_enabled?: boolean
  branch?: { source_name: string } | null
  journey?: TrainingJourney | null
  retraining?: { drill_id:string; score:number; focus?:{name:string;score:number;max_score:number} } | null
  commands?: CommandReceipt[]
  participants: Participant[]
  events: DrillEvent[]
  tasks: DrillTask[]
  robot: Robot | null
  score: Score | null
  score_preview: Score
  simulation: Simulation
}

export interface BranchPlan { strategy: string; name: string; evacuation_seconds: number | null; vulnerable_rescue_seconds: number | null; smoke_exposed: number; congested: number; unreachable: number; average_resident_route_units: number; projected_score: number }

export interface BranchComparison { at_seconds: number; projection_seconds: number; baseline: BranchPlan; alternative: BranchPlan; robots: { baseline: Robot | null; alternative: Robot | null }; worlds: { baseline: Simulation; alternative: Simulation }; improvement: { evacuation_seconds: number | null; vulnerable_rescue_seconds: number | null; smoke_exposed: number; score: number }; recommendation: string; disclaimer: string }

export type SpatialIntent =
  | { kind: 'vehicle'; vehicleId: string; targetNodeId?: string; command?: 'dispatch' | 'spray' | 'load' | 'handover'; residentId?: string; waterSourceId?: string }
  | { kind: 'road'; edgeId: string }
  | { kind: 'robot'; x: number; y: number; target: string }
  | { kind: 'residents'; residentIds: string[]; exit: 'north' | 'south'; action: 'evacuate' | 'priority_assist' }

export interface SpatialPreview {
  water_source?: { id:string; name:string; x:number; y:number }
  hose_length?: number
  hose_points?: Array<{x:number;y:number}>
  rescue_action?: 'spray' | 'load' | 'handover'
  kind: 'road' | 'robot' | 'residents' | 'vehicle'; can_apply: boolean; title?: string; notice: string
  expected_sequence: number
  context?: { x: number; y: number; target: string; road_edge_id?: string }
  route_points?: Array<{ x: number; y: number; height?: number }>; route_edge_ids?: string[]
  route_distance?: number; planned_duration_seconds?: number | null; queue_position?: number; risk_score?: number
  width_meters?: number; affected_residents?: number; affected_robot_tasks?: number
  exit?: 'north' | 'south'; action?: 'evacuate' | 'priority_assist'; residents?: Resident[]
  impact?: { congested_before: number; congested_after: number; smoke_exposed_before: number; smoke_exposed_after: number; forecast_horizon_seconds: number }
  score_impact?: { before: number; after: number; delta: number; note: string }
  intent: SpatialIntent
}

export interface Vehicle {
  motion_trace?: Array<{x:number;y:number;height:number;at_seconds:number}>
  id: string; name: string; kind: 'firetruck' | 'ambulance'; x: number; y: number
  heading_radians?: number
  state: 'idle' | 'moving' | 'blocked' | 'arrived' | 'yielding'; reason: string
  minimum_width: number; target_name: string; target_node_id: string | null
  mission_id: string | null; starts_at_seconds?: number; current_edge_id: string | null
  progress: number; remaining_seconds: number | null
  route_points: Array<{ x: number; y: number; edge_id?: string | null }>; route_edge_ids: string[]
  service?: RescueAction | null
  passenger?: { id: string; label: string; pickup_node_id: string } | null
  service_options?: Partial<Record<'spray' | 'handover', { can_apply: boolean; notice: string; duration_seconds: number; water_source?: WaterConnection; water_sources?: WaterConnection[] }>>
  rescue_actions?: RescueAction[]
  rescue_action_count?: number
}
export interface RescueAction {
  connection_position?: {x:number;y:number;height?:number}
  hose_points?: Array<{x:number;y:number}>
  hose_length?: number
  action_id: string; vehicle_id: string; action: 'spray' | 'load' | 'handover'; label: string
  status: 'executing' | 'completed' | 'cancelled'; progress: number; reason: string
  duration_seconds: number; remaining_seconds: number; starts_at_seconds: number; ends_at_seconds: number
  resident_id?: string; resident_label?: string; pickup_points?: Array<{ x: number; y: number }>
  approach_seconds?: number
  loading_position?: {x:number;y:number}; boarding_position?: {x:number;y:number}
  position?: { x: number; y: number }
  hazard_id?: string
  target_label?: string
  cooling?: boolean
  other_fires?: number
  target?: { x: number; y: number; height?:number }; water_source?: { id: string; name: string; x: number; y: number }
}
export interface WaterConnection {
  id:string; name:string; x:number; y:number; state?:'available'|'failed'
  can_connect?:boolean; notice?:string; hose_length?:number|null
}
export interface TransferCandidate { id: string; label: string; exit: string; eligible: boolean; reason: string }
export type EscortProgress = import('../three/helperPresentation').HelperState
export interface Simulation { helpers?: EscortProgress[]; community?:CommunityTraining|null; vehicles?: Vehicle[]; rescue_actions?: RescueAction[]; transfer_candidates?: TransferCandidate[]; patrol?: import('./patrol').SurveyProjection }

export interface ResponseStaff { id: string; name: string; source: string; state: string; resident_id?: string | null; participant_id?: string | null; responsible?: string | null; completed_count: number }
