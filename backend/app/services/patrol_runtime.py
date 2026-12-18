"""Patrol travel, recorded evidence and permission-safe projections."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import fields
from hashlib import sha256
import heapq
from math import atan2, degrees, dist

from app.services.navigation_geometry import clear_segment
from app.services.patrol_detection import Detector, Progress, settle
from app.services.patrol_visibility import Occluder, coverage_cells, encode_cells


SURVEY_EVENTS = {'patrol.started', 'patrol.sampled', 'hazard.detected', 'hazard.resolved', 'fire.ignited'}
ROAD_EVENTS = {'inject.channel_blocked': 'blocked', 'road.reopened': 'open'}
PUBLIC_SAMPLE = {'sample_index', 'sensor_xy_m', 'sensor_height_m', 'heading_deg', 'radius_m', 'fov_deg',
                 'coverage_delta', 'covered_m2', 'eligible_m2', 'visible_polygon_xy_m', 'required_hits',
                 'robot_id', 'map_version_id', 'algorithm_version'}


def settings_for(survey):
    return Detector(**{item.name: survey['detector'][item.name] for item in fields(Detector)})


def build_route(survey, edges, start_node, offset=0., origin=None):
    nodes = {node['id']: (node['x'], node['y']) for node in survey['nodes']}
    obstacles = [{'x': (solid['right']+solid['left'])/2, 'y': (solid['bottom']+solid['top'])/2,
                  'width': solid['right']-solid['left'], 'depth': solid['bottom']-solid['top']} for solid in survey['solids']]
    adjacent = defaultdict(list)
    for edge in edges:
        a, b = edge['start_node_id'], edge['end_node_id']
        if (a in nodes and b in nodes and edge['status'] != 'blocked' and edge['width_meters'] >= 1.7
                and clear_segment(nodes[a], nodes[b], obstacles, .85)):
            adjacent[a].append((b, edge['id']))
            adjacent[b].append((a, edge['id']))
    for neighbours in adjacent.values():
        neighbours.sort(key=lambda item: (sha256(f"{survey['seed']}:{item[1]}".encode()).digest(), item))
    # A configured itinerary uses shortest paths. Otherwise traverse each
    # reachable road, keeping the first traversal independent of hidden truth.
    requested = survey['detector'].get('waypoint_node_ids', [])
    trips = []
    if requested:
        current = start_node
        for goal in requested:
            costs, pending, links = {current: 0.}, [(0., current)], {}
            while pending:
                cost, current_id = heapq.heappop(pending)
                if current_id == goal:
                    break
                if cost != costs[current_id]:
                    continue
                for other, edge_id in adjacent[current_id]:
                    total = cost + dist(nodes[current_id], nodes[other])
                    if total < costs.get(other, float('inf')):
                        costs[other] = total
                        links[other] = (current_id, edge_id)
                        heapq.heappush(pending, (total, other))
            if goal not in costs:
                continue
            path, cursor = [], goal
            while cursor != current:
                parent, edge_id = links[cursor]
                path.append((cursor, edge_id)); cursor = parent
            trips.extend(reversed(path)); current = goal
    else:
        visited = set()
        stack = [(start_node, None, iter(adjacent[start_node]))]
        while stack:
            node, incoming, neighbours = stack[-1]
            candidate = next(neighbours, None)
            if candidate is None:
                stack.pop()
                if stack:
                    trips.append((stack[-1][0], incoming))
                continue
            other, edge_id = candidate
            if edge_id not in visited:
                visited.add(edge_id)
                trips.append((other, edge_id))
                stack.append((other, edge_id, iter(adjacent[other])))
    speed = survey['detector'].get('speed_mps',2.)
    if survey['detector'].get('strategy')=='loop' and trips:
        outbound = list(trips)
        if outbound[-1][0]!=start_node:
            previous = [start_node]+[p[0] for p in outbound[:-1]]
            trips.extend(reversed(list(zip(previous,[p[1] for p in outbound]))))
        cycle = sum(2+dist(nodes[a],nodes[b])/speed for a,(b,_) in zip([start_node]+[p[0] for p in trips],trips))
        trips *= max(1,int((survey['detector']['deadline_s']-offset)/cycle)+1)
    point = origin or nodes[start_node]
    frames = [{'at': offset, 'xy': tuple(point), 'node_id': start_node}]
    if dist(point, nodes[start_node]) > 1e-9:
        offset += dist(point, nodes[start_node])/speed
        point = nodes[start_node]
        frames.append({'at': offset, 'xy': point, 'node_id': start_node})
    for node_id, edge_id in trips:
        offset += 2.
        frames.append({'at': offset, 'xy': point, 'node_id': frames[-1]['node_id']})
        offset += dist(point, nodes[node_id])/speed
        point = nodes[node_id]
        frames.append({'at': offset, 'xy': point, 'node_id': node_id, 'edge_id': edge_id})
    return frames


def frame_index(route, at):
    return max(0, bisect_right([frame['at'] for frame in route], at) - 1)


def ground_pose(route, at):
    index = frame_index(route, at)
    start = route[index]
    stop = route[min(index+1, len(route)-1)]
    duration = stop['at'] - start['at']
    fraction = max(0., min(1., (at - start['at'])/duration)) if duration else 0.
    x, y = (a+(b-a)*fraction for a,b in zip(start['xy'], stop['xy']))
    segment = (start['xy'], stop['xy'])
    if segment[0] == segment[1]:
        segments = [(a['xy'],b['xy']) for a,b in zip(route, route[1:]) if a['xy'] != b['xy']]
        segment = next(((a['xy'],b['xy']) for a,b in zip(route[index:],route[index+1:]) if a['xy']!=b['xy']),
                       segments[-1] if segments else segment)
    heading = degrees(atan2(segment[1][1]-segment[0][1], segment[1][0]-segment[0][0]))
    return (x, y, 1.2), heading


def _splice(route, at, suffix):
    """Keep the travelled prefix and the exact pivot, including a mid-edge turn."""
    return [f for f in route if f['at'] < at] + suffix


def _at_frame(route, at):
    i = frame_index(route, at)
    pos, heading = ground_pose(route, at)
    return {'at': at, 'xy': pos[:2], 'node_id': route[i]['node_id'], 'heading_deg': heading}


def _auto(survey, edges, start, at=0, origin=None):
    route = build_route(survey, edges.values(), start, offset=at, origin=origin)
    deadline = survey['detector']['deadline_s']
    if route[-1]['at'] > deadline and at < deadline:
        route = _splice(route, deadline, [_at_frame(route, deadline)])
    return route


def _mission_frames(route, at, plan, duration):
    """Parameterise the accepted polyline by travelled distance, including access legs."""
    pivot = _at_frame(route, at)
    points = plan.get('route_points') or []
    frames = [pivot]
    if len(points) < 2:
        return frames
    lengths = []
    for point in points[1:]:
        xy = (point['x'], point['y'])
        length = dist(frames[-1]['xy'], xy)
        node = point.get('node_id') or frames[-1]['node_id']
        if length < 1e-8:
            frames[-1]['node_id'] = node
            continue
        lengths.append(length)
        frames.append({'xy': xy, 'node_id': node, 'at': at})
    total = sum(lengths)
    for frame, length in zip(frames[1:], lengths):
        at += duration*length/total
        frame['at'] = at
    return frames


def compile_motion(survey, events, through):
    """One ordered motion journal for automatic, manual and AI vehicle control.

    A replan replaces only the affected task's future. A road event cannot
    revive an abandoned automatic route while the operator owns the robot.
    """
    edges = {e['id']: dict(e) for e in survey['edges']}
    route = _auto(survey, edges, survey['origin_node_id'])
    revisions = [(0, route)]
    tasks = {}
    automatic = True
    for event in sorted(events, key=lambda item: (item.elapsed_seconds, item.sequence)):
        at, kind, data = event.elapsed_seconds, event.event_type, event.payload
        if at > through:
            break
        if kind in ROAD_EVENTS or kind == 'robot.patrol_resumed':
            if kind in ROAD_EVENTS:
                edge = edges.get(data.get('blocked_edge_id'))
                if not edge:
                    continue
                edge['status'] = ROAD_EVENTS[kind]
            else:
                automatic = True
            if not automatic or at >= survey['detector']['deadline_s']:
                continue
            pivot = _at_frame(route, at)
            suffix = _auto(survey, edges, pivot['node_id'], at, pivot['xy'])
            route = _splice(route, at, suffix)
        elif kind == 'robot.task_cancelled':
            task = tasks.get(data.get('target_event_id'))
            if not task:
                continue
            cut = max(at, task['starts_at_seconds'])
            task.update(status='cancelled', ends_at_seconds=at, progress=0)
            route = _splice(route, cut, [_at_frame(route, cut)])
        elif kind in {'robot.target_assigned', 'robot.replanned'}:
            automatic = False
            key = event.id if kind == 'robot.target_assigned' else data['target_event_id']
            start = at
            for prior, task in tasks.items():
                if prior == key:
                    break
                if task.get('status') != 'cancelled':
                    start = max(start, task['ends_at_seconds'])
            points = data.get('route_points') or []
            duration = max(8, data.get('planned_duration_seconds') or (len(points)-1)*4)
            end = start + (duration if len(points)>1 else 10**9)
            tasks[key] = dict(id=key, label=data.get('target') or getattr(event,'message','指派任务'),
                              starts_at_seconds=start, ends_at_seconds=end, planned_duration_seconds=duration,
                              route_points=points, route_edge_ids=data.get('route_edge_ids', []),
                              progress=round(max(0., min(1., (through-start)/duration)), 3) if len(points)>1 else 0.,
                              status='queued' if through<start else 'blocked' if len(points)<2 else
                                     'completed' if through>=end else 'executing')
            route = _splice(route, start, _mission_frames(route, start, data, duration))
        else:
            continue
        revisions.append((at, route))
    return revisions, list(tasks.values()), automatic


def motion_projection(survey, events, elapsed):
    versions, queue, auto = compile_motion(survey, events, elapsed)
    route = versions[-1][1]
    pos, heading = ground_pose(route, elapsed)
    i = frame_index(route, elapsed)
    speed = 0.
    if i+1 < len(route):
        a, b = route[i:i+2]
        speed = dist(a['xy'], b['xy'])/max(1e-9, b['at']-a['at'])
    requested = set(survey['detector'].get('waypoint_node_ids', []))
    missed = requested - {frame['node_id'] for frame in route}
    reason = None
    if auto and missed:
        reason = '道路封禁、净宽、障碍或时限限制，未覆盖：' + '、'.join(
            n['name'] for n in survey['nodes'] if n['id'] in missed)
    elif auto and len(route) == 1 and not requested:
        reason = '起点没有符合净宽、通行状态与障碍约束的道路。'
    return {'sensor_xy_m':pos[:2], 'heading_deg':heading, 'speed_mps':round(speed,3),
            'route':route, 'route_revision':len(versions), 'automatic':auto, 'route_notice':reason}, queue


def patrol_robot(robot, survey, events, elapsed):
    motion, queue = motion_projection(survey, events, elapsed)
    pending = next((t for t in queue if t['status'] in {'executing','blocked','queued'}), None)
    x, y = motion['sensor_xy_m']
    recent = next((e for e in reversed(events) if e.event_type in {
        'robot.broadcast_completed','robot.target_assigned','robot.replanned','robot.task_cancelled'}), None)
    if motion['automatic']:
        label, state = '自主巡检', 'executing' if elapsed < survey['detector']['deadline_s'] else 'idle'
        reason = motion['route_notice'] or ('按公开路网巡检，采样按演练时钟结算。' if state=='executing' else '巡检时段结束。')
    elif pending:
        state, label = pending['status'], pending['label']
        reason = '目标不可达，等待复通或取消任务。' if state=='blocked' else '按已受理的路线行驶。'
    elif recent and recent.event_type=='robot.broadcast_completed':
        label, state, reason = recent.payload.get('target'), 'completed', '目标点广播已完成。'
    elif recent and recent.event_type=='robot.task_cancelled':
        label, state, reason = None, 'idle', '已取消任务，可恢复自主巡逻。'
    else:
        label, state, reason = queue[-1]['label'], 'arrived', '已到达目标点，可广播或恢复自主巡逻。'
    return {'id':robot.id, 'name':robot.name, 'state':state, 'current_task':label,
            'battery':next((e.payload['battery'] for e in reversed(events) if 'battery' in e.payload),96),
            'x':round(x,5), 'y':round(y,5), 'heading_deg':motion['heading_deg'], 'speed_mps':motion['speed_mps'],
            'route':next((e.payload['route'] for e in reversed(events) if e.event_type in {
                'robot.target_assigned','robot.replanned'} and 'route' in e.payload),[]) if not motion['automatic'] else [],
            'reason':reason, 'task_queue':queue}


def route_at(revisions, at):
    return revisions[bisect_right([when for when, _ in revisions], at) - 1][1]


def patrol_records(survey, events, through):
    if survey.get('hazards'):
        from app.services.patrol_fleet import fleet_records
        yield from fleet_records(survey,events,through)
        return
    progress = Progress()
    for event in events:
        if event.event_type in SURVEY_EVENTS:
            progress.restore(event.event_type, event.payload, event.elapsed_seconds)
    config = settings_for(survey)
    if (progress.sample_index >= min(through, config.deadline_s)//config.sample_period_s
            and (through < config.deadline_s or progress.ignited_s is not None or progress.detected_s is not None)):
        return
    revisions, _, _ = compile_motion(survey, events, through)
    walls = tuple(Occluder(**wall) for wall in survey['solids'])
    bounds = survey['bounds_m']
    gaps = survey['detector'].get('signal_gaps_s', [])
    for kind, at, evidence in settle(progress, config, through, lambda at: ground_pose(route_at(revisions, at), at),
         lambda at: not any(start <= at < end for start,end in gaps),
         target=survey['hazard']['target'], walls=walls, bounds=bounds, eligible=coverage_cells(*bounds, walls)):
        yield kind, at, {**evidence, 'robot_id': 'R-01', 'algorithm_version': survey['version'],
                         'signal_source': survey['hazard']['source'], 'hazard_id': survey['hazard']['id']}


def event_payload(event):
    payload = {key: value for key, value in event.payload.items() if key not in {'world', 'token_hash', 'participant_token'}}
    if event.event_type == 'patrol.sampled':
        payload = {key: value for key, value in payload.items() if key in PUBLIC_SAMPLE}
    return payload


def project_patrol(survey, events, elapsed, status, *, instructor=False):
    if survey.get('hazards'):
        from app.services.patrol_fleet import fleet_projection
        return fleet_projection(survey,events,elapsed,status,instructor)
    evidence = [event for event in events if event.elapsed_seconds <= elapsed and event.event_type in SURVEY_EVENTS]
    by_kind = {event.event_type: event for event in evidence}
    progress = Progress()
    for event in evidence:
        progress.restore(event.event_type, event.payload, event.elapsed_seconds)
    sample = by_kind.get('patrol.sampled')
    detected = by_kind.get('hazard.detected')
    ignition = by_kind.get('fire.ignited')
    resolution = by_kind.get('hazard.resolved')
    target = survey['hazard']['target'][:2] if instructor or detected or ignition else None
    motion, _ = motion_projection(survey, events, elapsed)
    return {'bounds_m': survey['bounds_m'], 'deadline_s': survey['detector']['deadline_s'],
            'eligible_m2': sample.payload['eligible_m2'] if sample else None, 'covered_m2': len(progress.covered),
            'coverage': encode_cells(progress.covered), 'target_xy_m': target,
            'state': ('resolved' if resolution else 'detected' if detected else 'ignited' if ignition else
                      'undetermined' if status=='ended' else 'surveying' if evidence else 'ready'),
            **motion, 'detected_s': progress.detected_s, 'ignited_s': progress.ignited_s,
            'last_sample': ({'at': sample.elapsed_seconds, 'sequence': sample.sequence, **(sample.payload if instructor or detected or ignition else event_payload(sample))} if sample else None),
            'samples': [{'at': event.elapsed_seconds, 'sequence': event.sequence, **event.payload} for event in evidence
                        if instructor and event.event_type=='patrol.sampled']}
