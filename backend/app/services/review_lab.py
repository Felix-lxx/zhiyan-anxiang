"""Read-only paired experiments on a frozen exercise. No domain commands or live cache writes."""
from copy import deepcopy
from math import dist, isfinite
import logging

from app.services.patrol_runtime import ROAD_EVENTS, compile_motion, ground_pose, patrol_records

log = logging.getLogger(__name__)


def movement_budget(route, readings, detector, cutoff):
    """Measure road travel up to the last viable first hit, or the last recorded frame."""
    step = detector['sample_period_s']
    latest = (detector['deadline_s'] // step - detector['required_hits'] + 1) * step
    if latest < 0 or not route or route[0]['at'] != 0 or not readings:
        return None
    if [r['seconds'] for r in readings] != list(range(0, cutoff + 1, step)):
        return None
    for r in readings:
        xy, distance = r.get('sensor_xy_m'), r.get('distance_m')
        if not xy or len(xy) != 2 or distance is None or not isfinite(distance):
            return None
        if not dist(ground_pose(route, r['seconds'])[0][:2], xy) < 1e-4:
            return None
    at = min(latest, readings[-1]['seconds'])
    travelled = peak = 0.
    for a, b in zip(route, route[1:]):
        if a['at'] >= at:
            break
        dt = b['at'] - a['at']
        length = dist(a['xy'], b['xy'])
        if dt < 0 or (dt == 0 and length):
            return None
        if not dt:
            continue
        peak = max(peak, length / dt)
        travelled += length * (min(b['at'], at) - a['at']) / dt
    initial, final = readings[0]['distance_m'], readings[at // step]['distance_m']
    radius = detector['radius_m']
    return {'核算时刻秒': at, '最晚首帧秒': latest, '累计行驶米': round(travelled, 2),
            '直线净接近米': round(initial - final, 2), '距量程还差米': round(max(0, final - radius), 2),
            '起点至少需接近米': round(max(0, initial - radius), 2), '行驶峰值米每秒': round(peak, 2)}


def _path_check(survey, events, cutoff):
    from app.services.patrol_fleet import vehicles
    if len(survey.get('starts', [])) != 1 or len(survey['hazards']) != 1:
        return None
    config = {**survey['detector'], 'deadline_s': survey['hazards'][0]['deadline_s']}
    cutoff = min(cutoff, config['deadline_s'])
    _, car, ledger = next(vehicles(survey, events))
    route = compile_motion(car, ledger, cutoff)[0][-1][1]
    readings = [{**e.payload, 'seconds': e.elapsed_seconds} for e in events
                if e.event_type == 'patrol.sampled' and e.elapsed_seconds <= cutoff]
    return movement_budget(route, readings, config, cutoff)


def _survey_counts(records):
    found, covered, samples, nearest = {}, 0, 0, None
    for kind, at, payload in records:
        if kind == 'patrol.sampled':
            samples += 1
            covered = max(covered, payload.get('covered_m2', 0))
            for obs in payload.get('observations') or [payload]:
                distance = obs.get('distance_m')
                if distance is not None:
                    nearest = min(nearest, distance) if nearest is not None else distance
        if kind == 'hazard.detected':
            found.setdefault(payload.get('hazard_id', 'hazard-1'), at)
    return {'detected': len(found), 'first_seconds': min(found.values(), default=None),
            'covered_m2': covered, 'samples': samples, 'nearest_m': round(nearest, 2) if nearest is not None else None}


def patrol_variant(world, events, elapsed):
    """Never pass target positions to the route planner. Reuse its original random seed."""
    survey = world.get('patrol')
    if not survey or not survey.get('hazards'):
        return None
    cutoff = min(elapsed, survey['detector']['deadline_s'])
    manual = [e for e in events if e.elapsed_seconds <= cutoff and e.event_type == 'robot.target_assigned'
              and e.payload.get('purpose') != 'inspection']
    if not manual:
        return None
    roads = [e for e in events if e.event_type in ROAD_EVENTS and e.elapsed_seconds <= cutoff]
    recorded = _survey_counts((e.event_type, e.elapsed_seconds, e.payload) for e in events
                              if e.elapsed_seconds <= cutoff)
    if not recorded['samples']:
        return None
    changed = _survey_counts(patrol_records(deepcopy(survey), roads, cutoff))
    if changed['samples'] != recorded['samples']:
        return None  # Missing historical samples would bias a paired comparison.
    path = _path_check(survey, events, cutoff) if not recorded['detected'] else None
    return {'kind': 'keep_patrol', 'label': '保留原巡线', 'cutoff_s': cutoff,
            **({'path_check': path} if path else {}),
            'actual': recorded, 'alternative': changed, 'source': [e.sequence for e in manual + roads],
            'method': '保留同一底图、封路时刻、巡检种子和传感器配置，撤去人工改派，逐帧重算探测。',
            'limit': '只比较采样覆盖与发现。未推定新的核验结果或起火结局。'}


def _movement_view(result):
    people = result['residents']
    arrived = [p['assembly_arrived_at_seconds'] for p in people if p.get('assembly_arrived_at_seconds') is not None]
    meetings = [h['met_at_seconds'] for h in result.get('helpers', []) if h.get('met_at_seconds') is not None]
    return {'arrived': len(arrived), 'last_s': max(arrived) if arrived and len(arrived) == len(people) else None,
            'met_s': max(meetings, default=None),
            'queue_person_s': round(sum(p.get('queue_seconds') or 0 for p in people), 1),
            'exposed': result['summary'].get('smoke_exposed')}


def escort_variant(world, events, run):
    """For serial escorts only, replay a parallel dispatch after the same notification prerequisites."""
    from app.api.routes.operations import observed_patrol_world
    from app.services.spatial_simulation import simulate

    people = (run.evacuation or {}).get('residents', [])
    escorts = [p for p in people if p.get('escorted') and p.get('assignment') and p.get('notification')]
    slots = [s for s in world.get('response_staff', []) if s.get('available', True)]
    if (len(escorts) < 2 or not slots or not world.get('spatial_network')
            or not all(p.get('arrived_seconds') is not None for p in people)):
        return None
    by_sequence = {e.sequence: e for e in events}
    eligible = []
    for person in escorts:
        command = by_sequence.get(person['assignment']['sequence'])
        if (command and command.event_type == 'resident.command' and
                command.payload.get('resident_ids') == [person['id']] and not command.payload.get('waiting_resident_ids')):
            staff = (command.payload.get('staff_assignments') or {}).get(person['id'])
            if staff:
                eligible.append((command, person, staff))
    prior, selected = {}, None
    for event, person, staff in sorted(eligible, key=lambda row: row[0].sequence):
        if staff in prior:
            first, earlier = prior[staff]
            start = max(first.elapsed_seconds, person['notification']['seconds'])
            if start < earlier['arrived_seconds'] <= event.elapsed_seconds and start < event.elapsed_seconds:
                selected = (event, person, first, start)
                break
        prior[staff] = (event, person)
    if not selected:
        return None
    command, person, first, start = selected
    # A change of plans, route closure, missing person or door control in between
    # would invalidate the assumption that the second assignment was already feasible.
    if any(start <= e.elapsed_seconds < command.elapsed_seconds and e.event_type in
           {'inject.channel_blocked', 'road.reopened', 'inject.resident_missing',
            'indoor.door_changed', 'fire.ignited', 'inject.hydrant_failure'} for e in events):
        return None
    scene = deepcopy(world)
    survey = scene.pop('patrol', None)
    if survey:
        scene = observed_patrol_world(scene, survey, events, run.elapsed)
    ledger = [dict(sequence=e.sequence, elapsed_seconds=e.elapsed_seconds, event_type=e.event_type,
                   payload=deepcopy(e.payload)) for e in events if e.event_type != 'drill.created']
    actual = simulate(deepcopy(scene), deepcopy(ledger), run.elapsed)
    observed = {p['id']: p['arrived_seconds'] for p in people}
    if {p['id']: p.get('assembly_arrived_at_seconds') for p in actual['residents']} != observed:
        return None  # Never project a sensitivity range from an unreproducible baseline.
    extra = {'id': 'study-post', 'name': '对照接应岗', 'role': '物业/网格员', 'available': True,
             'source': 'simulation', 'origin': deepcopy(slots[0].get('origin') or scene['robot_origin'])}
    scene['response_staff'].append(extra)
    moved = next(e for e in ledger if e['sequence'] == command.sequence)
    moved['elapsed_seconds'] = start
    moved['payload']['staff_assignments'] = {person['id']: extra['id']}
    alternative = simulate(scene, ledger, run.elapsed)
    if not any(h.get('staff_id') == extra['id'] and h.get('resident_id') == person['id']
               for h in alternative.get('helpers', [])):
        return None
    return {'kind': 'parallel_escort', 'label': '增设一岗并行接应', 'cutoff_s': run.elapsed,
            'actual': _movement_view(actual), 'alternative': _movement_view(alternative),
            'start_s': start, 'old_start_s': command.elapsed_seconds, 'posts': len(slots),
            'source': [first.sequence, person['notification']['sequence'], command.sequence],
            'method': '逐人核对原场抵达时刻后，从同一值守点增设一个模拟岗位。在通知已确认且首批出发后并行接应，保留原出口、火情和通道条件。',
            'limit': '这是运力与放行时序的联合试验。未重排其他任务、审批或清点，不能将差异单独归因于增员。'}


def detector_variant(run):
    """Re-evaluate one isolated sensor with all original poses held fixed."""
    if run.status != 'ended' or not run.patrol:
        return None
    p = run.patrol
    cfg = p.get('settings', {})
    qty, step, end = cfg.get('required_hits'), cfg.get('sample_period_s'), cfg.get('deadline_s')
    if cfg.get('vehicle_count') != 1 or not qty or not step or not end:
        return None
    cutoff = min(run.elapsed, end)
    frames = [sample for sample in p.get('samples', []) if sample['seconds'] <= cutoff]
    if not frames or [f['seconds'] for f in frames] != list(range(0, cutoff+1, step)):
        return None
    if any(len(f.get('observations') or []) != 1 for f in frames):
        return None
    data = [f['observations'][0] for f in frames]
    if len({o.get('hazard_id') for o in data}) != 1 or any(type(o.get('hit')) is not bool for o in data):
        return None

    def evaluate(flags):
        consecutive = best = 0
        first = None
        for i, hit in enumerate(flags):
            consecutive = consecutive+1 if hit else 0
            best = max(best, consecutive)
            if consecutive >= qty and first is None:
                first = frames[i]['seconds']
        return {'detected': int(first is not None), 'first_seconds': first, 'max_streak': best}

    hits = [o['hit'] for o in data]
    original = evaluate(hits)
    at = next((e['seconds'] for e in p.get('outcomes', []) if e['kind'] == 'hazard.detected'), None)
    if original['first_seconds'] != at:
        return None
    if at is not None:
        # Drop each counted hit in turn. Continue with originally measured,
        # non-counting observations to test whether the detector could recover.
        trials = [i for i, o in enumerate(data) if o['hit'] and o.get('counting') is True]
        if not trials:
            return None
        times = [evaluate(hit and i != omitted for i, hit in enumerate(hits))['first_seconds'] for omitted in trials]
        recovered = [t for t in times if t is not None]
        return {'kind': 'one_lost_hit', 'label': '单帧信号缺失试验', 'cutoff_s': cutoff,
                'source': [frames[i]['sequence'] for i in trials],
                'actual': {'trials': len(trials), 'confirmations': len(trials), 'latest_confirmed_s': at},
                'alternative': {'trials': len(trials), 'confirmations': len(recovered),
                                'latest_confirmed_s': max(recovered, default=None)},
                'method': '逐次将一帧原有效命中改为无信号，其余车姿和采样时刻不变。每次从头计算连中，包括原确认后仍记录的观测。原场按相同试验数重复作基准。',
                'limit': '这是逐帧敏感性试验，次数不代表概率。未外推结束后的观测、核验任务或起火结果。'}
    blocked = [i for i, o in enumerate(data) if o.get('reason') == 'occluded']
    if not blocked or any(not all(type(data[i].get(k)) is bool for k in
                                  ('signal_present', 'in_range', 'in_fov')) for i in blocked):
        return None
    restored = list(hits)
    for i in blocked:
        o = data[i]
        restored[i] = o['signal_present'] and o['in_range'] and o['in_fov']
    return {'kind': 'line_of_sight', 'label': '隔离视线遮挡因素', 'cutoff_s': cutoff,
            'source': [frames[i]['sequence'] for i in blocked],
            'actual': original, 'alternative': evaluate(restored),
            'method': '保持车姿、朝向、距离、信号和时钟不变，只在探测判定中去掉挡光条件。按原采样顺序重算连续命中，截止帧先采样再判断超时。',
            'limit': '无挡光仅用于诊断传感器条件，不是可执行路线。保留实体障碍物，不能由此推断实际处置或火情结局。'}


def compare(world, events, run):
    if not world or run.status != 'ended':
        return []
    studies = []
    for study, args in ((patrol_variant, (world, events, run.elapsed)), (escort_variant, (world, events, run)),
                        (detector_variant, (run,))):
        try:
            if result := study(*args):
                studies.append(result)
        except Exception as exc:
            # An incomplete legacy route should not invalidate independent sensor or escort trials.
            log.warning('Skipping %s (%s)', study.__name__, type(exc).__name__)
    return studies
