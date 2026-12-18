"""Read-only action contracts for proposals. Validation never reserves resources."""
from collections import Counter
from hashlib import sha256
import json
import math

from app.services.agent_task_graph import compile_graph, validate_graph
from app.services.response_staff import roster
from app.services.water_resources import effective_spray
from app.services.agent_release import hazard_cleared

REVISION = 'task-contract-v1'
ALLOWED = {'residents.assign', 'community.notice', 'robot.command', 'vehicle.command', 'indoor.door.set'}
ARGUMENTS = {'robot.command': {'command', 'x', 'y', 'target'},
             'vehicle.command': {'command', 'vehicle_id', 'target_node_id', 'water_source_id'},
             'indoor.door.set': {'door_id', 'state'}}


def check_draft(candidate, data, scope):
    """Validate frozen targets, completion dependencies and exclusive resources.

    Current occupancy is a wait, not permission to invent more staff. Future
    door clearance, notice receipts and water effects remain runtime conditions.
    """
    simulation = data.get('simulation', {})
    world = simulation.get('world') or {}
    environment = simulation.get('environment') or {}
    people = {p['id']: p for p in simulation.get('residents', [])}
    houses = {h['id']: h for h in (simulation.get('community') or {}).get('households', [])}
    notice_required = (world.get('model_manifest') or {}).get('orchestration') == 'notice_gates_v1'
    pending_houses = {pid: h['id'] for h in houses.values() if h.get('notification_state') != 'confirmed'
                      for pid in h.get('resident_ids', [])} if notice_required else {}
    vehicles = {v['id']: v for v in simulation.get('vehicles', [])}
    doors = {d['id']: d for d in (environment.get('indoor') or {}).get('doors', [])}
    road_nodes = {n['id'] for n in world.get('road_network', {}).get('nodes', [])}
    sources = {s['id'] for s in environment.get('hydrants', [])}
    staff = [s for s in roster(world) if s.get('available', True)] if 'robot_origin' in world or 'response_staff' in world else []
    occupancy = environment.get('response_staff', [])
    available = sum(s.get('available', True) and s.get('state') == 'available' for s in occupancy)
    errors, waits = [], []

    def error(code, message, node_id=None, target_id=None):
        errors.append({'code': code, 'message': message, 'node_id': node_id, 'target_id': target_id})

    groups = candidate.get('groups', [])
    if not isinstance(groups, list) or len(groups) > 4096:
        error('GRAPH_LIMIT', '任务草案格式不正确或超出4096节点容量。')
        groups = []
    if not groups:
        error('EMPTY_DRAFT', '任务草案没有可执行节点。')
    for step in groups:
        if (not isinstance(step, dict) or not isinstance(step.get('id'), str)
                or not isinstance(step.get('resident_ids', []), list)
                or not isinstance(step.get('arguments', {}), dict)
                or ('command_id' in step and not isinstance(step['command_id'], str))
                or any(field in step and step[field] is not None and not isinstance(step[field], str) for field in
                       ('kind', 'action', 'exit', 'household_id', 'notification_household_id', 'release_condition', 'release_water_source_id'))
                or ('target_position' in step and not isinstance(step['target_position'], dict))
                or any(not isinstance(key, str) for key in step.get('resident_ids', []))
                or any(not isinstance(step.get(field, []), list) or
                       any(not isinstance(key, str) for key in step.get(field, []))
                       for field in ('depends_on', 'release_after'))):
            error('INVALID_NODE', '节点编号、对象名单或依赖字段格式不正确。')
            return _result(errors, waits, [], [], data)
    steps = []
    try:
        compiler_capacity = max(0, len(staff) - sum(s.get('state') == 'task' or s.get('activity') == 'household_visit' for s in occupancy))
        steps = compile_graph(groups, data.get('elapsed_seconds', 0), escort_capacity=compiler_capacity)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        error('INVALID_DEPENDENCY', '任务依赖不合法：' + str(exc)[:160])
    if not steps:
        return _result(errors, waits, [], [], data)

    known = {s['id']: s for s in steps}
    # Acceptance proves the parent's prerequisites, but never its own completion.
    # E.g. a resident batch accepted after spray implies dispatch already arrived.
    ancestors = {}
    for key in validate_graph(steps):
        ancestors[key] = set(known[key].get('depends_on', []))
        for parent in {*known[key].get('depends_on', []), *known[key].get('release_after', [])}:
            ancestors[key].update(ancestors[parent])
    counts, contracts, exclusive = Counter(), [], {}
    expected = {pid for pid in scope.get('resident_ids', [])
                if pid not in people or people[pid].get('status') != 'evacuated'}
    assignments = candidate.get('assignments', [])
    if not isinstance(assignments, list) or any(not isinstance(p, dict) or not isinstance(p.get('id'), str) for p in assignments):
        error('FORECAST_SCOPE', '预演对象名单格式不正确。')
        assignments = []
    forbidden = set(scope.get('forbidden_edge_ids', []))
    if forbidden:
        used = {eid for item in [*assignments, *groups] for eid in (item.get('route_edge_ids') or [])}
        for support in ('robot_support','vehicle_support'):
            used.update((candidate.get(support) or {}).get('route_edge_ids') or [])
        for eid in sorted(used & forbidden):
            error('FORBIDDEN_ROAD', '居民或资源路径经过已确认禁行路段，请调整派遣点或先在现场封路重算。', target_id=eid)
    allocation = {p['id']: p.get('exit') for p in assignments}
    if len(allocation) != len(assignments) or set(allocation) != expected:
        error('FORECAST_SCOPE', '预演名单与待执行目标不一致，请重新比较。')
    max_batch, escort_units = 0, 0
    commands = Counter(s['command_id'] for s in steps)
    for command, count in commands.items():
        if count > 1:
            error('DUPLICATE_COMMAND', '不同节点不能共用同一执行编号。', target_id=command)
    for step in steps:
        key, kind = step['id'], step.get('kind')
        ids, args = step.get('resident_ids', []), step.get('arguments', {})
        conditions, resources = [], []
        if kind not in ALLOWED:
            error('UNSUPPORTED_ACTION', '动作尚未接入领域执行器。', key)
        allowed_args = ARGUMENTS.get(kind, set())
        if isinstance(args, dict) and kind == 'robot.command' and args.get('command') == 'broadcast':
            allowed_args = {'command'}
        if isinstance(args, dict) and kind == 'vehicle.command':
            allowed_args = {'command', 'vehicle_id', 'target_node_id'} if args.get('command') == 'dispatch' else {'command', 'vehicle_id', 'water_source_id'}
        invalid_types = any(field in args and args[field] is not None and not isinstance(args[field], str) for field in
                            ('command', 'vehicle_id', 'target_node_id', 'water_source_id', 'door_id', 'state', 'target'))
        if not isinstance(args, dict) or set(args) - allowed_args or invalid_types:
            error('INVALID_ARGUMENTS', '动作参数不在已实现的契约内。', key)
            args = {}
        if kind == 'residents.assign':
            if not ids or len(set(ids)) != len(ids) or not set(ids).issubset(expected & people.keys()):
                error('INVALID_RESIDENT_SCOPE', '居民缺失、重复或不属于本次目标。', key)
            counts.update(ids)
            if step.get('exit') not in {'north', 'south'} or step.get('exit') in scope.get('forbidden_exits', []):
                error('FORBIDDEN_EXIT', '居民行动使用了无效或禁止出口。', key)
            if any(allocation.get(pid) != step.get('exit') for pid in ids):
                error('FORECAST_ACTION', '行动出口与本次预演分配不一致，不能沿用旧预测。', key)
            if step.get('action') not in {'evacuate', 'priority_assist'}:
                error('UNSUPPORTED_ACTION', '居民动作未接入自动编排。', key)
            if step.get('action') == 'priority_assist':
                if scope.get('priority_assist') is False:
                    error('UNREQUESTED_ACTION', '本次目标未授权重点护送。', key)
                required = len(ids)
                escort_units += required
                max_batch = max(max_batch, required)
                resources.append({'key': 'staff', 'label': '值守岗位', 'units': required})
                conditions.append('取得真实会合与同行回执；岗位不可凭计划增加')
                if required > len(staff):
                    error('STAFF_CAPACITY', f'本批需要{required}个岗位，实际当班只有{len(staff)}个。', key)
            gate = step.get('notification_household_id')
            if any(pending_houses.get(pid) and pending_houses[pid] != gate for pid in ids):
                error('NOTICE_DEPENDENCY', '未确认住户缺少逐户通知条件，不能直接放行。', key)
            if gate:
                house = houses.get(gate)
                notices = [s['id'] for s in steps if s.get('kind') == 'community.notice' and s.get('household_id') == gate]
                if not house or not set(ids).issubset(house.get('resident_ids', [])) or not any(n in ancestors[key] for n in notices):
                    error('NOTICE_DEPENDENCY', '本户行动缺少匹配的收到回执依赖。', key, gate)
                conditions.append('等待本户实际收到回执，广播或计时不能替代')
            if step.get('release_condition') == 'active_suppression' or (candidate.get('release_policy') or {}).get('requires_active_suppression'):
                spray = any(s['id'] in ancestors[key] and s.get('kind') == 'vehicle.command' and
                            s.get('arguments', {}).get('command') == 'spray' and
                            (not step.get('release_water_source_id') or s['arguments'].get('water_source_id') == step['release_water_source_id'])
                            for s in steps)
                active = effective_spray(simulation, vehicles.get('firetruck-1'), step.get('release_water_source_id'))
                if step.get('release_condition') != 'active_suppression' or not (spray or active or hazard_cleared(data)):
                    error('SUPPRESSION_DEPENDENCY', '压制后放行缺少有效喷水依据或依赖。', key)
                conditions.append('有效供水与喷水开始后才放行，水源失效时重新核对')
        elif ids:
            error('INVALID_ARGUMENTS', '设备和条件节点不能夹带居民派遣名单。', key)
        if kind == 'community.notice':
            if step.get('household_id') not in houses:
                error('UNKNOWN_HOUSEHOLD', '通知对象不属于本场住户。', key, step.get('household_id'))
            conditions.append('责任人联系并提交真实收到回执')
        elif kind == 'robot.command':
            resources.append({'key': 'robot:R-01', 'label': '巡检广播机器人', 'units': 1})
            exclusive.setdefault('robot:R-01', []).append(step)
            if not data.get('robot'):
                error('UNKNOWN_RESOURCE', '本场没有机器人。', key)
            if not scope.get('robot_broadcast'):
                error('UNREQUESTED_ACTION', '本次目标未授权机器人广播协同。', key)
            command = args.get('command')
            if command == 'move':
                if any(isinstance(args.get(axis), bool) or not isinstance(args.get(axis), (int, float)) or
                       not math.isfinite(args[axis]) or not 0 <= args[axis] <= 100 for axis in ('x', 'y')):
                    error('INVALID_TARGET', '机器人目标坐标不合法。', key)
            elif command == 'broadcast':
                moves = [s for s in steps if s['id'] in ancestors[key] and s.get('kind') == 'robot.command'
                         and s.get('arguments', {}).get('command') == 'move'
                         and all(s['arguments'].get(axis) == (step.get('target_position') or {}).get(axis) for axis in ('x', 'y'))]
                if not moves:
                    error('ARRIVAL_DEPENDENCY', '广播必须依赖匹配目标的真实到位。', key)
                conditions.append('机器人真实到位后广播；广播不替住户签收')
            else:
                error('UNSUPPORTED_ACTION', '机器人草案仅支持移动和到位广播。', key)
        elif kind == 'indoor.door.set':
            door_id = args.get('door_id')
            if door_id not in doors:
                error('UNKNOWN_DOOR', '房门对象不属于本场。', key, door_id)
            if args.get('state') != 'closed':
                error('UNSUPPORTED_ACTION', '自动控烟草案仅支持撤空后关门。', key)
            resources.append({'key': 'door:' + str(door_id), 'label': '目标房门', 'units': 1})
            exclusive.setdefault('door:' + str(door_id), []).append(step)
            conditions.append('房间与门洞撤空，服务端再次核对占用')
        elif kind == 'vehicle.command':
            vehicle_id, command = args.get('vehicle_id'), args.get('command')
            if vehicle_id != 'firetruck-1':
                error('UNSUPPORTED_RESOURCE', '当前自动压制契约只支持本场消防车，其他车辆由车辆调度处理。', key, vehicle_id)
            if vehicle_id not in vehicles:
                error('UNKNOWN_RESOURCE', '车辆对象不属于本场。', key, vehicle_id)
            resources.append({'key': 'vehicle:' + str(vehicle_id), 'label': '消防车辆', 'units': 1})
            if command == 'dispatch':
                if args.get('target_node_id') not in road_nodes:
                    error('INVALID_TARGET', '车辆目标不属于冻结路网。', key, args.get('target_node_id'))
                conditions.append('道路可达并等待行人清空，以车辆到场回执为准')
            elif command == 'spray':
                if args.get('water_source_id') and args['water_source_id'] not in sources:
                    error('UNKNOWN_WATER_SOURCE', '供水对象不属于本场。', key, args['water_source_id'])
                dispatches = [s['id'] for s in steps if s.get('kind') == kind and
                              s.get('arguments', {}).get('vehicle_id') == vehicle_id and s.get('arguments', {}).get('command') == 'dispatch']
                if dispatches and not any(d in ancestors[key] for d in dispatches):
                    error('ARRIVAL_DEPENDENCY', '喷水不能跳过车辆到场依赖。', key)
                conditions.append('真实到位、有效供水并收到喷水开始事件')
            else:
                error('UNSUPPORTED_ACTION', '车辆草案仅支持部署和供水压制。', key)
        contracts.append({'id': key, 'label': step.get('label', key), 'kind': kind,
                          'depends_on': step.get('depends_on', []), 'release_after': step.get('release_after', []),
                          'resources': resources, 'conditions': conditions,
                          'completion': step['completion_rule'], 'resident_ids': ids[:4],
                          'target_id': step.get('household_id') or args.get('door_id') or args.get('vehicle_id')})
    missing = expected - counts.keys()
    if missing:
        error('INCOMPLETE_SCOPE', f'{len(missing)}名目标居民没有对应行动。')
    if any(count > 1 for count in counts.values()):
        error('DUPLICATE_ASSIGNMENT', '同一居民被重复分配行动。')
    for resource, nodes in exclusive.items():
        for index, node in enumerate(nodes):
            for other in nodes[index + 1:]:
                if node['id'] not in ancestors[other['id']] and other['id'] not in ancestors[node['id']]:
                    error('EXCLUSIVE_RESOURCE', '共享设备缺少完成依赖，不能并行派遣。', other['id'], resource)
    if sum(s.get('kind') == 'vehicle.command' and s.get('arguments', {}).get('command') == 'dispatch' for s in steps) > 1:
        error('UNSUPPORTED_SEQUENCE', '当前压制草案只支持一次车辆部署；移位须从车辆调度另行核对。')
    if escort_units and available < max_batch:
        waits.append('当前岗位不足以立即开始最大批次，批准后仍等待真实释放。')
    if any(s.get('notification_household_id') for s in steps):
        waits.append('部分人员等待收到回执，核查完成时间未被自动填入。')
    resource_summary = [{'key': 'staff', 'label': '值守岗位', 'total': len(staff), 'available': available,
                         'max_batch': max_batch, 'assignments': escort_units}]
    if escort_units:
        resource_summary[0]['minimum_batches'] = math.ceil(escort_units / len(staff)) if staff else None
    basis_fields = ('id', 'kind', 'arguments', 'resident_ids', 'action', 'exit', 'depends_on', 'release_after',
                    'command_id', 'household_id', 'notification_household_id', 'target_position',
                    'release_condition', 'release_water_source_id', 'release_gate', 'gate_resident_ids', 'release_delay_s')
    basis = [{field: step[field] for field in basis_fields if field in step} for step in steps]
    return _result(errors, waits, contracts, resource_summary, data, basis)


def _result(errors, waits, nodes, resources, data, basis=None):
    # Hash full actions and all residents, never the truncated display sample.
    digest = sha256(json.dumps(basis if basis is not None else nodes, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {'revision': REVISION, 'valid': not errors, 'at_seconds': data.get('elapsed_seconds', 0),
            'source_sequence': data.get('latest_event_sequence', 0),
            'error_count': len(errors), 'errors': errors[:32], 'waits': waits, 'resources': resources,
            'node_count': len(nodes), 'nodes': nodes[:24], 'remaining_nodes': max(0, len(nodes) - 24),
            'contract_hash': digest, 'notice': '结构和对象校验不代替实时占用检查；人工回执不由预演补齐。'}
