"""Compare frozen training conditions without recalculating historical results."""
import hashlib
import json

from sqlalchemy import select

from app.models.operations import DrillCommand, DrillEvent
from app.models.training import DrillArchive
from app.services.exercise_world import frozen_world


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode()).hexdigest()


def comparison_basis(session, drill):
    world = frozen_world(session, drill)
    if not world:
        return None
    archive = session.scalar(select(DrillArchive).where(DrillArchive.drill_session_id == drill.id))
    branch = session.scalar(select(DrillEvent).where(
        DrillEvent.drill_session_id == drill.id, DrillEvent.event_type == 'drill.branched'))
    return {
        'parameters': world.get('parameters'),
        'models': world.get('model_manifest'),
        'engine': archive.payload.get('engine_revision') if archive else None,
        'space': _digest({key: world.get(key) for key in (
            'objects', 'road_network', 'spatial_network', 'indoor_environment', 'pedestrian_fire_avoidance_version')}),
        'population': _digest(world.get('residents')),
        'resources': _digest({key: world.get(key) for key in (
            'response_staff', 'water_resources', 'vehicles', 'robot_origin')}),
        'tasks': _digest(world.get('tasks')),
        'start': branch.payload if branch else None,
        'ending': ending_evidence(session, drill.id, world, archive.payload if archive else {}),
    }


def assess_comparability(baseline, candidate):
    if not baseline or not candidate:
        return {'status': 'unverified', 'differences': [],
                'notice': '历史记录缺少冻结条件，仅展示结果，无法确认同条件。'}
    labels = {'parameters': '场景参数、人数或训练模式', 'models': '模型与评分版本',
              'engine': '仿真计算修订', 'space': '空间、道路或门控初态',
              'population': '居民画像与起点', 'resources': '岗位、车辆或供水资源',
              'tasks': '责任任务配置', 'start': '演练起点与历史分支'}
    differences = [label for key, label in labels.items() if baseline[key] != candidate[key]]
    unknown = any(not basis.get('models') or not basis.get('engine') for basis in (baseline, candidate))
    status = 'different' if differences else 'unverified' if unknown else 'matched'
    return {'status': status, 'differences': differences,
            'notice': '初始条件与模型一致，现场事件和人工操作可能不同。'
            if status == 'matched' else '两轮初始条件有差异，仅对照实际记录。'
            if status == 'different' else '历史模型或计算修订未完整记录，无法确认同条件，仅展示结果差值。'}


def _has_late_end_receipt(session, drill_id, payload):
    """V3 archives could freeze just before their own end receipt.

    Correct the comparison view only when the next journal entry and ledger
    both prove this was the end command. Never alter the frozen archive.
    """
    if payload.get('version') != 3 or payload.get('origin') != 'end_transaction':
        return False
    endpoint = (payload.get('experience_basis') or {}).get('event_sequence_to')
    end = next((e for e in payload.get('events', ()) if e.get('kind') == 'drill.ended'), None)
    if not end or not endpoint or end.get('sequence') != endpoint:
        return False
    receipt = session.scalar(select(DrillEvent.payload).where(
        DrillEvent.drill_session_id == drill_id, DrillEvent.sequence == endpoint + 1,
        DrillEvent.event_type == 'command.accepted'))
    if (not receipt or receipt.get('kind') != 'state' or receipt.get('arguments', {}).get('action') != 'end'
            or end.get('id') not in receipt.get('event_ids', ())):
        return False
    return bool(session.scalar(select(DrillCommand.id).where(
        DrillCommand.drill_session_id == drill_id, DrillCommand.command_id == receipt.get('command_id'),
        DrillCommand.kind == 'state', DrillCommand.status == 'completed')))


def ending_evidence(session, drill_id, world, payload):
    """Read frozen completion checks. Fall back to event evidence for older archives."""
    metrics = payload.get('metrics') or {}
    blockers = payload.get('completion_blockers')
    if blockers and '1 条指令尚未结束' in blockers and _has_late_end_receipt(session, drill_id, payload):
        blockers = [item for item in blockers if item != '1 条指令尚未结束']
    state = payload.get('final_state') or {}
    survey_only = payload.get('survey_only')
    if blockers is None:
        unresolved = payload.get('unresolved') or {}
        blockers = []
        if world.get('ignition_mode') == 'patrol_timeout':
            survey_only = not session.scalar(select(DrillEvent.id).where(
                DrillEvent.drill_session_id == drill_id,
                DrillEvent.event_type.in_(['robot.alarm_confirmed', 'fire.ignited'])).limit(1))
        for key, label in [('unarrived', '人员未到场'), ('uncounted', '到场未清点'), ('tasks', '任务未核验'),
                           ('households_unconfirmed', '住户未确认'), ('household_visits_active', '入户核查未完成')]:
            if unresolved.get(key) and not (survey_only and key in {'unarrived', 'uncounted'}):
                blockers.append(label)
        if not survey_only and metrics.get('priority_assisted', 0) < metrics.get('priority_total', 0):
            blockers.append('重点人员护送未完成')
        if any(v.get('service') or v.get('state') in {'moving', 'blocked', 'yielding'}
               for v in state.get('vehicles', [])):
            blockers.append('车辆处置未结束')
        if world.get('map_schedule'):
            observed = {p.get('id') for p in session.scalars(select(DrillEvent.payload).where(
                DrillEvent.drill_session_id == drill_id, DrillEvent.event_type == 'map.incident'))}
            if any(item['id'] not in observed for item in world['map_schedule']):
                blockers.append('定时事件未全部触发')
    timings = [t.get('completed_on_time') for t in state.get('tasks', []) if t['status'] == 'completed']
    return {'blockers': blockers, 'survey_only': bool(survey_only), 'fire_intensity': metrics.get('fire_intensity'),
            'timely': sum(timings) if 'tasks' in state and all(t is not None for t in timings) else None}


def qualify_comparison(conditions, baseline, candidate):
    """Equal starting conditions do not make a shorter, abandoned run faster."""
    missing = []
    for label, run in [('基线', baseline), ('复演', candidate)]:
        summary = run['summary']
        ending = run['ending']
        reason = next(iter(ending.get('blockers') or ()), None)
        if not ending['survey_only'] and not reason:
            if any(summary.get(key) is None for key in ('total', 'evacuated', 'counted')):
                reason = '缺少到场或清点记录'
            elif summary['evacuated'] < summary['total']:
                reason = '仍有人员未到场'
            elif summary['counted'] < summary['total']:
                reason = '清点未完成'
        if run['tasks']['completed'] < run['tasks']['total'] and not reason:
            reason = '任务未核验完毕'
        if reason:
            missing.append(f'{label} · {reason}')
    if baseline['ending']['survey_only'] != candidate['ending']['survey_only']:
        missing.append('两轮触发的疏散要求不同')
    if baseline['tasks']['total'] != candidate['tasks']['total']:
        missing.append('两轮实际触发的任务数不同')
    # Residual fire is a separate outcome, even in a scenario without an
    # extinguishing action. A different end state invalidates a speed claim.
    fires = [run['ending']['fire_intensity'] for run in (baseline, candidate)]
    if None not in fires and (fires[0] > 0) != (fires[1] > 0):
        missing.append('两轮结束时的火情控制状态不同')
    return {**conditions, 'end_differences': missing,
            'can_rank': conditions['status'] == 'matched' and not missing}
