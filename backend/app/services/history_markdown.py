from html import escape
import re

from app.services.history_report import clock
from app.services.debrief import review_sections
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
        for i, part in enumerate(review_sections(run), 1):
            lines.extend([f"### {i:02} {part['title']}", ''])
            for paragraph in part['paragraphs']:
                lines.extend((markdown(paragraph), ''))
            if part['rows']:
                lines.extend(table(part['columns'], part['rows']))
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
