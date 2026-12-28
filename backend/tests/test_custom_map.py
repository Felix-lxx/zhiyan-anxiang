"""One director exercise: assemble, trigger incidents, resolve, replay."""
from uuid import uuid4

from app.api.routes import operations
from app.core.config import get_settings
from app.models.operations import DrillSession


def test_free_placement_and_live_map(client, monkeypatch):
    time = [0]
    monkeypatch.setattr(operations, 'wall_elapsed', lambda d: time[0] if d.status == 'running' else d.elapsed_seconds)
    cfg = get_settings()
    login = client.post('/api/v1/auth/login', json={'username': cfg.bootstrap_admin_username,
                                                   'password': cfg.bootstrap_admin_password}).json()

    def call(method, path, data=None):
        r = client.request(method, '/api/v1'+path, json=data,
                           headers={'Authorization':'Bearer '+login['access_token']})
        assert r.is_success, r.text[:900]
        return r.json()

    community = call('POST', '/communities/demo', {})
    template = next(t for t in call('GET','/scene-templates') if t['code']=='outdoor_patrol')
    base = '/communities/'+community['id']
    scene = call('POST', base+'/scenes', {'name':'自由布置联演', 'template_id':template['id']})
    path = '/scenes/'+scene['id']
    site = call('GET', base+'/exercise-map')
    building = next(o for o in site['objects'] if o['type']=='building' and o['rooms'])
    edge = next(e for e in site['edges'] if '南门' in e['name'])
    room = dict(x=building['x'], y=building['y'], object_id=building['id'],
                floor=2, room_key=building['rooms'][0]['key'])
    params = dict(fire_source_type='custom', resident_count=3, placements=[
        dict(kind='elder', x=25, y=14, count=2), dict(kind='elder', **room, needs_escort=False),
        dict(kind='fire', **room), dict(kind='fire', x=43, y=30, at_s=9),
        dict(kind='block', x=81, y=84, edge_ids=[edge['id']])])
    call('PATCH', path+'/parameters', params)
    preview = call('GET', path+'/preview?at_seconds=10')['simulation']
    assert len(preview['fire']['sources']) == 2
    call('POST', path+'/publish', {})
    drill = call('POST', path+'/drills', {'name':'地图实操'})
    assert drill['simulation']['fire']['intensity']==0
    root = '/drills/'+drill['id']

    def state(action):
        return call('PATCH', root+'/state', {'action':action})

    def draw(kind, **kwargs):
        return call('POST', root+'/commands', dict(command_id=uuid4().hex, kind='map.apply',
                   arguments=dict(kind=kind, **kwargs)))

    def replay(s):
        return call('GET',root+'/replay?at_seconds='+str(s))['simulation']

    def tick(s):
        time[0] = s
        with operations.SessionLocal() as session:
            operations.advance_engine(session,session.get(DrillSession,drill['id']))
        return call('GET', root)

    sim = state('start')['simulation']
    assert len(sim['fire']['sources'])==1 and sim['fire']['sources'][0]['origin'][2]>3
    assert sim['summary']['total']==6 and sim['summary']['vulnerable']==2
    assert sim['residents'][3]['x']==25 and sim['residents'][3]['y']==14
    assert sim['residents'][5]['start_zone_id'].endswith(room['room_key'])
    assert len(sim['helpers'])==2
    assert all(edge['id'] not in p['route_edge_ids'] for p in sim['residents'])
    time[0] = 12
    snapshot = state('pause')
    assert len(snapshot['simulation']['fire']['sources'])==2
    assert len(replay(8)['fire']['sources'])==1
    assert len(replay(9)['fire']['sources'])==2
    assert draw('reopen', x=80, y=80, edge_ids=[edge['id']])['simulation']['environment']['south_lane']=='open'
    assert draw('elder', x=19, y=13, age=81)['simulation']['summary']['total']==7
    assert replay(11)['summary']['total']==6
    assert replay(12)['residents'][-1]['age']==81
    state('resume')
    tick(14)
    draw('tree_fire', x=5, y=8)
    draw('explosion', x=13, y=13, radius_m=3)
    draw('burnout', x=79, y=82, edge_ids=[edge['id']])
    draw('burnout', x=58, y=55, break_type='power')
    draw('collapse', x=building['x'], y=building['y'], object_id=building['id'])
    view = draw('stampede', x=25, y=14)
    assert view['simulation']['environment']['power_interrupted']
    assert view['simulation']['environment']['south_lane']=='blocked'
    assert len(view['simulation']['world']['map_incidents'])==8
    assert len(view['simulation']['fire']['sources'])==4
    from app.services.state_store import persist_snapshot, load_snapshot
    with operations.SessionLocal() as session:
        persist_snapshot(session, session.get(DrillSession, drill['id']), view, force=True)
        restored = load_snapshot(session, drill['id'], view['state_version'])['simulation']['world']
        assert restored['map_incidents'] == view['simulation']['world']['map_incidents']
        assert len(restored['residents']) == 7
        assert restored['fire_origin'] == view['simulation']['world']['fire_origin']
        # Restart with only the serialised checkpoint available.
        from app.services import simulation_checkpoints
        monkeypatch.setattr(simulation_checkpoints, '_states', simulation_checkpoints.OrderedDict())
    cold = call('GET', root)['simulation']
    assert cold['summary'] == view['simulation']['summary']
    assert cold['world']['map_incidents'] == view['simulation']['world']['map_incidents']
    assert any(p.get('rescue_holds') for p in view['simulation']['residents'])
    task = next(t for t in view['tasks'] if '伤员' in t['title'])
    for action in ('accept', 'arrive', 'submit'):
        if action=='submit':
            time[0]=18
        call('POST', root+'/tasks/'+task['id']+'/actions',
             {'action': action, 'evidence':'已完成现场救援核验'})
    final = state('end')
    assert final['simulation']['world']['map_incidents'][-1]['resolved']
    assert len(replay(13)['world']['map_incidents'])==2
    assert len(replay(18)['world']['map_incidents'])==8
    assert replay(18)['summary']==final['simulation']['summary']


def test_wind_and_suppression_per_fire():
    """A hose shrinks the selected flame, while the other front advances."""
    from app.services.fire_environment import EnvironmentTimeline

    world = dict(ignition_mode='map', parameters={'wind_direction': '西风'},
                 objects=[dict(id='block', type='building'), dict(id='shed', type='charging_shed')])
    def ignition(number, target):
        return dict(event_type='fire.ignited', elapsed_seconds=1, sequence=number,
                    payload=dict(reason='map', source='fire', hazard_id=str(number), object_id=target,
                                 intensity=18, origin=[32, 43, 0]))
    events = [ignition(1, None), ignition(2, 'shed'), ignition(3, 'block'),
              dict(event_type='vehicle.action_started', sequence=4, elapsed_seconds=20,
                   payload=dict(action='spray', hazard_id='1', action_id='water', duration_seconds=30))]
    curve = EnvironmentTimeline(world, events)
    def sample(t):
        return curve.at(t)[0]['sources']

    before, active, after = sample(20), sample(29), sample(90)
    assert before[0]['burn_center'][0]>32 and before[0]['burn_center'][1]==43
    assert 0<active[0]['flame_radius']<before[0]['flame_radius']
    assert after[0]['intensity']==after[0]['flame_radius']==0
    assert after[0]['burn_radius']==sample(40)[0]['burn_radius']>before[0]['burn_radius']
    assert after[1]['flame_radius']>after[2]['flame_radius']>0
    assert after[1]['burn_center'][0]>32 and after[2]['burn_center']==[32,43,0]
    assert sample(20)==before


def test_group_stands_inside_boundary_and_keeps_assembly_slots():
    from app.schemas.map_director import MapPlacement
    from app.services.custom_layout import add_people, standing_points
    from app.services.spatial_world import add_spatial_layout

    building = dict(id='lot', type='building', name='1 号楼', x=50, y=50, width=9, depth=8, floors=3)
    exit_node = dict(id='north', name='出口', x=4, y=3, is_exit=True)
    world = add_spatial_layout(dict(objects=[building], residents=[], parameters={'fire_source_type':'custom'},
                                    road_network=dict(nodes=[exit_node], edges=[])), building)
    item = MapPlacement(kind='elder', x=.2, y=.3, count=20)
    old = add_people(world, item, 'first')
    graph = world['spatial_network']
    initial = dict(graph['berths']['north'])
    # Returning to a vacated point should use the actual click again.
    points = standing_points(world, item, [])
    assert points[0]==[.2,.3,0]
    add_people(world, item, 'again', live=True)
    assert len({(p['x'],p['y']) for p in world['residents']})==40
    assert all(0<=p['x']<=100 and 0<=p['y']<=100 for p in world['residents'])
    assert all(initial[pid]==graph['berths']['north'][pid] for pid in old)
    slots = set(graph['berths']['north'].values())
    assert len({(n['x'],n['y']) for n in graph['nodes'] if n['id'] in slots})==40
