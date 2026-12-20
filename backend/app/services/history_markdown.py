from collections import Counter
from html import escape
import re

from app.services.history_report import PATROL_REASONS, clock
from app.services.review_facts import number, observations, receipt
from app.services.review_layout import blocks
from app.services.review_graphics import fmt, milestones
from app.services.debrief_patrol import SAMPLE_HEADERS, samples_for_table


def markdown(value):
    # Keep record text on one line and neutralize Markdown and inline HTML.
    return re.sub(r'([\\`*_{}\[\]()#+.!|~$])', r'\\\1', escape(' '.join(str(value).split()), quote=False))


def table(headers, rows):
    yield '| ' + ' | '.join(headers) + ' |'
    yield '| ' + ' | '.join('---' for _ in headers) + ' |'
    for row in rows:
        yield '| ' + ' | '.join(markdown(value) for value in row) + ' |'
    yield ''


def _bar(x):
    width = round(20 * min(1, max(0, x)))
    return '█' * width + '░' * (20 - width)


def figure_data(run, series):
    """Text alternatives for Markdown readers without embedded images or JavaScript."""
    people = (run.evacuation or {}).get('residents') or []
    if series == 'reasons':
        counts = Counter(PATROL_REASONS.get(o.get('reason'), '其他') for _, o in observations(run.patrol))
        total = sum(counts.values())
        yield from table(('判定', '次数', '占比', '占有效观测比例'), [
            (label, n, f'{n/total:.1%}', _bar(n/total)) for label, n in counts.items()])
    elif series == 'scores':
        yield from table(('评分项', '得分 / 满分', '达成率'), [
            (r.get('name', ''), f"{fmt(r['score'])} / {fmt(r['max_score'])}", _bar(r['score']/r['max_score']))
            for r in run.details if number(r.get('score')) and number(r.get('max_score')) and r['max_score'] > 0])
    elif series == 'route':
        yield from table(('时刻（秒）', '车辆', '采样点 X（米）', '采样点 Y（米）', '朝向（度）'), [
            (s['seconds'], s.get('robot_id', '—'), *[fmt(v) for v in s['sensor_xy_m']], fmt(s.get('heading_deg')))
            for s in run.patrol['samples'] if s.get('sensor_xy_m')])
    elif series == 'risk':
        yield from table(('时刻（秒）', '火势指数', '指数 / 100', '烟气半径（米）'), [
            (fmt(s['seconds']), fmt(s['intensity']), _bar(s['intensity']/100), fmt(s['smoke_radius_m']))
            for s in run.context['observed']['risk_samples']])
    elif series == 'arrival':
        last = sorted((p for p in people if number(p.get('arrived_seconds'))),
                      key=lambda p: p['arrived_seconds'], reverse=True)[:8]
        yield from table(('居民', '派单秒', '接上秒', '抵达秒', '清点秒'), [
            (p.get('label', '—'), fmt(receipt(p, 'assignment')), fmt(p.get('meet_seconds')),
             fmt(p['arrived_seconds']), fmt(receipt(p, 'rollcall'))) for p in last])
    elif series == 'counts':
        arrivals = Counter(p.get('arrived_seconds') for p in people)
        confirmations = Counter(receipt(p, 'rollcall') for p in people)
        present = counted = 0
        rows = []
        for t in sorted(v for v in arrivals.keys() | confirmations.keys() if number(v)):
            present += arrivals[t]
            counted += confirmations[t]
            rows.append((fmt(t), present, counted, present-counted))
        yield from table(('时刻（秒）', '累计抵达', '累计清点', '已到待清点'), rows)


def plot(key, chart):
    # The chart vocabulary is constant. Never interpolate names or narrative into Mermaid.
    points = chart['points']
    if not 2 <= len(points) <= 32 or any(not number(p.get(key)) or not number(p.get('seconds')) for p in points):
        return
    if len({b['seconds'] - a['seconds'] for a, b in zip(points, points[1:])}) != 1:
        return  # A categorical axis would distort irregular intervals.
    axis = '覆盖率（%）' if key == 'coverage' else '观测距离（米）'
    if key == 'distance':
        yield markdown(chart.get('sensor', ''))
        yield ''
    yield '```mermaid'
    yield 'xychart-beta'
    yield '    x-axis "演练秒" [' + ', '.join(fmt(p['seconds']) for p in points) + ']'
    yield f'    y-axis "{axis}" 0 --> {fmt(chart[key + "Limit"])}'
    yield '    line [' + ', '.join(str(round(p[key], 3)) for p in points) + ']'
    yield '```'
    yield ''


def render_markdown(report):
    lines = [f'# {markdown(report.community)} · 演练复盘', '', f'报告编号 {report.reference}', '',
             f'证据摘要 SHA-256 `{report.fingerprint()}`', '']
    for index, run in enumerate(report.runs, start=1):
        population = run.summary.get('total', run.population)
        lines.extend([
            f'## 场次 {index:02} · {markdown(run.name)}', '',
            f'场景 {markdown(run.scene)}', '',
            f'场次编号 {markdown(run.drill_id or "—")} · 证据截至 #{run.event_sequence}', '',
            *table(('演练时长', '居民人数', '事件总数', '最终得分'), [(
                clock(run.elapsed), population if population is not None else '—',
                len(run.events), run.score if run.score is not None else '未评分',
            )]),
        ])
        for item in blocks(run):
            kind, title = item.kind, markdown(item.text)
            if kind == 'chapter':
                lines.extend([f'### {title}', ''])
            elif kind in ('finding', 'subhead', 'headline', 'decision'):
                lines.extend([f'#### {title}', ''])
            elif kind == 'table':
                lines.extend([f'**{title}**', '', *table(*item.data)])
            elif kind == 'flow':
                lines.extend(['```mermaid', 'flowchart TD'])
                for idx, (at, label) in enumerate(milestones(run)):
                    # Only labels from the closed vocabulary and simulation numbers.
                    lines.append(f'    N{idx}["{label} · {fmt(at)} 秒"]')
                    if idx:
                        lines.append(f'    N{idx-1} --> N{idx}')
                lines.extend(['```', '', f'**{title}**', '', markdown(item.data[1]), ''])
            elif kind == 'figure':
                lines.extend([f'**{title}**', '', *figure_data(run, item.series)])
                if not item.series:
                    lines.extend(['原场与对照的同口径数值见下表。', ''])
            elif kind == 'plots':
                lines.extend([f'**{title}**', ''])
                for key, chart in item.data:
                    lines.extend(plot(key, chart))
                    if key == 'coverage':
                        points = [p for p in chart['points'] if p['coverage'] is not None]
                        if points:
                            lines.extend(table(('采样时刻（秒）', '累计覆盖（平方米）', '覆盖率'), [
                                (fmt(p['seconds']), fmt(p['covered']), f"{p['coverage']:.2f}%") for p in points]))
            else:
                prefix = {'check': '**复验**　', 'limits': '**适用边界**　', 'lead': '> '}.get(kind, '')
                lines.extend((prefix + title, ''))
        if run.patrol and run.patrol['samples']:
            lines.extend(['### 逐车采样明细', ''])
            lines.extend(table(SAMPLE_HEADERS, samples_for_table(run.patrol)))
        lines.extend(['### 完整事件时间线', ''])
        if run.events:
            lines.extend(table(('序号', '演练时钟', '岗位', '事件'), (
                (f'#{event.sequence}', clock(event.seconds), event.actor, event.message) for event in run.events
            )))
        else:
            lines.extend(('暂无事件记录。', ''))
    return '\n'.join(lines)
