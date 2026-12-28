"""Opt-in score v5: auditable coverage, worst wait and explicit evidence gaps."""
import math
from app.services.task_workflow import requires_action_report, task_start_times
from app.services.patrol_score import apply_patrol_response


def response_progress(tasks, history):
    """The same per-role, 30-second window drives live guidance and the v5 score."""
    required = sorted({task['responsible_role'] for task in tasks if task.get('responsible_role')})
    alarm = next((e for e in history if e.event_type == 'robot.alarm_confirmed'), None)
    at = getattr(alarm, 'elapsed_seconds', 0)
    receipts = [e for e in history if e.event_type == 'participant.acknowledge' and alarm
                and getattr(e, 'elapsed_seconds', 0) >= at]
    roles = {e.payload.get('role') or getattr(e, 'actor', None) for e in receipts}
    in_time = {e.payload.get('role') or getattr(e, 'actor', None) for e in receipts
               if getattr(e, 'elapsed_seconds', 0) <= at + 30}
    return {'required': required, 'on_time': sorted(in_time.intersection(required)),
            'late': sorted(roles.intersection(required) - in_time),
            'pending': sorted(set(required) - roles),
            'deadline': at + 30 if alarm else None}


def apply_policy(report, world, history, simulation):
    rows = {row['name']: row for row in report['details']}
    people = simulation['residents']
    tasks = world.get('tasks', [])
    alarm = next((e for e in history if e.event_type == 'robot.alarm_confirmed'), None)
    task_row = rows['按时核验处置']
    verified, timely, gaps = [], [], []
    starts = task_start_times(tasks, history)
    for task in tasks:
        events = [e for e in history if e.payload.get('task_id') == task['id']]
        release = max((getattr(e, 'sequence', 0) for e in events if e.event_type == 'task.released'), default=-1)
        events = [e for e in events if getattr(e, 'sequence', 0) > release]
        done = next((e for e in reversed(events) if e.event_type == 'task.completed'), None)
        accepted = next((e for e in events if e.event_type == 'task.accepted'), None)
        arrived = next((e for e in events if e.event_type == 'task.arrived'), None)
        actor = done.payload.get('participant_id') if done else None
        valid = bool(done and accepted and arrived and actor and
                     accepted.payload.get('participant_id') == arrived.payload.get('participant_id') == actor
                     and accepted.elapsed_seconds <= arrived.elapsed_seconds <= done.elapsed_seconds
                     and len(done.payload.get('evidence', '').strip()) >= 6
                     and done.payload.get('target_object_id') == task.get('target_object_id'))
        if valid:
            valid = done.elapsed_seconds-arrived.elapsed_seconds >= task.get('duration_seconds', 0)
        if valid and task.get('responsible_role'):
            valid = all(e.payload.get('role') == task['responsible_role'] for e in (accepted, arrived, done))
        if valid and requires_action_report(world, task):
            valid = any(e.event_type == 'task.action_reported' and e.payload.get('participant_id') == actor
                        and arrived.elapsed_seconds <= e.elapsed_seconds <= done.elapsed_seconds for e in events)
        if valid:
            verified.append(task['id'])
            start = starts[task['id']]
            if start is not None and 0 <= done.elapsed_seconds - start <= task['deadline_seconds']:
                timely.append(task['id'])
        else:
            gaps.append({'task_id': task['id'], 'reason':
                         '已有行动或完成报告，接收、到位、责任人、对象或文字证据链待核对' if events else
                         '尚无行为回执，无法从缺记录区分未做与漏记'})
    task_row.update(score=round(20*len(timely)/max(1, len(tasks))),
                    evidence=f'证据链有效 {len(verified)}/{len(tasks)} 项，按时核验 {len(timely)} 项；未证实项待补核，不据缺记录判定未做；报告不等于位置实测。',
                    evidence_status='missing' if gaps else 'recorded' if verified else 'not_recorded',
                    evidence_gaps=gaps, position_verified=False)
    task_evidence = [e for e in history if e.event_type in {
        'task.accepted', 'task.arrived', 'task.action_reported', 'task.completed', 'task.overdue', 'task.released'}]
    if task_evidence:
        task_row.update(event_ids=[e.id for e in task_evidence],
                        at_seconds=task_evidence[-1].elapsed_seconds, time_basis='event')
    progress = response_progress(tasks, history)
    required = progress['required']
    covered = len(progress['on_time'])
    text = f'报警确认后 30 秒内响应 {covered}/{len(required)} 个责任角色。' if alarm else '尚未记录报警确认。'
    if alarm and progress['pending']:
        text += '未回执 · ' + '、'.join(progress['pending']) + '。'
    if progress['late']:
        text += '超时回执 · ' + '、'.join(progress['late']) + '。'
    links = [e.id for e in history if e.event_type == 'robot.alarm_confirmed' or
             (e.event_type == 'participant.acknowledge' and alarm and e.elapsed_seconds >= alarm.elapsed_seconds)]
    rows['感知与响应'].update(score=(5 if alarm else 0) + round(5*covered/max(1, len(required))),
                              evidence=text, event_ids=links, response=progress)
    if world.get('ignition_mode') == 'patrol_timeout' and simulation.get('patrol'):
        apply_patrol_response(rows['感知与响应'], simulation['patrol'], history, round(5*covered/max(1, len(required))))
    waits = sorted(max(0., float(person.get('queue_seconds', 0))) for person in people)
    longest = max(waits, default=0.)
    p95 = waits[max(0, math.ceil(len(waits)*.95)-1)] if waits else 0.
    ratio = simulation['summary']['evacuated']/max(1, len(people))
    average = report['metrics']['average_queue_seconds']
    old_queue = round(ratio * max(0, 4-max(0, int(average)-10+9)//10))
    new_queue = round(ratio * max(0, 4-max(0, int(longest)-10+9)//10))
    efficiency = rows['决策效率']
    efficiency['score'] += new_queue-old_queue
    reference = world.get('scoring_reference') or {}
    if reference.get('version') != 1 or reference.get('unreachable_resident_ids'):
        efficiency['score'] = new_queue
        efficiency['evidence'] = '自由流参考缺失或包含不可达对象，速度部分暂不评定；不按人数自动放宽时限'
    efficiency['evidence'] += f'；最长排队 {longest:.1f} 秒，P95 {p95:.1f} 秒，排队分按最长等待计算'
    scale = world['scoring_policy'].get('initial_time_scale')
    efficiency['evidence'] += f'；统一按演练秒评价，初始倍率 {scale if scale is not None else "未记录"}，比较时须核对倍率与模式'
    efficiency['scoring_version'] = 5
    if not any(person.get('vulnerable') for person in people):
        rows['重点人员护送'].update(score=0, max_score=0, applicable=False, evidence='本场无重点人员，本项不适用；其余适用项归一化。')
    if not tasks:
        task_row.update(score=0, max_score=0, applicable=False, evidence='本场无处置任务，本项不适用。')
    maximum = sum(row['max_score'] for row in rows.values())
    for row in rows.values():
        row.update(raw_score=row['score'], raw_max_score=row['max_score'])
        row['normalized_score'] = round(100*row['score']/maximum, 2) if maximum else 0
    report.update(version=5, total_score=round(100*sum(row['score'] for row in rows.values())/maximum) if maximum else 0,
                  score_status='evidence_pending' if gaps else 'assessed', evidence_gaps=gaps,
                  applicable_max_score=maximum,
                  clock={'unit': 'simulation_seconds', 'initial_time_scale': world['scoring_policy'].get('initial_time_scale'),
                         'notice': '时限统一按演练时钟；倍速压缩真实操作窗口，跨场次请同时核对模式与倍率。'})
    report['metrics'].update(max_queue_seconds=round(longest, 1), p95_queue_seconds=round(p95, 1),
                             response_coverage=covered/max(1, len(required)), response_roles=required,
                             verified_task_count=len(verified))
    report['recommendations'] = [row['name']+'：'+row['evidence'] for row in rows.values()
                                 if row['score'] < row['max_score'] and row.get('evidence_status') != 'missing']
    if gaps:
        report['recommendations'].insert(0, f'{len(gaps)} 项证据待补核；当前分值为已证实结果下界，不能据缺记录断言未行动。')
    return report
