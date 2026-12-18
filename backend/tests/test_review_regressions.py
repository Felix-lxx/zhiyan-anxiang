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
    monkeypatch.setattr(operations, "wall_elapsed" if hasattr(operations,"wall_elapsed") else "effective_elapsed", lambda d: clock['t'] if d.status == 'running' else d.elapsed_seconds)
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
        if members := extra.pop('members',None):
            building=next(o for o in site['objects'] if o['type']=='building' and '3号楼' in o['name'].replace(' ',''))
            profile={'placed_members':[dict(building_id=building['id'],**m) for m in members],
                     **{flag+'_count':sum(m.get(flag,False) for m in members) for flag in ('mobility','sleeping','direct_contact')}}
            extra.update(community_profile='night_shift',population_profile=profile)
        if name := extra.pop('object_name',None):
            extra['hazard_object_id'] = next(obj['id'] for obj in site['objects'] if obj['type']==('building' if extra['hazard_type']=='kitchen' else 'charging_shed') and name in obj['name'].replace(' ',''))
            extra['ground_point'] = None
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
        return SimpleNamespace(id=drill['id'],
            history=lambda:call('POST','/communities/'+community['id']+'/drill-history/report.json',{'drill_ids':[drill['id']]}),
            trial=lambda t:call('POST',path+'/preview?trial=true&at_seconds='+str(t),
            {**params,**extra,'allow_missed_detection':False}),preview=lambda t:call('GET',path+'/preview?at_seconds='+str(t)),clock=clock,request=request,state=state,command=command,tick=tick,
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


def test_solver_diagnoses_unassigned_separately():
    people = {key:{'walking_speed':1} for key in ['senior','alone','long']}
    routes = {'north': {key:{'route_reachable':key!='alone','remaining_seconds':50000 if key=='long' else 30}
                        for key in people}}
    _, receipts = optimize(routes,people,[],list(people),forbidden={'south'},
                           needs_assist={'senior'},staff=0,at=1,seed=4)
    assert receipts[0]['unassigned_reasons']=={'senior':'staff_shortage','alone':'unreachable','long':'horizon_exceeded'}


def test_ambiguous_closure_requires_road_selection(patrol_case):
    case = patrol_case()
    state = case.tick(1)
    from fastapi import HTTPException
    from app.services.goal_roads import bind_roads
    with pytest.raises(HTTPException):
        bind_roads(state,SimpleNamespace(goal='假设消防通道封禁，疏散居民'))
    road = case.edges['南门消防通道']
    facts = bind_roads(state,SimpleNamespace(goal='假设南门消防通道封禁，疏散居民'))
    assert facts['road_assumption']=='hypothesis' and facts['forbidden_edge_ids']==[road]
    assert facts['road_constraints'][0]['status']=='open'


def test_planning_only_road_binding_survives_execution(patrol_case):
    case = patrol_case(deadline=60)
    state = case.tick(1)
    person = state['simulation']['residents'][0]['id']
    road = case.edges['南门消防通道']
    payload = dict(request_id=uuid4().hex,goal='疏散选中居民',resident_ids=[person],forbidden_edge_ids=[road])
    review = case.request('POST','/agent/goal-review',payload)
    plan = case.request('POST','/agent/runs',{**payload,'goal_review_fingerprint':review['fingerprint']})
    choice = next(c for c in plan['candidates'] if c['can_apply'])
    case.request('POST','/agent/runs/'+plan['id']+'/actions',dict(action='approve',revision=1,candidate_id=choice['id']))
    view = case.tick(5)
    movement = next(e for e in view['events'] if e['event_type']=='resident.command')
    assert movement['payload']['forbidden_edge_ids']==[road]
    assert road not in view['simulation']['residents'][0]['route_edge_ids']
    assert next(e for e in view['simulation']['road_network']['edges'] if e['id']==road)['status']=='open'


def test_latency_and_unhandled_detection_ignite_once(patrol_case):
    case = patrol_case(point=(30,18),deadline=18,latent_s=3,response_window_s=6,
                       detector={'radius_m':24,'speed_mps':1.2})
    early = case.tick(4)
    assert early['simulation']['patrol']['detected_s'] is None
    assert early['simulation']['fire']['intensity']==0
    detected = case.tick(8)['simulation']['patrol']
    assert detected['detected_s']==8 and detected['response_due_s']==14
    view = case.tick(20)
    assert view['simulation']['patrol']['state']=='ignited'
    assert view['simulation']['patrol']['ignited_s']==14
    assert len([e for e in view['events'] if e['event_type']=='fire.ignited'])==1
    assert case.replay(13)['simulation']['fire']['intensity']==0
    assert case.replay(14)['simulation']['fire']['intensity']>0


def test_two_cars_one_clock_distinct_motion_shared_coverage(patrol_case):
    from app.services.patrol_visibility import decode_cells
    case = patrol_case(deadline=20,point=(90,10),detector={'vehicle_count':2,'speed_mps':3,'strategy':'coverage'})
    state = case.tick(6)
    patrol = state['simulation']['patrol']
    assert len(patrol['vehicles'])==2
    assert len({tuple(v['sensor_xy_m']) for v in patrol['vehicles']})==2
    samples = case.request('GET','/patrol/evidence')['samples']
    assert len(samples)==8
    cells=set()
    for sample in samples:
        assert sample['robot_id'] in ('R-01','R-02')
        delta = decode_cells(sample['coverage_delta'])
        assert not cells & delta
        cells.update(delta)
        assert len(cells)==sample['covered_m2']
        rec = case.replay(sample['at'])['simulation']['patrol']
        car = next(v for v in rec['vehicles'] if v['robot_id']==sample['robot_id'])
        assert dist(car['sensor_xy_m'],sample['sensor_xy_m'])<.001
    assert decode_cells(patrol['coverage'])==cells
    other = patrol_case(deadline=20,point=(10,90),detector={'vehicle_count':2,'speed_mps':3,'strategy':'coverage'})
    assert [v['route'] for v in other.tick(6)['simulation']['patrol']['vehicles']]==[v['route'] for v in patrol['vehicles']]


def test_multiple_fires_are_independent_and_private(patrol_case):
    case = patrol_case(point=(90,5),deadline=9,additional_hazards=[
        {'ground_point':{'x':5,'y':90},'hazard_type':'battery','detection_deadline_s':5}])
    public = case.tick(2)['simulation']
    assert 'additional_hazards' not in public['world']['parameters']
    assert public['patrol']['target_xy_m'] is None
    state = case.tick(11)
    assert sorted((e['elapsed_seconds'],e['payload']['hazard_id']) for e in state['events']
                  if e['event_type']=='fire.ignited')==[(5,'hazard-2'),(9,'hazard-1')]
    assert len(state['simulation']['fire']['sources'])==2
    assert len(case.replay(7)['simulation']['fire']['sources'])==1
    assert case.replay(7)['simulation']['patrol']['hazards'][0]['target_xy_m'] is None


@pytest.mark.parametrize('kind,name,source',[('charging_shed','充电棚','shed_perimeter'),('kitchen','3号楼','building_panel')])
def test_facility_detection_is_at_external_beacon(patrol_case,kind,name,source):
    case = patrol_case(deadline=5,hazard_type=kind,object_name=name,hazard_floor=2,hazard_room='east')
    before = case.tick(2)['simulation']
    assert before['fire']['intensity']==before['fire']['smoke_radius']==0
    assert 'hazard_object_id' not in before['world']['parameters']
    assert before['patrol']['target_xy_m'] is None
    truth = case.request('GET','/patrol/evidence')
    assert truth['samples'][0]['signal_source']==source
    view = case.tick(10)['simulation']
    assert view['patrol']['ignited_s']==5
    assert view['fire']['intensity']>0
    if kind=='kitchen':
        assert view['environment']['indoor']['source_zone_id'].endswith(':2:east')
        assert any(z['smoke_density']>0 for z in view['environment']['indoor']['zones'])


def test_unaccompanied_minor_needs_escort_independently_of_mobility(patrol_case):
    case = patrol_case(members=[dict(floor=2,age=8),dict(floor=2,age=71)])
    child,adult = case.tick(1)['simulation']['residents'][:2]
    assert child['age']==8 and child['vulnerable'] and 'child' in child['traits']
    assert 'mobility' not in child['traits'] and '陪同' in child['profile_label']
    assert not adult['vulnerable']
    assert child['walking_speed']==adult['walking_speed']
    goal = case.request('POST','/agent/goal-review',{'goal':'疏散3号楼的儿童，安排接应','request_id':uuid4().hex,'use_model':False})
    assert goal['summary']['total']==goal['summary']['priority']==1


def test_designer_can_select_real_indoor_room_before_ignition_without_disclosing_it_in_drill(patrol_case):
    case = patrol_case(deadline=40,hazard_type='kitchen',object_name='3号楼',hazard_floor=2,hazard_room='east')
    preview=case.preview(0)['simulation']
    assert preview['environment']['indoor']['source_zone_id'].endswith(':2:east')
    assert not any(zone['smoke_density'] for zone in preview['environment']['indoor']['zones'])
    assert not preview['fire']['intensity']
    live=case.tick(1)['simulation']
    assert not live['environment'].get('indoor')
    assert not live['world'].get('indoor_environment')
    assert 'ignition_position' not in live['world']['fire_source']


def test_preview_can_explain_unobservable_point_without_silently_permitting_publication(patrol_case):
    case=patrol_case(deadline=7,point=(92,10))
    trial=case.trial(7)
    assert not trial['configuration_validation']['passed']
    assert trial['configuration_validation']['issue_details'][0]['code']=='insufficient_observations'
    assert trial['simulation']['patrol']['ignited_s']==7
    assert trial['simulation']['patrol']['samples'][-1]['reason']=='out_of_range'
    assert case.preview(1)['configuration_validation']['passed']


def test_manual_robot_beyond_midpoint_stops_when_lone_edge_closes(patrol_case):
    case=patrol_case(deadline=35)
    move=case.command('robot.command',command='move',x=12,y=12,target='北门出口')
    task=move['robot']['task_queue'][0]
    halfway=int(task['ends_at_seconds']*.7)
    before=case.tick(halfway)
    edge=case.edges['北门主通道']
    case.command('event.inject',event_type='channel_blocked',road_edge_id=edge)
    closed=case.tick(halfway+12)
    assert closed['robot']['state']=='blocked'
    assert dist(closed['simulation']['patrol']['sensor_xy_m'],before['simulation']['patrol']['sensor_xy_m'])<.001
    assert not closed['simulation']['patrol']['detected_s']
    case.request('POST','/roads/'+edge+'/reopen')
    assert case.tick(halfway+23)['robot']['state']=='arrived'
    assert_anchor(case.replay(halfway+8))


def test_closed_edge_is_not_an_access_leg_to_a_mid_road_target(patrol_case):
    case=patrol_case()
    case.command('event.inject',event_type='channel_blocked',road_edge_id=case.edges['北门主通道'])
    preview=case.request('POST','/robot/preview',dict(command='move',x=25.5,y=16.5,target='封闭路段内部'))
    assert not preview['can_apply']


def test_robot_dispatch_does_not_advance_while_planning(patrol_case,monkeypatch):
    case=patrol_case()
    base=case.tick(4)
    plan=operations.plan_robot_route
    def slow_plan(*args,**kwargs):
        case.clock['t']=7
        return plan(*args,**kwargs)
    monkeypatch.setattr(operations,'plan_robot_route',slow_plan)
    move=case.command('robot.command',command='move',x=48,y=38,target='中部路口')
    issued=next(e for e in move['events'] if e['event_type']=='robot.target_assigned')
    assert issued['elapsed_seconds']==4
    assert move['robot']['task_queue'][0]['starts_at_seconds']==4
    assert case.replay(4)['simulation']['patrol']['sensor_xy_m']==base['simulation']['patrol']['sensor_xy_m']
    assert_anchor(case.tick(8))


def test_agent_robot_move_uses_same_patrol_history(patrol_case):
    from app.models.agent import AgentRun
    from app.services.agent_workflow import advance_run
    case=patrol_case(deadline=60)
    data=case.tick(2)
    resident=next(p for p in data['simulation']['residents'] if not p['vulnerable'])
    run=case.request('POST','/agent/runs',{'request_id':uuid4().hex,'goal':'疏散选中居民，安排机器人到楼门广播',
        'use_model':False,'resident_ids':[resident['id']],'robot_broadcast':True,'include_case_tasks':False})
    candidate=next(c for c in run['candidates'] if c['can_apply'] and not c.get('vehicle_support'))
    case.request('POST','/agent/runs/'+run['id']+'/actions',{'action':'approve','revision':1,'candidate_id':candidate['id']})
    for t in range(3,8):
        case.tick(t)
        with operations.SessionLocal() as session:
            advance_run(session,session.get(AgentRun,run['id']),SimpleNamespace(username=get_settings().bootstrap_admin_username))
        if case.request('GET')['robot']['task_queue']:break
    issued=case.tick(9)
    assert issued['robot']['task_queue']
    assert not issued['simulation']['patrol']['automatic']
    assert_anchor(issued)
    for t in range(0,9,2):assert_anchor(case.replay(t))


def test_fleet_auto_starts_do_not_overlap_standby_emergency_vehicles(patrol_case):
    case=patrol_case(detector={'vehicle_count':3,'strategy':'coverage'})
    view=case.tick(0)['simulation']
    cars=view['patrol']['vehicles']
    assert len(cars)==3 and len(view['vehicles'])==2
    for car in cars:
        for truck in view['vehicles']:
            assert dist(car['sensor_xy_m'],(truck['x'],truck['y']))>=4


def test_robot_connector_retreats_to_approach_node_instead_of_crossing_a_closed_lane():
    from app.services.drill_simulation import plan_route
    nodes=[dict(id=k,name=k,x=x,y=y) for k,x,y in [('A',0,0),('B',20,0),('C',10,12)]]
    edges=[dict(id=a+b,name=a+b,start_node_id=a,end_node_id=b,width_meters=4,
                status='blocked' if a+b=='AB' else 'open') for a,b in [('A','B'),('A','C'),('C','B')]]
    graph=dict(nodes=nodes,edges=edges,actor_clearance=.85,approach_node_id='A')
    _,points,chosen,_,_=plan_route(graph,(14.,0.),(20.,0.))
    assert points[1]['node_id']=='A' and chosen==['AC','CB']
    assert len(plan_route(graph,(0.,0.),(14.,1.))[1])==1
    assert len(plan_route(graph,(0.,0.),(13.,-4.))[1])==1
    assert len(plan_route(graph,(20.,0.),(10.,12.))[1])>=2


def test_robot_routing_honours_plan_only_road_exclusion_without_changing_public_network(patrol_case):
    case=patrol_case()
    edge=case.edges['北门主通道']
    with operations.SessionLocal() as session:
        drill=session.get(DrillSession,case.id)
        _,points,_,_,_=operations.plan_robot_route(session,drill,(30,18),(12,12),forbidden_edge_ids=[edge])
        assert len(points)==1
        _,points,edges,_,_=operations.plan_robot_route(session,drill,(30,18),(12,12))
        assert len(points)>1 and edge in edges
