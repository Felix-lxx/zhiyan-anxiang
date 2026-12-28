"""Frozen human-action contract; reports never imply evidence verification."""


def freeze_workflow(world):
    world['task_workflow_version'] = 2 if world.get('community_training') else 1
    for task in world['tasks']:
        if requires_action_report(world, task):
            task['steps'] = ['接收责任任务', '回执到位并完成现场操作',
                             '报告动作结果并释放作业岗位', '提交核验证据并归档']


def requires_action_report(world, task):
    return world.get('task_workflow_version', 1) >= 2 and task.get('kind') in {'gas_off', 'power_off'}


def task_start_times(tasks, history):
    """A hazard check has its own trigger, even if a different fire starts first."""
    alarm = first_hazard = None
    by_hazard = {}
    for event in history:
        if event.event_type == 'robot.alarm_confirmed' and alarm is None:
            alarm = event.elapsed_seconds
        if event.event_type in {'hazard.detected', 'fire.ignited'}:
            if first_hazard is None:
                first_hazard = event.elapsed_seconds
            by_hazard.setdefault(event.payload.get('hazard_id', 'hazard-1'), event.elapsed_seconds)
    result = {}
    for task in tasks:
        if task.get('trigger') == 'drill_start':
            result[task['id']] = next((e.elapsed_seconds for e in history if e.event_type == 'drill.started'), None)
            continue
        if task.get('trigger') == 'map_incident':
            result[task['id']] = task['triggered_at']
            continue
        hid = task.get('hazard_id')
        result[task['id']] = ((by_hazard.get(hid) if hid else first_hazard)
                              if task.get('trigger') == 'hazard_check' else alarm)
    return result
