"""Household scope and bounded ordering over the existing evacuation executor."""
from copy import deepcopy
from uuid import uuid4

from fastapi import HTTPException


def catalog(data, resident_ids=None):
    simulation = data.get('simulation') or {}
    people = {p['id']: p for p in simulation.get('residents', [])}
    selected = set(resident_ids) if resident_ids is not None else set(people)
    result = []
    for house in (simulation.get('community') or {}).get('households', []):
        members = [people[key] for key in house['resident_ids'] if key in selected and key in people]
        if members:
            result.append({'id': house['id'], 'label': house.get('label', house['id']),
                'building_id': house.get('building_id'), 'floor': house.get('floor'),
                'notification_state': house.get('notification_state', 'unknown'), 'residents': len(members),
                'priority': sum(bool(p.get('vulnerable')) for p in members)})
    return result


def request_households(data, request):
    houses = {h['id']: h for h in catalog(data)}
    selected = list(dict.fromkeys(getattr(request, 'household_ids', [])))
    priority = list(dict.fromkeys(getattr(request, 'priority_household_ids', [])))
    if not set(selected + priority).issubset(houses):
        raise HTTPException(422, '所选或优先接应住户不属于本场，请重新选择。')
    return houses, selected, priority


def order_departures(groups, data, scope, routes):
    """Keep ready households ahead of unconfirmed gates; never fabricate receipts."""
    priority = scope.get('priority_household_ids') or []
    if not priority:
        return groups
    metadata = {h['id']: h for h in catalog(data, scope['resident_ids'])}
    houses = {pid: metadata[h['id']] for h in data['simulation']['community']['households']
              if h['id'] in metadata for pid in h['resident_ids']}
    rank = {key: index for index, key in enumerate(priority)}
    parts = []
    for group in groups:
        partitions = {}
        for pid in group['resident_ids']:
            house = houses.get(pid)
            partitions.setdefault(house['id'] if house else None, []).append(pid)
        for index, (house_id, ids) in enumerate(partitions.items()):
            part = deepcopy(group)
            part.update(id=group['id'] + f'-house-{index}', resident_ids=ids,
                route_edge_ids=sorted({edge for pid in ids for edge in routes[group['exit']][pid].get('route_edge_ids', [])}))
            part['label'] = group['label'].rsplit(' · ', 1)[0] + f' · {len(ids)} 人'
            if house_id:
                part['label'] += ' · ' + houses[ids[0]]['label']
            parts.append((bool(part.get('notification_household_id')), rank.get(house_id, len(rank)), part))
    return [part for _, _, part in sorted(parts, key=lambda item: item[:2])]


def schedule_view(groups, data, scope):
    houses = {pid: h for h in (data['simulation'].get('community') or {}).get('households', []) for pid in h['resident_ids']}
    actions = []
    for step in groups:
        if step.get('action') not in {'evacuate', 'priority_assist'}:
            continue
        seen = set()
        for pid in step['resident_ids']:
            house = houses.get(pid)
            if not house or house['id'] in seen:
                continue
            seen.add(house['id'])
            actions.append({'step_id': step['id'], 'household_id': house['id'], 'label': house['label'],
                'action': step['action'], 'residents': sum(p in house['resident_ids'] for p in step['resident_ids']),
                'notification_ready': house['notification_state'] == 'confirmed',
                'prioritized': house['id'] in scope.get('priority_household_ids', [])})
    if not actions:
        return None
    return {'origin': 'confirmed_target' if scope.get('priority_household_ids') else 'domain_rule',
        'household_order': scope.get('priority_household_ids', []), 'actions': actions[:24],
        'remaining': max(0, len(actions) - 24),
        'notice': '已具备通知条件的批次先执行；同等条件下按接应顺序分配岗位。未收到回执不自动放行，时间不是完成证据。'}


def evaluate_order(session, drill, data, scope, source, household_order):
    """A model may change ordering, never population, exits or physical actions."""
    from app.services.agent_workflow import build_candidates
    from app.services.agent_task_graph import distinct_candidates

    known = {h['id'] for h in catalog(data, scope['resident_ids'])}
    if not household_order or len(set(household_order)) != len(household_order) or not set(household_order).issubset(known):
        raise ValueError('UNKNOWN_HOUSEHOLD：顺序必须为目标范围内不重复的真实住户。')
    fixed = [key for key in scope.get('priority_household_ids', []) if key in known]
    if household_order[:len(fixed)] != fixed:
        raise ValueError('GOAL_CONFLICT：不能改变组织者已经确认的优先住户顺序。')
    revised = {**scope, 'priority_household_ids': household_order,
               '_candidate_rule': source['allocation']['rule']}
    options = build_candidates(session, drill, data, revised)
    if not options:
        raise ValueError('NO_EXECUTABLE_DRAFT：未能重新生成本次动作草案。')
    candidate = options[0]
    if not candidate['can_apply'] or not candidate['draft_validation']['valid']:
        raise ValueError('INVALID_DRAFT：' + candidate['reason'])
    if len(distinct_candidates([deepcopy(source), deepcopy(candidate)])) == 1:
        raise ValueError('EQUIVALENT_SCHEDULE：该顺序没有改变实际动作或依赖，请保留原候选。')
    candidate['id'] = 'model-order-' + uuid4().hex[:16]
    candidate['title'] = source['title'] + ' · 住户接应重排'
    candidate['household_schedule'].update(origin='model_proposed', baseline_candidate_id=source['id'])
    candidate['coverage'] += ' 接应顺序已重新编译与预演，后续批次仍受原预演时域限制。'
    return candidate
