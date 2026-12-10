from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.services.indoor_layout import kitchen_rooms
from app.services.map_validation import validate_map_object
from app.models.domain import MapObjectType
from app.services.release_conditions import check_release, preceding_releases
from app.services.scoring import score_frozen_world
from test_scoring_v3 import completed_simulation
from test_community_training import community_run
from test_exercise_world import exercise
from test_kitchen_fire import kitchen


@pytest.mark.parametrize('properties', [{'floors': 0}, {'floors': True}, {'width': float('inf')}, {'depth': -1}, {'stair_width': 8}])
def test_invalid_map_properties_rejected_before_freezing(properties):
    with pytest.raises(ValueError):
        validate_map_object(MapObjectType.BUILDING, {'x': 50, 'y': 50}, properties)


def rooms():
    return [{'id': f'kitchen_{i}', 'label': f'{i+1}号厨房', 'x_offset': x, 'y_offset': -2.35,
             'width': 3.6, 'depth': 3, 'capacity': 4} for i, x in enumerate([-2.1, 1.7, 5.5])]


def test_room_table_is_geometry_and_capacity_not_an_east_west_alias():
    building = {'x': 50, 'y': 50, 'width': 16, 'depth': 9, 'properties': {'room_layout': rooms()}}
    result = kitchen_rooms(building)
    assert len(result) == 3 and sum(room['capacity'] for room in result.values()) == 12
    building['properties']['room_layout'][1]['x_offset'] = -2
    with pytest.raises(ValueError, match='墙体间隔'):
        kitchen_rooms(building)


def test_custom_room_ids_reach_preview_population_and_source_selection(kitchen):
    client, headers, root, parameters, drill, *_ = kitchen
    communities = client.get('/api/v1/communities', headers=headers).json()
    map_root = '/api/v1/communities/'+communities[0]['id']+'/map-objects'
    source_id = parameters['fire_source_object_id']
    original = next(item for item in client.get(map_root, headers=headers).json() if item['id'] == source_id)
    bad = client.patch(map_root+'/'+source_id, headers=headers, json={'properties': {**original['properties'], 'floors': 0}})
    assert bad.status_code == 422
    assert next(item for item in client.get(map_root, headers=headers).json() if item['id'] == source_id)['properties'] == original['properties']
    changed = client.patch(map_root+'/'+source_id, headers=headers, json={'properties': {
        **original['properties'], 'floors': 2, 'width': 16, 'depth': 9, 'room_layout': rooms()}})
    assert changed.status_code == 200, changed.text
    sources = client.get(root+'/fire-sources', headers=headers).json()
    assert next(item for item in sources if item['id'] == source_id)['rooms'][2]['id'] == 'kitchen_2'
    saved = client.patch(root+'/parameters', headers=headers, json={**parameters, 'fire_room': 'kitchen_2', 'resident_count': 18})
    assert saved.status_code == 200, saved.text
    preview = client.get(root+'/preview', headers=headers)
    assert preview.status_code == 200, preview.text
    simulation = preview.json()['simulation']
    assert simulation['world']['fire_source']['location']['room'] == 'kitchen_2'
    source_zone = simulation['world']['fire_source']['location']['node_id']
    assert next(node for node in simulation['world']['spatial_network']['nodes'] if node['id'] == source_zone)['room_key'] == 'kitchen_2'
    assert len(simulation['residents']) == 18
    assert len({p['start_node_id'] for p in simulation['world']['residents']}) == 18
    zones = {node['id']: node for node in simulation['world']['spatial_network']['nodes']}
    for person in simulation['world']['residents']:
        room = zones[person['start_zone_id']]
        assert abs(person['x']-room['x'])+.3 <= room['width']/2
        assert abs(person['y']-room['y'])+.3 <= room['depth']/2
    assert client.post(root+'/publish', headers=headers).status_code == 200
    # Previously frozen worlds keep their original room identities and population.
    old = client.get('/api/v1/drills/'+drill['id'], headers=headers).json()
    assert old['simulation']['world']['fire_source']['location']['room'] == 'east'


def test_notice_no_answer_is_recorded_and_retry_is_idempotent(community_run):
    client, headers, root, data, *_ = community_run
    house = data['simulation']['community']['households'][0]
    body = {'request_id': 'receipt-no-answer-001', 'role': '物业/网格员', 'action': 'household_notified',
            'household_id': house['id'], 'channel': 'phone', 'contact_outcome': 'no_answer', 'message': '本户电话无人接听，等待再次联系'}
    first = client.post(root+'/participant-actions', headers=headers, json=body)
    assert first.status_code == 200, first.text
    second = client.post(root+'/participant-actions', headers=headers, json=body)
    assert second.status_code == 200, second.text
    history = second.json()['events']
    assert sum(e['payload'].get('request_id') == body['request_id'] for e in history) == 1
    projected = next(h for h in second.json()['simulation']['community']['households'] if h['id'] == house['id'])
    assert projected['notification_state'] == 'sent' and projected['contact_outcome'] == 'no_answer'
    assert client.post(root+'/participant-actions', headers=headers, json={**body, 'message': '更改同一回执编号的内容'}).status_code == 409
    invalid = {**body, 'request_id': 'receipt-no-answer-002', 'action': 'household_confirmed'}
    assert client.post(root+'/participant-actions', headers=headers, json=invalid).status_code == 422


def test_batch_capacity_and_previous_arrival_are_distinct_from_acceptance():
    people = [{'id': 'a', 'status': 'moving'}, {'id': 'b', 'status': 'waiting'}, {'id': 'c', 'status': 'waiting'}]
    prior = {'id': 'prior', 'resident_ids': ['a'], 'route_edge_ids': ['lane'], 'status': 'accepted'}
    step = {'id': 'next', 'resident_ids': ['b', 'c'], 'release_after': ['prior'], 'route_edge_ids': ['lane'],
            'release_gate': {'mode': 'shared_corridor', 'version': 2, 'density_limit': 55}}
    data = {'elapsed_seconds': 20, 'commands': [], 'simulation': {'residents': people, 'spatial_network': {'edges': [
        {'id': 'lane', 'name': '楼梯', 'status': 'open', 'capacity_persons': 4, 'live_occupancy': 1, 'density_percent': 25}]}}}
    assert preceding_releases(step, [prior, step], data) == [prior]
    view = check_release(step, data, [prior, step])
    assert not next(item for item in view['checks'] if item['kind'] == 'capacity')['passed']
    people[0]['status'] = 'evacuated'
    data['simulation']['spatial_network']['edges'][0]['live_occupancy'] = 0
    assert check_release(step, data, [prior, step])['ready']
    people[0]['status'] = 'moving'
    prior['command_id'] = 'already-accepted'
    step['release_after'] = []
    view = check_release(step, data, [prior, step])
    assert not view['ready'] and '在途预留 1 人' in view['reason']


def test_manual_mixed_group_moves_confirmed_people_and_holds_only_unconfirmed(community_run):
    client, headers, root, data, tick, clock, _ = community_run
    houses = data['simulation']['community']['households']
    first, second = houses[:2]
    def confirm(house):
        for action in ('household_notified', 'household_confirmed'):
            result = client.post(root+'/participant-actions', headers=headers, json={
                'role':'物业/网格员','action':action,'household_id':house['id'],
                'channel':'phone','message':'已经直接联系并核对收到训练通知'})
            assert result.status_code == 200, result.text
    confirm(first)
    ids = [first['resident_ids'][0], second['resident_ids'][0]]
    result = client.post(root+'/residents', headers=headers, json={'resident_ids':ids,'exit':'south','action':'evacuate'})
    assert result.status_code == 200, result.text
    state = tick(clock['t']+15)
    people = {p['id']: p for p in state['simulation']['residents']}
    assert people[ids[0]]['release_at'] < 10**9
    assert people[ids[1]]['release_at'] >= 10**9
    assert people[ids[1]]['notification_waiting'] is True
    confirm(second)
    state = tick(clock['t']+10)
    assert next(p for p in state['simulation']['residents'] if p['id']==ids[1])['release_at'] < 10**9


def event(kind, at, payload=None):
    return SimpleNamespace(id=kind+str(at), event_type=kind, elapsed_seconds=at, payload=payload or {}, actor='物业/网格员', sequence=at)


def test_v5_applicability_coverage_and_worst_wait_preserve_historical_rubric():
    world = {'scoring_policy': {'version': 5, 'initial_time_scale': 4}, 'tasks': [
        {'id': 'a', 'deadline_seconds': 180, 'responsible_role': '物业/网格员'},
        {'id': 'b', 'deadline_seconds': 180, 'responsible_role': '居民代表'}]}
    simulation = completed_simulation(90, 0)
    for p in simulation['residents']: p['vulnerable'] = False
    simulation['residents'][0]['queue_seconds'] = 60
    history = [event('robot.alarm_confirmed', 5), event('participant.acknowledge', 10, {'role': '物业/网格员'})]
    result = score_frozen_world(world, history, simulation)
    assert result['version'] == 5 and result['applicable_max_score'] == 90
    assert result['metrics']['response_coverage'] == .5 and result['metrics']['max_queue_seconds'] == 60
    priority = next(row for row in result['details'] if row['name'] == '重点人员护送')
    assert priority['max_score'] == 0 and priority['score'] == 0
    legacy = score_frozen_world({'tasks': world['tasks']}, history, simulation)
    assert legacy['version'] == 4
    assert next(row for row in legacy['details'] if row['name'] == '重点人员护送')['score'] == 10


def test_task_completion_without_cross_checked_evidence_is_pending_not_proven():
    world = {'scoring_policy': {'version': 5}, 'tasks': [{'id': 'a', 'deadline_seconds': 180, 'target_object_id': 'valve'}]}
    history = [event('robot.alarm_confirmed', 5), event('task.completed', 20, {'task_id': 'a', 'evidence': '自称已经完成操作'})]
    result = score_frozen_world(world, history, completed_simulation(90, 0))
    assert result['score_status'] == 'evidence_pending'
    assert result['metrics']['verified_task_count'] == 0
    assert result['evidence_gaps'][0]['task_id'] == 'a'
    history[1].payload.update(participant_id='worker', target_object_id='valve')
    history += [event('task.accepted', 8, {'task_id': 'a', 'participant_id': 'worker'}),
                event('task.arrived', 12, {'task_id': 'a', 'participant_id': 'worker'})]
    assert score_frozen_world(world, history, completed_simulation(90, 0))['metrics']['verified_task_count'] == 1
