import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import ts from 'typescript'

const source = readFileSync(new URL('../src/domain/trainingStatus.ts', import.meta.url), 'utf8')
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext },
})
const {
  surveyBeforeIgnition, statusOfTraining, nextStepForTraining, firstLoss, responseGaps, scoreReferences, dispatchStatus, personProgress,
} = await import('data:text/javascript;base64,' + Buffer.from(outputText).toString('base64'))

const event = (sequence, event_type, elapsed_seconds, payload = {}) =>
  ({ id: 'e' + sequence, sequence, event_type, elapsed_seconds, payload, actor: '总控' })

function drill(simulation = {}, extra = {}) {
  return {
    status: 'ended', events: [], tasks: [], score: { total_score: 100, details: [] },
    simulation: {
      residents: [], summary: { total: 0, evacuated: 0 }, fire: { intensity: 0 }, ...simulation,
    },
    ...extra,
  }
}

test('the briefing does not report a fire or overdue evacuation from a preset initial state', () => {
  const result = statusOfTraining(drill({
    fire: { intensity: 18 }, summary: { total: 8, evacuated: 0 },
  }, { status: 'ready', tasks: [{ status: 'waiting' }] }))
  assert.equal(result.fireText, '尚未开演')
  assert.equal(result.active, false)
  assert.ok(result.rows.every(row => !row.attention))
})

test('arrivals, confirmed headcount, verified tasks and active fires are independent of score', () => {
  const input = drill({
    residents: [
      { status: 'evacuated', counted: true }, { status: 'evacuated' }, { status: 'moving', counted: true },
    ],
    summary: { total: 3, evacuated: 2 },
    fire: { intensity: 90, sources: [{ intensity: 0 }, { intensity: 50 }, { intensity: 90 }] },
  }, { tasks: [
    { status: 'completed', completed_on_time: false, overdue: true },
    { status: 'verifying', overdue: true }, { status: 'pending' },
  ] })
  const { rows, arrived, counted, verified, overdue, late } = statusOfTraining(input)
  assert.deepEqual([arrived, counted, verified, overdue, late], [2, 1, 1, 1, 1])
  assert.deepEqual(rows.map(row => row.label), ['人员撤离', '集合清点', '任务核验', '火情控制'])
  assert.match(rows[3].value, /2 处仍有火情/)
  assert.equal(rows[3].attention, true)
})

test('a completed kitchen drill can retain fire and must not recommend exterior spray', () => {
  const input = drill({
    residents: [{ status: 'evacuated', counted: true }], summary: { total: 1, evacuated: 1 },
    fire: { intensity: 100 }, environment: { indoor: {} },
  }, { tasks: [{ status: 'completed' }] })
  assert.deepEqual(statusOfTraining(input).rows.map(row => row.attention), [false, false, false, true])
  assert.match(nextStepForTraining(input), /房门/)
  assert.doesNotMatch(nextStepForTraining(input), /喷水/)
})

test('unknown historical values, no ignition and a confirmed suppression stay distinct', () => {
  const world = { parameters: { fire_source_type: 'charging_shed' } }
  for (const fire of [undefined, { intensity: null }, { intensity: 0, sources: [{}] }]) {
    const result = statusOfTraining(drill({ world, fire }))
    assert.equal(result.known, false)
    assert.equal(result.fireText, '火势待核对')
  }
  assert.match(statusOfTraining(drill({ world })).fireText, /已熄灭/)
  assert.match(statusOfTraining(drill({ world: { ...world, ignition_mode: 'map' } })).fireText, /未记录/)
  const map = drill({}, { events: [event(1, 'fire.ignited', 12)] })
  assert.match(statusOfTraining(map).fireText, /已熄灭/)
  const mixed = statusOfTraining(drill({ fire: { intensity: 0, sources: [{ intensity: 7 }] } }))
  assert.equal(mixed.active, true)
  assert.doesNotMatch(mixed.fireText, /已熄灭|指数 0/)
})

test('successful and interrupted surveys recommend survey work, never evacuation of uninvolved residents', () => {
  for (const state of ['resolved', 'detected', 'undetermined']) {
    const input = drill({
      patrol: { state }, residents: [{ vulnerable: true }], summary: { total: 1, evacuated: 0 },
    })
    const result = statusOfTraining(input)
    assert.equal(result.noFireDrill, true)
    assert.equal(result.rows[0].attention, false)
    assert.match(result.fireText, state === 'resolved' ? /已核验/ : /巡检未完成/)
    assert.doesNotMatch(nextStepForTraining(input), /接应|到场|撤离/)
  }
})

test('a separate missed hazard triggers emergency feedback even after a successful detection', () => {
  const input = drill({ patrol: { state: 'ignited' } }, {
    events: [event(1, 'hazard.detected', 5, { hazard_id: 'a' }), event(2, 'fire.ignited', 30, { hazard_id: 'b' })],
    score: { details: [{ name: '感知与响应', score: 5, max_score: 10 }] },
  })
  assert.equal(statusOfTraining(input).noFireDrill, false)
  assert.match(nextStepForTraining(input), /漏检点/)
})

test('a missing handover, untriggered event and delayed verification lead to different retraining actions', () => {
  assert.match(nextStepForTraining(drill({ vehicles: [{ passenger: { label: '甲' } }] })), /移交/)
  const journey = { completion: { checks: [{ id: 'schedule' }] } }
  assert.match(nextStepForTraining(drill({}, { journey })), /定时事件/)
  assert.match(nextStepForTraining(drill({}, { tasks: [{ status: 'completed', completed_on_time: false }] })), /超时/)
})

test('ending before the first incident points back to detection or setup, not a later task', () => {
  const ended = (id, environment = {}) => drill({
    summary: { total: 1, evacuated: 0 }, residents: [{ vulnerable: true }], environment,
  }, { journey: { completion: { checks: [{ id }] } } })
  assert.match(nextStepForTraining(ended('alarm')), /巡检车/)
  assert.match(nextStepForTraining(ended('alarm', { indoor: {} })), /烟感/)
  assert.match(nextStepForTraining(ended('incident')), /布置事件/)
  assert.match(nextStepForTraining(ended('schedule')), /首个定时事件/)
})

test('legacy response evidence includes the alarm and later receipts in sequence, without altering the score', () => {
  const events = [
    event(1, 'participant.acknowledge', 1, { role: '甲' }), event(2, 'robot.alarm_confirmed', 10),
    event(3, 'participant.acknowledge', 40, { role: '乙' }), event(4, 'participant.acknowledge', 41, { role: '丙' }),
    event(5, 'command.accepted', 41),
  ].reverse()
  const row = { name: '感知与响应', event_ids: ['e2'] }
  assert.deepEqual(scoreReferences(row, events).map(e => e.id), ['e2', 'e3', 'e4'])
  assert.deepEqual(row.event_ids, ['e2'])
  assert.equal(events[0].id, 'e5')
  const input = drill({}, { events, score: { details: [row], metrics: { response_roles: ['甲', '乙', '丙'] } } })
  assert.deepEqual(responseGaps(input), ['甲', '丙'])
  row.response = { pending: ['丁'], late: ['戊'] }
  assert.deepEqual(responseGaps(input), ['丁', '戊'])
})

test('legacy verification and timeout evidence is clickable without unrelated receipts', () => {
  const events = ['task.accepted', 'task.arrived', 'task.overdue', 'task.action_reported', 'task.completed', 'robot.arrived']
    .map((kind, i) => event(i + 1, kind, i * 10))
  const row = { name: '按时核验处置', score: 12, max_score: 20, event_ids: ['e5'] }
  assert.deepEqual(scoreReferences(row, events).map(e => e.sequence), [1, 2, 3, 4, 5])
  assert.deepEqual(scoreReferences({ name: '其他', event_ids: ['e6'] }, events), [events[5]])
  assert.deepEqual(scoreReferences(undefined, events), [])
  assert.equal(firstLoss({ details: [{ score: 0, max_score: 1, applicable: false }, { score: 0 }, row] }), 2)
})

test('traffic holds, departure, arrival and service feedback follow the actual vehicle state', () => {
  assert.match(dispatchStatus({ state: 'yielding', progress: 0 }), /等待人员通过后出发/)
  assert.match(dispatchStatus({ state: 'yielding', progress: .3 }), /途中让行/)
  assert.match(dispatchStatus({ state: 'moving', remaining_seconds: 4.2 }), /已出发.*5 秒/)
  assert.doesNotMatch(dispatchStatus({ state: 'moving', remaining_seconds: 0 }), /0 秒/)
  assert.match(dispatchStatus({ state: 'blocked', remaining_seconds: 17 }), /重算路线/)
  assert.match(dispatchStatus({ state: 'arrived', remaining_seconds: 0 }), /已到场/)
  assert.match(dispatchStatus({ passenger: { label: '甲' } }), /甲.*待移交/)
  const service = { label: '喷水', status: 'executing', progress: .5 }
  assert.match(dispatchStatus({ service }), /50%/)
  assert.match(dispatchStatus({ service: { ...service, action: 'spray', cooling: true } }), /火点已压制.*冷却中/)
  assert.match(dispatchStatus({ service: { ...service, progress: 1 } }), /待完成回执/)
  assert.match(dispatchStatus({ service: { ...service, status: 'completed' } }), /已完成/)
})

test('person feedback separates fire avoidance, rescue, arrival and confirmed headcount', () => {
  assert.match(personProgress({ fire_avoidance: 'waiting' }), /明火阻断/)
  assert.match(personProgress({ fire_avoidance: 'retreating' }), /退回/)
  assert.match(personProgress({ fire_avoidance: 'escaping' }), /远离火点/)
  assert.match(personProgress({ status: 'missing' }, { state: 'blocked' }), /搜索路线受阻/)
  assert.match(personProgress({}, { staff_name: '小王', state: 'approaching' }), /小王.*会合/)
  assert.match(personProgress({ needs_escort: true }, { state: 'cancelled' }), /等待接应/)
  assert.match(personProgress({ status: 'evacuated', assisted: true }), /待清点/)
  assert.match(personProgress({ status: 'evacuated', counted: true }), /已清点/)
})

test('patrol uses survey progress until a fire actually triggers evacuation', () => {
  assert.equal(surveyBeforeIgnition(undefined), false)
  for (const state of ['ready','surveying','detected','resolved','undetermined'])
    assert.equal(surveyBeforeIgnition({state}), true)
  assert.equal(surveyBeforeIgnition({state:'ignited'}), false)
  assert.equal(surveyBeforeIgnition({state:'surveying', hazards:[{state:'resolved'},{state:'ignited'}]}), false)
})
