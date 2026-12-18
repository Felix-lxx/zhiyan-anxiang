"""Compile and validate durable dependencies without invoking models or commands."""
from copy import deepcopy
from collections import deque
from hashlib import sha256
import json


def validate_graph(steps):
    ids = [step['id'] for step in steps]
    if any(not isinstance(key, str) or not key for key in ids):
        raise ValueError('任务图节点编号不正确。')
    if len(set(ids)) != len(ids):
        raise ValueError('任务图包含重复节点。')
    known = set(ids)
    dependencies = {step['id']: set([*step.get('depends_on', []), *step.get('release_after', [])]) for step in steps}
    followers = {key: [] for key in ids}
    for key, parents in dependencies.items():
        if not parents.issubset(known):
            raise ValueError('任务图引用了不存在的前置步骤。')
        for parent in parents:
            followers[parent].append(key)
    remaining = {key: len(parents) for key, parents in dependencies.items()}
    queue = deque(key for key in ids if not remaining[key])
    order = []
    while queue:
        key = queue.popleft()
        order.append(key)
        for child in followers[key]:
            remaining[child] -= 1
            if not remaining[child]:
                queue.append(child)
    if len(order) != len(ids):
        raise ValueError('任务图存在循环依赖。')
    return order


def compile_graph(groups, at, escort_capacity=1):
    steps = deepcopy(groups)
    escort_lanes = [None] * max(1, escort_capacity)
    next_lane = 0
    for step in steps:
        step.setdefault('kind', 'residents.assign')
        step.setdefault('depends_on', [])
        if step.get('release_delay_s'):
            step['not_before_seconds'] = at + step['release_delay_s']
        if step.get('action') == 'priority_assist':
            # Split-floor groups may each need only one staff member. Reserve
            # lanes by actual group size instead of serializing every escort.
            lanes = [(next_lane + offset) % len(escort_lanes)
                     for offset in range(min(len(escort_lanes), max(1, len(step['resident_ids']))))]
            step['depends_on'] = list(dict.fromkeys([*step['depends_on'],
                *(escort_lanes[lane] for lane in lanes if escort_lanes[lane])]))
            for lane in lanes:
                escort_lanes[lane] = step['id']
            next_lane = (next_lane + len(lanes)) % len(escort_lanes)
        step.update(command_id=step.get('command_id') or 'agent-' + step['id'],
                    status='pending', reason='等待资源与前置条件校验', progress=0, last_progress_at=at)
        step['completion_rule'] = ('本户收到通知的真实回执；不以广播或计时替代' if step.get('kind') == 'community.notice'
            else '起火房间与门洞撤空后，由房门领域命令确认关闭' if step.get('kind') == 'indoor.door.set'
            else '消防车到达目标道路节点并恢复沿途交通' if step.get('kind') == 'vehicle.command' and step.get('arguments', {}).get('command') == 'dispatch'
            else '车辆处置事件确认有效供水与喷水已开始' if step.get('kind') == 'vehicle.command' and step.get('arguments', {}).get('command') == 'spray'
            else '机器人移动回执确认到位' if step.get('arguments', {}).get('command') == 'move'
            else '目标点广播事件确认' if step.get('kind') == 'robot.command'
            else '会合护送并到达集合点' if step.get('action') == 'priority_assist' else '居民实际到达集合点')
    validate_graph(steps)
    return steps


def _task_dependencies(task, steps):
    """Link human-verified case work to the physical action that enables it.

    These links explain ordering only.  They never turn a robot, door or
    resident receipt into proof that a responsible person completed the task.
    """
    kind = task.get('kind')
    return [step['id'] for step in steps if
            (kind == 'broadcast' and step.get('kind') == 'robot.command'
             and step.get('arguments', {}).get('command') == 'broadcast')
            or (kind == 'escort' and step.get('action') == 'priority_assist')
            or (kind == 'containment' and step.get('kind') == 'indoor.door.set')]


def _task_next_action(task):
    if task['status'] == 'completed':
        return '已完成现场动作并核验归档'
    if task['status'] == 'waiting':
        return '等待火情确认后下发责任任务'
    if task.get('can_report'):
        return '现场操作计时已满足，请报告实际动作结果；核验另行提交'
    if task.get('verification_ready'):
        return '现场条件已满足，请提交核验证据'
    blockers = task.get('blockers', [])
    if blockers:
        return blockers[0]
    if task['status'] == 'pending':
        return '接收任务并明确现场责任人'
    if task['status'] == 'executing':
        return '到达目标位置并回执'
    return '按任务要求完成现场动作'


def case_task_view(steps, data):
    result = []
    for task in data.get('tasks', []):
        result.append({'id': task['id'], 'kind': task.get('kind'),
            'label': task.get('title', task['id']), 'state': task['status'],
            'responsible_role': task.get('responsible_role', '现场责任人'),
            'remaining_seconds': task.get('remaining_seconds'),
            'overdue': task.get('overdue', False),
            'completed_on_time': task.get('completed_on_time'),
            'blockers': task.get('blockers', []),
            'verification_ready': task.get('verification_ready', False),
            'can_report': task.get('can_report', False),
            'action_reported_at': task.get('action_reported_at'),
            'operation_phase': (task.get('operation') or {}).get('phase'),
            'depends_on': _task_dependencies(task, steps),
            'next_required_action': _task_next_action(task),
            'completion_rule': '责任人到位、实际动作满足后提交核验证据',
            'automation': 'human_verified'})
    return result


def graph_view(steps, data, resident_ids):
    """Project automatic actions and human gates in one observable graph."""
    people = [p for p in data['simulation']['residents'] if p['id'] in set(resident_ids)]
    ready = bool(people) and all(p['status'] == 'evacuated' for p in people)
    counted = ready and all(p.get('counted') for p in people)
    tasks = case_task_view(steps, data)
    return {'version': 2, 'nodes': [
        {'id': s['id'], 'label': s['label'], 'state': s['status'], 'depends_on': s.get('depends_on', []),
         'release_after': s.get('release_after', []),
         'command_id': s['command_id'], 'completion_rule': s.get('completion_rule', '领域命令回执')}
        for s in steps],
        'case_tasks': tasks,
        'human_gate': {'label': '集合到场核验', 'state': 'completed' if counted else 'ready' if ready else 'waiting',
                       'depends_on': [s['id'] for s in steps if s.get('resident_ids')],
                       'reason': '人工核验已完成' if counted else '居民已到场，请提交核验' if ready else '等待目标居民实际到场'}}


def distinct_candidates(candidates):
    result, seen = [], {}
    for candidate in candidates:
        fingerprint = candidate_signature(candidate)
        # Candidates are decisions, not cards. If every resident, robot action
        # and dependency is identical, minor forecast jitter does not create a
        # second actionable choice.
        if fingerprint in seen:
            seen[fingerprint].setdefault('equivalent_rules', []).append(candidate['title'])
            continue
        seen[fingerprint] = candidate
        result.append(candidate)
    return result


def candidate_signature(candidate):
    """Compare actions and dependency semantics, independent of random node IDs."""
    groups = candidate.get('groups', [])
    try:
        order = validate_graph(groups)
    except (ValueError, KeyError, TypeError):
        # Invalid drafts must survive deduplication so their errors stay visible.
        return 'invalid:' + str(candidate['id'])
    by_id, signatures = {s['id']: s for s in groups}, {}
    fields = ('action', 'exit', 'household_id', 'notification_household_id', 'target_position',
              'release_condition', 'release_water_source_id', 'release_gate', 'building_id', 'release_wave', 'release_delay_s')
    for key in order:
        step = by_id[key]
        action = {field: step[field] for field in fields if field in step}
        action.update(kind=step.get('kind', 'residents.assign'), arguments=step.get('arguments', {}),
                      resident_ids=sorted(step.get('resident_ids', [])),
                      complete=sorted(signatures[p] for p in step.get('depends_on', [])),
                      accepted=sorted(signatures[p] for p in step.get('release_after', [])))
        signatures[key] = sha256(json.dumps(action, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    basis = {'assignments': sorted((p['id'], p['exit'], bool(p.get('vulnerable')),
                json.dumps(p.get('route_points', []), sort_keys=True)) for p in candidate['assignments']),
             'release_mode': (candidate.get('release_policy') or {}).get('mode', 'immediate'),
             'actions': sorted(signatures.values()),
             'escort_order': [signatures[s['id']] for s in groups if s.get('action') == 'priority_assist']}
    return sha256(json.dumps(basis, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
