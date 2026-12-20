"""Shared vector figures for the web, print and editable case report."""
from collections import Counter

from app.services.history_graphics import BRAND, INK, MUTED
from app.services.history_report import PATROL_REASONS
from app.services.review_facts import number, observations, receipt, rollcall_intervals

MIST, GRID, TEAL, BLUE, RUST, GOLD = '#f4f8f8', '#dbe6e5', '#147e73', '#295f92', '#b04934', '#af7121'
MILESTONES = {
    'drill.started': '演练开始', 'patrol.started': '巡检启动', 'robot.target_assigned': '人工改派',
    'robot.task_cancelled': '撤销改派', 'robot.replanned': '巡检重算', 'inject.channel_blocked': '通道封闭',
    'road.reopened': '通道恢复', 'hazard.detected': '确认隐患', 'hazard.resolved': '核验处置',
    'fire.ignited': '起火', 'vehicle.dispatched': '车辆调派', 'vehicle.arrived': '车辆到场',
    'participant.household_confirmed': '通知确认', 'task.completed': '任务完成', 'drill.ended': '演练结束',
}
ALERTS = {'起火', '通道封闭'}


def fmt(v):
    return f'{v:g}' if number(v) else '—'


def milestones(run):
    """Registered events plus timed trajectory observations, ordered on one simulation clock."""
    points = []
    seen = set()
    for event in run.events:
        if event.kind not in MILESTONES or event.kind in seen:
            continue
        if event.kind == 'drill.started' and run.patrol:
            continue
        seen.add(event.kind)
        points.append((event.seconds, event.sequence, MILESTONES[event.kind]))
    evac = run.evacuation or {}
    approvals = [v.get('approved_at') for p in evac.get('plans', []) for v in p.get('approvals', [])
                 if number(v.get('approved_at'))]
    if approvals:
        points.append((min(approvals), -1, '批准方案'))
    people = evac.get('residents') or []
    for field, label in [('meet_seconds', '首次接上'), ('arrived_seconds', '首人抵达')]:
        times = [p[field] for p in people if number(p.get(field))]
        if times:
            points.append((min(times), 0, label))
        if field == 'arrived_seconds' and len(times) == len(people) and times:
            if max(times) == min(times):
                points.pop()
            points.append((max(times), 1, '全部抵达'))
    if t := rollcall_intervals(people):
        points.append((t['last_count_s'], 2, '清点完成'))
    return [(at, label) for at, _, label in sorted(points)]


def flow_graphic(run):
    data = milestones(run)
    if len(data) < 2:
        return
    ncol = min(4, len(data))
    rows = (len(data)+ncol-1)//ncol
    step = 504/ncol
    yield ('rect', MIST, 0, 0, 516, 60*rows + 6)
    prior = None
    for i, (at, label) in enumerate(data):
        row, col = divmod(i, ncol)
        if row % 2:
            col = ncol-col-1
        x, y, w = 14+step*col, 11+60*row, step-16
        color = RUST if label in ALERTS else TEAL if i in (0, len(data)-1) else BLUE
        if prior:
            px, py = prior
            if py != y:
                a = x + w/2
                yield ('line', MUTED, 1, a, py+42, a, y-3)
                for k in (-1, 1):
                    yield ('line', MUTED, 1, a, y-3, a+k*3, y-7)
            else:
                sign = 1 if px < x else -1
                edge = x if sign == 1 else x+w
                yield ('line', MUTED, 1, edge-sign*16, y+21, edge-sign*3, y+21)
                for k in (-1, 1):
                    yield ('line', MUTED, 1, edge-sign*3, y+21, edge-sign*7, y+21+k*3)
        prior = x, y
        yield ('rect', '#ffffff', x, y, w, 42)
        yield ('rect', color, x, y, 2, 42)
        yield ('text', color, x+9, y+14, 8, f'{i+1:02}   /   {fmt(at)} 秒')
        yield ('text', INK, x+9, y+31, 11, label)


def reason_graphic(run):
    reasons = Counter(PATROL_REASONS.get(o.get('reason'), '其他') for _, o in observations(run.patrol or {}))
    total = sum(reasons.values())
    if not total:
        return
    yield ('rect', MIST, 0, 0, 516, 39+21*len(reasons))
    yield ('text', BRAND, 14, 17, 9, f'有效观测分布     n = {total} 次')
    yield ('text', MUTED, 427, 17, 8.5, '次数       占比')
    for index, (name, n) in enumerate(reasons.most_common()):
        y = 27+index*21
        yield ('text', INK, 14, y+10, 9, name)
        yield ('rect', GRID, 84, y+1, 326, 9)
        yield ('rect', TEAL if name == '命中' else RUST, 84, y+1, 326*n/total, 9)
        yield ('text', INK, 427, y+10, 8.5, str(n))
        yield ('text', INK, 464, y+10, 8.5, f'{100*n/total:.1f}%')


def score_graphic(run):
    data = [row for row in run.details if number(row.get('score')) and number(row.get('max_score'))
            and row['max_score'] > 0]
    if not data:
        return
    yield ('rect', MIST, 0, 0, 516, 36+19*len(data))
    yield ('text', BRAND, 14, 17, 9, '各项达成率')
    yield ('text', MUTED, 124, 17, 8, '0%')
    yield ('text', MUTED, 247, 17, 8, '50%')
    yield ('text', MUTED, 368, 17, 8, '100%')
    yield ('text', MUTED, 414, 17, 8, '得分 / 满分')
    for i, row in enumerate(data):
        y, score, possible = 26+i*19, row['score'], row['max_score']
        label = str(row.get('name', ''))[:12]
        yield ('text', INK, 14, y+9, 8.5, label)
        yield ('rect', GRID, 124, y+1, 262, 8)
        yield ('rect', TEAL, 124, y+1, 262*max(0, min(1, score/possible)), 8)
        yield ('line', '#ffffff', .7, 255, y+1, 255, y+9)
        yield ('text', INK, 414, y+9, 8.5, f'{fmt(score)} / {fmt(possible)}')
        yield ('text', BRAND, 472, y+9, 8.5, f'{100*score/possible:.0f}%')


def movement_graphic(run):
    people = (run.evacuation or {}).get('residents') or []
    arrived = sorted((p for p in people if number(p.get('arrived_seconds'))),
                     key=lambda p: p['arrived_seconds'], reverse=True)[:8]
    if not arrived:
        return
    height = 73+len(arrived)*24
    yield ('rect', MIST, 0, 0, 516, height)
    legend = [('派单或通知前', '#9fbbb9'), ('派单至接上', BLUE), ('至抵达（含等待）', TEAL), ('到场后待清点', GOLD)]
    for x, (name, color) in zip((14, 126, 232, 379), legend):
        yield ('rect', color, x, 10, 8, 8)
        yield ('text', INK, x+13, 18, 8.5, name)
    end = max(1, run.elapsed, *[p['arrived_seconds'] for p in arrived])
    x0, width = 90, 401
    for i in range(5):
        x = x0+i*width/4
        yield ('line', GRID, .6, x, 30, x, height-26)
        yield ('text', MUTED, x-(15 if i else 0), height-10, 8, f'{end*i/4:g} 秒')
    for i, p in enumerate(arrived):
        y = 35+24*i
        yield ('text', INK, 14, y+10, 9, str(p.get('label') or f'轨迹 {i+1}')[:8])
        assigned, met, notified = receipt(p, 'assignment'), p.get('meet_seconds'), receipt(p, 'notification')
        arrival, count = p['arrived_seconds'], receipt(p, 'rollcall')
        spans = [(0, arrival, 2)]
        if number(assigned) and number(met) and 0 <= assigned <= met <= arrival:
            spans = [(0, assigned, 0), (assigned, met, 1), (met, arrival, 2)]
        elif number(notified) and 0 <= notified <= arrival:
            spans = [(0, notified, 0), (notified, arrival, 2)]
        if number(count) and count >= arrival:
            spans.append((arrival, count, 3))
        for a, b, key in spans:
            yield ('rect', legend[key][1], x0+a*width/end, y, (b-a)*width/end, 12)
        yield ('line', INK, 1, x0+arrival*width/end, y-2, x0+arrival*width/end, y+14)


def accumulation_graphic(run):
    people = (run.evacuation or {}).get('residents') or []
    events = [[p.get('arrived_seconds') for p in people], [receipt(p, 'rollcall') for p in people]]
    if not people or not any(number(t) for t in events[0]):
        return
    yield ('rect', MIST, 0, 0, 516, 149)
    end = max(1, run.elapsed)
    yield ('text', BRAND, 14, 18, 9, '累计人数')
    for i in sorted({0, len(people)//2, len(people)}):
        y = 115-80*i/len(people)
        yield ('line', GRID, .7, 38, y, 487, y)
        yield ('text', MUTED, 10, y+3, 8, str(i))
    for i in range(5):
        yield ('text', MUTED, 31+110*i, 135, 8, f'{end*i/4:g} 秒')
    for k, times in enumerate(events):
        color, name = (BLUE, '抵达') if k == 0 else (GOLD, '清点')
        yield ('line', color, 2, 329+k*84, 14, 349+k*84, 14)
        yield ('text', INK, 355+k*84, 18, 8.5, name)
        last, amount = 38, 0
        changes = Counter(t for t in times if number(t) and 0 <= t <= end)
        for at in sorted(changes):
            x, y = 38+449*at/end, 115-80*amount/len(people)
            yield ('line', color, 1.55, last, y, x, y)
            amount += changes[at]
            y2 = 115-80*amount/len(people)
            yield ('line', color, 1.55, x, y, x, y2)
            yield ('dot', color, x, y2, 2.25)
            last = x
        yield ('line', color, 1.55, last, 115-80*amount/len(people), 487, 115-80*amount/len(people))


def paired_graphic(rows):
    """Each row has its own zero-based scale. No aggregation of unlike units."""
    pairs = [(name, a, b) for name, a, b, _ in rows if number(a) and number(b)]
    if not pairs:
        return
    yield ('rect', MIST, 0, 0, 516, 40+26*len(pairs))
    for x, color, title in [(14, BLUE, '原场回放'), (116, TEAL, '条件对照')]:
        yield ('rect', color, x, 11, 14, 6)
        yield ('text', INK, x+19, 18, 8.5, title)
    yield ('text', MUTED, 352, 18, 8, '每行独立刻度，从零计量')
    for i, (name, a, b) in enumerate(pairs):
        y = 29+i*26
        yield ('text', INK, 14, y+11, 8.5, name)
        for n, color, off in [(a, BLUE, 0), (b, TEAL, 9)]:
            length = 315*n/max(a, b, 1)
            yield ('rect', color, 118, y+off, length, 6)
            yield ('text', color, 124+length, y+off+6, 7.5, fmt(n))


def patrol_panels(plots):
    """Two small multiples, also usable without JavaScript or a chart engine."""
    yield ('rect', MIST, 0, 0, 516, 157)
    for i, (key, chart) in enumerate(plots):
        x0 = 35+258*i
        width = (516/len(plots))-54
        distance = key == 'distance'
        title = chart.get('sensor', '') + '  探测距离（米）' if distance else '累计覆盖率（%）'
        yield ('text', BRAND, x0-21, 18, 9, title)
        radius = chart.get('radius')
        note = (f'量程 {fmt(radius)} 米，绿色为命中' if distance else '全车并集占可巡地面的比例')
        yield ('text', MUTED, x0-21, 32, 8, note)
        maximum = chart['distanceLimit' if distance else 'coverageLimit']
        for n in range(5):
            y = 46+18*n
            yield ('line', GRID, .65, x0, y, x0+width, y)
            yield ('text', MUTED, x0-27, y+3, 7.4, fmt(maximum*(4-n)/4))
            yield ('text', MUTED, x0-5+width*n/4, 132, 7.4, fmt(chart['timeLimit']*n/4))
        yield ('text', MUTED, x0+width-38, 147, 8, '演练秒')
        if distance and number(radius):
            y = 118-72*radius/maximum
            for x in range(int(x0), int(x0+width), 6):
                yield ('line', MUTED, .7, x, y, x+3, y)
        previous = None
        for p in chart['points']:
            value = p.get(key)
            if not number(value):
                previous = None
                continue
            point = x0+width*p['seconds']/chart['timeLimit'], 118-72*value/maximum
            if previous:
                yield ('line', BLUE, 1.2, *previous, *point)
            yield ('dot', TEAL if p.get('hit') or not distance else RUST, *point, 2.1)
            previous = point
