from copy import deepcopy

import pytest

from app.services.agent_schedule import simulated_schedule
from test_community_training import community_run  # noqa: F401
from test_exercise_world import exercise  # noqa: F401


@pytest.mark.parametrize('broadcast', [False, True])
def test_real_conditional_preview_covers_later_building_without_saving_commands(community_run, broadcast):
    client, headers, root, data, _, _, _ = community_run
    people = {}
    for person in data['simulation']['residents']:
        if not person['vulnerable']:
            people.setdefault(person['building_id'], person['id'])
    ids = list(people.values())[:2]
    assert len(ids) == 2
    for house in data['simulation']['community']['households']:
        if not set(ids).intersection(house['resident_ids']):
            continue
        for action in ('household_notified', 'household_confirmed'):
            response = client.post(root + '/participant-actions', headers=headers, json={
                'role': '物业/网格员', 'name': '值守协调员', 'action': action, 'household_id': house['id'],
                'channel': 'phone', 'message': '已联系本户并核对收到通知'})
            assert response.status_code == 200, response.text
    before = client.get(root, headers=headers).json()
    created = client.post(root + '/agent/runs', headers=headers, json={
        'request_id': f'staged-forecast-{broadcast}', 'goal': '组织两栋居民撤离',
        'resident_ids': ids, 'priority_assist': False, 'robot_broadcast': broadcast})
    assert created.status_code == 201, created.text
    run = created.json()
    candidate = next(c for c in run['candidates'] if c.get('vehicle_support'))
    report = candidate['schedule_assessment']
    assert report['kind'] == 'bounded_simulation'
    assert len(report['waves']) == 2
    assert report['dispatched_groups'] == 2, report
    assert all(w['release_at'] is not None and w['released'] == 1 for w in report['waves']), report
    assert report['waves'][1]['release_at'] >= report['waves'][0]['release_at']
    assert not report['budget_exhausted'], report
    if report['complete']:
        assert '缺少可推进的自动事件' not in report['notice'], report
    after = client.get(root, headers=headers).json()
    assert after['latest_event_sequence'] == before['latest_event_sequence']
    assert after['commands'] == before['commands']
    assert after['simulation']['environment'] == before['simulation']['environment']
    restored = client.get(root + '/agent/runs', headers=headers)
    assert restored.status_code == 200
    saved = next(r for r in restored.json()['runs'] if r['id'] == run['id'])
    assert next(c for c in saved['candidates'] if c['id'] == candidate['id'])['schedule_assessment'] == report


def test_unconfirmed_wave_is_retained_and_report_never_invents_its_release(community_run):
    client, headers, root, data, _, _, _ = community_run
    house = next(h for h in data['simulation']['community']['households'] if h['notification_state'] != 'confirmed')
    response = client.post(root + '/agent/runs', headers=headers, json={
        'request_id': 'staged-unknown-receipt', 'goal': '通知后组织本户撤离',
        'household_ids': [house['id']], 'priority_assist': False})
    assert response.status_code == 201, response.text
    candidate = next(c for c in response.json()['candidates'] if c.get('vehicle_support'))
    report = candidate['schedule_assessment']
    assert report['dispatched_groups'] == 0 and report['pending_groups'] > 0
    assert report['estimated_completion_at'] is None and not report['complete']
    assert all(w['release_at'] is None for w in report['waves'])
    assert '通知' in report['notice']


def test_schedule_keeps_partial_arrival_and_missing_release_distinct():
    steps = [{'id': 'first', 'kind': 'residents.assign', 'resident_ids': ['a'], 'release_wave': 1,
              'building_id': 'A', 'status': 'accepted'},
             {'id': 'second', 'kind': 'residents.assign', 'resident_ids': ['b'], 'release_wave': 2,
              'building_id': 'B', 'status': 'waiting', 'reason': '等待本户收到回执。'}]
    simulation = {'residents': [{'id': 'a', 'status': 'evacuated', 'assembly_arrived_at_seconds': 15},
                                {'id': 'b', 'status': 'waiting'}]}
    before = deepcopy(steps)
    report = simulated_schedule(steps, {'first': 5}, simulation, {}, 20, '等待收到回执。', False)
    assert report['waves'][0]['arrival_at'] == 15
    assert report['waves'][1]['release_at'] is None
    assert report['estimated_completion_at'] is None
    assert report['pending_groups'] == 1 and not report['complete']
    assert steps == before
