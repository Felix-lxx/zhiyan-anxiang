"""A road drawn on the editor must remain a physical path in the simulation."""
from copy import deepcopy
import json
import math
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.schemas.map_director import CustomDrillParameters, EscapeRoute, MapPlacement
from app.services.custom_layout import add_people, validate_escape_routes
from app.services.fire_sources import InvalidFireSource
from app.services.mobility_geometry import body_width
from app.services.navigation_geometry import building_obstacles, clear_segment, street_approach
from app.services.spatial_simulation import simulate, xyz
from app.services.spatial_world import add_spatial_layout
from app.services.vehicle_dispatch import fleet, plan_vehicle, vehicle_runtime
from test_drill_simulation import event
from test_exercise_world import exercise
from test_pedestrian_clearance import _ignite, _out, _street


def bend(width=4):
    nodes = [dict(id=key, name=key, x=x, y=y, is_exit=key in ('a', 'loose')) for key,x,y in
             [('a', 15, 12), ('b', 15, 52), ('c', 50, 52), ('loose', 50, 49)]]
    edges = [dict(id=a+b, name=a+b, start_node_id=a, end_node_id=b, status='open', width_meters=width,
                  start=nodes[i], end=nodes[i+1]) for i,(a,b) in enumerate(['ab', 'bc'])]
    home = dict(id='home', type='building', name='住宅', x=50, y=45, width=8, depth=6, floors=1)
    people = [dict(id='p', label='住户', vulnerable=False, floor=1, indoor_stage='room',
                   preparation_seconds=0, building_id='home')]
    return add_spatial_layout(dict(parameters={}, objects=[home], residents=people,
                                   fire_origin=dict(x=95,y=95), robot_origin=dict(x=50,y=52),
                                   pedestrian_fire_avoidance_version=1,
                                   road_network=dict(nodes=nodes, edges=edges)), home)


def test_door_connects_to_street_not_isolated_exit_and_blocked_bend_is_not_bypassed():
    world = bend()
    assert world['objects'][0]['entry'] == {'x':50, 'y':52}
    events = [event('robot.broadcast_completed', 0, {})]
    result = simulate(world, events, 150)['residents'][0]
    assert result['status'] == 'evacuated'
    assert result['walked_road_ids'] == ['bc','ab']
    events.append(event('inject.channel_blocked', 0, {'blocked_edge_id':'bc'}, 2))
    stopped = simulate(world, events, 50)['residents'][0]
    assert not stopped['route_reachable'] and stopped['status'] != 'evacuated'
    assert not stopped.get('walked_road_ids')
    events.append(event('road.reopened', 51, {'blocked_edge_id':'bc'}, 3))
    assert simulate(world, events, 180)['residents'][0]['walked_road_ids'] == ['bc','ab']
    barrier = [dict(x=40, y=50, width=10, depth=100)]
    assert street_approach((20,50), dict(nodes=[dict(id='x',x=62,y=50),dict(id='y',x=68,y=50)],
                                        edges=[dict(start_node_id='x',end_node_id='y')]), barrier) is None


@pytest.mark.parametrize('index,width', [(0,3.5), (1,2.8)])
def test_vehicle_stays_in_lane_around_drawn_bend_and_can_resume(index, width):
    world = bend(width)
    vehicle = fleet(world)[index]
    plan = plan_vehicle(world['road_network'], vehicle, 'c')
    assert plan['can_apply'] and plan['route_edge_ids'] == ['ab', 'bc']
    dispatch = SimpleNamespace(id='ride', sequence=1, elapsed_seconds=0, event_type='vehicle.dispatched',
                               payload={**plan, 'vehicle_id':vehicle['id']})
    for step in range(1, 200):
        live = vehicle_runtime(world, [dispatch], step * plan['planned_duration_seconds']/200)[index]
        lateral = abs(live['x']-15) if live['current_edge_id']=='ab' else abs(live['y']-52)
        assert lateral + body_width(live) / 2 <= width / 2 + .001
        assert plan_vehicle(world['road_network'], live, 'c')['can_apply']
    blocked = deepcopy(world['road_network'])
    blocked['edges'][0]['status'] = 'blocked'
    assert not plan_vehicle(blocked, vehicle, 'c')['can_apply']


def test_stopped_vehicle_cannot_jump_to_unjoined_crossing_or_wrong_segment():
    world = bend()
    roads, vehicle = world['road_network'], fleet(world)[0]
    roads['nodes'].extend([dict(id='x', x=15, y=30), dict(id='y', x=35, y=30)])
    roads['edges'].append(dict(id='xy', start_node_id='x',end_node_id='y',width_meters=4,status='open'))
    vehicle.update(x=15, y=30, current_edge_id='ab')
    assert not plan_vehicle(roads, vehicle, 'y')['can_apply']
    vehicle.update(x=25)
    assert not plan_vehicle(roads, vehicle, 'a')['can_apply']


def plan_world():
    world = _street(detour=True)
    nodes, edges = world['road_network']['nodes'], world['road_network']['edges']
    nodes.append(dict(id='s', name='南门', x=15, y=40, height=0, kind='outdoor', is_exit=True))
    edges.append(dict(id='cs', name='南路', start_node_id='c', end_node_id='s', start=nodes[2], end=nodes[-1],
                      width_meters=2, status='open', kind='outdoor'))
    world['spatial_network']['destinations']['south'] = 's'
    world['residents'][0]['building_id'] = 'home'
    world['parameters'].update(auto_evacuate=True, escape_routes=[
        dict(building_id=None, exit_node_id='s', via_node_ids=[]),
        dict(building_id='home', exit_node_id='b', via_node_ids=['c','d']),
    ])
    return world


def test_preferred_route_uses_real_edges_and_resumes_in_order_after_restart():
    world = plan_world()
    events = [event('robot.alarm_confirmed',0,{})]
    before = simulate(world, events, 0)['residents'][0]
    assert before['exit'] == 'north' and before['route_edge_ids'] == ['ac','cd','db']
    checkpoint = {}
    mid = simulate(world, events, 20, checkpoint_out=checkpoint)['residents'][0]
    assert mid['escape_route']['via_index'] == 1 and mid['current_edge_id'] == 'cd'
    final = simulate(world, events, 80)
    assert final == simulate(world, events, 80, checkpoint=json.loads(json.dumps(checkpoint)))
    person = final['residents'][0]
    assert person['status'] == 'evacuated' and person['walked_road_ids'] == ['ac', 'cd', 'db']
    world['residents'][0].pop('building_id')
    assert simulate(world, events, 0)['residents'][0]['route_edge_ids'] == ['ac','cs']


def test_preference_yields_to_fire_roadblocks_and_explicit_orders():
    world = plan_world()
    events = [event('robot.alarm_confirmed',0,{})]
    wildfire = simulate(world, [*events, _ignite(25,29)], 0)['residents'][0]
    assert wildfire['route_edge_ids'] == ['ab'] and wildfire['escape_route']['state']=='detour'
    blocked = [*events, event('inject.channel_blocked',0,{'blocked_edge_id':'db'}, 2),
               event('inject.channel_blocked',0,{'blocked_edge_id':'ab'}, 3)]
    alternate = simulate(world, blocked, 0)['residents'][0]
    assert alternate['route_edge_ids']==['ac','cs'] and alternate['escape_route']['state']=='alternate'
    blocked.append(event('inject.channel_blocked',0,{'blocked_edge_id':'ac'}, 4))
    still = simulate(world, blocked, 28)['residents'][0]
    assert not still['route_reachable'] and xyz(still)==(15,15,0)
    manual = event('resident.command',0,{'resident_ids':['resident'], 'exit':'south'},2)
    assert simulate(world, [*events,manual], 0)['residents'][0]['exit']=='south'


def test_route_validation_rejects_duplicate_scopes_stale_points_and_disconnected_waypoints():
    route = dict(building_id=None, exit_node_id='b', via_node_ids=['c','d'])
    with pytest.raises(ValueError, match='只能设置一条'):
        CustomDrillParameters(fire_source_type='custom', escape_routes=[route,route])
    with pytest.raises(ValueError, match='不能重复'):
        EscapeRoute(**{**route,'via_node_ids':['c','c']})
    site = {**plan_world()['road_network'],'objects':[]}
    validate_escape_routes(site,[EscapeRoute(**route)])
    for rule in (dict(building_id='gone'),dict(exit_node_id='a'),dict(via_node_ids=['gone'])):
        with pytest.raises(InvalidFireSource):
            validate_escape_routes(site,[EscapeRoute(**{**route,**rule})])
    site['edges'] = [e for e in site['edges'] if 'd' not in e['id']]
    with pytest.raises(InvalidFireSource, match='不连通'):
        validate_escape_routes(site,[EscapeRoute(**route)])


def test_draggable_assembly_area_is_reached_after_exit_around_buildings_and_waits_for_fire():
    world = bend()
    marker = dict(id='park', type='assembly_point', x=35, y=12, name='小广场')
    wall = dict(id='wall', type='building', x=25, y=12, width=6, depth=5, floors=1, name='挡路住宅')
    world['objects'].extend([marker, wall])
    world['parameters']['fire_source_type'] = 'custom'
    world['ignition_mode'] = 'map'
    site = {**world['road_network'], 'objects': world['objects']}
    validate_escape_routes(site, [])
    with pytest.raises(InvalidFireSource, match='集合点'):
        validate_escape_routes({**site, 'objects': [wall, dict(marker, x=25)]}, [])
    world = add_spatial_layout(world, world['objects'][0])
    barriers = building_obstacles(world)
    for segment in world['spatial_network']['edges']:
        if segment['kind'] == 'assembly':
            assert clear_segment(xyz(segment['start'])[:2], xyz(segment['end'])[:2], barriers, .22)
    events = [event('robot.broadcast_completed', 0, {})]
    path = simulate(world, events, 0)['residents'][0]['route_points']
    ids = [point.get('id') for point in path]
    assert ids.index('a') < ids.index('assembly:north:turn:0') < ids.index('assembly:north')
    assert path[-2]['assembly_point_id'] == 'park'
    burning = [*events, _ignite(35, 12)]
    waiting = simulate(world, burning, 20)['residents'][0]
    assert not waiting['route_reachable'] and waiting['status'] != 'evacuated'
    arrived = simulate(world, [*burning, _out(21)], 190)['residents'][0]
    assert arrived['status'] == 'evacuated'
    assert math.dist(xyz(arrived)[:2], (35, 12)) < 1.


def test_marked_assembly_preserves_berths_at_map_boundary_for_late_arrivals():
    world = bend()
    world['objects'].append(dict(id='corner', type='assembly_point', name='边界集合点', x=.1, y=.1))
    fixed = add_spatial_layout(deepcopy(world), world['objects'][0])
    assert not any(n.get('assembly_point_id') for n in fixed['spatial_network']['nodes'])
    world['parameters']['fire_source_type'] = 'custom'
    world = add_spatial_layout(world, world['objects'][0])
    plan = MapPlacement(kind='elder', x=15, y=30, count=20)
    add_people(world, plan, 'initial')
    graph = world['spatial_network']
    original = dict(graph['berths']['north'])
    add_people(world, plan, 'late', live=True)
    assert original.items() <= graph['berths']['north'].items()
    keys = set(graph['berths']['north'].values())
    points = {xyz(n)[:2] for n in graph['nodes'] if n['id'] in keys}
    assert len(points) == 41
    assert all(.5 <= value <= 99.5 for point in points for value in point)


def test_editor_to_new_drill_freezes_real_segments_without_changing_history(exercise):
    client, headers, demo, root, _, _, _, tick, _ = exercise
    old = tick(0)['simulation']['world']
    endpoint = '/api/v1/communities/' + demo['community']['id'] + '/road-network'
    network = client.get(endpoint,headers=headers).json()
    north = min((node for node in network['nodes'] if node['is_exit']), key=lambda n:n['y'])
    bend_id, end_id = str(uuid4()), str(uuid4())
    network['nodes'].extend([dict(id=bend_id,name='新路口',x=12,y=30,is_exit=False),
                             dict(id=end_id,name='新路终点',x=5,y=30,is_exit=False)])
    new_edges = [dict(id=str(uuid4()),name='自绘支路',start_node_id=a,end_node_id=b,
                      width_meters=4,status='open') for a,b in [(north['id'],bend_id),(bend_id,end_id)]]
    network['edges'].extend(new_edges)
    saved = client.post(endpoint+'/edit',headers=headers,json=network)
    assert saved.status_code == 200, saved.text[:300]
    created = client.post('/api/v1/scenes/'+demo['scene_id']+'/drills',headers=headers,json={'name':'路网冻结验证'})
    assert created.status_code == 201, created.text[:300]
    world = created.json()['simulation']['world']
    path = plan_vehicle(world['road_network'], fleet(world)[0], end_id)
    assert path['route_edge_ids'] == [e['id'] for e in new_edges]
    assert math.isclose(path['route_points'][-1]['x'],5)
    assert {e['id'] for e in new_edges} <= {e['id'] for e in world['spatial_network']['edges']}
    assert client.get(root+'/replay?at_seconds=0', headers=headers).json()['simulation']['world'] == old


def test_custom_route_survives_scene_save_preview_publish_and_live_replay(exercise, monkeypatch):
    from app.api.routes import operations

    client, headers, demo, *_ = exercise
    clock = [0]
    monkeypatch.setattr(operations, 'effective_elapsed', lambda d: clock[0] if d.status == 'running' else 0)
    def call(method, path, data=None):
        result = client.request(method, '/api/v1'+path, headers=headers, json=data)
        assert result.is_success, result.text[:300]
        return result.json()

    template = next(t for t in call('GET','/scene-templates') if t['code']=='outdoor_patrol')
    root = '/communities/' + demo['community']['id']
    scene = call('POST', root+'/scenes', {'name':'绕行疏散演练', 'template_id':template['id']})
    site = call('GET', root+'/exercise-map')
    marker = next(obj for obj in site['objects'] if obj['name'] == '南侧集合点')
    call('PATCH', root+'/map-objects/'+marker['id'], {'geometry': {'x': 88, 'y': 94}})
    site = call('GET', root+'/exercise-map')
    assert any(edge['kind'] == 'assembly' and xyz(edge['end']) == (88, 94, 0) for edge in site['walkways'])
    junction = {n['name']:n['id'] for n in site['nodes']}
    via = [junction['中部路口'], junction['楼西消防转角']]
    route = dict(building_id=None, exit_node_id=junction['南门出口'], via_node_ids=via)
    params = dict(fire_source_type='custom', resident_count=0, escape_routes=[route],
                  placements=[dict(kind='elder', x=30, y=18, needs_escort=False), dict(kind='fire',x=3,y=98)])
    scene_path = '/scenes/'+scene['id']
    call('PATCH', scene_path+'/parameters', params)
    preview = call('GET', scene_path+'/preview?at_seconds=1')['simulation']
    person = preview['residents'][0]
    assert person['exit'] == 'south'
    assert [p['id'] for p in person['route_points'] if p.get('id') in via] == via
    assert person['route_points'][-3]['id'] == route['exit_node_id']
    assert person['route_points'][-2]['assembly_point_id'] == marker['id']
    call('POST', scene_path+'/publish', {})
    drill = call('POST', scene_path+'/drills', {'name':'疏散路线保留'})
    assert drill['simulation']['world']['parameters']['escape_routes'] == [route]
    session = '/drills/'+drill['id']
    call('PATCH',session+'/state',{'action':'start'})
    clock[0] = 190
    with operations.SessionLocal() as db:
        operations.advance_engine(db, db.get(operations.DrillSession, drill['id']))
    live = call('GET',session)['simulation']['residents'][0]
    assert live['status'] == 'evacuated'
    assert math.dist(xyz(live)[:2], (88, 94)) < 1.
    assert live['escape_route']['via_index'] == 2
    replay = call('GET',session+'/replay?at_seconds=190')['simulation']['residents'][0]
    assert replay['walked_road_ids'] == live['walked_road_ids']
    assert replay['escape_route'] == live['escape_route']
    assert xyz(replay) == xyz(live)
