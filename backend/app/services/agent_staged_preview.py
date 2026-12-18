"""Read-only, bounded rehearsal of the approved vehicle/building task graph.

All movement and environmental effects come from the normal simulator. Only
supported automatic commands are projected; no human receipt is manufactured.
"""
from copy import deepcopy
from math import ceil
from types import SimpleNamespace

from app.services.agent_notifications import notice_state
from app.services.agent_release import hazard_cleared, suppression_blocker
from app.services.agent_resources import robot_precondition
from app.services.agent_task_graph import compile_graph
from app.services.release_conditions import check_release, preceding_releases
from app.services.vehicle_dispatch import plan_vehicle
from app.services.vehicle_rescue import action_plan
from app.services.vehicle_traffic import protect_plan
from app.services.water_resources import effective_spray


class StagedPreview:
    """Advance automatic work at simulated boundaries, with a query budget."""

    def __init__(self, operations, session, drill, data, events, steps, capacity, horizon):
        self.operations, self.session, self.drill = operations, session, drill
        self.data, self.events = data, list(events)
        self.steps = compile_graph(steps, data['elapsed_seconds'], capacity)
        self.capacity, self.at = capacity, data['elapsed_seconds']
        self.end = self.at + horizon
        self.sequence = max((e.sequence for e in events), default=0)
        self.original_count = len(events)
        self.sent, self.move_due = {}, {}
        self.queries, self.budget = 0, 128
        self.last_evaluated_at, self.budget_exhausted = self.at, False
        self.cache = {}
        self.stop_reason = '预演时域已到，剩余事项继续等待。'

    def state(self, at):
        if at not in self.cache:
            self.queries += 1
            self.cache[at] = self.operations.simulation_state(
                self.drill, self.events, at, session=self.session)
        return self.cache[at]

    def append(self, kind, payload):
        self.sequence += 1
        event = SimpleNamespace(id=f'staged-preview-{self.sequence}', sequence=self.sequence,
            elapsed_seconds=self.at, event_type=kind, payload=payload, message='方案预演')
        self.events.append(event)
        self.cache.clear()
        return event

    def projection(self, state):
        robot = self.data.get('robot')
        if robot:
            robot = SimpleNamespace(**robot)
            for event in self.events[self.original_count:]:
                if 'battery' in event.payload:
                    robot.battery = event.payload['battery']
            robot = self.operations.robot_runtime(robot, self.events, self.at)
        return {**self.data, 'elapsed_seconds': self.at, 'simulation': state, 'robot': robot,
            'commands': [{'id': s['command_id'], 'status': s['status']} for s in self.steps
                         if s['id'] in self.sent]}

    def settle(self, data):
        people = {p['id']: p for p in data['simulation']['residents']}
        for step in self.steps:
            if step['kind'] == 'community.notice':
                step.update(notice_state(step, data))
            elif step['id'] in self.sent and step['kind'] == 'residents.assign':
                selected = [people[pid] for pid in step['resident_ids']]
                if all(p['status'] == 'evacuated' and
                       (step['action'] != 'priority_assist' or p.get('assisted')) for p in selected):
                    step['status'] = 'completed'
            elif step['id'] in self.move_due and self.at >= self.move_due[step['id']]:
                step['status'] = 'completed'
            elif step['id'] in self.sent and step['kind'] == 'vehicle.command':
                vehicle = self.vehicle(data, step)
                if step['arguments']['command'] == 'dispatch' and vehicle and vehicle['state'] == 'arrived':
                    step['status'] = 'completed'

    @staticmethod
    def vehicle(data, step):
        return next((v for v in data['simulation'].get('vehicles', [])
                     if v['id'] == step['arguments'].get('vehicle_id')), None)

    def vehicle_step(self, step, data):
        state, args = data['simulation'], step['arguments']
        vehicle = self.vehicle(data, step)
        if not vehicle:
            step.update(status='blocked', reason='预演中目标车辆不可用。')
            return False
        if args['command'] == 'dispatch':
            plan = protect_plan(plan_vehicle(state['road_network'], vehicle, args['target_node_id']), state, vehicle['id'])
            if not plan['can_apply']:
                step.update(status='blocked', reason=plan['notice'])
                return False
            self.append('vehicle.dispatched', {**deepcopy(plan), 'vehicle_id': vehicle['id']})
            step['status'] = 'accepted'
        else:
            if hazard_cleared(data) or effective_spray(state, vehicle, args.get('water_source_id')):
                step['status'] = 'completed'
                return False
            if vehicle.get('service') or state['fire']['intensity'] <= 0:
                step.update(status='waiting', reason='等待有效供水、现有处置结束或残余烟气消退。')
                return False
            plan = action_plan(state['world'], state, vehicle, 'spray', water_source_id=args.get('water_source_id'))
            if not plan['can_apply']:
                step.update(status='blocked', reason=plan['notice'])
                return False
            self.append('vehicle.action_started', {**deepcopy(plan), 'vehicle_id': vehicle['id'],
                'action_id': step['command_id']})
            step['status'] = 'pending'  # Recheck effective spray in the normal projection.
        self.sent[step['id']] = self.at
        return True

    def robot_step(self, step, data):
        problem = robot_precondition(step, data)
        if problem:
            step.update(status='blocked', reason=problem)
            return False
        robot, args = data['robot'], step['arguments']
        if args['command'] == 'move':
            route, points, edges, distance, _ = self.operations.plan_robot_route(
                self.session, self.drill, (robot['x'], robot['y']), (args['x'], args['y']), step.get('forbidden_edge_ids', []))
            if len(points) < 2 or '目标不可达' in route:
                step.update(status='blocked', reason='预演中楼门广播点不可达。')
                return False
            duration = max(8, round(distance / 3.5))
            self.append('robot.target_assigned', {'target': args['target'], 'target_x': args['x'],
                'target_y': args['y'], 'route': route, 'route_points': points, 'route_edge_ids': edges,
                'planned_duration_seconds': duration, 'battery': robot['battery'] - max(1, round(distance / 18))})
            self.move_due[step['id']] = self.at + duration
            step['status'] = 'accepted'
        else:
            active = {h['resident_id'] for h in data['simulation'].get('helpers', []) if h['state'] != 'completed'}
            awaiting = {pid for s in self.steps if s.get('action') == 'priority_assist'
                        for pid in s['resident_ids']} - active
            self.append('robot.broadcast_completed', {'building_id': step.get('building_id'),
                'target': step['label'], **step['target_position'], 'awaiting_escort_ids': sorted(awaiting),
                'battery': robot['battery'] - 3})
            step['status'] = 'completed'
        self.sent[step['id']] = self.at
        return True

    def dispatch(self, step, data):
        dependencies = [s for s in self.steps if s['id'] in step['depends_on']]
        if any(s['status'] != 'completed' for s in dependencies):
            step['reason'] = '等待：' + '、'.join(s['label'] for s in dependencies if s['status'] != 'completed')
            return False
        if preceding_releases(step, self.steps, data):
            step['reason'] = '等待前批满足本场冻结的放行条件。'
            return False
        gate = check_release(step, data, self.steps)
        if gate and not gate['ready']:
            step.update(status=gate['state'], reason=gate['reason'])
            return False
        if step['kind'] == 'vehicle.command':
            return self.vehicle_step(step, data)
        if step['kind'] == 'robot.command':
            return self.robot_step(step, data)
        if step['kind'] != 'residents.assign':
            step.update(status='blocked', reason='该人工或设备动作尚不支持自动预演。')
            return False
        problem = suppression_blocker(data, step.get('release_water_source_id'))
        if problem:
            step.update(status='blocked', reason=problem)
            return False
        active = {h['resident_id'] for h in data['simulation'].get('helpers', []) if h['state'] != 'completed'}
        people = {p['id']: p for p in data['simulation']['residents']}
        needed = {pid for pid in step['resident_ids'] if people[pid]['status'] != 'evacuated' and pid not in active}
        if step['action'] == 'priority_assist' and len(active) + len(needed) > self.capacity:
            step.update(status='waiting', reason='等待接应岗位释放。')
            return False
        self.append('resident.command', {key: step[key] for key in ('resident_ids', 'exit', 'action', 'forbidden_edge_ids') if key in step})
        self.sent[step['id']] = self.at
        step.update(status='accepted', reason='预演指令已受理，等待模拟到场。')
        return True

    def run(self):
        # Reserve the final observation query; the budget also covers it.
        while self.at <= self.end and self.queries < self.budget - 1:
            state = self.state(self.at)
            self.last_evaluated_at = self.at
            data = self.projection(state)
            self.settle(data)
            changed = False
            for vehicle in state.get('vehicles', []):
                if vehicle['state'] == 'yielding' and not any(e.get('live_occupancy', 0)
                    for e in state['road_network']['edges'] if e['id'] in vehicle['route_edge_ids']):
                    self.append('vehicle.traffic_released', {key: vehicle[key]
                        for key in ('id', 'mission_id', 'planned_duration_seconds')} | {'vehicle_id': vehicle['id']})
                    changed = True
                    break
            if changed:
                continue
            for step in self.steps:
                if step['status'] == 'completed' or step['kind'] == 'community.notice':
                    continue
                if step['id'] in self.sent and not (step['kind'] == 'vehicle.command' and step['arguments']['command'] == 'spray'):
                    continue
                if self.dispatch(step, data):
                    changed = True
                    break  # Reproject before another command competes for capacity or traffic.
                if step['status'] == 'blocked':
                    self.stop_reason = '自动节点需要现场复核：' + step['reason']
                    return self.finish()
            if changed:
                continue
            pending = [s for s in self.steps if s['status'] != 'completed']
            if not pending:
                self.stop_reason = '本次时域内全部自动节点已完成；责任核验仍需人工提交。'
                break
            if self.at == self.end:
                break
            future = self.state(self.end)
            times = [t for sid, t in self.move_due.items() if t > self.at]
            current_people = {p['id']: p for p in state['residents']}
            times += [max(self.at + 1, p['assembly_arrived_at_seconds']) for p in future['residents']
                      if p.get('assembly_arrived_at_seconds') is not None and
                      current_people[p['id']]['status'] != 'evacuated']
            times += [self.at + v['remaining_seconds'] for v in state.get('vehicles', [])
                      if v.get('remaining_seconds') and v['state'] == 'moving']
            times += [v['service']['ends_at_seconds'] for v in state.get('vehicles', [])
                      if v.get('service') and v['service'].get('ends_at_seconds', self.at) > self.at]
            # Capacity/traffic may change before assembly arrival. Check the
            # normal state every second in these cases, never assume monotonicity.
            if any(s.get('release_gate') and s['id'] not in self.sent and
                   all(parent['status'] == 'completed' for parent in self.steps if parent['id'] in s['depends_on']) and
                   not preceding_releases(s, self.steps, data) for s in pending) or any(
                    v['state'] == 'yielding' for v in state.get('vehicles', [])):
                times.append(self.at + 1)
            if not times:
                self.stop_reason = '缺少可推进的自动事件，等待通知回执、岗位或现场条件。'
                break
            self.at = min(self.end, max(self.at + 1, ceil(min(times))))
        if self.queries >= self.budget - 1:
            self.budget_exhausted = True
            self.stop_reason = '达到预演计算预算，剩余节点与时刻未覆盖。'
        return self.finish()

    def finish(self):
        final = self.state(self.end)
        from app.services.agent_schedule import simulated_schedule
        report = simulated_schedule(self.steps, self.sent, final, self.data, self.last_evaluated_at,
                                    self.stop_reason, self.budget_exhausted)
        return self.events, report


def staged_batches(operations, session, drill, data, events, steps, capacity, horizon):
    return StagedPreview(operations, session, drill, data, events, steps, capacity, horizon).run()
