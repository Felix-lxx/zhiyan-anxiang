"""Bounded simulated schedules and legacy queue-free timing estimates."""
from math import ceil


def simulated_schedule(steps, sent, simulation, data, evaluated_until, stop_reason, budget_exhausted):
    """Summarize only events actually projected in the bounded rehearsal."""
    batches = {}
    for step in steps:
        if step.get('release_wave'):
            batches.setdefault(step['release_wave'], []).append(step)
    people = {p['id']: p for p in simulation['residents']}
    world = simulation.get('world', {})
    buildings = {b['id']: b['name'] for b in world.get('buildings', []) or
                 [obj for obj in world.get('objects', []) if obj['type'] == 'building']}
    waves = []
    for number, members in sorted(batches.items()):
        ids = list(dict.fromkeys(pid for step in members for pid in step['resident_ids']))
        released = {pid for step in members if step['id'] in sent for pid in step['resident_ids']}
        escort_ids = {pid for step in members if step.get('action') == 'priority_assist' for pid in step['resident_ids']}
        arrived = [people[pid] for pid in ids if people[pid]['status'] == 'evacuated' and
                   (pid not in escort_ids or people[pid].get('assisted')) and
                   people[pid].get('assembly_arrived_at_seconds') is not None]
        all_released = all(step['id'] in sent for step in members)
        all_arrived = len(arrived) == len(ids)
        waiting = next((s for s in members if s['id'] not in sent), None)
        building_id = members[0].get('building_id')
        waves.append({'wave': number, 'building_id': building_id,
            'building_name': buildings.get(building_id, building_id or '室外人员'),
            'resident_id': ids[0] if ids else None, 'residents': len(ids),
            'released': len(released), 'arrived': len(arrived),
            'release_at': max((sent[s['id']] for s in members), default=None) if all_released else None,
            'arrival_at': ceil(max(p['assembly_arrived_at_seconds'] for p in arrived))
                if all_arrived and all(p.get('assembly_arrived_at_seconds') is not None for p in arrived) else None,
            'state': 'arrived' if all_arrived else 'moving' if all_released else 'waiting',
            'reason': waiting.get('reason', stop_reason) if waiting else
                '预演内已全部到场，集合核验仍需人工完成。' if all_arrived else '已放行，尚未覆盖全批到场。'})
    complete = bool(waves) and all(w['state'] == 'arrived' for w in waves)
    alarm = next((e for e in data.get('events', []) if e['event_type'] == 'robot.alarm_confirmed'), None)
    risks = []
    # Human verification is not simulated. Report a task risk only when all
    # required physical prerequisites have an observed simulated timestamp.
    broadcasts = [s for s in steps if s['kind'] == 'robot.command' and s['arguments']['command'] == 'broadcast']
    for task in data.get('tasks', []) if alarm else []:
        if task['status'] == 'completed' or task.get('deadline_seconds') is None:
            continue
        ready_at = (max((sent[s['id']] for s in broadcasts), default=None)
                    if task.get('kind') == 'broadcast' and broadcasts and all(s['id'] in sent for s in broadcasts)
                    else max(w['arrival_at'] for w in waves) if task.get('kind') == 'escort' and complete else None)
        deadline = alarm['elapsed_seconds'] + task['deadline_seconds']
        if ready_at is not None and ready_at > deadline:
            risks.append({'task_id': task['id'], 'title': task['title'], 'deadline_at': deadline,
                'estimated_ready_at': ready_at, 'delay_seconds': ceil(ready_at - deadline)})
    resident_steps = [s for s in steps if s['kind'] == 'residents.assign']
    return {'kind': 'bounded_simulation', 'method': 'staged_execution_graph_v1', 'tick_seconds': 1,
        'complete': complete, 'evaluated_until': evaluated_until, 'budget_exhausted': budget_exhausted,
        'estimated_completion_at': max(w['arrival_at'] for w in waves) if complete else None,
        'dispatched_groups': sum(s['id'] in sent for s in resident_steps),
        'pending_groups': sum(s['id'] not in sent for s in resident_steps),
        'waves': waves[:24], 'remaining_waves': max(0, len(waves) - 24), 'deadline_risks': risks,
        'notice': '在同一冻结现场内，按任务依赖、实际模拟到场和持续喷水逐批预演；通道条件按1秒核对，指令假设当秒受理。'
                  '未知通知、处置报告与集合核验不自动补齐。' + stop_reason}


def release_schedule(groups, routes, resource_steps, support, data):
    """Estimate every serial building's timing without inventing arrivals.

    Uses current route travel times and the robot's planned segments. This is
    an optimistic schedule check, not a future simulation: queues, escort
    approach, traffic and human verification can only add unresolved work.
    """
    batches = {}
    for group in groups:
        if group.get('release_wave'):
            batches.setdefault(group['release_wave'], []).append(group)
    if not batches:
        return None
    if any(group.get('release_gate') for group in groups):
        return {'kind':'queue_free_schedule', 'complete':False, 'estimated_completion_at':None,
                'waves':[{'wave':n,'building_id':members[0].get('building_id'),
                          'release_at':None,'arrival_at':None} for n,members in sorted(batches.items())],
                'deadline_risks':[],
                'notice':'本方案按实时通道条件放行，后续时刻取决于占用、管制与岗位释放；尚未完成全批次动态推演，不提供总完成时间或无超时保证。'}
    start = data['elapsed_seconds']
    deployment = support.get('duration_seconds')
    known = deployment is not None or support.get('already_active')
    previous_arrival = start + (deployment or 0)
    robot_free = previous_arrival
    waves = []
    for number, members in sorted(batches.items()):
        building_id = members[0].get('building_id')
        move = next((step for step in resource_steps if step.get('building_id') == building_id
                     and step.get('arguments', {}).get('command') == 'move'), None)
        segment = move.get('planned_duration_seconds') if move else 0
        travel_times = []
        for group in members:
            for resident_id in group['resident_ids']:
                route = routes.get(group['exit'], {}).get(resident_id, {})
                remaining = route.get('remaining_seconds', route.get('estimated_seconds'))
                if not route.get('route_reachable') or remaining is None:
                    known = False
                else:
                    travel_times.append(max(0, float(remaining)))
        if segment is None:
            known = False
        release_at = max(previous_arrival, robot_free + (segment or 0)) + (1 if move else 0)
        arrival_at = release_at + max(travel_times, default=0)
        waves.append({'wave': number, 'building_id': building_id,
                      'release_at': ceil(release_at) if known else None,
                      'arrival_at': ceil(arrival_at) if known else None})
        robot_free, previous_arrival = release_at, arrival_at
    alarm = next((e for e in data.get('events', []) if e['event_type'] == 'robot.alarm_confirmed'), None)
    risks = []
    if alarm and known:
        for task in data.get('tasks', []):
            if task['status'] == 'completed' or task.get('kind') not in {'broadcast', 'escort'}:
                continue
            deadline = task.get('deadline_seconds')
            if deadline is None:
                continue
            finish = waves[-1]['release_at'] if task['kind'] == 'broadcast' else waves[-1]['arrival_at']
            deadline_at = alarm['elapsed_seconds'] + deadline
            if finish > deadline_at:
                risks.append({'task_id': task['id'], 'title': task['title'],
                              'deadline_at': deadline_at, 'estimated_ready_at': finish,
                              'delay_seconds': ceil(finish - deadline_at)})
    return {'kind': 'queue_free_schedule', 'complete': known,
            'estimated_completion_at': waves[-1]['arrival_at'] if known else None,
            'waves': waves, 'deadline_risks': risks,
            'notice': '逐栋时序估算使用当前路线与机器人行程，不含新增拥堵、护送接近、交通等待及人工核验；不是全程仿真或到场保证。'}
