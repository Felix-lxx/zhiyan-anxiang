"""Time-ordered sampling for independent patrol vehicles and hazard clocks.

Navigation receives a public map, never an alarm address. Only the detector
joins that trajectory to private targets. All normal views redact the join.
"""
from collections import Counter
from functools import lru_cache

from app.services.patrol_runtime import (ROAD_EVENTS, compile_motion, event_payload, ground_pose,
                                         motion_projection, route_at)
from app.services.patrol_visibility import (Occluder, coverage_cells, decode_cells, encode_cells, observation,
                                            visible_cells, visible_polygon)


def vehicles(survey, events):
    public = {k:survey[k] for k in ('nodes','edges','detector','bounds_m','solids','seed','version')}
    for i,node in enumerate(survey['starts']):
        car = {**public,'origin_node_id':node,'seed':survey['seed']+i}
        if i:
            # The manually dispatched main vehicle never steers the other cars.
            history = [e for e in events if e.event_type in ROAD_EVENTS]
            if survey['detector']['strategy']=='coverage':
                car['detector'] = {**survey['detector'],'waypoint_node_ids':[]}
        else:
            history = events
        yield f'R-{i+1:02}',car,history


def poses_at(routes, at):
    return {rid:ground_pose(route_at(versions,at),at) for rid,versions in routes.items()}


def blockers(survey, walls, poses, rid):
    if survey['detector'].get('obstacle_profile')!='structures_and_vehicles':
        return walls
    return walls+tuple(Occluder(other,x-.65,y-.65,x+.65,y+.65,1.45)
                       for other,((x,y,_),_) in poses.items() if other!=rid)


def reading(config, hazard, at, pose, walls):
    origin,heading = pose
    enabled = at>=hazard['latent_s'] and not any(a<=at<b for a,b in config.get('signal_gaps_s',[]))
    hit = observation(origin,hazard['target'],heading,walls,radius_m=config['radius_m'],
                      fov_deg=config['fov_deg'],signal_present=enabled)
    if not enabled and at<hazard['latent_s']:
        hit['reason']='latent'
    return {**hit,'signal_source':hazard['source'],'target_xy_m':hazard['target'][:2],
            'hazard_id':hazard['id'],'accuracy':hazard['accuracy']}


def observable_hazards(survey):
    config = survey['detector']
    walls = tuple(Occluder(**o) for o in survey['solids'])
    routes = {k:compile_motion(car,[],config['deadline_s'])[0] for k,car,_ in vehicles(survey,[])}
    streak,found = Counter(),set()
    for at in range(0,config['deadline_s']+1,config['sample_period_s']):
        poses = poses_at(routes,at)
        for rid,pose in poses.items():
            solids = blockers(survey,walls,poses,rid)
            for h in survey['hazards']:
                key = rid,h['id']
                if at>h['deadline_s'] or h['id'] in found:
                    continue
                streak[key] = streak[key]+1 if reading(config,h,at,pose,solids)['hit'] else 0
                if streak[key]>=config['required_hits']:
                    found.add(h['id'])
        if len(found)==len(survey['hazards']):
            break
    return found


def milestones(events):
    facts = {}
    for e in events:
        if e.event_type in ('hazard.detected','fire.ignited','hazard.resolved'):
            facts[e.payload.get('hazard_id','hazard-1'),e.event_type] = e.elapsed_seconds
    return facts


def due_at(h, facts):
    detected = facts.get((h['id'],'hazard.detected'))
    return h['deadline_s'] if detected is None else detected+h['response_window_s']


def pending(h, facts):
    return all((h['id'],kind) not in facts for kind in ('hazard.resolved','fire.ignited'))


@lru_cache(maxsize=192)
def _region(origin,heading,walls,radius,fov):
    return visible_polygon(origin,heading,walls,radius_m=radius,fov_deg=fov)


def fleet_records(survey,events,through):
    config = survey['detector']
    period,required = config['sample_period_s'],config['required_hits']
    hazards = survey['hazards']
    facts = milestones(events)
    last = next((e for e in reversed(events) if e.event_type=='patrol.sampled'),None)
    next_at = (last.elapsed_seconds+period) if last else 0
    stop = min(through,config['deadline_s'])
    if next_at>stop and not any(pending(h,facts) and due_at(h,facts)<=through for h in hazards):
        return
    covered,streak = set(),Counter()
    for event in events:
        if event.event_type=='patrol.sampled':
            data = event.payload
            covered.update(decode_cells(data['coverage_delta']))
            for item in data.get('observations',[data]):
                streak[data['robot_id'],item['hazard_id']] = item['consecutive_hits']
    bounds = survey['bounds_m']
    walls = tuple(Occluder(**wall) for wall in survey['solids'])
    eligible = coverage_cells(*bounds,walls)
    routes = {rid:compile_motion(car,history,through)[0] for rid,car,history in vehicles(survey,events)}
    while True:
        deadlines = [due_at(h,facts) for h in hazards if pending(h,facts) and due_at(h,facts)<=through]
        times = deadlines+([next_at] if next_at<=stop else [])
        if not times:
            break
        at = min(times)
        if at==next_at and at<=stop:
            poses = poses_at(routes,at)
            confirmations = {}
            for rid,(origin,heading) in poses.items():
                solids = blockers(survey,walls,poses,rid)
                samples = []
                for h in hazards:
                    hid = h['id']
                    result = reading(config,h,at,(origin,heading),solids)
                    counting = pending(h,facts) and (hid,'hazard.detected') not in facts
                    if counting:
                        streak[rid,hid] = streak[rid,hid]+1 if result['hit'] else 0
                        if streak[rid,hid]>=required:
                            confirmations.setdefault(hid,(rid,h))
                    samples.append({**result,'consecutive_hits':streak[rid,hid],'counting':counting})
                radius,fov = config['radius_m'],config['fov_deg']
                cells = visible_cells(origin,heading,solids,eligible,width=bounds[0],height=bounds[1],
                                      radius_m=radius,fov_deg=fov)
                delta = cells-covered
                covered.update(delta)
                yield 'patrol.sampled',at,{**samples[0],'observations':samples,'robot_id':rid,
                    'sample_index':at//period,'sensor_xy_m':origin[:2],'sensor_height_m':origin[2],
                    'heading_deg':heading,'radius_m':radius,'fov_deg':fov,'required_hits':required,
                    'visible_polygon_xy_m':_region(origin,heading,solids,radius,fov),
                    'coverage_delta':encode_cells(delta),'covered_m2':len(covered),'eligible_m2':len(eligible),
                    'algorithm_version':survey['version']}
            for hid,(rid,h) in confirmations.items():
                facts[hid,'hazard.detected'] = at
                yield 'hazard.detected',at,{'hazard_id':hid,'robot_id':rid,'target_xy_m':h['target'][:2],
                    'sample_index':at//period,'confirmed_hits':required,'response_due_s':due_at(h,facts),
                    'accuracy':h['accuracy'],'signal_source':h['source'],'algorithm_version':survey['version']}
            next_at += period
        for h in hazards:
            hid = h['id']
            if pending(h,facts) and due_at(h,facts)==at:
                facts[hid,'fire.ignited'] = at
                reason = 'unverified_timeout' if (hid,'hazard.detected') in facts else 'patrol_timeout'
                yield 'fire.ignited',at,{'hazard_id':hid,'reason':reason,'origin':h['origin'],
                    'sample_index':min(at,config['deadline_s'])//period,'algorithm_version':survey['version']}


def fleet_projection(survey,events,elapsed,status,instructor=False):
    config = survey['detector']
    events = [e for e in events if e.elapsed_seconds<=elapsed]
    facts = milestones(events)
    active = any(e.event_type in ('patrol.started','patrol.sampled') for e in events)
    hazards = []
    for h in survey['hazards']:
        hid = h['id']
        detected = facts.get((hid,'hazard.detected'))
        ignition = facts.get((hid,'fire.ignited'))
        resolution = facts.get((hid,'hazard.resolved'))
        visible = instructor or ignition is not None or detected is not None
        phase = ('ignited' if ignition is not None else 'resolved' if resolution is not None else
                 'detected' if detected is not None else 'undetermined' if status=='ended' else
                 'surveying' if active else 'ready')
        hazards.append({'id':hid,'state':phase,'target_xy_m':h['target'][:2] if visible else None,
                        'type':h['type'] if visible else None,'deadline_s':h['deadline_s'],
                        'response_due_s':due_at(h,facts) if phase=='detected' else None,'detected_s':detected,
                        'ignited_s':ignition,'resolved_s':resolution,'accuracy':h['accuracy'] if visible else None,
                        **({'origin':h['origin'],'location':h.get('location'),'latent_s':h['latent_s']}
                           if instructor or ignition is not None or resolution is not None else {})})
    states = {h['state'] for h in hazards}
    phase = next(k for k in ('ignited','detected','surveying','undetermined','ready','resolved') if k in states)
    focus = next(h for h in hazards if h['state']==phase)
    latest,samples,covered = {},[],set()
    heat = [[],[],[]]
    walls = tuple(Occluder(**wall) for wall in survey['solids'])
    for event in events:
        if event.event_type!='patrol.sampled':
            continue
        data = event.payload
        covered.update(decode_cells(data['coverage_delta']))
        age = elapsed-event.elapsed_seconds
        heat[0 if age<=5 else 1 if age<=20 else 2].extend(data['coverage_delta'])
        sample = {'at':event.elapsed_seconds,'sequence':event.sequence}
        if instructor:
            sample.update(data)
            samples.append(sample)
        else:
            sample.update(event_payload(event))
            # A public progress indicator has no direction, target or distance.
            sample['consecutive_hits'] = max((r['consecutive_hits'] for r in data['observations'] if r['counting']),default=0)
            item = next((r for r in data['observations'] if r['hazard_id']==focus['id']),None)
            if focus['target_xy_m'] and item:
                sample.update(item)
        latest[data['robot_id']] = sample
    cars = []
    for rid,car,history in vehicles(survey,events):
        motion,_ = motion_projection(car,history,elapsed)
        cars.append({**motion,'robot_id':rid,'last_sample':latest.get(rid)})
    poses = {v['robot_id']:((*v['sensor_xy_m'],1.2),v['heading_deg']) for v in cars}
    for v in cars:
        rid = v['robot_id']
        solids = blockers(survey,walls,poses,rid)
        v['visible_polygon_xy_m'] = _region(*poses[rid],solids,config['radius_m'],config['fov_deg'])
    eligible = len(coverage_cells(*survey['bounds_m'],walls))
    return {**cars[0],**focus,'state':phase,'bounds_m':survey['bounds_m'],'vehicles':cars,'hazards':hazards,
            'covered_m2':len(covered),'eligible_m2':eligible,'blind_m2':eligible-len(covered),
            'coverage':encode_cells(covered),'coverage_age':heat,'solids':survey['solids'],
            'vehicle_occlusion':config['obstacle_profile']=='structures_and_vehicles','samples':samples,'radius_m':config['radius_m'],'fov_deg':config['fov_deg'],
            'sample_period_s':config['sample_period_s'],'required_hits':config['required_hits'],
            'deadline_s':config['deadline_s'],'strategy':config['strategy'],'sensor_active':active and elapsed<=config['deadline_s'] and status!='ended'}
