"""Designer fire types and checks use the same runtime, receipts and replay."""
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.api.routes import operations
from app.models.operations import DrillSession
from app.schemas.map_director import CustomDrillParameters, MapPlacement
from app.services.custom_layout import address, resolve_target
from app.services.fire_sources import InvalidFireSource
from test_road_network_api import headers


@pytest.fixture
def composer(client, monkeypatch):
    clock = [0]
    monkeypatch.setattr(operations, 'wall_elapsed',
                        lambda d: clock[0] if d.status == 'running' else d.elapsed_seconds)
    auth = headers(client)

    def api(method, path, data=None, *, expected=None):
        response = client.request(method, '/api/v1' + path, json=data, headers=auth)
        if expected:
            assert response.status_code == expected, response.text[:500]
        else:
            assert response.is_success, response.text[:500]
        return response.json()

    demo = api('POST', '/communities/demo')
    template = next(t for t in api('GET', '/scene-templates') if t['code'] == 'outdoor_patrol')
    root = '/communities/' + demo['id']
    scene = api('POST', root + '/scenes', {'name': '分类火点与巡检', 'template_id': template['id']})
    site = api('GET', root + '/exercise-map')
    house = next(o for o in site['objects'] if o['type'] == 'building' and o['rooms'])
    shed = next(o for o in site['objects'] if o['type'] == 'charging_shed')
    return api, '/scenes/' + scene['id'], house, shed, clock


def test_checks_can_be_completed_and_replayed_with_typed_incidents(composer):
    api, scene, house, shed, clock = composer
    checks = [
        dict(title='查看楼门通行情况', object_id=house['id'], deadline_seconds=10),
        dict(title='核查全区消防通道', object_id=None, deadline_seconds=5),
    ]
    layout = dict(fire_source_type='custom', resident_count=1, inspection_tasks=checks, placements=[
        dict(kind='fire', fire_type='kitchen', x=0, y=0, object_id=house['id'], floor=2),
        dict(kind='fire', fire_type='charging', x=0, y=0, object_id=shed['id'], at_s=6),
    ])
    api('PATCH', scene + '/parameters', layout)
    preview = api('GET', scene + '/preview?at_seconds=7')['simulation']['world']
    assert [e['fire_type'] for e in preview['map_incidents']] == ['kitchen', 'charging']
    assert preview['map_incidents'][0]['room_key'] == house['rooms'][0]['key']
    assert preview['map_incidents'][0]['origin'][2] > 3
    assert preview['map_incidents'][1]['origin'][:2] == [shed['x'], shed['y']]
    api('POST', scene + '/publish')
    drill = api('POST', scene + '/drills', {'name': '责任任务核查'})
    root = '/drills/' + drill['id']

    def task(data, key):
        return next(t for t in data['tasks'] if t['id'] == key)

    assert task(drill, 'inspection-1')['status'] == 'waiting'
    active = api('PATCH', root + '/state', {'action': 'start'})
    assert task(active, 'inspection-1')['status'] == 'pending'
    assert task(active, 'inspection-1')['target'] == house['name']
    assert task(active, 'inspection-1')['target_position']
    assert task(active, 'inspection-2')['target_object_id'] is None
    assert task(active, 'inspection-2')['target'] == '全区现场'
    kitchen = task(active, 'incident-plan-1')
    assert '厨房' in kitchen['title'] and kitchen['fire_type'] == 'kitchen'
    assert 'incident-plan-2' not in {t['id'] for t in active['tasks']}
    actions = root + '/tasks/inspection-1/actions'
    api('POST', actions, {'action': 'accept'})
    api('POST', actions, {'action': 'arrive'})
    evidence = '楼门通畅，已核查出入口'
    api('POST', actions, {'action': 'submit', 'evidence': evidence}, expected=409)
    clock[0] = 3
    done = api('POST', actions, {'action': 'submit', 'evidence': evidence})
    assert task(done, 'inspection-1')['status'] == 'completed'
    assert task(done, 'inspection-1')['evidence'] == evidence
    clock[0] = 7
    with operations.SessionLocal() as session:
        operations.advance_engine(session, session.get(DrillSession, drill['id']))
    latest = api('GET', root)
    assert task(latest, 'inspection-2')['overdue']
    assert any(e['event_type'] == 'task.overdue' and e['payload']['task_id'] == 'inspection-2'
               for e in latest['events'])
    assert task(latest, 'incident-plan-2')['target'] == shed['name']
    for kind in ('map.incident', 'fire.ignited'):
        assert {e['payload']['fire_type'] for e in latest['events'] if e['event_type'] == kind} == {'kitchen', 'charging'}
    for fire_type in ('debris', 'electrical', 'other'):
        live = api('POST', root + '/commands', dict(command_id=uuid4().hex, kind='map.apply',
                   arguments=dict(kind='fire', fire_type=fire_type, x=6, y=5)))
        incident = live['simulation']['world']['map_incidents'][-1]
        assert incident['fire_type'] == fire_type
        assert task(live, incident['task_id'])['title'].startswith(incident['task_title'])
    previous = api('GET', root + '/replay?at_seconds=5')
    assert [i['fire_type'] for i in previous['simulation']['world']['map_incidents']] == ['kitchen']
    assert task(previous, 'inspection-1')['evidence'] == evidence


def test_reject_foreign_or_mismatched_targets(composer):
    api, scene, house, shed, _ = composer
    for fire_type, obj in [('kitchen', shed), ('charging', house), ('kitchen', None), ('charging', None),
                           ('debris', house), ('debris', shed)]:
        fire = dict(kind='fire', x=5, y=5, fire_type=fire_type, object_id=obj and obj['id'])
        api('PATCH', scene + '/parameters', dict(fire_source_type='custom', placements=[fire]), expected=422)
    fire = dict(kind='fire', x=house['x'], y=house['y'], fire_type='debris')
    api('PATCH', scene + '/parameters', dict(fire_source_type='custom', placements=[fire]), expected=422)
    invalid = dict(title='核查楼门', object_id=str(uuid4()), deadline_seconds=30)
    api('PATCH', scene + '/parameters', dict(fire_source_type='custom', inspection_tasks=[invalid]), expected=422)
    with pytest.raises(ValidationError):
        MapPlacement(kind='elder', x=2, y=2, fire_type='kitchen')
    for check in [dict(invalid, deadline_seconds=4), dict(invalid, title='   ')]:
        with pytest.raises(ValidationError):
            CustomDrillParameters(fire_source_type='custom', inspection_tasks=[check])


def test_small_house_without_room_plan_keeps_floor_accuracy():
    building = dict(type='building', name='老公房', id='old', x=40, y=30, floors=3, rooms=[])
    site = dict(objects=[building], edges=[])
    p = resolve_target(MapPlacement(kind='fire', fire_type='kitchen', object_id='old', x=0, y=0, floor=2), site)
    hall = dict(id='home:hall:2', building_id='old', name='老公房 · 2层走廊', x=40, y=30, height=3.38, floor=2)
    world = dict(objects=[building], spatial_network={'nodes': [hall]})
    assert address(world, p)[:2] == ('老公房 · 2层', [40, 30, 3.38])
    with pytest.raises(InvalidFireSource):
        resolve_target(p.model_copy(update={'floor': 5}), site)


def test_typed_kitchen_uses_named_kitchens_when_the_floor_plan_has_them():
    building = dict(type='building', name='老公房', id='old', x=40, y=30, floors=3,
                    rooms=[dict(key='living', label='客厅'), dict(key='east', label='东侧厨房'),
                           dict(key='west', label='西侧厨房')])
    site = dict(objects=[building], edges=[])
    fire = MapPlacement(kind='fire', fire_type='kitchen', object_id='old', x=0, y=0, floor=2)
    assert resolve_target(fire, site).room_key == 'east'
    assert resolve_target(fire.model_copy(update={'room_key': 'west'}), site).room_key == 'west'
    with pytest.raises(InvalidFireSource, match='厨房'):
        resolve_target(fire.model_copy(update={'room_key': 'living'}), site)
    # Unclassified fires from older scenes may still occur in any room.
    assert resolve_target(fire.model_copy(update={'fire_type': None, 'room_key': 'living'}), site).room_key == 'living'
