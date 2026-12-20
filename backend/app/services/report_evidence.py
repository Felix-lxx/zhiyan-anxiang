"""Project only public drill evidence at the report's captured event sequence."""
from collections import defaultdict

from sqlalchemy import select

from app.models.operations import DrillEvent

OUTCOMES = ('hazard.detected', 'hazard.resolved', 'fire.ignited')
SAMPLE = ('robot_id', 'sample_index', 'sensor_xy_m', 'sensor_height_m', 'heading_deg', 'radius_m',
          'fov_deg', 'covered_m2', 'eligible_m2', 'coverage_delta', 'visible_polygon_xy_m')
READING = ('hazard_id', 'target_xy_m', 'distance_m', 'reason', 'first_blocker_id', 'first_intersection_xy_m',
           'consecutive_hits', 'counting', 'signal_source', 'accuracy', 'hit', 'signal_present', 'in_range',
           'in_fov', 'bearing_offset_deg')
VEHICLE = ('vehicle.dispatched', 'vehicle.replanned', 'vehicle.arrived', 'vehicle.cancelled',
           'vehicle.traffic_released', 'vehicle.action_started', 'vehicle.action_completed', 'vehicle.action_stopped')


def extract(data, fields):
    return {key: data[key] for key in fields if key in data}


def scene_context(world, ended):
    params = world.get('parameters', {})
    patrol = world.get('patrol') or {}
    roads = world.get('road_network', {})
    context = {**extract(params, ('start_time', 'wind_direction', 'hydrant_status', 'south_lane_status',
                                 'duty_staff_count', 'stair_width', 'fire_source_type')),
               'map_version': world.get('community_version_id'), 'scene_version': world.get('scene_version_id'),
               'bounds_m': patrol.get('bounds_m'),
               'buildings': [extract(obj, ('name', 'x', 'y', 'width', 'depth', 'floors', 'id', 'type'))
                             for obj in world.get('objects', [])
                             if obj.get('type') in ('building', 'charging_shed', 'fire_station')],
               'roads': [extract(road, ('name', 'id', 'status', 'width_meters', 'start', 'end'))
                         for road in roads.get('edges', [])],
               'exits': [node['name'] for node in roads.get('nodes', []) if node.get('is_exit')],
               'vehicles': [], 'interventions': []}
    if ended and patrol:
        hazards = patrol.get('hazards') or ([patrol['hazard']] if patrol.get('hazard') else [])
        context['hazards'] = [extract(h, ('id', 'type', 'deadline_s', 'latent_s', 'response_window_s',
                                           'source', 'origin', 'target', 'accuracy')) for h in hazards]
    elif ended:
        context['source_name'] = world.get('fire_source', {}).get('name')
    return context


def attach_evidence(session, runs):
    """Permit a live history export to see only the individual hazards already disclosed."""
    kinds = (*OUTCOMES, *VEHICLE, 'drill.created', 'drill.ended', 'patrol.sampled', 'inject.channel_blocked',
             'road.reopened', 'robot.dispatched', 'robot.patrol_resumed', 'robot.replanned', 'robot.cancelled',
             'robot.target_assigned', 'robot.task_cancelled')
    columns = (DrillEvent.drill_session_id, DrillEvent.id, DrillEvent.sequence, DrillEvent.elapsed_seconds,
               DrillEvent.event_type, DrillEvent.payload)
    events = select(*columns).where(DrillEvent.drill_session_id.in_(runs), DrillEvent.event_type.in_(kinds))
    released = defaultdict(set)
    samples = defaultdict(list)
    # MySQL does not filesort large payloads. Sort only rows in this captured range.
    for key, eid, seq, at, kind, data in sorted(session.execute(events), key=lambda r: r.sequence):
        run = runs[key]
        if seq > run.event_sequence:
            continue
        event = {'sequence': seq, 'seconds': at, 'kind': kind}
        if kind == 'drill.created':
            world = data.get('world') or {}
            run.context = scene_context(world, run.status == 'ended')
            if run.patrol:
                run.patrol['settings'].update(extract(world['patrol']['detector'],
                    ('speed_mps', 'vehicle_count', 'strategy', 'obstacle_profile')))
                run.patrol['outcomes'] = []
        elif kind == 'drill.ended':
            run.context['observed'] = data.get('response_evidence') or {}
        elif kind in VEHICLE:
            run.context.setdefault('vehicles', []).append({**event, **extract(data, ('vehicle_id', 'target_name',
                'planned_duration_seconds', 'route_distance', 'can_apply', 'action', 'route_edge_ids')),
                'mission_id': eid if kind == 'vehicle.dispatched' else data.get('mission_id')})
        elif kind in OUTCOMES and run.patrol:
            hid = data.get('hazard_id', 'hazard-1')
            released[key].add(hid)
            outcome = {**event, 'hazard_id': hid, **extract(data, ('robot_id', 'confirmed_hits', 'reason'))}
            run.patrol['outcomes'].append(outcome)
            # Keep the original single-target fields scoped to the primary hazard.
            if hid == 'hazard-1':
                run.patrol.setdefault(kind, {'seconds': at, 'sequence': seq})
        elif kind == 'patrol.sampled' and run.patrol:
            samples[key].append((seq, at, data))
        elif kind not in OUTCOMES:
            run.context.setdefault('interventions', []).append({**event, **extract(data,
                ('blocked_edge_id', 'blocked_edge_name', 'target_name', 'target_node_id', 'robot_id'))})
    for key, rows in samples.items():
        run = runs[key]
        for seq, at, data in sorted(rows, key=lambda row: (row[1], row[0])):
            sample = {'sequence': seq, 'seconds': at, **extract(data, SAMPLE)}
            readings = []
            for observation in data.get('observations') or [data]:
                hid = observation.get('hazard_id', 'hazard-1')
                if run.status != 'ended' and hid not in released[key]:
                    continue
                reading = {**extract(observation, READING), 'hazard_id': hid}
                if hid == 'hazard-1':
                    sample.update(reading)
                readings.append(reading)
            sample['observations'] = readings
            run.patrol['samples'].append(sample)
