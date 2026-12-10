"""Bounded, read-only responsibility gaps from the authoritative scene projection."""
import math


def responsibility_view(data, resident_ids=None):
    simulation = data.get('simulation', {})
    selected = set(resident_ids) if resident_ids is not None else None
    people = [p for p in simulation.get('residents', []) if selected is None or p['id'] in selected]
    ids = {p['id'] for p in people}
    houses = [h for h in (simulation.get('community') or {}).get('households', [])
              if ids.intersection(h.get('resident_ids', []))]
    unconfirmed = [h for h in houses if h.get('notification_state') != 'confirmed']
    assistance = [p for p in people if p.get('vulnerable') and not p.get('assisted')
                  and p.get('status') != 'evacuated']
    blocked = [p for p in people if p.get('status') != 'evacuated' and
               (p.get('status') == 'missing' or p.get('route_reachable') is False)]
    uncounted = [p for p in people if p.get('status') == 'evacuated' and not p.get('counted')]
    staff = simulation.get('environment', {}).get('response_staff', [])
    available = [s for s in staff if s.get('available', True) and s.get('state') == 'available']
    tasks = [t for t in data.get('tasks', []) if t.get('status') != 'completed']
    issues = []
    # Ready reports take priority over accepting more work on an already busy shift.
    for task in sorted(tasks, key=lambda t: (not (t.get('can_report') or t.get('verification_ready')),
                                            not t.get('overdue', False),
                                            t.get('remaining_seconds') if t.get('remaining_seconds') is not None else float('inf'))):
        if task.get('status') == 'waiting':
            continue
        issues.append({'id': 'task:' + task['id'], 'kind': 'task', 'target_id': task['id'],
                       'label': task.get('title', task['id']),
                       'reason': '实际动作可报告，核验另行提交' if task.get('can_report') else
                                 '已有条件满足，请提交核验证据' if task.get('verification_ready') else
                                 (task.get('blockers') or ['接收责任任务并核对前置条件'])[0]})
    for person in blocked:
        issues.append({'id': 'blocked:' + person['id'], 'kind': 'resident', 'target_id': person['id'],
                       'label': person.get('label', person['id']), 'reason': '人员或路线待核查，不能自动记为安全到场'})
    by_id = {person['id']: person for person in people}
    origin = simulation.get('world', {}).get('robot_origin', {})
    anchors = [person['origin'] for person in available if person.get('origin')] or [origin]
    def notice_priority(house):
        members = [by_id[pid] for pid in house.get('resident_ids', []) if pid in by_id]
        return (not house.get('direct_contact_required'),
                -sum(bool(p.get('vulnerable')) for p in members),
                -max((p.get('floor', house.get('floor', 0)) for p in members), default=house.get('floor', 0)),
                min((math.hypot(p.get('x', 0)-anchor.get('x', 0), p.get('y', 0)-anchor.get('y', 0))
                     for p in members for anchor in anchors), default=float('inf')), house['id'])
    for house in sorted(unconfirmed, key=notice_priority):
        issues.append({'id': 'notice:' + house['id'], 'kind': 'household', 'target_id': house['id'],
                       'label': house.get('label', house['id']),
                       'reason': '需直接联系，广播覆盖不能代替收到回执' if house.get('direct_contact_required') else
                                 '通知尚未确认，请联系住户或安排到户核查'})
    for person in assistance:
        issues.append({'id': 'assist:' + person['id'], 'kind': 'resident', 'target_id': person['id'],
                       'label': person.get('label', person['id']), 'reason': '待接应，护送需先真实会合'})
    if uncounted:
        issues.append({'id': 'rollcall', 'kind': 'rollcall', 'target_id': '', 'label': '集合清点',
                       'reason': f'{len(uncounted)} 名已到场居民尚未核验'})
    from app.services.agent_household_schedule import catalog
    households = catalog(data, ids)
    return {'version': 1, 'at_seconds': data.get('elapsed_seconds', 0),
            'households': households[:100], 'remaining_households': max(0, len(households) - 100),
            'scope_label': '人员按当前目标范围，处置任务按本场统计' if selected is not None else '本场住户、人员与处置任务',
            'counts': {'households': len(houses), 'unconfirmed': len(unconfirmed),
                       'direct_contact': sum(bool(h.get('direct_contact_required')) for h in unconfirmed),
                       'assistance': len(assistance), 'blocked': len(blocked), 'uncounted': len(uncounted),
                       'pending_tasks': len(tasks), 'staff_total': len(staff), 'staff_available': len(available)},
            'issues': issues[:6], 'remaining_issues': max(0, len(issues) - 6),
            'notice': '依据当前场次回执与模拟状态；承担责任、实际行动、收到报告和核验分别记录。'}
