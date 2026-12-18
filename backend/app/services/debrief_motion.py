"""Separate prospective solver outputs from observed motion and receipt times."""
from collections import Counter

from app.services.history_report import clock

INTERVALS = ('接单至出发', '接应途中', '到达至会合', '会合至起步', '陪同至集合点', '到场至清点')
EXITS = {'north': '北门', 'south': '南门'}


def number(value, unit=''):
    if value is None:
        return '—'
    return f'{value:g}{unit}' if isinstance(value, (int, float)) else str(value)


def diff(start, end):
    return round(end - start, 2) if start is not None and end is not None and end >= start else None


def escort_times(person):
    return [(person.get('assignment') or {}).get('seconds'), person.get('staff_started_s'),
            person.get('staff_arrived_s'), person.get('meet_seconds'), person.get('escorted_departure_s'),
            person.get('arrived_seconds'), (person.get('rollcall') or {}).get('seconds')]


def escort_intervals(person):
    times = escort_times(person)
    return [diff(a, b) for a, b in zip(times, times[1:])]


def review_escorts(residents, goals):
    rows, notes, waits = [], [], []
    for person in residents:
        if not person.get('needs_assistance') and not person.get('assignment'):
            continue
        name = person['label']
        times = escort_times(person)
        durations = escort_intervals(person)
        rows.append([name, *[number(d) for d in durations]])
        location = person.get('household') or (f"{person['floor']} 层" if person.get('floor') else '起点未记录')
        age = f"{person['age']} 岁，" if person.get('age') is not None else ''
        marks = ['指令下达', '接应员出发', '到达接应位置', '会合', '陪同起步', '抵达集合点', '清点']
        sequence = '、'.join(f'{label} {at:g} 秒' for label, at in zip(marks, times) if at is not None)
        notes.append(f"{name}，{age}{location}。{sequence or '尚无可核对的接应里程碑'}。")
        assigned_to_meeting = diff(times[0], times[3])
        meeting_to_arrival = diff(times[3], times[5])
        if assigned_to_meeting is not None:
            waits.append(assigned_to_meeting)
            total = f'，会合至到场 {meeting_to_arrival:g} 秒' if meeting_to_arrival is not None else ''
            known = [(value, label) for value, label in zip(durations, INTERVALS) if value is not None]
            bottleneck = f'。已记录的最长阶段为{max(known)[1]}，耗时 {max(known)[0]:g} 秒' if known else ''
            notes.append(f'{name}从下达到会合 {assigned_to_meeting:g} 秒{total}{bottleneck}。')
        elif times[0] is not None:
            goals['roots'].append(f'{name}有接应指令，截面内尚未形成会合记录。')
    if waits and max(waits) > 0:
        goals['actions'].append('保持路况、种子和人员设置不变，调整值守员起点后复测。核对其他任务缺口和累计暴露。')
        goals['targets'].append(f'最慢一组下达至会合用时低于本场 {max(waits):g} 秒，同时检查其余岗位缺口是否增加。')
    if rows:
        notes.append('下表列出各段耗时（秒）。到达接应位置和会合可发生于同一仿真步。缺少任一端记录时以横线标记。')
    return notes, rows


def plan_comparison(plans):
    notes, rows, bases, routes = [], [], [], []
    for index, plan in enumerate(plans, 1):
        for rev in plan.get('revisions', []):
            name = f"P{index} V{rev['revision']}"
            candidates = rev['candidates']
            accepted = [a for a in plan.get('approvals', []) if a.get('revision') == rev['revision']]
            actions = [f"第 {a['approved_at']} 秒批准「{a['title']}」" for a in accepted]
            notes.append(f"{name} 比较 {len(candidates)} 个候选，{sum(bool(c.get('can_apply')) for c in candidates)} 个通过校验。"
                         + ('，'.join(actions) + '。' if actions else '无此版本的批准记录。'))
            for c in candidates:
                m = c.get('forecast') or {}
                status = '通过' if c.get('can_apply') else '受阻'
                if any(a.get('candidate_id') == c.get('id') for a in accepted):
                    status = '已批准'
                rows.append([name + ' ' + c['title'], status, number(m.get('estimated_duration_s')),
                             number(m.get('exposed')), number(m.get('queue_seconds')),
                             number(m.get('estimated_last_meeting_s')), number(m.get('escort_post_seconds'))])
                if m.get('timing_basis'):
                    bases.append(m['timing_basis'])
                if c.get('forecast_at') is not None and c.get('forecast_seconds') is not None:
                    bases.append(f"{name} 从第 {c['forecast_at']} 秒起预演 {c['forecast_seconds']} 秒。")
                if status == '已批准':
                    assignments = Counter((EXITS.get(a.get('exit'), '未分配出口'),
                                           ' → '.join(a.get('roads') or [])) for a in c.get('assignments', []))
                    for (gate, route), count in assignments.items():
                        routes.append(f'{name} 批准路线，{count} 人经{gate}' + (f'，途经{route}。' if route else '。'))
    return notes, rows, list(dict.fromkeys(bases)), routes


def vehicle_missions(events):
    rows, notes = [], []
    for e in events:
        if e['kind'] != 'vehicle.dispatched':
            continue
        history = [x for x in events if x.get('mission_id') == e['mission_id'] and x['sequence'] > e['sequence']]
        finish = next((x for x in history if x['kind'] in ('vehicle.arrived', 'vehicle.cancelled')), None)
        label = e.get('vehicle_id') or ''
        name = '消防车' if 'firetruck' in label else '救护车' if 'ambulance' in label else label
        waited = sum(h['kind'] == 'vehicle.traffic_released' for h in history)
        replans = sum(h['kind'] == 'vehicle.replanned' for h in history)
        receipt = '未回执'
        if finish:
            receipt = ('到达 ' if finish['kind'] == 'vehicle.arrived' else '取消 ') + clock(finish['seconds'])
        rows.append([f"{name} #{e['sequence']}", e.get('target_name') or '—', clock(e['seconds']),
                     number(e.get('planned_duration_seconds')), receipt, str(replans)])
        if waited or replans:
            notes.append(f"{name}任务 #{e['sequence']} 中有 {replans} 次改道评估、{waited} 次通道放行记录。")
    if rows:
        notes.append('初始预计耗时按下达时的路线计算。到场时间采用演练引擎登记的回执，可能包含等待通道和引擎结算的时间。')
    return notes, rows
