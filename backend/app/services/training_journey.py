"""Read-only training guidance derived from the same state used by the scene.

No clock advancement, commands, score changes or database writes belong here.
The briefing is frozen for new runs; old runs get a labelled compatibility view.
"""
from copy import deepcopy


def build_briefing(world: dict) -> dict:
    people = world.get("residents", [])
    kitchen = world.get("parameters", {}).get("fire_source_type") == "kitchen"
    source = world.get("fire_source", {})
    address = source.get("label") or source.get("name") or ("住宅厨房" if kitchen else "充电棚")
    floor = source.get("floor") or world.get("parameters", {}).get("fire_floor")
    if kitchen and floor and not source.get("name"):
        address = f"{address} · {floor} 层"
    briefing = {
        "version": 1,
        "case_title": world.get("scenario_contract", {}).get("title", "社区消防训练"),
        "objective": ("逐户核实通知，分配夜班岗位。" if world.get("community_training") else "") + ("护送重点人员，清点全员，核验燃气、房门与广播。" if kitchen
                     else "护送重点人员，清点全员，核验断电与广播。"),
        "mode": world.get("parameters", {}).get("training_mode", "assessment"),
        "fire_location": address,
        "population": len(people),
        "priority_people": [{"id": p["id"], "label": p["label"], "floor": p.get("floor")}
                            for p in people if p.get("vulnerable")],
        "responsibilities": [{"id": t["id"], "title": t["title"], "role": t.get("responsible_role", "处置人员")}
                             for t in world.get("tasks", [])],
        "completion_conditions": ["居民实际到达集合点", "到场居民逐人清点", "重点人员完成护送", "处置任务提交有效证据", "运行中指令完成或明确取消"],
        "measures": ["到达与清点人数", "重点人员护送结果", "累计烟气暴露", "处置与核验时刻"],
    }
    if world.get('ignition_mode') == 'map':
        briefing.update(case_title='自定义演练', objective='按路况安排疏散和接应，逐项核验事件并清点全员。',
                        fire_location=source.get('name', '等待地图事件'))
    if world.get('ignition_mode') == 'patrol_timeout':
        briefing.update(objective='限时发现并核验隐患，超时后转入火灾处置。',
                        fire_location='等待巡检确认',
                        completion_conditions=['限时确认隐患并提交人工核验，或完成起火后的响应'],
                        measures=['发现时刻', '覆盖面积', '连续有效采样', '人工核验时刻'])
    return briefing


ACTIVE_COMMANDS = {'submitted', 'accepted', 'executing', 'queued', 'blocked', 'paused'}


def _action(key, label, detail, kind, target_id=None, severity='normal'):
    return dict(id=key, label=label, detail=detail, kind=kind, target_id=target_id, severity=severity)


def _execution_rows(simulation, robot, tasks, elapsed):
    """Use the live projections. An arrival is never a service completion."""
    rows = []
    for vehicle in simulation.get('vehicles', []):
        name, state = vehicle['name'], vehicle['state']
        service, passenger = vehicle.get('service'), vehicle.get('passenger')
        blocked = state == 'blocked'
        remaining = vehicle.get('remaining_seconds')
        if service:
            label = '火点已压制，冷却中' if service.get('cooling') else service['label']
            remaining = service.get('remaining_seconds')
            detail = service.get('target_label') or service.get('reason') or '正在处置'
            if service.get('other_fires'):
                detail = service['reason']
        elif state in {'moving', 'blocked', 'yielding'}:
            label = {'moving': '在途', 'blocked': '受阻', 'yielding': '等待让行'}[state]
            detail = vehicle.get('reason') or vehicle.get('target_name') or '查看行程'
            if blocked:
                detail += ' · 可重算路线'
        elif passenger:
            label, detail = '待移交', f"{passenger['label']} 已上车，核对转运目的地和移交回执"
        elif state == 'arrived':
            label, detail = '已到场', vehicle.get('target_name') or '查看到场处置'
            latest = (vehicle.get('rescue_actions') or [None])[-1]
            if (latest and latest.get('starts_at_seconds', -1) >= vehicle.get('starts_at_seconds', 0)
                    and latest.get('status') in {'completed', 'cancelled'}):
                suffix = '已完成' if latest['status'] == 'completed' else '已停止'
                label = latest['label'] + suffix
                detail = latest.get('target_label') or latest.get('resident_label') or detail
        else:
            continue
        if remaining is not None and remaining > 0 and (service or state == 'moving'):
            detail += f' · 预计还需 {max(1, round(remaining))} 秒'
        rows.append(_action('vehicle-' + vehicle['id'], f'{name} · {label}', detail,
                            'vehicles', vehicle['id'], 'urgent' if blocked else 'normal'))
    for task in (robot or {}).get('task_queue', []):
        state = task['status']
        if state not in {'executing', 'queued', 'blocked'}:
            continue
        seconds = max(0, round(task.get('ends_at_seconds', elapsed) - elapsed))
        detail = {'blocked': '路径受阻，可重算或取消后重新指派',
                  'executing': f'约 {seconds} 秒后到达', 'queued': '等待前序任务'}[state]
        rows.append(_action(task['id'], task.get('label', '机器人任务'), detail, 'robot',
                            severity='urgent' if state == 'blocked' else 'normal'))
    for task in tasks:
        op = task.get('operation') or {}
        if task.get('status') != 'verifying' or op.get('phase') != 'working':
            continue
        actor = task.get('assignee') or task.get('staff_name') or task.get('responsible_role') or '责任岗位'
        rows.append(_action('working-' + task['id'], task['title'],
                            f"{actor} · 处置还需 {op['remaining_seconds']} 秒", 'task', task['id']))
    names = {p['id']: p['label'] for p in simulation.get('residents', [])}
    for helper in simulation.get('helpers', []):
        rid, state = helper.get('resident_id'), helper.get('state')
        if helper.get('purpose') == 'household_visit' or rid not in names or state not in {'approaching', 'blocked', 'escorting'}:
            continue
        detail = {'approaching': '前往会合途中', 'blocked': '接应受阻，定位后核对通道',
                  'escorting': '已会合，正在护送至集合点'}[state]
        rows.append(_action('escort-' + rid, f"{helper.get('staff_name') or '接应员'} · {names[rid]}",
                            detail, 'locate', rid, 'urgent' if state == 'blocked' else 'normal'))
    # A blocked resource must stay visible even when several vehicles are en route.
    return sorted(rows, key=lambda row: row['severity'] != 'urgent')


def _task_suggestion(task):
    key, title = task['id'], task['title']
    if task.get('can_report'):
        return _action('report-' + key, '报告动作：' + title,
                       '报告后释放岗位，仍需提交核验', 'task', key, 'urgent')
    if task.get('can_submit'):
        text = '超时可补交，不补计按时分' if task.get('overdue') else '填写处置结果'
        return _action('verify-' + key, '提交核验 · ' + (title.removeprefix('核验').strip() or title), text, 'task', key, 'urgent')
    if task['status'] == 'pending':
        reasons = task.get('acceptance_blockers') or []
        detail = '、'.join(reasons) if reasons else (
            f"等待 {task.get('assignee') or '指定成员'} 接收" if task.get('assignee_id')
            else '可指派成员或由总控代办')
    elif task['status'] == 'executing':
        detail = '已接收，到达目标后回执。'
    else:
        detail = '、'.join(task.get('blockers') or []) or '核对完成条件，再提交处置证据。'
    if task.get('overdue'):
        detail = '超时可补交。' + detail
    return _action('task-' + key, title, detail, 'task', key, 'urgent' if task.get('overdue') else 'normal')


def _task_order(task):
    # Prefer the step that can actually advance. Do not keep sending a learner
    # to a disabled submit button while other work is available.
    blocked = (task.get('can_accept') is False if task['status'] == 'pending'
               else task['status'] == 'verifying' and not (task.get('can_submit') or task.get('can_report')))
    return (blocked, not task.get('overdue', False), task.get('remaining_seconds') or 0)


def _patrol_progress(patrol, elapsed, briefing, tasks, status):
    state = patrol['state']
    titles = {'ready': '开始限时巡检', 'surveying': '巡检车正在查找隐患', 'detected': '隐患已确认，等待核验',
              'resolved': '隐患核验已完成', 'undetermined': '提前结束，巡检结果未定', 'ignited': '巡检超时起火'}
    title = titles[state]
    hazards = patrol.get('hazards') or []
    target = patrol.get('target_xy_m')
    action = _action('patrol', '查看巡检进度', '查看采样位置、覆盖和连续命中次数。', 'patrol')
    summary = f"已扫 {patrol['covered_m2']} 平方米，发现时限 {patrol['deadline_s']} 秒。"
    if state == 'surveying':
        # The fleet-wide deadline can outlast an individual hidden hazard.
        pending = [h['deadline_s'] for h in hazards if h['state'] == 'surveying' and h.get('deadline_s') is not None]
        due = min(pending, default=patrol['deadline_s'])
        label = '距最早发现期限' if len(pending) > 1 else '距发现期限'
        summary = f"已扫 {patrol['covered_m2']} 平方米，{label}还剩 {max(0, due - elapsed)} 秒。"
    if state == 'detected':
        # The first confirmed hazard in the scene is not necessarily the one
        # needing attention first. Keep the action, address and timer together.
        detected = [h for h in hazards if h['state'] == 'detected']
        by_id = {h['id']: h for h in detected if h.get('id')}
        checks = [t for t in tasks if t['status'] in {'pending', 'executing', 'verifying'}]
        focus = None
        if checks:
            def urgency(task):
                due = by_id.get(task.get('hazard_id'), {}).get('response_due_s')
                blocked, overdue, remaining = _task_order(task)
                return blocked, due if due is not None else float('inf'), overdue, remaining

            task = min(checks, key=urgency)
            focus = by_id.get(task.get('hazard_id'))
            action = _action('check-' + task['id'], '查看核查任务',
                             _task_suggestion(task)['detail'], 'task', task['id'], 'urgent')
        if focus:
            target = focus.get('target_xy_m')
        deadlines = [h['response_due_s'] for h in ([focus] if focus else detected) if h.get('response_due_s') is not None]
        if deadlines:
            due = min(deadlines)
            summary = f"已扫 {patrol['covered_m2']} 平方米，" + (
                f"距核验期限还剩 {max(0, due - elapsed)} 秒。" if status != 'ended'
                else f"核验期限为第 {due} 秒。")
    if target and state in {'detected', 'resolved'}:
        x, y = target[:2]
        briefing['fire_location'] = f'已确认隐患 ({x:.2f}, {y:.2f})'
    return title, summary, action


def project_journey(*, world: dict | None, status: str, elapsed: int,
                    simulation: dict, tasks: list[dict], robot: dict | None,
                    commands: list[dict], events: list) -> dict | None:
    if not world:
        return None
    briefing = deepcopy(world.get('training_briefing') or build_briefing(world))
    people = simulation.get('residents', [])
    remaining = [p for p in people if p.get('status') != 'evacuated']
    arrivals = [p for p in people if p.get('status') == 'evacuated' and not p.get('counted')]
    pending = [t for t in tasks if t.get('status') != 'completed']
    triggered = [t for t in pending if t.get('status') != 'waiting']
    commands_open = [c for c in commands if c.get('status') in ACTIVE_COMMANDS
                     or (status == 'ended' and c.get('status') == 'unfinished')]
    event_types = {e.event_type for e in events}
    alarm = 'robot.alarm_confirmed' in event_types
    from app.services.scoring_policy import response_progress
    progress = response_progress(tasks, events) if world.get('scoring_policy', {}).get('version') == 5 else None
    role_due = (progress or {}).get('pending') or []
    acknowledged = (bool(progress['on_time'] or progress['late']) if progress and progress['required']
                    else 'participant.acknowledge' in event_types)
    custom = world.get('ignition_mode') == 'map'
    patrol = simulation.get('patrol') if not alarm else None
    active = status in {'running', 'paused'}
    helpers = {h['resident_id']: h for h in simulation.get('helpers', [])
               if h.get('resident_id') and h.get('purpose') != 'household_visit' and h.get('state') not in {'completed', 'cancelled'}}
    unescorted = [p for p in people if p.get('vulnerable') and
                  (not p.get('assisted') or p.get('status') != 'evacuated')]
    need_help = [p for p in remaining if p.get('vulnerable') and not p.get('assisted')
                 and p['id'] not in helpers]
    missing = [p for p in remaining if p.get('status') == 'missing']
    blocked = [p for p in remaining if p.get('route_reachable') is False or
               helpers.get(p['id'], {}).get('state') == 'blocked']
    ordered = {rid for e in events if e.event_type == 'resident.command'
               for rid in e.payload.get('resident_ids', [])}
    unassigned = [p for p in remaining if p.get('release_at', 10**9) >= 10**9 and
                  (p.get('indoor_stage') == 'room' or p.get('map_group')) and p['id'] not in ordered
                  and p['id'] not in helpers]
    fired = {e.payload.get('id') for e in events if e.event_type == 'map.incident'}
    upcoming = [row['placement']['at_s'] for row in world.get('map_schedule', [])
                if row['id'] not in fired] if custom else []
    if custom:
        incidents = [e.payload for e in events if e.event_type == 'map.incident']
        if incidents:
            resolved = {e.payload.get('task_id') for e in events if e.event_type == 'task.completed'}
            outstanding = [row for row in incidents if row.get('task_id') not in resolved]
            recent = (outstanding or incidents)[-1]
            label = ' · '.join(str(recent[key]) for key in ('location', 'title') if recent.get(key))
            briefing['fire_location'] = label or f'已触发 {len(incidents)} 项现场事件'
        elif upcoming:
            first = min(upcoming)
            when = '开演即触发' if first == 0 else f'第 {first} 秒触发'
            briefing['fire_location'] = f'{len(upcoming)} 项预设事件 · 首项{when}'
        else:
            briefing['fire_location'] = '现场布置后触发'
    staff = simulation.get('environment', {}).get('response_staff', world.get('response_staff', []))
    fleet = simulation.get('vehicles', [])
    community = simulation.get('community')
    households = (community['summary']['total'] - community['summary']['confirmed']) if community else 0
    checks, actions = [], []
    waiting = _execution_rows(simulation, robot, tasks, elapsed) if active else []

    def check(key, label, detail, kind, target_id=None):
        checks.append(_action(key, label, detail, kind, target_id))

    if patrol:
        title, summary, patrol_action = _patrol_progress(patrol, elapsed, briefing, tasks, status)
        if patrol['state'] != 'resolved':
            check('survey', title, patrol_action['label'], patrol_action['kind'], patrol_action['target_id'])
    else:
        if not alarm:
            if custom:
                title = f'第 {min(upcoming)} 秒触发首个事件' if upcoming else '等待你在地图上触发事件'
                summary = f'现场 {len(people)} 人，可继续布置事件或核对本场任务。'
                if not upcoming:
                    check('incident', '尚未触发现场事件', '打开现场布置', 'map')
                if arrivals:
                    check('rollcall', f'{len(arrivals)} 名到场居民待清点', '集合清点', 'rollcall')
            else:
                title = '确认火情与响应'
                summary = f"{briefing['fire_location']} · {len(pending) - len(triggered)} 项任务待触发"
                check('alarm', '尚无火情确认记录', '查看确认过程',
                      'indoor' if simulation.get('environment', {}).get('indoor') else 'missions')
        else:
            title = '组织疏散' if remaining else '清点与核验'
            summary = f"{briefing['fire_location']} · {len(triggered)} 项待核验"
            if not acknowledged:
                title = '现场警报待确认' if custom else '火情待响应'
            elif role_due:
                title = f'还有 {len(role_due)} 个岗位待确认报警'
            if role_due:
                check('ack', '待确认报警 · ' + '、'.join(role_due), '查看岗位回执', 'overview')
            elif not acknowledged:
                check('ack', '尚无响应确认记录', '查看当前任务', 'overview')
            if households > 0:
                check('households', f'{households} 户尚未确认收到通知', '核实住户通知', 'households')
            if remaining:
                first = (missing or blocked or remaining)[0]
                check('people', f'{len(remaining)} 人尚未到集合点', '定位' + first['label'], 'locate', first['id'])
            if arrivals:
                check('rollcall', f'{len(arrivals)} 名到场居民待清点', '集合清点', 'rollcall')
            if unescorted:
                check('escort', f'{len(unescorted)} 名重点人员未完成护送', '查看接应状态', 'rollcall')
        if upcoming:
            check('schedule', f'{len(upcoming)} 项定时事件未触发，下一项在第 {min(upcoming)} 秒',
                  '查看布置', 'map')
        if pending:
            task = min(triggered, key=_task_order) if triggered else None
            check('tasks', f'{len(pending)} 项处置任务待核验' if triggered else f'{len(pending)} 项任务待触发',
                  '查看处置任务', 'task' if task else 'missions', task['id'] if task else None)

    if commands_open:
        check('commands', f'{len(commands_open)} 条指令尚未结束', '查看执行回执', 'execution')
    for vehicle in fleet:
        if vehicle.get('passenger'):
            check('transfer-' + vehicle['id'], f"{vehicle['name']} 车上人员尚未移交",
                  '查看接运', 'vehicles', vehicle['id'])
        elif vehicle.get('service') or vehicle['state'] in {'moving', 'blocked', 'yielding'}:
            check('vehicle-' + vehicle['id'], f"{vehicle['name']} 行程或处置未结束",
                  '查看车辆', 'vehicles', vehicle['id'])
    if status == 'ready':
        phase = 'prepare'
        title = '开始限时巡检' if patrol else '核对本场任务'
        actions.append(_action('start', '开始巡检' if patrol else '开始演练',
                               '自动出发并采样' if patrol else
                               '按布置触发事件，演练中可追加' if custom else
                               '烟感报警后开放处置任务'
                               if simulation.get('environment', {}).get('indoor') else
                               '巡检确认后开放处置任务', 'start'))
    elif status == 'ended':
        phase = 'review'
        if not patrol:
            title = '本场已结束，核对遗留事项' if checks else '本场已结束，查看评分依据'
        actions.append(_action('review', '查看巡检回放' if patrol else '查看结果与遗漏',
                               '按事件查看处置、人员结果和评分依据。', 'review'))
    elif not checks:
        phase = 'verify'
        if not patrol:
            title = '人员与任务已核对'
            if simulation.get('fire', {}).get('intensity', 0) > 0:
                summary = ('楼内仍有火情，已核验疏散与门控' if simulation.get('environment', {}).get('indoor')
                           else '仍有火情，可查看消防车处置')
        if not patrol and simulation.get('fire', {}).get('intensity', 0) > 0:
            if simulation.get('environment', {}).get('indoor'):
                actions.append(_action('indoor', '核对楼内火情', '查看起火楼层与烟气', 'indoor'))
            elif any(vehicle.get('kind') == 'firetruck' for vehicle in fleet):
                actions.append(_action('vehicles', '查看消防车处置', '核对火点与供水', 'vehicles'))
        actions.append(_action('finish', '结束巡检' if patrol else '结束演练并查看结果',
                               '结束后不可修改本场记录', 'finish'))
    else:
        confirming = not alarm or not acknowledged or bool(role_due)
        phase = 'detect' if confirming else 'respond' if remaining else 'verify'
        if patrol:
            if patrol['state'] != 'resolved':
                actions.append(patrol_action)
        elif not alarm:
            if custom:
                actions.append(_action('map', '打开现场布置', '查看定时事件或在地图上追加。', 'map'))
            else:
                indoor = simulation.get('environment', {}).get('indoor')
                actions.append(_action('detect', '查看火情确认过程',
                                       '等待烟感报警，可查看室内烟气' if indoor else
                                       '巡检车连续采样 3 次后确认',
                                       'indoor' if indoor else 'missions'))
        else:
            if role_due:
                role = '应急指挥人员' if '应急指挥人员' in role_due else role_due[0]
                left = progress['deadline'] - elapsed
                timing = f'剩余 {left} 秒' if left > 0 else '本秒截止' if left == 0 else '已超时，仍可补回执'
                actions.append(_action('acknowledge', '确认报警并组织响应' if not acknowledged else role + '确认报警',
                                       f'总控代办 · {role} · {timing}', 'acknowledge', role, 'urgent'))
            elif not acknowledged:
                actions.append(_action('acknowledge', '确认报警并组织响应',
                                       '登记响应并查看待办', 'acknowledge', severity='urgent'))
            if missing or blocked:
                person = (missing or blocked)[0]
                fire_blocked = person.get('fire_avoidance') or helpers.get(person['id'], {}).get('fire_avoidance')
                reason = ('人员失联，定位后核对搜索安排。' if missing else
                          '明火挡住通道，查看位置后调整分流或处置火点。' if fire_blocked else
                          '接应路线受阻，检查人员位置与封路情况。'
                          if helpers.get(person['id'], {}).get('state') == 'blocked' else
                          '当前路线不可达，定位后核对通道或重新分流。')
                actions.append(_action('locate', '定位' + person['label'], reason, 'locate', person['id'], 'urgent'))
            if households > 0:
                actions.append(_action('households', '核实住户通知', '逐户核对收到回执后安排人员。', 'households',
                                       severity='urgent'))
        for row in waiting:
            if row['severity'] == 'urgent' and row['kind'] in {'vehicles', 'robot'}:
                actions.append(row)
        for vehicle in fleet:
            if vehicle.get('passenger') and vehicle['state'] in {'idle', 'arrived'} and not vehicle.get('service'):
                actions.append(_action('handover-' + vehicle['id'], '核对转运与移交',
                                       f"{vehicle['name']} 仍有乘员，请核对目的地并完成移交。",
                                       'vehicles', vehicle['id'], 'urgent'))
        if not patrol:
            for flag in ('can_report', 'can_submit'):
                ready = [t for t in triggered if t.get(flag)]
                if ready:
                    actions.append(_task_suggestion(min(ready, key=_task_order)))
            if (alarm or custom) and arrivals:
                actions.append(_action('rollcall', f'清点 {len(arrivals)} 名到场居民',
                                       '核对到场人员，可定位未到场者', 'rollcall'))
            if alarm and (need_help or unassigned):
                actions.append(_action('plan', '安排分流与重点护送',
                                       f'{len(unassigned)} 人待安排撤离，{len(need_help)} 名重点人员待接应', 'plan'))
            actionable = [t for t in triggered if not t.get('can_report') and not t.get('can_submit')
                          and t['status'] in {'pending', 'executing', 'verifying'}]
            if actionable:
                actions.append(_task_suggestion(min(actionable, key=_task_order)))
            if custom and alarm and upcoming:
                actions.append(_action('map', '查看定时事件', f'下一项在第 {min(upcoming)} 秒触发。', 'map'))
        if not actions:
            if waiting:
                actions.append(waiting[0])
            elif remaining and alarm:
                actions.append(_action('track', '查看未到场人员', '核对撤离进度和接应状态。', 'rollcall'))
            else:
                actions.append(_action('observe', '查看执行进度', checks[0]['label'], 'execution'))

    return {
        'version': 1, 'as_of_seconds': elapsed, 'phase': phase, 'title': title,
        'paused': status == 'paused', 'briefing': briefing,
        'response': progress,
        'briefing_origin': 'frozen' if 'training_briefing' in world else 'legacy_derived',
        'summary': summary, 'actions': actions[:3], 'additional_actions': actions[3:],
        'additional_action_count': max(0, len(actions) - 3), 'waiting': waiting,
        'completion': {'ready': active and not checks, 'blockers': [row['label'] for row in checks], 'checks': checks},
        'resources': {
            'staff_available': sum(p.get('state') == 'available' for p in staff), 'staff_total': len(staff),
            'robot_state': (robot or {}).get('state'),
            'vehicles': [{'id': v['id'], 'name': v.get('name', v['id']), 'state': v.get('state', v.get('status', 'unknown'))}
                         for v in fleet],
        },
    }
