"""Director map actions. Scheduled and live incidents share one event contract."""
from math import hypot
from types import SimpleNamespace

from sqlalchemy import select

from app.domain.errors import CommandRejected
from app.models.operations import DrillEvent, RobotAgent
from app.schemas.map_director import MapPlacement
from app.services.custom_layout import address, add_people, frozen_site, resolve_target, standing_points
from app.services.exercise_world import frozen_world
from app.services.fire_sources import InvalidFireSource
from app.services.navigation_geometry import clear_segment

FIRE = {'fire', 'explosion', 'tree_fire'}
AREA = {'explosion', 'collapse', 'stampede'}
NAMES = {'fire': '起火', 'elder': '放置老人', 'block': '封路', 'reopen': '复通',
         'explosion': '爆炸', 'burnout': '道路烧断', 'collapse': '楼栋坍塌',
         'tree_fire': '树木着火', 'stampede': '人群踩踏'}
TASKS = {'fire': '核验火点处置', 'explosion': '核验爆点搜救与火情处置', 'tree_fire': '核验树木火情处置',
         'collapse': '核验坍塌区域搜救', 'stampede': '核验伤员救助与人群疏导', 'burnout': '核验烧断区域排险'}
FIRE_TYPES = {
    'debris': ('路面堆积物起火', '核验堆积物火情与通道占用情况'),
    'electrical': ('电路起火', '核验电路火情与断电记录'),
    'kitchen': ('厨房起火', '核验厨房火情与住户撤离情况'),
    'charging': ('充电棚起火', '核验充电棚火情与断电记录'),
    'other': ('其他起火', '核验其他火情处置结果'),
}


def _distance(x, y, edge):
    a, b = edge['start'], edge['end']
    dx, dy = b['x']-a['x'], b['y']-a['y']
    t = max(0., min(1., ((x-a['x'])*dx+(y-a['y'])*dy)/max(.0001, dx*dx+dy*dy)))
    return hypot(x-a['x']-dx*t, y-a['y']-dy*t)


def _affected(p, people):
    if p.kind not in AREA:
        return []
    def inside(person):
        if person.get('status') == 'evacuated':
            return False
        indoor = person.get('indoor_stage') not in {'outdoor', None}
        if p.kind == 'collapse' and indoor:
            return person.get('building_id') == p.object_id
        if indoor and p.kind == 'stampede':
            return False
        return hypot(person['x']-p.x, person['y']-p.y) <= p.radius_m
    return [person['id'] for person in people if inside(person)]


def effects(world, p, key, at, people, edges, alarm):
    """Yield domain events in order. Edges are from the current simulation."""
    label, origin, _ = address(world, p)
    title = '线路烧断' if p.kind == 'burnout' and p.break_type == 'power' else NAMES[p.kind]
    if p.fire_type:
        title = FIRE_TYPES[p.fire_type][0]
    if p.kind == 'elder':
        ids = [f'elder-{key}-{i+1}' for i in range(p.count)]
        yield 'map.placed', f'{label}新增 {p.count} 位老人，{p.age} 岁。', dict(
            id=key, placement=p.model_dump(), resident_ids=ids, location=label,
            points=standing_points(world, p, people))
        return
    selected = set(p.edge_ids)
    if p.kind in AREA:
        selected.update(e['id'] for e in edges if _distance(p.x, p.y, e) <= p.radius_m + e['width_meters']/2)
    roads = [e for e in edges if e['id'] in selected and
             (e['status'] != 'open' if p.kind == 'reopen' else e['status'] != 'blocked')]
    if p.kind not in {'block', 'reopen'}:
        affected = _affected(p, people)
        data = dict(id=key, kind=p.kind, title=title, location=label, x=p.x, y=p.y,
                    object_id=p.object_id, floor=p.floor, room_key=p.room_key, origin=origin,
                    radius_m=p.radius_m if p.kind in AREA else 0, affected_ids=affected,
                    edge_ids=[e['id'] for e in edges if e['id'] in selected],
                    task_id='incident-'+key, at_s=at, break_type=p.break_type)
        if p.fire_type:
            data.update(fire_type=p.fire_type, task_title=FIRE_TYPES[p.fire_type][1])
        impact = (f'，影响 {len(affected)} 人、{len(selected)} 段道路' if p.kind in AREA else '')
        yield 'map.incident', f'{label}发生{title}{impact}。', data
        if p.kind in FIRE:
            message = f'{label}发生{title}。' if p.fire_type else f'{label}出现火情。'
            yield 'fire.ignited', message, dict(
                hazard_id=key, origin=origin, reason='map', intensity=p.intensity, source=p.kind,
                object_id=p.object_id, address=label, task_id=data['task_id'],
                **({'fire_type': p.fire_type, 'floor': p.floor, 'room_key': p.room_key} if p.fire_type else {}))
        if not alarm:
            yield 'robot.alarm_confirmed', f'导演台已发出{title}警报，启动现场响应。', dict(
                source='map', incident_id=key, x=p.x, y=p.y)
    for e in roads:
        a, b = e['start'], e['end']
        reopen = p.kind == 'reopen'
        yield ('road.reopened' if reopen else 'inject.channel_blocked',
               e['name'] + ('已恢复通行。' if reopen else '已封锁，重新规划通行路线。'),
               dict(blocked_edge_id=e['id'], blocked_edge_name=e['name'], map_id=key,
                    x=(a['x']+b['x'])/2, y=(a['y']+b['y'])/2))


def observed_patrol_world(world, patrol, events, elapsed, *, designer=False):
    ignition = next((e for e in sorted(events,key=lambda e:(e.elapsed_seconds,e.sequence))
                     if e.event_type=='fire.ignited' and e.payload.get('reason') != 'map' and e.elapsed_seconds<=elapsed),None)
    if ignition or (designer and patrol.get('indoor_environment')):
        x,y,h = ignition.payload.get('origin',patrol['hazard']['target']) if ignition else patrol['hazard']['origin']
        world['fire_origin'] = {'x':x,'y':y}
        world['fire_source']['position'] = dict(world['fire_origin'])
        world['fire_source']['ignition_position'] = dict(world['fire_origin'])
        world['training_briefing']['fire_location'] = f'起火点 ({x:.2f}, {y:.2f})'
        if patrol.get('indoor_environment'):
            world['indoor_environment'] = patrol['indoor_environment']
            world['fire_source'] = patrol['fire_source']
            world['fire_origin']['height'] = h
            location = patrol['fire_source']['location']
            world['parameters'].update(fire_source_type='kitchen',fire_floor=location['floor'],fire_room=location['room'],
                                      fire_source_object_id=location['object_id'])
            world['training_briefing']['fire_location'] = patrol['fire_source']['name']
            world.pop('outdoor_smoke_domain',None)
    return world


def incident_task(event):
    """Use the same independent deadline in the live view and the event log."""
    data = event.payload
    title = data.get('task_title') or TASKS[data['kind']]
    return dict(id=data['task_id'], kind='manual', trigger='map_incident',
                triggered_at=event.elapsed_seconds, title=title+' · '+data['location'],
                target=data['location'], target_object_id=data['object_id'], responsible_role='物业/网格员',
                target_position={'x': data['x'], 'y': data['y']}, duration_seconds=3, deadline_seconds=300,
                **({'fire_type': data['fire_type']} if data.get('fire_type') else {}),
                steps=['接收现场处置任务', '到位并核对影响范围', '记录处置结果，提交核验'])


def project_history(world, events, elapsed):
    """Materialize the relevant prefix into a disposable copy of the frozen world."""
    relevant = [e for e in events if e.elapsed_seconds <= elapsed and e.event_type in
                {'map.placed', 'map.incident', 'task.completed', 'fire.ignited'}]
    if not any(e.event_type.startswith('map.') for e in relevant):
        return
    done = {e.payload.get('task_id') for e in relevant if e.event_type == 'task.completed'}
    incidents = []
    for e in sorted(relevant, key=lambda event: (event.elapsed_seconds, event.sequence)):
        data = e.payload
        if e.event_type == 'map.placed':
            add_people(world, MapPlacement.model_validate(data['placement']), data['id'], live=True,
                       points=data.get('points'))
        elif e.event_type == 'map.incident':
            incidents.append({**data, 'resolved': data['task_id'] in done})
            world['tasks'].append(incident_task(e))
    world['map_incidents'] = incidents
    if world.get('ignition_mode') in {'map', 'patrol_timeout'}:
        first = next((e for e in sorted(relevant, key=lambda ev:(ev.elapsed_seconds, ev.sequence))
                      if e.event_type == 'fire.ignited'), None)
        if first and first.payload.get('reason') == 'map':
            x, y, h = first.payload['origin']
            world['fire_origin'] = dict(x=x, y=y, height=h)
            world['fire_source'] = {**world['fire_source'], 'name': first.payload['address'],
                'position': dict(world['fire_origin']), 'ignition_position': dict(world['fire_origin']),
                'location': {'kind': 'object' if first.payload.get('object_id') else 'ground',
                             'object_id': first.payload.get('object_id')}}
            if first.payload.get('fire_type'):
                world['fire_source']['fire_type'] = first.payload['fire_type']
                if h > 0:
                    world['fire_source']['location'].update(floor=first.payload['floor'], room=first.payload['room_key'])
    if world.get('training_briefing'):
        from app.services.training_journey import build_briefing
        info = build_briefing(world)
        if incidents:
            info['fire_location'] = '、'.join(dict.fromkeys(
                item['location'] for item in incidents if item['kind'] in FIRE)) or incidents[-1]['location']
        world['training_briefing'] = info


def _reroute(ops, session, drill):
    robot = session.scalar(select(RobotAgent).where(RobotAgent.drill_session_id == drill.id))
    if robot:
        ops.replan_robot_queue(session, drill, robot, '地图通行条件变化，重新规划未完成的任务。')
    ops.replan_vehicle_fleet(session, drill)


def _write(ops, session, drill, world, history, p, key, at, actor, state=None):
    if state is None and p.kind in AREA:
        state = ops.simulation_state(drill, history, at, session=session)
    roads = (state['road_network'] if state else world['road_network'])['edges']
    stream = effects(world, p, key, at, state['residents'] if state else [], roads,
                     any(e.event_type == 'robot.alarm_confirmed' for e in history))
    written = [ops.append_event(session, drill, kind, actor, message, data, logical_seconds=at)
               for kind, message, data in stream]
    if any(e.event_type in {'inject.channel_blocked', 'road.reopened'} for e in written):
        _reroute(ops, session, drill)
    return written


def settle_schedule(ops, session, drill, world, history, through):
    """Settle once at each logical second, including missed ticks and pause/end."""
    fired = {e.payload.get('id') for e in history if e.event_type == 'map.incident'}
    written = []
    for item in world.get('map_schedule', []):
        p = MapPlacement.model_validate(item['placement'])
        if p.at_s > through:
            break
        if item['id'] not in fired:
            written.extend(_write(ops, session, drill, world, [*history, *written], p, item['id'],
                                  p.at_s, '演练脚本'))
    return written


def apply_live(ops, session, drill, placement, identity):
    if drill.status not in {'running', 'paused'}:
        raise CommandRejected(409, '请在推演中或暂停时布置现场，已结束的演练不能修改。')
    if placement.at_s:
        raise CommandRejected(422, '现场操作立即生效，定时事件请在场景准备中设置。')
    at = ops.effective_elapsed(drill)
    world = frozen_world(session, drill)
    if not world or world.get('scenario_contract', {}).get('code') != 'outdoor_patrol':
        raise CommandRejected(409, '地图布置仅适用于自定义巡检场次。')
    ops.settle_patrol_at(session, drill, at)
    history = list(session.scalars(select(DrillEvent).where(
        DrillEvent.drill_session_id == drill.id).order_by(DrillEvent.sequence)))
    state = ops.simulation_state(drill, history, at, session=session)
    try:
        p = resolve_target(placement, frozen_site(world))
    except InvalidFireSource as exc:
        raise CommandRejected(422, str(exc)) from exc
    if p.kind == 'elder' and len(state['residents']) + p.count > 1000:
        raise CommandRejected(422, '本场最多支持 1000 名居民。')
    roads = [e for e in state['road_network']['edges'] if e['id'] in p.edge_ids]
    if p.kind == 'reopen':
        if all(e['status'] == 'open' for e in roads):
            raise CommandRejected(409, '所选路段均已畅通。')
        if any(e.get('geometry_blocked') or not clear_segment((e['start']['x'], e['start']['y']),
               (e['end']['x'], e['end']['y']), world['road_network'].get('obstacles', []), .22) for e in roads):
            raise CommandRejected(409, '所选路段与楼栋相交，不能直接恢复通行。')
    if p.kind == 'block' and all(e['status'] == 'blocked' for e in roads):
        raise CommandRejected(409, '所选路段已经封锁。')
    key = f'live-{history[-1].sequence+1}'
    _write(ops, session, drill, world, history, p, key, at, identity.username, state)
    return ops.snapshot(session, drill)


def preview_schedule(world, through):
    """Pure trial of an unpublished composition. No event or roster writes."""
    from app.services.drill_simulation import simulate_residents
    records = []
    for item in world['map_schedule']:
        p = MapPlacement.model_validate(item['placement'])
        if p.at_s > through:
            break
        state = None
        if p.kind in AREA:
            state = simulate_residents(world['road_network'], records, p.at_s, world=world)
        for kind, _, data in effects(world, p, item['id'], p.at_s, state['residents'] if state else [],
                                     (state or world)['road_network']['edges'], bool(records)):
            records.append(dict(sequence=len(records)+1, elapsed_seconds=p.at_s, event_type=kind, payload=data))
    events = [SimpleNamespace(**e) for e in records]
    project_history(world, events, through)
    return events, records
