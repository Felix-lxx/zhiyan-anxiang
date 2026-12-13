export interface AccountProfile {
  username: string
  role: string
  display_name: string
  organization: string
  job_title: string
  duty_area: string
  duty_shift: '' | '白班' | '夜班' | '轮班' | '机动值班'
  drill_role: '' | '演练总控/导演' | '应急指挥人员' | '物业/网格员' | '居民代表'
  default_community_id: string | null
  text_size: 'comfortable' | 'large'
  reduced_motion: boolean
  revision: number
  updated_at: string | null
  authentication_mode: 'account_session' | 'development_legacy'
}
export interface AccountActivity {
  community_count: number; drill_count: number; completed_count: number; unfinished_count: number
  recent: { id: string; scene_id: string; community_id: string; community_name: string; name: string; status: string; created_at: string; score: number | null }[]
}

export interface AuthSessionInfo {
  id: string
  current: boolean
  status: 'active' | 'revoked' | 'expired'
  created_at: string
  last_used_at: string
  expires_at: string
}
