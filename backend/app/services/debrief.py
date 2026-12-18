"""One evidence-based outline shared by JSON, HTML, Markdown, PDF and Word."""
from collections import Counter

from app.services.debrief_motion import (EXITS, INTERVALS, number, plan_comparison, review_escorts,
                                         vehicle_missions)
from app.services.debrief_patrol import LABELS, SOURCES, coverage, diagnoses
from app.services.history_report import clock, progression


def section(title, text=(), columns=(), rows=(), fallback=''):
    paragraphs = list(dict.fromkeys(line for line in text if line))
    if not paragraphs and not rows and fallback:
        paragraphs.append(fallback)
    return dict(title=title, paragraphs=paragraphs, columns=list(columns), rows=rows)


def details(run):
    c = run.context
    area = c.get('bounds_m')
    observations = c.get('observed', {})
    scene = [f"场景为{run.scene}，演练时长 {clock(run.elapsed)}，结束截面的时钟倍率为 {run.time_scale:g} 倍。"]
    if c.get('start_time'):
        wind = f"，风向设定为{c['wind_direction']}" if c.get('wind_direction') else ''
        scene.append(f"场景起始时刻为 {c['start_time']}{wind}。")
    if observations.get('available_posts') is not None:
        scene.append(f"冻结值守表中有 {observations['available_posts']} 个可用接应岗位。")
    space = []
    roads = c.get('roads') or []
    buildings = [b for b in c.get('buildings', []) if b.get('type') == 'building']
    if roads:
        space.append(f"底图有 {len(buildings)} 栋建筑、{len(roads)} 段道路。"
                     + ('出口为' + '、'.join(c['exits']) + '。' if c.get('exits') else ''))
    if area:
        space.append(f"巡检坐标范围为 {area[0]} × {area[1]} 米。")
    closed = [road['name'] for road in roads if road.get('status') == 'blocked']
    if closed:
        space.append('开场已封禁的路段有' + '、'.join(closed) + '。')
    return scene, space


def review_sections(run):
    sections = []
    c = run.context
    survey = run.patrol
    evacuation = run.evacuation or {}
    residents = evacuation.get('residents', [])
    scene, space = details(run)
    goals = {'roots': [], 'actions': [], 'targets': []}
    summary = [line for line in progression(run) if not line.startswith('00:')]
    statuses = Counter(e.kind for e in run.events)
    if survey:
        summary.insert(0, f"巡检确认 {statuses['hazard.detected']} 处，人工核验处置 {statuses['hazard.resolved']} 处，"
                          f"起火 {statuses['fire.ignited']} 处。巡检确认与人工处置分别计数。")
    sections.append(section('演练概况与场景配置', scene))
    sections.append(section('执行摘要', summary, fallback='尚无可汇总的处置或评分记录。'))
    sections.append(section('小区空间环境', space, fallback='历史底图未记录可核验的道路或建筑清单。'))
    hazard = []
    for h in c.get('hazards', []):
        label = h.get('id', 'hazard-1').replace('hazard-', '隐患 ')
        source = SOURCES.get(h.get('source'), '巡检信号')
        target = h.get('origin') or h.get('target')
        loc = f'，源点位于 ({target[0]:g}, {target[1]:g}) 米' if target else ''
        hazard.append(f"{label}采用{source}{loc}。潜伏 {number(h.get('latent_s'))} 秒，未确认时限 {number(h.get('deadline_s'))} 秒。"
                      + (f"确认后另计 {h['response_window_s']} 秒处置窗口。" if h.get('response_window_s') else ''))
    if c.get('source_name'):
        hazard.append(f"起始火源为{c['source_name']}。")
    outcomes = survey.get('outcomes', []) if survey else []
    changes = [[e['hazard_id'].replace('hazard-', '隐患 '), LABELS[e['kind']], clock(e['seconds']),
                f"#{e['sequence']}"] for e in outcomes]
    sections.append(section('隐患与发展过程', hazard, ['目标', '状态', '时刻', '事件'], changes,
                            '当前截面没有可公开的隐患位置或处置结果。'))
    patrol, area, findings = [], [], []
    if survey:
        config = survey['settings']
        samples = survey['samples']
        ids = set(s.get('robot_id') for s in samples if s.get('robot_id'))
        count = len(ids) or config.get('vehicle_count')
        patrol.append(f"{number(count)} 辆巡检车，量程 {number(config.get('radius_m'))} 米，水平视场 "
                      f"{number(config.get('fov_deg'))} 度。每 {number(config.get('sample_period_s'))} 秒采样，"
                      f"需连续命中 {number(config.get('required_hits'))} 次，实际记录 {len(samples)} 个采样事件。")
        if config.get('speed_mps') is not None:
            patrol.append(f"设定速度 {config['speed_mps']:g} 米/秒。图中按车辆分别连接传感器采样坐标。")
        area = coverage(survey)
        findings, reasons, actions, targets = diagnoses(survey, c)
        goals['roots'].extend(reasons)
        goals['actions'].extend(actions)
        goals['targets'].extend(targets)
        last = samples[-1] if samples else {}
        eligible, covered = last.get('eligible_m2'), last.get('covered_m2')
        if eligible and covered is not None and covered < eligible:
            goals['actions'].append('对照轨迹图补排未覆盖道路。固定巡检时长、车数和传感器参数，只改变一条巡检路线。')
            goals['targets'].append(f'可巡面积相同时，累计覆盖超过本场 {covered} 平方米，单独复核按时处置数。')
    sections.append(section('巡检轨迹与探测范围', patrol, fallback='本场未记录巡检传感器配置。'))
    sections.append(section('累计覆盖与盲区', area, fallback='无可用于网格统计的巡检记录。'))
    sections.append(section('发现与漏检原因', findings, fallback='没有已公开的目标级判定，暂不推断发现或漏检原因。'))
    risk = c.get('observed', {}).get('risk_samples', [])
    notes = []
    if risk:
        peak = max(risk, key=lambda x: x['intensity'])
        if peak['intensity'] > 0:
            notes.append(f"共抽取 {len(risk)} 个时刻。采样火势指数最高为 {peak['intensity']:g}，首次出现在第 {peak['seconds']} 秒。"
                         f"结束时指数 {risk[-1]['intensity']:g}，模型烟气半径 {risk[-1]['smoke_radius_m']:g} 米。")
        else:
            notes.append(f'{len(risk)} 个时刻的模型火势指数均为零。')
    sections.append(section('火情与风险变化', notes, fallback='历史记录无分时火势样本，仅可核对已登记的事件。'))
    plans, comparison, basis, routes = plan_comparison(evacuation.get('plans', []))
    sections.append(section('AI 决策与方案修订', plans, fallback='截面内没有可供比较的冻结决策版本。'))
    if comparison:
        basis.insert(0, '下表为候选预演。耗时和末次会合按秒计，暴露按人数计，排队和岗位占用按人秒计。横线表示缺少估计。')
    sections.append(section('多方案量化比较', basis, ['候选方案', '校验', '耗时', '暴露', '排队', '末次会合', '占岗'],
                            comparison, '无候选预测，不评价方案优劣。'))
    arrived = Counter(EXITS.get(p.get('assembly'), '其他集合点') for p in residents if p.get('arrived_seconds') is not None)
    if arrived:
        routes.insert(0, '实际登记到场人数为' + '、'.join(f'{gate} {n} 人' for gate, n in arrived.items()) + '。')
    path_rows = [[p['label'], ' → '.join(p.get('walked_roads') or []) or '未记录',
                  number(round(p['travelled_m'], 1)) if p.get('travelled_m') is not None else '—',
                  number(p.get('arrived_seconds')), number((p.get('rollcall') or {}).get('seconds'))] for p in residents]
    sections.append(section('居民疏散路径', routes, ['居民', '实际途经道路', '路程（米）', '到场（秒）', '清点（秒）'],
                            path_rows, '未记录居民移动轨迹。'))
    notes, escort_rows = review_escorts(residents, goals)
    sections.append(section('高层与特殊人员接应', notes, ['居民', *INTERVALS], escort_rows,
                            '没有需要接应的人员记录。'))
    notes, missions = vehicle_missions(c.get('vehicles', []))
    sections.append(section('消防车与救护车调度', notes, ['任务', '目的地', '下达时刻', '预计秒数', '回执', '重算次数'],
                            missions, '无车辆派遣事件。'))
    milestones = {'drill.started', 'patrol.started', 'robot.dispatched', 'robot.patrol_resumed', 'fire.ignited',
                  'hazard.detected', 'hazard.resolved', 'inject.channel_blocked', 'road.reopened', 'vehicle.arrived',
                  'vehicle.dispatched', 'resident.command', 'participant.resident_counted', 'drill.ended'}
    key_events = [[f'#{e.sequence}', clock(e.seconds), e.message] for e in run.events if e.kind in milestones]
    sections.append(section('关键事件时间轴', [], ['事件', '时刻', '动作'], key_events, '截面内没有里程碑事件。'))
    queues = [p for p in residents if p.get('queue_seconds') is not None]
    pressure = []
    if queues:
        worst = max(queues, key=lambda p: p['queue_seconds'])
        amount = sum(p['queue_seconds'] for p in queues)
        pressure.append(f"{len(queues)} 人累计排队 {amount:g} 人秒。")
        if amount:
            pressure.append(f"等待时间最长的是{worst['label']}，累计 {worst['queue_seconds']:g} 秒。")
            goals['actions'].append('保持人员和出口不变，错开同一楼梯的放行时间，检查排队和最后到场时间。')
            goals['targets'].append(f'同规模居民累计排队低于本场 {amount:g} 人秒，同时对照现场暴露人数。')
    for road in c.get('observed', {}).get('roads_at_end', []):
        state = '封禁' if road.get('status') == 'blocked' else '排队'
        pressure.append(f"结束时{road.get('name', '道路')}处于{state}状态，等待人数 {number(road.get('waiting_count'))}。")
    sections.append(section('拥堵与资源瓶颈', pressure, fallback='缺少排队计时或路段占用数据。'))
    scores = [[d.get('name', ''), f"{number(d.get('score'))} / {d['max_score']}" if d.get('max_score') else '不适用',
               d.get('evidence') or '未记录'] for d in run.details]
    sections.append(section('评分依据', [], ['评分项', '分项得分', '依据'], scores, '当前截面没有最终评分。'))
    if run.summary.get('counted') is not None and run.summary.get('total') is not None:
        gap = run.summary['total'] - run.summary['counted']
        if gap > 0 and (evacuation.get('plans') or statuses['resident.command']):
            goals['roots'].append(f'清点记录缺 {gap} 人。到场状态与人工核验是独立证据。')
            goals['actions'].append('按居民编号比对到场与清点记录，逐一核对尚未回执的人员。')
            goals['targets'].append('结束时清点缺口为 0 人，逐人保留核验回执。')
    sections.append(section('问题与根本原因', goals['roots'], fallback='目前证据不足以归因于单一故障。'))
    sections.append(section('整改措施', goals['actions'] or run.recommendations, fallback='对照缺失的处置回执补核记录后再确定整改项。'))
    if not goals['targets'] and run.score is not None:
        goals['targets'].append(f'保持同场景条件复测 1 次，目标为得分不低于本场 {run.score} 分，同时核对各项时限。')
    sections.append(section('下一轮量化复训目标', goals['targets'], fallback='待本场结束并冻结基线后再设定目标。'))
    notes = [f"本场取自演练 {run.drill_id or '—'}，事件截至 #{run.event_sequence}。原始时钟按演练秒计，暂停不增加用时。"]
    if c.get('map_version'):
        notes.append(f"底图版本 {c['map_version']}。场景版本 {c.get('scene_version') or '—'}。")
    if survey:
        notes.append(f"探测模型 {survey.get('model') or '—'}。封闭网格不进入覆盖率分母，采样点之间的连线仅表示相邻观测。")
    notes.append('火势与暴露为教学模型输出。抽样趋势可能遗漏瞬时变化，不能据此推定伤亡。预演与现场回执须分别人工复核。')
    sections.append(section('数据来源、模型假设与局限', notes))
    return sections
