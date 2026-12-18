from html import escape
import re

from app.services.history_report import clock, evacuation_overview, patrol_overview, progression, sample_row


def markdown(value):
    # Keep record text on one line and neutralize Markdown and inline HTML.
    return re.sub(r'([\\`*_{}\[\]()#+.!|~$])', r'\\\1', escape(' '.join(str(value).split()), quote=False))


def table(headers, rows):
    yield '| ' + ' | '.join(headers) + ' |'
    yield '| ' + ' | '.join('---' for _ in headers) + ' |'
    for row in rows:
        yield '| ' + ' | '.join(markdown(value) for value in row) + ' |'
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
            '### 指挥摘要', '',
        ])
        for item in list(progression(run)) or ['本场暂无过程证据。']:
            lines.extend((markdown(item), ''))
        if run.patrol:
            lines.extend(('### 巡检取证', ''))
            for item in patrol_overview(run.patrol):
                lines.extend((markdown(item), ''))
            if run.patrol['samples']:
                lines.extend(table(('事件', '演练时刻', '距离（米）', '观测结果', '连续有效次数'),
                                   map(sample_row, run.patrol['samples'])))
        if run.evacuation:
            lines.extend(('### 封路重算与接应取证', ''))
            for item in evacuation_overview(run.evacuation):
                lines.extend((markdown(item), ''))
        lines.extend(('### 评分与证据', ''))
        if run.details:
            lines.extend(table(('项目', '得分', '依据'), (
                (item.get('name', ''), '不适用' if item.get('max_score') == 0 else item.get('score', '—'),
                 item.get('evidence', '—')) for item in run.details
            )))
        else:
            lines.extend(('暂无最终评分依据。', ''))
        lines.extend(('### 整改与复训', ''))
        lines.extend(f'- {markdown(item)}' for item in run.recommendations or ['本场尚无冻结整改建议。'])
        lines.extend(('', '### 事件时间线', ''))
        if run.events:
            lines.extend(table(('序号', '演练时钟', '岗位', '事件'), (
                (f'#{event.sequence}', clock(event.seconds), event.actor, event.message) for event in run.events
            )))
        else:
            lines.extend(('暂无事件记录。', ''))
    return '\n'.join(lines)
