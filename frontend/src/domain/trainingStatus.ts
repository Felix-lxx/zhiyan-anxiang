import type { Drill, DrillEvent, Resident, Score, Vehicle } from './drill'
import type { TrainingAction } from './training'
import type { SurveyProjection } from './patrol'

export function surveyBeforeIgnition(patrol?:SurveyProjection) {
  return Boolean(patrol && patrol.state !== 'ignited' && !patrol.hazards?.some(h => h.state === 'ignited'))
}

/** Every consumer reads one drill snapshot. Never infer evacuation from an order,
 * or fire control from the score, an acknowledgement, or a completed task. */
export function statusOfTraining(drill: Drill) {
  const { simulation: sim, tasks } = drill
  const { total, evacuated: arrived } = sim.summary
  const counted = sim.residents.filter(p => p.status === 'evacuated' && p.counted).length
  const verified = tasks.filter(task => task.status === 'completed').length
  const overdue = tasks.filter(task => task.status !== 'completed' && task.overdue).length
  const late = tasks.filter(task => task.status === 'completed' && task.completed_on_time === false).length
  // Fixed scenes can have a nonzero initial fire model in the briefing.
  const ready = drill.status === 'ready'
  const intensity = sim.fire?.intensity
  const sources = sim.fire?.sources ?? []
  const burning = sources.filter(source => source.intensity > 0).length
  const active = !ready && (burning > 0 || intensity > 0)
  const known = Number.isFinite(intensity) && intensity >= 0 &&
    sources.every(source => Number.isFinite(source.intensity) && source.intensity >= 0)
  const survey = sim.patrol
  const recorded = Boolean(sources.length || survey?.state === 'ignited' ||
    survey?.hazards?.some(h => h.state === 'ignited') || drill.events.some(e => e.event_type === 'fire.ignited'))
  const noFireDrill = Boolean(survey && !ready && !recorded && !active &&
    !drill.events.some(e => e.event_type === 'robot.alarm_confirmed'))
  const scene = (sim as {world?:{ignition_mode?:string; parameters?:{fire_source_type?:string}}}).world
  const fixed = ['kitchen', 'charging_shed'].includes(scene?.parameters?.fire_source_type ?? '') &&
    scene?.ignition_mode !== 'map' && scene?.ignition_mode !== 'patrol_timeout'
  const fireText = ready ? '尚未开演' :
    active ? (burning > 1 ? burning + ' 处仍有火情' : '仍有火情') +
      (known && intensity > 0 ? ' · 指数 ' + intensity : '') :
    !known ? '火势待核对' :
    noFireDrill ? survey?.state === 'resolved' ? '已核验，未起火' : '未起火，巡检未完成' :
    recorded || fixed ? '仿真火焰已熄灭' : '未记录活动火情'
  const rows = [
    {icon: 'users', label:'人员撤离', value: noFireDrill ? '未触发疏散' : total ? arrived + ' / ' + total + ' 人到场' : '本场无居民',
      attention: !ready && !noFireDrill && arrived < total},
    {icon: 'rollcall', label:'集合清点', value:noFireDrill ? '无需集合清点' : total ? counted + ' / ' + total + ' 人已清点' : '无须清点',
      attention: !ready && !noFireDrill && counted < total},
    {icon: 'tasks', label:'任务核验', value:tasks.length ? verified + ' / ' + tasks.length + ' 项已核验' : '尚无责任任务',
      attention: !ready && verified < tasks.length},
    {icon: 'fire', label:'火情控制', value:fireText, attention:!ready && (active || !known)},
  ]
  return { total, arrived, counted, verified, overdue, late, rows, active, known, fireText, noFireDrill }
}

export function nextStepForTraining(drill: Drill): string {
  const s = statusOfTraining(drill)
  const sim = drill.simulation
  if (s.noFireDrill) {
    if (sim.patrol?.state === 'resolved') return '保持路线与时限一致，比较两轮发现和人工核验用时。'
    if (sim.patrol?.state === 'detected' || sim.patrol?.hazards?.some(h => h.state === 'detected'))
      return '复查已发现的隐患，比较发现至提交核验回执的用时。'
    return '回看采样与遮挡，调整巡检路线后比较限时发现数量。'
  }
  const checks = drill.journey?.completion.checks ?? []
  if (checks.some(row => row.id.startsWith('transfer-')) || sim.vehicles?.some(v => v.passenger))
    return '核对救护车装载与移交回执，复训时跟踪乘员直至移交。'
  if (checks.some(row => row.id === 'alarm')) return sim.environment?.indoor
    ? '回看起火楼层的烟感记录，复训时等到报警确认再核对任务。'
    : '回看巡检车的到位与采样记录，复训时核对报警确认时刻。'
  if (checks.some(row => row.id === 'incident')) return '复训时在地图上布置事件，核对触发位置和责任任务。'
  const scheduled = checks.some(row => row.id === 'schedule')
  if (scheduled && !firstAlarm(drill.events)) return '先核对首个定时事件的触发时刻，复训时跟进对应任务。'
  const missing = sim.residents.find(p => p.status === 'missing')
  if (missing) return '回看' + missing.label + '最后出现的位置，比较两轮搜索与会合用时。'
  if (sim.residents.some(p => p.status !== 'evacuated' && p.vulnerable))
    return '核对重点人员接应和会合时刻，比较两轮最后一人到场用时。'
  if (s.arrived < s.total) return '复查未到场人员的通道与放行记录，比较两轮到场和暴露人数。'
  if (s.arrived > s.counted) return '逐人核对到场与清点回执，比较两轮未清点人数。'
  if (scheduled) return '核对未触发的定时事件，复训时等最后一项处置完成再结束。'
  if (s.overdue || s.late) return '回看超时任务的接收、到位和核验时刻，比较两轮按时核验项数。'
  if (s.verified < drill.tasks.length) return '核对责任任务的接收、到位和结果证据，比较两轮核验项数。'
  const loss = drill.score?.details[firstLoss(drill.score)]
  if (loss?.name === '烟气与失联控制') {
    const first = loss.occurrences?.[0]
    return first
      ? '回看' + first.label + (first.location ? '在' + first.location : '') +
        (first.kind === 'missing' ? '失联前的路线，比较两轮搜索用时。' : '暴露前的路线，比较两轮暴露人数。')
      : '复查人员路线与放行时刻，比较两轮的暴露和失联人数。'
  }
  if (loss?.name === '感知与响应') {
    if (sim.patrol && drill.events.some(e => e.event_type === 'fire.ignited')) {
      const discovered = new Set(drill.events.filter(e => e.event_type === 'hazard.detected').map(e => e.payload?.hazard_id))
      if (drill.events.some(e => e.event_type === 'fire.ignited' && !discovered.has(e.payload?.hazard_id)))
        return '回看巡检车路线和漏检点，复训时比较限时发现数量。'
    }
    const roles = responseGaps(drill)
    return roles.length ? '报警后 30 秒内核对' + roles.join('、') + '的回执，比较两轮响应覆盖率。'
      : '回看报警与首次回执，复训时比较两者的时间差。'
  }
  if (loss?.name === '决策效率') return '检查排队最久的通道，调整分流后比较最后到场时间。'
  if (s.active) return sim.environment?.indoor ? '对照房门、燃气和疏散记录，比较两轮人员暴露情况。'
    : '核对车辆到场和喷水回执，比较两轮结束时的火势。'
  if (!s.known) return '先核对本场火情记录，再比较两轮处置结果。'
  return loss ? '复查“' + loss.name + '”的关联事件，比较两轮得分。' : '保持场景条件一致，比较两轮到场和核验用时。'
}

export function responseGaps(drill:Drill) {
  const frozen = drill.score?.details.find(item=>item.name==='感知与响应')?.response
  if (frozen) return [...frozen.pending,...frozen.late]
  const alarm = firstAlarm(drill.events)
  if (!alarm) return []
  const acknowledgements = drill.events.filter(e=>e.event_type==='participant.acknowledge' &&
    e.elapsed_seconds>=alarm.elapsed_seconds && e.elapsed_seconds<=alarm.elapsed_seconds+30)
  const covered = new Set(acknowledgements.map(e=>e.payload?.role ?? e.actor))
  const roles = drill.score?.metrics?.response_roles ?? drill.journey?.response?.required
  if (!roles || (acknowledgements.length && acknowledgements.every(e=>!e.payload?.role && !roles.includes(e.actor)))) return []
  return roles.filter(role=>!covered.has(role))
}

function firstAlarm(events: DrillEvent[]) {
  return events.reduce<DrillEvent|undefined>((first,e) =>
    e.event_type === 'robot.alarm_confirmed' && (!first || e.sequence < first.sequence) ? e : first,
  undefined)
}

/** Older frozen scores may index only the alarm or only the final submission.
 * Join the recorded history for navigation, without changing the score. */
export function scoreReferences(row:Score['details'][number]|undefined, events:DrillEvent[]) {
  if (!row) return []
  const ids = new Set(row.event_ids??[])
  const alarm = firstAlarm(events)
  return events.filter(e=>ids.has(e.id) ||
    (row.name==='感知与响应' && alarm && (e.id===alarm.id ||
      (e.event_type==='participant.acknowledge' && e.elapsed_seconds>=alarm.elapsed_seconds))) ||
    (row.name==='按时核验处置' &&
      ['task.overdue','task.accepted','task.arrived','task.action_reported','task.released','task.completed'].includes(e.event_type)))
    .sort((a,b) => a.sequence - b.sequence)
}

export function firstLoss(score:Score) {
  return score.details.findIndex(row => row.applicable !== false && row.max_score != null && row.score < row.max_score)
}

export function dispatchStatus(vehicle:Vehicle) {
  const service = vehicle.service
  if (service) {
    if (service.status === 'completed') return service.label + '已完成'
    if (service.status === 'cancelled') return service.label + '已停止'
    if (service.progress >= 1) return service.label + ' · 待完成回执'
    if (service.cooling) return '火点已压制 · 冷却中'
    return service.label + ' · ' + Math.floor(service.progress * 100) + '%'
  }
  if (vehicle.state === 'blocked') return '受阻 · 可重算路线'
  if (vehicle.state === 'yielding') return vehicle.progress > 0 ? '途中让行 · 等待人员通过' : '等待人员通过后出发'
  if (vehicle.state === 'moving') return '已出发 · ' + (vehicle.target_name || '前往目标') +
    (vehicle.remaining_seconds != null && vehicle.remaining_seconds > 0 ? ' · 预计还需 ' + Math.ceil(vehicle.remaining_seconds) + ' 秒' : '')
  if (vehicle.passenger) return (vehicle.state === 'arrived' ? '已到场 · ' : '') + vehicle.passenger.label + ' 已上车 · 待移交'
  if (vehicle.state === 'arrived') return '已到场 · ' + (vehicle.target_name || '查看处置')
  return '待命'
}

export function personProgress(person:Resident, helper?: NonNullable<Drill['simulation']['helpers']>[number]) {
  if (person.status === 'evacuated') return person.counted ? '已到场，已清点' : '已到场，待清点'
  if (helper?.state === 'completed' || helper?.state === 'cancelled') helper = undefined
  const actor = helper?.staff_name ? helper.staff_name + ' · ' : ''
  if (person.rescue_holds?.length) return '等待现场救助核验'
  if (person.status === 'missing') {
    if (helper?.fire_avoidance === 'waiting') return actor + '搜索通道有明火'
    if (helper?.state === 'blocked') return actor + '搜索路线受阻'
    return helper?.state === 'approaching' ? actor + '正在搜索' : '失联，待搜索'
  }
  if (person.fire_avoidance==='waiting') return '明火阻断，等待改道或火势受控'
  if (person.fire_avoidance==='retreating') return '前方起火，正在退回路口'
  if (person.fire_avoidance==='escaping') return '正在远离火点'
  if (helper?.fire_avoidance) return actor + (helper.fire_avoidance==='waiting' ? '接应通道有明火' : '避开明火中')
  if (helper?.state === 'blocked') return actor + '接应路线受阻'
  if (helper?.state === 'approaching') return actor + '前往会合'
  if (person.route_reachable === false) return '路线受阻，需改道'
  if (helper?.state === 'escorting' || person.assisted) return actor + '已会合，护送中'
  if (person.awaiting_escort || person.needs_escort) return '等待接应'
  return person.behavior || '等待撤离'
}

export function navigation(kind:TrainingAction['kind'], label:string, target_id:string|null=null):TrainingAction {
  return { id:kind, kind, label, target_id, detail:'', severity:'normal' }
}
