"""Pedestrians follow the displayed flame front, never the smoke halo or burn scar."""
import json
import math
from copy import deepcopy

import pytest

from app.services.navigation_geometry import building_obstacles, clear_segment
from app.services.pedestrian_clearance import PedestrianClearance, Flame
from app.services.spatial_simulation import simulate, xyz
from test_drill_simulation import event


def _street(*, width=1.2, detour=False, start='a', goal='b', helper=None):
    """Short streets allow checking each 0.5 s motion sample including turns."""
    coords = {'a': (15, 15), 'b': (35, 15), 'c': (15, 29), 'd': (35, 29)}
    keys = ['ab', 'ac', 'cd', 'db'] if detour else ['ab']
    nodes = {k: dict(id=k, x=x, y=y, height=0, kind='outdoor', name=k, is_exit=k==goal)
             for k, (x, y) in coords.items() if detour or k in 'ab'}
    edges = [dict(id=key, name=key, start_node_id=key[0], end_node_id=key[1],
                  start=nodes[key[0]], end=nodes[key[1]], width_meters=width,
                  status='open', kind='outdoor') for key in keys]
    roads = dict(nodes=list(nodes.values()), edges=edges)
    person = dict(id='resident', label='居民', x=nodes[start]['x'], y=nodes[start]['y'], height=0,
                  start_node_id=start, vulnerable=bool(helper), needs_escort=bool(helper),
                  indoor_stage='outdoor', preparation_seconds=0, walking_speed=1.)
    return dict(pedestrian_fire_avoidance_version=1, parameters={}, objects=[], ignition_mode='map',
                fire_origin=dict(x=25, y=15), robot_origin=nodes[helper or start], residents=[person],
                road_network=roads, spatial_network={**roads, 'destinations': {'north': goal, 'south': 'c' if detour else goal}})


def _ignite(x=25., y=15., at=0, key='fire', *, height=0., building=None):
    return event('fire.ignited', at,
                 dict(origin=[x, y, height], hazard_id=key, reason='map', source='fire',
                      object_id=building, task_id='incident-'+key, intensity=18.), 2)


def _out(at, key='fire'):
    return event('task.completed', at, {'task_id': 'incident-'+key}, 3)


def _release(*, assist=False):
    return event('resident.command', 0, dict(resident_ids=['resident'], exit='north',
                                            action='priority_assist' if assist else 'evacuate'))


def _person(world, history, t):
    return simulate(world, history, t)['residents'][0]


def test_new_front_stops_admission_without_mutating_roads_and_old_world_replays():
    world = _street()
    history = [_release(), _ignite()]
    frozen = deepcopy(world)
    stopped = simulate(world, history, 16)
    person = stopped['residents'][0]
    assert person['fire_avoidance']=='waiting' and not person['route_reachable']
    assert not person['route_edge_ids'] and len(person['route_points']) == 1
    assert '明火' in person['behavior'] and xyz(person) == (15,15,0)
    assert stopped['road_network']['edges'][0]['status']=='open'
    assert not stopped['environment']['blockages']
    assert world == frozen
    limit = stopped['fire']['pedestrian_limits'][0]
    assert limit['radius'] > stopped['fire']['sources'][0]['flame_radius']
    assert limit['height'] == 0
    assert 'pedestrian_limits' not in simulate(world, history + [_out(17)], 18)['fire']
    del world['pedestrian_fire_avoidance_version']
    old = _person(world, history, 16)
    assert old['x'] > 25 and 'fire_avoidance' not in old


def test_different_sources_and_manual_closures_release_independently():
    world = _street(detour=True)
    history = [_release(), _ignite()]
    assert _person(world, history, 0)['route_edge_ids'] == ['ac','cd','db']
    history += [_ignite(15,22,key='other'), _out(3, 'other')]
    assert not _person(world, history, 1)['route_reachable']
    assert _person(world, history, 3)['route_edge_ids'] == ['ac','cd','db']
    history += [event('inject.channel_blocked',3,{'blocked_edge_id':'ac'},4),
                event('road.reopened',4,{'blocked_edge_id':'ab'},5)]
    assert not _person(world, history, 5)['route_reachable']
    history += [_out(6)]
    after = simulate(world, history, 7)
    assert after['fire']['intensity'] == 0 and after['fire']['smoke_radius'] > 0
    assert after['fire']['sources'][0]['burn_radius'] > 0
    assert after['road_network']['edges'][1]['status']=='blocked'
    assert after['residents'][0]['route_edge_ids']==['ab']
    assert 'fire_avoidance' not in after['residents'][0]
    assert _person(world, history, 30)['status']=='evacuated'


def test_in_flight_ignition_retreat_replan_and_checkpoint_seek():
    world = _street(detour=True)
    history = [_release(), _ignite(at=5)]
    cp = {}
    before = simulate(world, history, 5, checkpoint_out=cp)['residents'][0]
    assert before['fire_avoidance']=='retreating'
    assert before['route_edge_ids']==['ab','ac','cd','db']
    assert before['route_points'][1]['id']=='a' and before['x']==20
    assert _person(world, history, 5.5)['x']==19.5
    assert _person(world, history, 10)['x']==15
    assert _person(world, history, 12)['y']==17
    assert _person(world, history, 63)['status']=='evacuated'
    for at in (4,5,8,16,63):
        assert simulate(world, history, at, checkpoint=json.loads(json.dumps(cp))) == simulate(world, history, at)
    # Same logical instant with a new flame behind the walker. Neither leg can be taken.
    history += [_ignite(17,15,5,'rear')]
    trapped = simulate(world, history, 8, checkpoint=cp)
    assert trapped == simulate(world, history, 8)
    person = trapped['residents'][0]
    assert person['fire_avoidance']=='waiting' and person['x']==20
    assert not person['route_edge_ids'] and len(person['route_points'])==1
    history += [_out(9)]
    assert _person(world, history, 10)['x']==21


def test_ignition_behind_an_occupied_walker_does_not_send_them_back_through_fire():
    world = _street()
    history = [_release(), _ignite(19.5,15,5)]
    p = _person(world, history, 5)
    assert p['fire_avoidance']=='escaping' and p['route_reachable']
    assert _person(world, history, 6)['x']==21.
    assert _person(world, history, 21)['status']=='evacuated'
    closure = event('inject.channel_blocked',5,{'blocked_edge_id':'ab'},4)
    assert _person(world, [*history,closure], 6)['fire_avoidance']=='waiting'


@pytest.mark.parametrize('start,goal',[('a','b'),('b','a')])
def test_open_side_lane_bends_in_both_directions_without_clipping_building(start, goal):
    world = _street(width=6.5, start=start, goal=goal)
    world['objects'] = [dict(id='block', type='building', x=25,y=12.8,width=5,depth=2.)]
    # Use a stationary shed flame to measure the exact lane without front expansion.
    world.pop('ignition_mode')
    snapshot = _person(world, [_release()], 0)
    assert snapshot['route_edge_ids']==['ab'] and len(snapshot['route_points'])==2
    assert 'walk_path' in snapshot
    path = [xyz(p) for p in snapshot['walk_path']]
    assert Flame(25,15,0,1.5,None).permits(path)
    assert all(clear_segment(a,b,building_obstacles(world),.22) for a,b in zip(path,path[1:]))
    points = [xyz(_person(world, [_release()], i*.5)) for i in range(46)]
    assert min(math.dist(p,(25,15,0)) for p in points) > 1.5
    assert max(math.dist(a,b) for a,b in zip(points,points[1:])) <= .500001
    assert points[-1] == pytest.approx(path[-1])


def test_helper_cannot_meet_across_a_fire_and_resumes_after_suppression():
    world = _street(helper='b')
    history = [_release(assist=True), _ignite()]
    state = simulate(world,history,10)
    h = state['helpers'][0]
    assert h['state']=='blocked' and h['fire_avoidance']=='waiting'
    assert not state['residents'][0]['assisted'] and h['x']==35
    history.append(_out(11))
    met = simulate(world, history, 27)
    assert met['residents'][0]['assisted'] and met['helpers'][0]['state']=='escorting'
    assert simulate(world,history,45)['helpers'][0]['state']=='completed'


def test_only_the_affected_building_and_storey_are_blocked():
    world = _street()
    world['objects']=[dict(id='home',type='building',x=25,y=15,width=21,depth=3)]
    nodes,edges={},{}
    for floor,building in [(1,'home'),(2,'home'),(2,'other')]:
        eid = building+str(floor)
        for key,x in [('a',15),('b',35)]:
            nodes[eid+key]=dict(id=eid+key,x=x,y=15,height=(floor-1)*3.2+.18,building_id=building)
        edges[eid] = dict(id=eid,kind='corridor',start_node_id=eid+'a',end_node_id=eid+'b',
                          status='open',width_meters=1.2)
    history=[_ignite(height=3.38,building='home')]
    guard=PedestrianClearance(world,history,nodes,edges,[])
    guard.sync(dict(intensity=32,sources=[dict(hazard_id='fire',origin=(25,15,3.38),intensity=32,
                                              burn_center=(25,15,3.38),flame_radius=2.)]))
    assert guard.blocked=={('home2','home2a'),('home2','home2b')}
    guard.sync(dict(intensity=0))
    assert not guard.blocked


def test_fire_between_escort_and_resident_cannot_pull_the_helper_through_the_front():
    world = _street(helper='a')
    history = [_release(assist=True), _ignite(20.5, 15, at=5), _out(8)]
    cp = {}
    state = simulate(world, history, 5, checkpoint_out=cp)
    frozen = json.loads(json.dumps(cp))
    p, h = state['residents'][0], state['helpers'][0]
    assert h['x'] < 20.5 < p['x'] and h['state']=='escorting'
    for actor in (p, h):
        assert actor['fire_avoidance']=='waiting'
        assert not actor['route_reachable'] and len(actor['route_points'])==1
    for at in (5, 6.5, 8, 11, 35):
        frame = simulate(world, history, at, checkpoint=frozen)
        assert frame == simulate(world, history, at)
        if at <= 8:
            assert xyz(frame['residents'][0]) == xyz(p)
            assert xyz(frame['helpers'][0]) == xyz(h)
    assert frame['residents'][0]['status']=='evacuated'
    assert frame['helpers'][0]['state']=='completed'


def test_route_exits_through_another_street_on_same_tick_ignition():
    world = _street(detour=True)
    world['parameters']['auto_evacuate'] = True
    history = [event('robot.alarm_confirmed', 0, {}), _ignite()]
    p = _person(world, history, 0)
    assert p['exit']=='south' and p['route_edge_ids']==['ac']
    # An explicit order is never silently replaced with another destination.
    p = _person(world, [*history, _release()], 0)
    assert p['exit']=='north' and p['route_edge_ids']==['ac','cd','db']


def test_charging_shed_does_not_become_the_only_access_to_a_front_door():
    from app.services.spatial_world import add_spatial_layout
    home = dict(id='home', type='building', name='住宅', x=62, y=31, width=12, depth=8, floors=2)
    shed = dict(id='shed', type='charging_shed', x=66, y=43, width=5, depth=3)
    roads = dict(nodes=[dict(id='service', name='棚内作业点', x=68, y=44, is_exit=False),
                        dict(id='gate', name='出口', x=48, y=38, is_exit=True)], edges=[])
    world = add_spatial_layout(dict(parameters={}, objects=[home,shed], residents=[],
                                     road_network=roads), home)
    connectors = [e for e in world['spatial_network']['edges'] if e['kind']=='outdoor']
    assert connectors[-1]['end_node_id']=='gate'
    assert all(clear_segment(xyz(e['start']), xyz(e['end']), [home,shed], .22) for e in connectors)


def test_stairs_consider_height_at_the_crossing_in_both_directions():
    stairs = [(0,0,0.), (5,0,3.2)]
    for path in (stairs, stairs[::-1]):
        assert Flame(0,0,3.2,.6,'home').permits(path)
        assert not Flame(4,0,3.2,.6,'home').permits(path)
        assert not Flame(2,0,1.6,.6,'home').permits(path)


def test_dormant_session_with_an_occupied_lane_stops_at_next_suppression():
    world = _street()
    # A long-running exercise can be reopened after both fronts have grown
    # around an occupied lane. Do not fast-forward past the release event.
    history = [_release(), _ignite(at=5), _ignite(17,15,5,'rear'),
               _out(4000), _out(4000, 'rear')]
    cp = {}
    before = simulate(world, history, 3998, checkpoint_out=cp)['residents'][0]
    assert before['x']==20 and before['fire_avoidance']=='waiting'
    assert before['smoke_exposure'] > 1000
    after = simulate(world, history, 4001, checkpoint=cp)['residents'][0]
    assert after['x']==21 and 'fire_avoidance' not in after
    assert _person(world, history, 4020)['status']=='evacuated'


def test_automatic_choice_includes_the_last_assembly_segment():
    world = _street(detour=True)
    world['parameters']['auto_evacuate'] = True
    graph = world['spatial_network']
    hub = next(n for n in graph['nodes'] if n['id']=='c')
    slot = dict(id='berth', name='集合位', kind='assembly', x=15, y=33, height=0)
    graph['nodes'].append(slot)
    graph['berths'] = {'south': {'resident':'berth'}}
    graph['edges'].append(dict(id='final', name='清点通道', kind='assembly', start=hub, end=slot,
                               start_node_id='c', end_node_id='berth', width_meters=.8, status='open'))
    alarm = event('robot.alarm_confirmed', 0, {})
    assert _person(world, [alarm], 0)['exit']=='south'
    p = _person(world, [alarm, _ignite(15, 31)], 0)
    assert p['exit']=='north' and p['route_reachable'] and p['route_edge_ids']==['ab']
