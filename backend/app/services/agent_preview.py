"""Preview known resident work with the executor's dependency graph.

No human receipt is invented. Planned commands are assumed accepted at integer
simulation ticks; real request latency belongs to the execution forecast.
"""
from types import SimpleNamespace
from math import ceil

from app.services.agent_notifications import notice_state
from app.services.agent_task_graph import compile_graph


def resident_batches(operations, session, drill, data, events, groups, notices, capacity, horizon):
    at = data['elapsed_seconds']
    steps = compile_graph(notices + groups, at, capacity)
    forecast_events = list(events)
    sent, complete = set(), set()
    sequence = max((event.sequence for event in forecast_events), default=0)
    elapsed = at
    # Jump to authoritative simulated arrival events. Polling every second
    # would repeatedly rebuild the same long paths for no new decision.
    for _ in range(len(steps) + capacity + 1):
        state = operations.simulation_state(drill, forecast_events, elapsed, session=session)
        people = {p['id']: p for p in state['residents']}
        active = {h['resident_id'] for h in state.get('helpers', [])
                  if h['state'] != 'completed' and h.get('purpose') != 'household_visit'}
        for step in steps:
            if step['kind'] == 'community.notice':
                if notice_state(step, data)['status'] == 'completed':
                    complete.add(step['id'])
                continue
            if all(people[pid]['status'] == 'evacuated' and
                   (step['action'] != 'priority_assist' or people[pid].get('assisted')) for pid in step['resident_ids']):
                complete.add(step['id'])
        for step in steps:
            if step['kind'] != 'residents.assign' or step['id'] in sent or step['id'] in complete:
                continue
            if elapsed < step.get('not_before_seconds', 0):
                continue
            if not set(step.get('depends_on', [])).issubset(complete):
                continue
            needed = {pid for pid in step['resident_ids'] if people[pid]['status'] != 'evacuated' and pid not in active}
            if step['action'] == 'priority_assist':
                if len(active) + len(needed) > capacity:
                    continue
                active.update(needed)
            sequence += 1
            forecast_events.append(SimpleNamespace(id='agent-preview-batch-' + step['id'], sequence=sequence,
                elapsed_seconds=elapsed, event_type='resident.command',
                payload={key: step[key] for key in ('resident_ids', 'exit', 'action', 'forbidden_edge_ids') if key in step}))
            sent.add(step['id'])
        pending = [s for s in steps if s['kind'] == 'residents.assign' and
                   s['id'] not in sent and s['id'] not in complete]
        if not pending:
            break
        future = operations.simulation_state(drill, forecast_events, at + horizon, session=session)
        future_people = {p['id']: p for p in future['residents']}
        due = [step['not_before_seconds'] for step in pending if step.get('not_before_seconds',0)>elapsed]
        for step in steps:
            if step['kind'] != 'residents.assign' or step['id'] not in sent or step['id'] in complete:
                continue
            predicted = [future_people[pid] for pid in step['resident_ids']]
            if all(p['status'] == 'evacuated' and (step['action'] != 'priority_assist' or p.get('assisted'))
                   and p.get('assembly_arrived_at_seconds') is not None for p in predicted):
                due.append(max(p['assembly_arrived_at_seconds'] for p in predicted))
        for pid in active:
            person = future_people.get(pid, {})
            if person.get('status') == 'evacuated' and person.get('assembly_arrived_at_seconds') is not None:
                due.append(person['assembly_arrived_at_seconds'])
        due = [max(elapsed + 1, ceil(value)) for value in due if value <= at + horizon]
        if not due:
            break
        elapsed = min(due)
        if elapsed > at + horizon:
            break
    return forecast_events, {'method': 'execution_graph_events_v1', 'tick_seconds': 1,
        'dispatched_groups': len(sent), 'pending_groups': sum(s['kind'] == 'residents.assign' and
            s['id'] not in sent and s['id'] not in complete for s in steps),
        'notice': '按任务依赖与实际模拟到场事件推进批次，时间粒度1秒；不自动生成通知、断气或核验回执，指令假设当秒受理。'}


def clearance_time(operations, session, drill, events, at, horizon, door):
    from app.services.agent_containment import occupied
    for elapsed in range(at, at + horizon + 1):
        simulation = operations.simulation_state(drill, events, elapsed, session=session)
        if not occupied({'simulation': simulation}, door):
            return elapsed
    return None
