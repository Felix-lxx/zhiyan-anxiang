"""Per-sensor observations and diagnostics derived from released, frozen readings."""
from collections import Counter, defaultdict

from app.services.history_report import PATROL_REASONS, clock

LABELS = {'hazard.detected': '巡检确认', 'hazard.resolved': '人工核验处置', 'fire.ignited': '起火'}
SOURCES = {'simulated_outdoor_signal': '室外信号', 'building_panel': '楼门报警面板', 'shed_perimeter': '充电棚外报警灯'}
SAMPLE_HEADERS = ('事件', '时刻', '车辆', '目标', '距离（米）', '判定', '连续命中')


def samples_for_table(survey):
    for sample in survey['samples']:
        for item in sample.get('observations') or [sample]:
            counted = item.get('counting')
            count = item.get('consecutive_hits')
            hits = '已停计' if counted is False else str(count) if count is not None else '未公开'
            distance = item.get('distance_m')
            yield (f"#{sample['sequence']}", clock(sample['seconds']), sample.get('robot_id', '—'),
                   item.get('hazard_id', '—').replace('hazard-', 'H'),
                   f'{distance:.2f}' if distance is not None else '—',
                   PATROL_REASONS.get(item.get('reason'), '未公开'), hits)


def diagnoses(survey, context):
    observations = defaultdict(list)
    for sample in survey['samples']:
        for reading in sample.get('observations') or [sample]:
            if not reading.get('reason') or reading.get('counting') is False:
                continue
            observations[reading.get('hazard_id', 'hazard-1')].append((sample, reading))
    names = {obj['id']: obj['name'] for obj in context.get('buildings', []) if obj.get('id')}
    findings, roots, actions, targets = [], [], [], []
    for hid, pairs in observations.items():
        label = hid.replace('hazard-', '隐患 ')
        cases = [e for e in survey.get('outcomes', []) if e['hazard_id'] == hid]
        detected = next((e for e in cases if e['kind'] == 'hazard.detected'), None)
        resolved = next((e for e in cases if e['kind'] == 'hazard.resolved'), None)
        ignition = next((e for e in cases if e['kind'] == 'fire.ignited'), None)
        timed = [(s, r) for s, r in pairs if r.get('distance_m') is not None]
        if detected:
            count = detected.get('confirmed_hits')
            if count is None:
                count = next((r['consecutive_hits'] for s, r in pairs if s['seconds'] == detected['seconds']
                              and r.get('hit') and r.get('consecutive_hits')), None)
            confirmation = f'确认时连续命中 {count} 次' if count is not None else '确认次数缺失'
            findings.append(f"{label}由 {detected.get('robot_id') or '巡检车'} 在第 {detected['seconds']} 秒确认，"
                            f"{confirmation}（事件 #{detected['sequence']}）。确认后采样不再累计命中。")
            if resolved:
                delay = resolved['seconds'] - detected['seconds']
                findings.append(f"从确认到人工核验处置用了 {delay} 秒（事件 #{resolved['sequence']}）。")
            if ignition:
                delay = ignition['seconds'] - detected['seconds']
                roots.append(f"{label}已被发现，但 {delay} 秒内未完成核验处置，随后起火。")
                actions.append('给核验岗位指定替补，分别记录接单和处置完成时刻。')
                targets.append(f'{label}在确认后少于 {delay} 秒完成核验处置，另核对处置回执。')
            continue
        if not ignition:
            findings.append(f'{label}在本截面尚无确认或起火事件，暂不归类为漏检。')
            continue
        before = [(s, r) for s, r in pairs if s['seconds'] <= ignition['seconds']]
        reasons = Counter(r['reason'] for s, r in before)
        counts = '、'.join(f'{PATROL_REASONS.get(key, key)} {n} 次' for key, n in reasons.most_common())
        findings.append(f"{label}在第 {ignition['seconds']} 秒前未确认，含截止时刻共有 {len(before)} 次有效判定记录。{counts}。")
        timed = [(s, r) for s, r in timed if s['seconds'] <= ignition['seconds']]
        if timed:
            sample, nearest = min(timed, key=lambda pair: pair[1]['distance_m'])
            line = (f"最近一次观测距离 {nearest['distance_m']:.2f} 米，来自 {sample.get('robot_id') or '巡检车'}，"
                    f"第 {sample['seconds']} 秒（事件 #{sample['sequence']}）。")
            findings.append(line)
        blocked = next(((s, r) for s, r in before if r['reason'] == 'occluded'), None)
        if blocked:
            sample, reading = blocked
            oid = reading.get('first_blocker_id')
            obstacle = names.get(oid, oid if str(oid).startswith('R-') else '场景障碍物')
            findings.append(f"第 {sample['seconds']} 秒进入量程和视场，但视线首先被{obstacle}遮挡（事件 #{sample['sequence']}）。")
        required = survey['settings'].get('required_hits')
        best = max((r.get('consecutive_hits', 0) for s, r in before), default=0)
        if required is not None:
            roots.append(f'{label}单车最长连续命中 {best} 次，未达到 {required} 次的确认条件。')
            targets.append(f"{label}在第 {ignition['seconds']} 秒前由同一辆车连续命中至少 {required} 次，并在处置时限内核验。")
        if blocked:
            actions.append('对遮挡路段从另一侧道路复测，保持量程、视场和采样周期不变，比较可见采样次数。')
        elif reasons['out_of_view']:
            actions.append('在原路线增加反向巡查，记录进入视场的持续时间与连续命中数。')
        elif reasons['signal_missing'] or reasons['latent']:
            actions.append('对照信号缺失和潜伏时段调整复访间隔，核查信号恢复后是否仍有完整的识别窗口。')
        elif reasons['out_of_range']:
            actions.append('以未覆盖道路为依据调整巡检起点或路线，复测最近观测距离。保留原传感器量程。')
        elif reasons['hit']:
            actions.append('单独降低巡检车速度复测，在同一探测范围内比较有效采样数与全区覆盖率。')
    return findings, roots, actions, targets


def coverage(survey):
    rows = survey['samples']
    if not rows:
        return ['该截面没有巡检查验点，无法计算覆盖率。']
    last = rows[-1]
    area, total = last.get('covered_m2'), last.get('eligible_m2')
    if not total or area is None:
        return ['记录缺少有效地面网格总数，无法计算未覆盖面积。']
    return [f'累计覆盖 {area} / {total} 平方米（{area / total:.1%}），尚未覆盖 {total - area} 平方米。',
            '覆盖按可巡地面上曾可见的 1 平方米网格去重。未覆盖区包括未到访和视线受阻区域。单点核验成功不代表全区已排查。']
