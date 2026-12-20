"""Count physical detections per hazard. Automatic fire alarms do not imply sensor success."""


def outcomes(patrol, history):
    hazards = patrol.get('hazards') or [patrol]
    deadlines = {h.get('id', 'hazard-1'): h.get('deadline_s') for h in hazards}
    detected, resolved, ignited = {}, {}, {}
    for event in history:
        if event.event_type not in {'hazard.detected', 'hazard.resolved', 'fire.ignited'}:
            continue
        hid = event.payload.get('hazard_id', 'hazard-1')
        if hid not in deadlines or hid in ignited:
            continue
        if event.event_type == 'fire.ignited':
            ignited[hid] = event
        elif event.event_type == 'hazard.detected':
            if deadlines[hid] is None or event.elapsed_seconds <= deadlines[hid]:
                detected.setdefault(hid, event)
        elif hid in detected:
            resolved.setdefault(hid, event)
    return len(deadlines), list(detected.values()), list(resolved.values()), list(ignited.values())


def score_patrol(history, patrol):
    total, detected, resolved, _ = outcomes(patrol, history)
    last = next((e for e in reversed(history) if e.event_type == 'patrol.sampled'), None)
    active = bool(last or detected) or patrol['state'] not in {'ready', 'undetermined'}

    def item(name, value, maximum, evidence, events):
        result = {'name': name, 'score': value, 'max_score': maximum, 'evidence': evidence,
                  'event_ids': [event.id for event in events]}
        if events:
            result['at_seconds'] = max(e.elapsed_seconds for e in events)
        return result

    coverage = f"已扫 {patrol['covered_m2']} / {patrol['eligible_m2']} 平方米" if last else '等待首次采样'
    confirmations = f"限时内确认 {len(detected)}/{total} 处"
    if detected:
        confirmations += '，确认时刻为' + '、'.join(f'第 {e.elapsed_seconds} 秒' for e in detected)
    if patrol['state'] == 'undetermined':
        confirmations += '。演练提前结束，未确认点仍待核查'
    details = [
        item('限时发现隐患', round(55 * len(detected) / total), 55 if active else 0, confirmations, detected),
        item('人工核验回执', round(30 * len(resolved) / len(detected)) if detected else 0, 30 if detected else 0,
             f'已核验 {len(resolved)}/{len(detected)} 处已确认隐患' if detected else '尚无已确认隐患', resolved),
        item('巡检证据完整性', 15 if last else 0, 15 if active else 0, coverage, [last] if last else []),
        item('疏散与灭火处置', 0, 0, '本场尚未起火，本项不适用', []),
    ]
    maximum = sum(entry['max_score'] for entry in details)
    score = round(sum(entry['score'] for entry in details) / maximum * 100) if maximum else 0
    recommendations = []
    if len(detected) < total:
        recommendations.append(f'{total - len(detected)} 处尚未确认。回放采样覆盖，核对观察位和连续有效读数。')
    if len(resolved) < len(detected):
        recommendations.append('按已确认位置提交核查回执，保留责任岗位和处置结果。')
    return {'total_score': score, 'details': details,
            'recommendations': recommendations or ['选择有明显遮挡的对照点并复训，保留同一路线和时限。']}


def apply_patrol_response(row, patrol, history, acknowledged_points):
    total, detected, resolved, ignited = outcomes(patrol, history)
    row['score'] = round(5 * len(detected) / total) + acknowledged_points
    row['evidence'] = (f'巡检确认 {len(detected)}/{total} 处，提前核验 {len(resolved)} 处，起火 {len(ignited)} 处。'
                       '起火自动告警不计巡检发现分。' + row['evidence'])
    row['event_ids'] = list(dict.fromkeys([*row['event_ids'], *(e.id for e in [*detected, *resolved, *ignited])]))
