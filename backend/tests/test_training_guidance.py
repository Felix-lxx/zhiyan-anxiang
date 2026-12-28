"""Workflow regressions. A navigation hint must never complete a task."""
import pytest

from app.services.training_journey import project_journey
from test_training_journey import event, state


def test_detection_before_alarm_has_no_premature_acceptance_or_route_command():
    data = state(events=[], tasks=[dict(id='a', title='切断燃气', status='waiting', can_accept=False)])
    data['simulation']['residents'][0]['route_reachable'] = False
    data['simulation']['environment']['indoor'] = {'zones': []}
    journey = project_journey(**data)
    assert journey['phase'] == 'detect'
    assert journey['actions'][0]['kind'] == 'indoor'
    assert all(a['kind'] not in {'acknowledge', 'task', 'plan'} for a in journey['actions'])
    assert '待触发' in journey['summary']


def test_alarm_takes_precedence_and_every_suggestion_keeps_its_destination():
    data = state(events=[event('robot.alarm_confirmed')], tasks=[
        dict(id='gas', title='燃气', status='verifying', can_submit=True),
        dict(id='door', title='房门', status='executing', remaining_seconds=10)])
    data['simulation']['residents'][0].update(status='missing', route_reachable=False)
    data['simulation']['residents'].append(dict(id='r2', label='居民 02', status='evacuated'))
    journey = project_journey(**data)
    assert journey['actions'][0]['kind'] == 'acknowledge'
    assert len(journey['actions']) == 3
    assert len(journey['additional_actions']) == journey['additional_action_count'] > 0
    options = journey['actions'] + journey['additional_actions']
    assert {'rollcall', 'locate', 'plan', 'task'} <= {item['kind'] for item in options}
    assert any(a['target_id'] == 'gas' for a in options)


def test_escort_met_is_not_an_arrival_and_blocked_escort_is_actionable():
    data = state()
    person = data['simulation']['residents'][0]
    person.update(release_at=5, assisted=True)
    helper = dict(staff_name='夜班一岗', resident_id=person['id'], state='escorting')
    data['simulation']['helpers'] = [helper]
    result = project_journey(**data)
    assert any('护送' in reason for reason in result['completion']['blockers'])
    assert any('夜班一岗' in row['label'] and '居民 01' in row['label'] for row in result['waiting'])
    helper['state'] = 'blocked'
    person.update(assisted=False)
    result = project_journey(**data)
    assert result['actions'][0]['kind'] == 'locate'
    assert result['actions'][0]['target_id'] == person['id']
    assert any(row['severity']=='urgent' for row in result['waiting'])
    assert not any(a['kind']=='plan' for a in result['actions'])


@pytest.mark.parametrize('phase', ['running', 'paused', 'ended'])
def test_no_fire_patrol_does_not_demand_evacuation_and_never_offers_a_locked_task(phase):
    data = state(status=phase, events=[], tasks=[dict(id='hazard', title='核查', status='waiting', trigger='hazard_check')])
    data['world']['ignition_mode'] = 'patrol_timeout'
    data['simulation']['patrol'] = dict(state='undetermined' if phase=='ended' else 'surveying',
                                      covered_m2=36, deadline_s=30)
    data['simulation']['vehicles'] = [dict(id='truck', name='消防车', state='idle')]
    result = project_journey(**data)
    assert result['actions'][0]['kind'] == ('review' if phase=='ended' else 'patrol')
    assert len(result['resources']['vehicles']) == 1
    assert all('集合点' not in item for item in result['completion']['blockers'])


def test_patrol_target_and_manual_verification_are_distinct():
    data = state(events=[], tasks=[dict(id='check-1', title='核查', status='pending', trigger='hazard_check')])
    data['world']['ignition_mode'] = 'patrol_timeout'
    data['simulation']['patrol'] = dict(state='detected', covered_m2=50, deadline_s=30,
                                       hazards=[dict(state='detected',response_due_s=25)])
    result = project_journey(**data)
    assert result['actions'][0]['target_id'] == 'check-1'
    assert '5 秒' in result['summary']
    data['tasks'][0]['status'] = 'completed'
    data['simulation']['patrol']['state'] = 'resolved'
    assert project_journey(**data)['completion']['ready']
    data['commands'] = [dict(status='executing')]
    assert not project_journey(**data)['completion']['ready']


def test_custom_waits_for_scheduled_event_even_after_first_alarm():
    data = state()
    data['world'].update(ignition_mode='map',map_schedule=[
        {'id':'first','placement':{'at_s':0}}, {'id':'next','placement':{'at_s':45}}])
    data['events'].append(event('map.incident', id='first'))
    data['simulation']['residents'][0].update(assisted=True, status='evacuated', counted=True)
    result = project_journey(**data)
    assert not result['completion']['ready']
    assert any('45 秒' in item for item in result['completion']['blockers'])
    assert result['actions'][0]['kind'] == 'map'
    data['events'].append(event('map.incident', id='next'))
    data['elapsed'] = 45
    assert project_journey(**data)['completion']['ready']


def test_custom_incident_free_end_preserves_actual_tasks_and_does_not_invent_fire():
    data = state(status='ended',events=[],tasks=[dict(id='m',title='核对现场',status='pending')])
    data['world'].update(ignition_mode='map',map_schedule=[])
    result = project_journey(**data)
    assert result['phase'] == 'review' and result['actions'][0]['kind'] == 'review'
    assert not any('火情确认' in item or '响应确认' in item for item in result['completion']['blockers'])
    assert any('任务' in item for item in result['completion']['blockers'])


def test_vehicle_arrival_and_passenger_handover_are_separate():
    data = state()
    data['simulation']['residents'][0].update(status='evacuated', counted=True, assisted=True)
    vehicle = dict(id='a', name='救护车', state='arrived', passenger={'id':'r1','label':'居民 01'})
    data['simulation']['vehicles'] = [vehicle]
    result = project_journey(**data)
    assert not result['completion']['ready']
    assert any('移交' in b for b in result['completion']['blockers'])
    assert result['actions'][0]['kind'] == 'vehicles' and result['actions'][0]['target_id']=='a'
    vehicle['passenger'] = None
    assert project_journey(**data)['completion']['ready']
    vehicle.update(state='blocked',reason='南门封路')
    result = project_journey(**data)
    assert result['actions'][0]['kind']=='vehicles'
    assert '南门封路' in result['actions'][0]['detail']
    assert not result['completion']['ready']


def test_late_work_survives_ending_freeze():
    data = state(status='ended', commands=[dict(status='unfinished')])
    assert any('指令' in b for b in project_journey(**data)['completion']['blockers'])


def test_custom_schedule_briefing_and_latest_report_keep_hidden_locations_private():
    data = state(status='ready', events=[])
    data['world'].update(ignition_mode='map', map_schedule=[
        {'id': 'one', 'placement': {'at_s': 0, 'location': '隐藏地点'}},
        {'id': 'two', 'placement': {'at_s': 90}},
    ])
    result = project_journey(**data)
    assert result['briefing']['fire_location'] == '2 项预设事件 · 首项开演即触发'
    data['world']['training_briefing'] = result['briefing']
    data.update(status='running', events=[event('map.incident', id='one', title='树木着火', location='西门',
                                                task_id='incident-one'), event('robot.alarm_confirmed')])
    data['simulation']['residents'][0].update(route_reachable=False, fire_avoidance='waiting')
    live = project_journey(**data)
    assert '西门 · 树木着火' in live['summary'] and '隐藏地点' not in live['summary']
    assert '预设事件' in data['world']['training_briefing']['fire_location']
    assert any(a['kind'] == 'locate' and '明火' in a['detail'] for a in live['actions'])


def test_independent_overdue_events_are_emitted_once_and_only_strictly_after_cutoff(monkeypatch):
    from app.api.routes import operations
    from app.services.map_director import incident_task

    history = []

    def record(kind, at, **payload):
        e = event(kind, **payload)
        e.elapsed_seconds = at
        history.append(e)
        return e

    def append(_session, _drill, kind, _actor, _message, payload, *, logical_seconds):
        return record(kind, logical_seconds, **payload)

    monkeypatch.setattr(operations, 'append_event', append)
    record('drill.started', 0)
    record('hazard.detected', 3, hazard_id='h1')
    record('robot.alarm_confirmed', 12)
    record('task.completed', 14, task_id='on-time')
    incident = record('map.incident', 21, task_id='on-map', kind_code='tree_fire',
                      x=0, y=0, object_id=None, location='水泵旁')
    incident.payload['kind'] = incident.payload.pop('kind_code')
    world = {'tasks': [
        dict(id='at-start', trigger='drill_start', deadline_seconds=10, title='开演'),
        dict(id='on-alarm', trigger='alarm_confirmed', deadline_seconds=4, title='报警'),
        dict(id='on-time', trigger='alarm_confirmed', deadline_seconds=5, title='已完成'),
        dict(id='not-yet', trigger='hazard_check', hazard_id='h2', deadline_seconds=1, title='未触发'),
        dict(id='detected', trigger='hazard_check', hazard_id='h1', deadline_seconds=10, title='巡检'),
    ]}

    def settle(now):
        operations.record_overdue_tasks(None, None, world, [e for e in history if e.elapsed_seconds <= now], now)
        return [(e.payload['task_id'], e.payload['deadline_at_seconds']) for e in history if e.event_type == 'task.overdue']

    assert not settle(10)
    assert settle(11) == [('at-start', 10)]
    assert settle(13) == [('at-start', 10)]
    assert settle(16)[-1] == ('detected', 13)
    assert settle(17)[-1] == ('on-alarm', 16)
    assert len(settle(321)) == 3
    # Both the frozen and projected inputs are accepted without duplication.
    world['tasks'].append(incident_task(incident))
    assert settle(322)[-1] == ('on-map', 321)
    assert len(settle(430)) == 4



def test_v5_guidance_follows_required_roles_without_fabricating_receipts():
    data = state(events=[event('robot.alarm_confirmed')], tasks=[
        dict(id='a', title='切断电源', status='pending', responsible_role='物业/网格员'),
        dict(id='b', title='组织响应', status='pending', responsible_role='应急指挥人员')])
    data['world']['scoring_policy'] = {'version': 5}
    data['events'][0].elapsed_seconds = 8
    first = project_journey(**data)
    assert first['phase'] == 'detect'
    assert first['actions'][0]['target_id'] == '应急指挥人员'
    assert '剩余 18 秒' in first['actions'][0]['detail']
    receipt = event('participant.acknowledge', role='应急指挥人员')
    receipt.elapsed_seconds = 38
    data['events'].extend([receipt, receipt])
    data.update(elapsed=41)
    later = project_journey(**data)
    assert later['phase'] == 'detect' and '还有 1 个岗位' in later['title']
    assert later['response']['on_time'] == ['应急指挥人员']
    assert later['actions'][0]['target_id'] == '物业/网格员'
    assert '超时' in later['actions'][0]['detail']
    for task in data['tasks']:
        task['status'] = 'completed'
    assert not project_journey(**data)['completion']['ready']
    assert any('物业/网格员' in check for check in project_journey(**data)['completion']['blockers'])
    other = event('participant.acknowledge', role='物业/网格员')
    other.elapsed_seconds = 42
    data['events'].append(other)
    data.update(elapsed=42)
    last = project_journey(**data)
    assert last['phase'] == 'respond'
    assert last['response']['late'] == ['物业/网格员']
    assert last['response']['pending'] == []
    assert all(a['kind'] != 'acknowledge' for a in last['actions'])
    assert all('待确认报警' not in check for check in last['completion']['blockers'])


def test_plan_reason_uses_same_order_and_reports_the_tradeoff():
    from app.services.agent_contract import comparison_reason, rank_candidate
    a = dict(title='直接分流', can_apply=True, metrics=dict(score=49, arrived=7, exposed=3,
                                                        queue_seconds=8, cumulative_exposure=48.5))
    b = dict(title='分批撤离', can_apply=True, metrics=dict(score=43, arrived=2, exposed=0,
                                                        queue_seconds=7, cumulative_exposure=0.))
    plans = [b, {**a, 'can_apply': False}, a]
    assert min(plans, key=rank_candidate) == a
    assert comparison_reason(plans, 'balanced') == '比「分批撤离」预演分高 6 分，暴露人数多 3 人。'
    assert comparison_reason(plans, 'low_exposure') == '比「直接分流」暴露人数少 3 人，到场人数少 5 人。'
    assert comparison_reason(plans, 'fast_arrival') == '比「分批撤离」到场人数多 5 人，暴露人数多 3 人。'
    assert '指标并列' in comparison_reason([a, a], 'balanced')
    assert '仅此方案' in comparison_reason([a, {**b, 'can_apply': False}], 'balanced')
    assert '暂无可执行方案' in comparison_reason([], 'balanced')
    assert '预演时段不同' in comparison_reason([a, {**b, 'forecast_at': 10}], 'balanced')
    assert '累计暴露少 0.1' in comparison_reason([a, {**b, 'metrics': {**a['metrics'], 'cumulative_exposure':48.4}}], 'balanced')


def test_latest_service_is_distinct_from_arrival_and_does_not_follow_a_new_trip():
    from app.services.training_journey import _execution_rows
    spray = dict(action='spray', label='喷水压制', status='completed', target_label='西侧树冠', starts_at_seconds=35)
    truck = dict(id='t', name='消防车', state='arrived', starts_at_seconds=5, target_name='西门', rescue_actions=[spray])

    def row():
        return _execution_rows({'vehicles': [truck]}, None, [], 82)[0]

    assert row()['label'] == '消防车 · 喷水压制已完成'
    assert row()['detail'] == '西侧树冠'
    spray.update(status='cancelled')
    assert row()['label'].endswith('已停止')
    truck.update(starts_at_seconds=81, target_name='北门')
    assert row()['label'] == '消防车 · 已到场'
    assert row()['detail'] == '北门'
    truck.update(service={**spray, 'status': 'executing', 'remaining_seconds': .3})
    assert row()['detail'].endswith('还需 1 秒')
    truck['service'].update(cooling=True, other_fires=1, reason='另有 1 处火情，可停止喷水后重新部署。')
    assert '冷却中' in row()['label']
    assert '停止喷水' in row()['detail']
