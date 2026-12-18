"""End-to-end regressions from the review. Use real commands with an isolated logical clock."""
from math import dist
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.api.routes import operations, agent
from app.core.config import get_settings
from app.models.operations import DrillSession
from app.services.agent_contract import goal_constraints
from app.services.agent_planner import interpret_goal
from app.services.agent_solver import optimize
from test_exercise_world import exercise


@pytest.fixture
def patrol_case(client, monkeypatch):
    clock = {"t": 0}
    monkeypatch.setattr(operations, "effective_elapsed", lambda d: clock['t'] if d.status == 'running' else d.elapsed_seconds)
    cfg = get_settings()
    token = client.post('/api/v1/auth/login', json={'username':cfg.bootstrap_admin_username,
                        'password':cfg.bootstrap_admin_password}).json()['access_token']
    def call(method, url, data=None):
        response = client.request(method, '/api/v1'+url, headers={'Authorization':'Bearer '+token}, json=data)
        assert response.is_success, response.text[:500]
        return response.json()
    community = call('POST','/communities/demo',{})
    template = next(t for t in call('GET','/scene-templates') if t['code']=='outdoor_patrol')
    def create(south=False, deadline=30, point=None, blocked=False, detector=None, **extra):
        clock['t'] = 0
        scene = call('POST','/communities/'+community['id']+'/scenes',{'name':'评审核查','template_id':template['id']})
        path = '/scenes/'+scene['id']
        site = call('GET',path+'/patrol-map')
        nodes = {n['name']: n['id'] for n in site['nodes']}
        edges = {e['name']: e['id'] for e in site['edges']}
        side = '南' if south else '北'
        x, y = point or ((84,88) if south else (12,12))
        params = dict(fire_source_type='outdoor_point',ground_point={'x':x,'y':y},start_time='20:00',
            wind_direction='微风',resident_count=3,hydrant_status='available',south_lane_status='blocked' if blocked else 'open',
            detection_deadline_s=deadline,allow_missed_detection=True,
            patrol={'radius_m':5,'start_node_id':nodes[side+'侧路口'],'waypoint_node_ids':[nodes[side+'门出口']],**(detector or {})})
        call('PATCH',path+'/parameters',{**params,**extra})
        call('POST',path+'/publish',{})
        drill = call('POST',path+'/drills',{'name':'实测巡检时序'})
        root = '/drills/'+drill['id']
        def request(method, url='', data=None):
            return call(method,root+url,data)
        def state(action, **kwargs):
            return request('PATCH','/state',dict(action=action,**kwargs))
        def command(kind, **args):
            return request('POST','/commands',dict(kind=kind,command_id=uuid4().hex,arguments=args))
        def tick(t):
            clock['t'] = t
            with operations.SessionLocal() as session:
                operations.advance_engine(session,session.get(DrillSession,drill['id']))
            return request('GET')
        state('start')
        return SimpleNamespace(id=drill['id'],clock=clock,request=request,state=state,command=command,tick=tick,
            replay=lambda t:request('GET','/replay?at_seconds='+str(t)),edges=edges,nodes=nodes)
    return create


def assert_anchor(view):
    robot, patrol = view['robot'], view['simulation']['patrol']
    assert dist((robot['x'],robot['y']),patrol['sensor_xy_m']) < .01
    if patrol['last_sample']['at']==view.get('at_seconds',view.get('elapsed_seconds')):
        assert dist((robot['x'],robot['y']),patrol['last_sample']['sensor_xy_m']) < .01


def test_dispatch_cannot_detect_from_abandoned_route(patrol_case):
    case = patrol_case()
    case.tick(1)
    case.command('robot.command',command='move',x=48,y=38,target='中部路口')
    case.tick(14)
    view = case.replay(14)
    assert_anchor(view)
    assert view['simulation']['patrol']['detected_s'] is None
    assert case.tick(30)['simulation']['patrol']['ignited_s']==30
    for t in range(0,31,2):
        assert_anchor(case.replay(t))


def test_south_lane_merged_and_reopened(patrol_case):
    case = patrol_case(south=True,blocked=True, deadline=40)
    view = case.tick(14)
    network = {e['name']:e['status'] for e in view['simulation']['road_network']['edges']}
    assert network['南门消防通道']=='blocked'
    assert view['simulation']['patrol']['detected_s'] is None
    assert view['simulation']['patrol']['sensor_xy_m']==[66,78]
    case.request('POST','/roads/'+case.edges['南门消防通道']+'/reopen')
    assert case.tick(34)['simulation']['patrol']['detected_s'] is not None
    assert case.replay(12)['simulation']['patrol']['sensor_xy_m']==[66,78]


@pytest.mark.parametrize('pause_at, expected', [(8,[]),(10,[9])])
def test_review_pause_settles_before_end(patrol_case, pause_at, expected):
    case = patrol_case(deadline=9)
    case.tick(8)
    case.clock['t'] = pause_at
    with operations.SessionLocal() as db:
        agent.pause_review(db,db.get(DrillSession,case.id),True)
        db.commit()
    def times(view):
        return [e['elapsed_seconds'] for e in view['events'] if e['event_type']=='fire.ignited']
    assert times(case.request('GET'))==expected
    assert times(case.state('end'))==expected


@pytest.mark.parametrize('goal,forbidden', [
    ('南门消防通道封禁','south'),('禁止走南门','south'),('封闭南门，不封北门','south'),
    ('假设北门暂时关闭','north'),('南门消防通道被车辆堵塞，北门附近有烟雾','south')])
def test_goal_closure_before_preference(goal,forbidden):
    assert goal_constraints(SimpleNamespace(goal=goal))['forbidden_exits']==[forbidden]
    assert interpret_goal(goal,[],False)[0]['exit_preference']!=forbidden


@pytest.mark.parametrize('count,goal', [(3,'南门消防通道封禁，疏散选中居民'),
    (6,'先派消防车到场喷水压制，再分批疏散居民'),(9,'先派消防车到场喷水压制，再分批疏散居民')])
def test_goal_constraints_before_shortlist(exercise,monkeypatch,count,goal):
    monkeypatch.setattr(get_settings(),'decision_solver','ortools_cp_sat')
    client, headers, _, root, *_, start = exercise
    state = start()
    ids = [p['id'] for p in state['simulation']['residents'] if not p['vulnerable']][:count]
    payload = dict(request_id=uuid4().hex,goal=goal,resident_ids=ids,use_model=False)
    review = client.post(root+'/agent/goal-review',headers=headers,json=payload).json()
    run = client.post(root+'/agent/runs',headers=headers,json={**payload,'goal_review_fingerprint':review['fingerprint']})
    assert run.is_success,run.text[:200]
    candidates = run.json()['candidates']
    viable = [c for c in candidates if c['can_apply']]
    assert viable,[c['reason'] for c in candidates]
    if count==3:
        road = next(e['id'] for e in state['simulation']['road_network']['edges'] if e['name']=='南门消防通道')
        assert all(road not in p['route_edge_ids'] and p['exit']!='south' for c in viable for p in c['assignments'])
        assert review['scope']['forbidden_exits']==['south']
    else:
        assert all(c['vehicle_support'] and c['release_policy']['requires_active_suppression'] for c in viable)


def test_long_stair_route_not_reported_unreachable():
    people = {'senior':{'walking_speed':.65,'vulnerable':True}}
    routes = {'north':{'senior':{'route_reachable':True,'route_edge_ids':['stairs']}}}
    result, receipts = optimize(routes,people,[{'id':'stairs','kind':'stairs','length':130}],list(people),
        forbidden={'south'},needs_assist={'senior'},staff=1,at=25,seed=4)
    assert result and all(a['senior']=='north' for a,_ in result)
    assert all(r['horizon_seconds']>300 for r in receipts)


def test_runtime_closed_edge_preserves_travel_and_retreat(patrol_case):
    case = patrol_case()
    before = case.tick(8)['simulation']['patrol']
    case.command('event.inject',event_type='channel_blocked',road_edge_id=case.edges['北门主通道'])
    patrol = case.tick(16)['simulation']['patrol']
    assert patrol['sensor_xy_m']==[30,18] and not patrol['detected_s']
    assert any(frame['at']==8 and dist(frame['xy'],before['sensor_xy_m'])<.001 for frame in patrol['route'])
    assert case.replay(8)['simulation']['patrol']['sensor_xy_m']==before['sensor_xy_m']


def test_replan_cancel_resume_preserves_sampling(patrol_case):
    case = patrol_case(deadline=50)
    case.tick(3)
    move = case.command('robot.command',command='move',x=48,y=38,target='中部路口')
    case.tick(6)
    case.command('robot.command',command='replan')
    case.tick(8)
    case.command('robot.command',command='cancel',task_id=move['robot']['task_queue'][0]['id'])
    case.tick(10)
    case.command('robot.command',command='resume_patrol')
    view = case.tick(43)
    assert view['simulation']['patrol']['detected_s']>10
    for t in range(0,44,2):
        assert_anchor(case.replay(t))


def test_speed_change_settles_deadline_once(patrol_case):
    case = patrol_case(deadline=9)
    case.tick(8)
    case.clock['t'] = 10
    view = case.state('scale',time_scale=4)
    assert view['time_scale']==4 and view['simulation']['patrol']['ignited_s']==9
    case.state('pause')
    case.state('resume')
    assert sum(e['event_type']=='fire.ignited' for e in case.state('end')['events'])==1


def test_deadline_hit_wins_and_no_early_disclosure(patrol_case):
    case = patrol_case(deadline=4,point=(30,18))
    public = case.tick(2)['simulation']['patrol']
    assert public['target_xy_m'] is None and 'distance_m' not in public['last_sample']
    view = case.tick(6)['simulation']['patrol']
    assert view['detected_s']==4 and view['ignited_s'] is None
