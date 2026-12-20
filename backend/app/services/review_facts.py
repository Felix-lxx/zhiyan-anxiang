"""Numeric projections for the model, charts and the evidence index.

Fields are opt-in. In particular, never serialise an event, name, route, address,
free text, score comment, identifier or participant credential to the provider.
"""
from collections import Counter
from math import ceil, isfinite

from app.services.exposure import EXPOSURE_THRESHOLD
from app.services.history_report import PATROL_REASONS


def number(v):
    return type(v) in (float, int) and isfinite(v)


def delta(start, end):
    if number(start) and number(end):
        return round(end - start, 2)


def receipt(person, field):
    return (person.get(field) or {}).get('seconds')


def rollcall_intervals(people):
    pairs = [(p.get('arrived_seconds'), receipt(p, 'rollcall')) for p in people]
    if not pairs or any(not number(a) or not number(c) or c < a for a, c in pairs):
        return None
    first, last = min(a for a, _ in pairs), max(a for a, _ in pairs)
    counted = max(c for _, c in pairs)
    before = sum(min(c, last) - a for a, c in pairs)
    after = sum(max(0, c - last) for _, c in pairs)
    return dict(first_arrival_s=first, last_arrival_s=last, last_count_s=counted,
                arrival_spread_s=delta(first, last), tail_s=delta(last, counted),
                total_wait_person_s=round(before + after, 2), before_all_person_s=round(before, 2),
                after_all_person_s=round(after, 2))


def observations(survey):
    for sample in survey.get('samples', []):
        for item in sample.get('observations') or [sample]:
            if item.get('counting') is not False:
                yield sample, item


def survey_summary(survey):
    counted = list(observations(survey))
    reasons = Counter(PATROL_REASONS.get(o.get('reason'), '其他') for _, o in counted)
    distances = [o['distance_m'] for _, o in counted if number(o.get('distance_m'))]
    covered = max((s['covered_m2'] for s in survey.get('samples', []) if number(s.get('covered_m2'))), default=None)
    area = max((s['eligible_m2'] for s in survey.get('samples', []) if number(s.get('eligible_m2'))), default=None)
    radius = (survey.get('settings') or {}).get('radius_m')
    return {'累计覆盖平方米': covered, '可巡平方米': area,
            '覆盖百分比': round(100 * covered / area, 2) if area and number(covered) else None,
            '有效观测次': len(counted), **{k + '次': v for k, v in reasons.items()},
            '最长连续命中次': max((o.get('consecutive_hits') or 0 for _, o in counted), default=None),
            '最小距离米': min(distances, default=None),
            '比量程多出米': delta(radius, min(distances)) if distances and number(radius) and min(distances) > radius else None}


def forecast_rows(evac):
    people = evac.get('residents', [])
    for plan in evac.get('plans', []):
        for approval in plan.get('approvals', []):
            for rev in plan.get('revisions', []):
                if rev.get('revision') != approval.get('revision'):
                    continue
                for c in rev.get('candidates', []):
                    if c.get('id') != approval.get('candidate_id'):
                        continue
                    estimate = c.get('forecast') or {}
                    start = c.get('forecast_at')
                    assigned = {a.get('id') for a in c.get('assignments', [])}
                    cohort = [p for p in people if p.get('id') in assigned]
                    if not number(start) or not cohort or len(cohort) != len(assigned):
                        continue
                    arrivals = [p.get('arrived_seconds') for p in cohort]
                    end = max(arrivals) if all(number(a) for a in arrivals) else None
                    duration = estimate.get('estimated_duration_s')
                    elapsed = delta(start, end)
                    yield {'版本': rev['revision'], '比较起点秒': start, '批准时刻秒': approval.get('approved_at'),
                           '覆盖人数': len(cohort), '预计历时秒': duration, '实际历时秒': elapsed,
                           '实减预估秒': delta(duration, elapsed),
                           '用时偏差百分比': round((elapsed / duration - 1) * 100, 1)
                           if number(duration) and duration > 0 and number(elapsed) else None}


def mission_rows(context):
    events = context.get('vehicles', [])
    for e in events:
        if e.get('kind') != 'vehicle.dispatched':
            continue
        arrival = next((a['seconds'] for a in events if a.get('kind') == 'vehicle.arrived' and
                        e.get('mission_id') and a.get('mission_id') == e['mission_id']), None)
        duration = delta(e.get('seconds'), arrival)
        planned = e.get('planned_duration_seconds')
        label = {'firetruck': '消防车', 'ambulance': '救护车'}.get(str(e.get('vehicle_id')).split('-')[0], '车辆')
        yield label, {'调派秒': e.get('seconds'), '计划用时秒': planned, '抵达秒': arrival,
                      '事件间隔秒': duration, '时差秒': delta(planned, duration)}


STUDY_KEYS = {'trials': '试验次数', 'confirmations': '完成确认次数', 'latest_confirmed_s': '最晚确认秒',
              'max_streak': '原始观测最长连中次', 'nearest_m': '最小观测距离米', 'covered_m2': '覆盖平方米', 'detected': '发现隐患数', 'first_seconds': '首次发现秒',
              'samples': '采样帧数', 'arrived': '抵达人数', 'last_s': '末人抵达秒',
              'met_s': '最晚接上秒', 'queue_person_s': '排队人秒', 'exposed': '暴露超阈人数'}


def study_values(study):
    actual, alt = study['actual'], study['alternative']
    for k, title in STUDY_KEYS.items():
        if k in actual or k in alt:
            yield title, actual.get(k), alt.get(k), delta(actual.get(k), alt.get(k))


EVENT_NAMES = {
    'robot.target_assigned': '巡检改派', 'robot.task_cancelled': '改派取消',
    'robot.replanned': '巡检重规划', 'inject.channel_blocked': '封路',
    'road.reopened': '道路恢复', 'hazard.detected': '发现隐患', 'hazard.resolved': '隐患处置',
    'fire.ignited': '起火', 'vehicle.dispatched': '车辆调派', 'vehicle.arrived': '车辆到达',
    'participant.acknowledge': '参演回执', 'task.overdue': '任务逾期',
    'task.accepted': '任务接单', 'task.completed': '任务完成', 'inject.hydrant_failure': '水源故障',
}


def detection_windows(run):
    """An optimistic geometric bound, calculated only after all targets are public.

    Each car could move straight toward the target at the configured patrol speed.
    Ignore turns, access, line of sight, outages and any manual mission speed.
    This does not claim the autonomous planner knows where the target is.
    """
    if run.status != 'ended' or not run.patrol:
        return
    cfg = run.patrol.get('settings') or {}
    speed, radius = cfg.get('speed_mps'), cfg.get('radius_m')
    step, needed, cars = cfg.get('sample_period_s'), cfg.get('required_hits'), cfg.get('vehicle_count')
    if not all(number(x) and x > 0 for x in (speed, radius, step, needed, cars)):
        return
    initial = {}
    for frame in run.patrol.get('samples') or []:
        if frame.get('seconds') != 0 or not frame.get('robot_id'):
            continue
        for obs in frame.get('observations') or [frame]:
            if number(obs.get('distance_m')):
                initial.setdefault(obs.get('hazard_id'), {})[frame['robot_id']] = obs['distance_m']
    for idx, h in enumerate(run.context.get('hazards', []), 1):
        deadline, latent = h.get('deadline_s'), h.get('latent_s')
        distances = initial.get(h.get('id'), {})
        if len(distances) != cars or not number(deadline) or not number(latent):
            continue
        nearest = min(distances.values())
        approach = max(0, nearest - radius)
        streak = step * (needed-1)
        first = step * ceil(max(latent, approach / speed) / step - 1e-9)
        last = (deadline // step)*step - streak
        duration = first + streak
        yield {'目标序号': idx, '设定车速米每秒': speed, '起点最近距离米': round(nearest, 2),
               '至少需接近米': round(approach, 2), '量程米': radius, '信号潜伏秒': latent,
               '确认所需连中次': needed, '连中跨度秒': streak, '最早首帧秒': first,
               '最晚首帧秒': last if last >= 0 else None, '最早确认秒': duration, '设定截止秒': deadline,
               '时限余量秒': deadline-duration,
               '最小平均接近速度米每秒': round(approach/last, 2) if last > 0 and last >= latent else None}


def _traces(people):
    latest = sorted(people, key=lambda p: p.get('arrived_seconds') or 0, reverse=True)[:6]
    for i, p in enumerate(latest):
        yield '匿名轨迹' + '甲乙丙丁戊己'[i] + ('（有接应）' if p.get('escorted') else ''), p


def local_trace(run, facts):
    """An operator-only legend. Keep it outside the model request."""
    labels = {label: p.get('label') for label, p in _traces((run.evacuation or {}).get('residents', []))}
    return {key: labels[item['label']] for key, item in facts.items() if labels.get(item['label'])}


def patrol_only(run):
    return bool(run.patrol and not any(e.kind in ('fire.ignited', 'resident.command') for e in run.events)
                and any(d.get('name') == '疏散与灭火处置' and not d.get('max_score') for d in run.details))


SCORE_ITEMS = {'限时发现隐患', '人工核验回执', '巡检证据完整性', '疏散与灭火处置', '疏散与清点', '烟气与失联控制',
               '按时核验处置', '重点人员护送', '感知与响应', '决策效率', '演练完整性'}


def facts_for(run, study):
    facts = {}

    def record(label, values):
        data = {key: round(v, 2) if type(v) is float else v for key, v in values.items() if number(v)}
        if data:
            facts[f'F{len(facts) + 1:02}'] = {'label': label, 'values': data}

    summary, ctx, survey, evac = run.summary, run.context, run.patrol or {}, run.evacuation or {}
    observed = ctx.get('observed') or {}
    people = evac.get('residents', [])
    prevention = patrol_only(run)
    outcome = {'结束秒': run.elapsed, '总分': run.score, '任务数': run.tasks.get('total'),
               '已完成任务数': run.tasks.get('completed')}
    if not prevention:
        outcome.update({'模拟人数': summary.get('total', run.population), '抵达人数': summary.get('evacuated'),
                        '清点人数': summary.get('counted'), '失联人数': summary.get('missing'),
                        '可用岗位': observed.get('available_posts')})
    else:
        people = []
    record('演练结果（仅巡检防控阶段，疏散、清点与灭火均未触发且不适用）' if prevention else '演练结果', outcome)
    items = {}
    for d in run.details:
        if d.get('name') in SCORE_ITEMS and d.get('max_score'):
            items[d['name'] + '得分'] = d.get('score')
            items[d['name'] + '满分'] = d['max_score']
    record('冻结评分分项（仅列适用项）', items)
    for kind, label in EVENT_NAMES.items():
        times = [e.seconds for e in run.events if e.kind == kind]
        if times:
            record(label + '事件', {'发生次数': len(times), '首次秒': min(times), '末次秒': max(times)})
    if survey.get('samples'):
        settings = survey.get('settings') or {}
        record('传感器与采样窗口', {'巡检车数': settings.get('vehicle_count'), '量程米': settings.get('radius_m'),
                            '视角度': settings.get('fov_deg'), '周期秒': settings.get('sample_period_s'),
                            '截止秒': settings.get('deadline_s'), '需连中次': settings.get('required_hits'),
                            '采样帧数': len(survey['samples'])})
        deadline = settings.get('deadline_s')
        if number(deadline) and run.elapsed < deadline:
            record('本场在设定的巡检时限前结束（仅能解释观测窗口内的记录）',
                   {'已观测至秒': run.elapsed, '距原截止还剩秒': delta(run.elapsed, deadline)})
        record('覆盖与探测（每车每帧每目标分别计次，仅计有效窗口）', survey_summary(survey))
        for window in detection_windows(run):
            record('理论时间下界（仅按设定自主巡检速度，从最近起点直线接近，采样对齐后连续命中。'
                   '忽略路网、视场、遮挡和信号中断。人工改派速度可不同，不据此断言实际可达性）', window)
    for label, data in list(mission_rows(ctx))[:6]:
        record(label + '调度回执', data)
    if people:
        exposures = [p['exposure'] for p in people if number(p.get('exposure'))]
        queues = [p['queue_seconds'] for p in people if number(p.get('queue_seconds'))]
        record('模拟烟气与排队（超阈才计入暴露人数）', {
            '暴露阈值': EXPOSURE_THRESHOLD, '暴露超阈人数': summary.get('smoke_exposed'),
            '累计暴露量': sum(exposures) if exposures else None, '个人峰值': max(exposures, default=None),
            '排队人秒': sum(queues) if queues else None, '单人最长排队秒': max(queues, default=None)})
        # Largest delays first. Never expose identity or artificially treat a missing time as zero.
        for label, p in _traces(people):
            notified, assigned = receipt(p, 'notification'), receipt(p, 'assignment')
            met, arrived, counted = p.get('meet_seconds'), p.get('arrived_seconds'), receipt(p, 'rollcall')
            record(label, {
                '通知确认秒': notified, '接应派单秒': assigned, '接上秒': met, '离楼秒': p.get('building_exited_at_s'),
                '抵达秒': arrived, '清点秒': counted, '通知到派单用时秒': delta(notified, assigned),
                '派单到接上用时秒': delta(assigned, met), '接上到抵达用时秒': delta(met, arrived),
                '抵达到清点用时秒': delta(arrived, counted), '排队秒': p.get('queue_seconds'), '暴露量': p.get('exposure')})
        t = rollcall_intervals(people)
        if t:
            record('到场与清点（人秒为逐人等待之和）', {
                '首人抵达秒': t['first_arrival_s'], '末人抵达秒': t['last_arrival_s'], '清点完成秒': t['last_count_s'],
                '首末抵达差秒': t['arrival_spread_s'], '到齐后至清点完成秒': t['tail_s'],
                '等待总人秒': t['total_wait_person_s'], '到齐前已到者等待人秒': t['before_all_person_s'],
                '到齐后等待人秒': t['after_all_person_s']})
    for row in list(forecast_rows(evac))[-4:]:
        record('获批方案与同组抵达回放（按比较起点计，预估未纳入通知等待、动态拥堵与后续回程）', row)
    for result in study:
        if path := result.get('path_check'):
            record('原场全程轨迹核算（从起点至核算时刻，含改派。净接近为初距减当前距离，负数表示远离。'
                   '逐帧对齐实录，段速峰值并非全程速度。进入量程只是必要条件）', path)
        vals = {'截止秒': result.get('cutoff_s'), '原岗位数': result.get('posts'),
                '原派单秒': result.get('old_start_s'), '对照派单秒': result.get('start_s')}
        for key, actual, alt, diff in study_values(result):
            vals.update({'原场' + key: actual, '对照' + key: alt, '对照减原场' + key: diff})
        record('对照推演 · ' + result['label'] + '。' + result['method'] + result['limit'], vals)
    return facts
