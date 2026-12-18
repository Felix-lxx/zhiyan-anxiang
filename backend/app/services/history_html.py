"""Self-contained HTML derived from the same evidence as the A4 report."""

from base64 import b64encode
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from app.services.history_charts import patrol_charts
from app.services.history_report import clock, evacuation_overview, patrol_overview, progression, sample_row


STYLE = '''
@page{size:A4;margin:16mm}
*{box-sizing:border-box}body{margin:0;background:#f1f5f2;color:#172c2a;font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1050px;margin:auto;padding:clamp(16px,4vw,52px)}header,section{background:white;padding:24px 28px;margin-bottom:20px;border:1px solid #d5e3dc;border-radius:12px}
header{border-top:5px solid #115c55}h1,h2,h3{color:#115c55;line-height:1.2}a{color:#155a52}small{color:#46625a}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px}dt{font-size:14px}dd{font-size:22px;font-weight:650;margin:0}
.table{overflow:auto}table{width:100%;border-collapse:collapse;overflow-wrap:anywhere}caption{text-align:left;color:#115c55;font-weight:650}
th,td{text-align:left;vertical-align:top;padding:8px;border-bottom:1px solid #d5e3dc}th{background:#edf5f1}th[scope=row],time{white-space:nowrap}
.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:12px;margin:16px 0}.charts:empty{display:none}
.charts figure{margin:0;min-width:0;border:1px solid #d5e3dc;border-radius:8px;padding:12px;background:#f8fbf9;break-inside:avoid}
.charts strong,.charts small{display:block}.charts strong{color:#115c55}.charts .chart{height:205px}
@media print{body{background:white;font-size:10pt}main{max-width:none;padding:0}header,section{padding:12px;margin:0 0 12px;border-radius:0}.table{overflow:visible}thead{display:table-header-group}tr{break-inside:avoid}h2,h3{break-after:avoid}}
'''

ASSETS = Path(__file__).resolve().parents[1] / 'data' / 'report-assets'


def html(value):
    return escape(str(value), quote=True)


@lru_cache(maxsize=1)
def chart_script():
    notice = (ASSETS / 'NOTICE').read_text(encoding='utf-8')
    license_text = '\n'.join(path.read_text(encoding='utf-8') for path in sorted(ASSETS.glob('LICENSE*')))
    bundle = (ASSETS / 'echarts.min.js').read_text(encoding='utf-8')
    boot = (ASSETS / 'boot.js').read_text(encoding='utf-8')
    script = f'/*\n{notice}\n{license_text}\n*/\n{bundle}\n{boot}'
    digest = b64encode(sha256(script.encode()).digest()).decode()
    return f"; script-src 'sha256-{digest}'", f'<script>{script}</script>'


def chart_figures(charts):
    if charts is None:
        return ''
    data = html(json.dumps(charts, ensure_ascii=False, separators=(',', ':')))
    figures = []
    if charts['distanceLimit'] is not None:
        radius, hits = charts['radius'], charts['requiredHits']
        note = ['绿点命中', '橙点未命中']
        if radius is not None:
            note.append(f'横虚线量程 {radius:g} 米')
        if hits is not None:
            note.append(f'连续 {hits} 次确认')
        figures.append(('distance', '探测距离（米）', ' · '.join(note)))
    if charts['coverageLimit'] is not None:
        figures.append(('coverage', '累计覆盖率（%）', '覆盖率按当前已覆盖面积占可巡检面积计算'))
    return '<div class="charts">' + ''.join(
        f'<figure class="{key}-chart" data-patrol-chart="{data}"><figcaption><strong>{title}</strong>'
        f'<small>{note}</small></figcaption><div class="chart" role="img" aria-label="{title}"></div></figure>'
        for key, title, note in figures
    ) + '</div>'


def patrol_section(survey):
    samples = survey['samples']
    overview=''.join(f'<p>{html(line)}</p>' for line in patrol_overview(survey))
    rows=''.join('<tr>'+''.join(f'<td>{html(value)}</td>' for value in sample_row(sample))+'</tr>' for sample in samples)
    charts = chart_figures(patrol_charts(survey))
    return f'<h3>巡检取证</h3>{overview}{charts}<div class="table"><table><thead><tr><th>事件</th><th>演练时刻</th><th>距离（米）</th><th>观测结果</th><th>连续有效次数</th></tr></thead><tbody>{rows}</tbody></table></div>'


def run_section(run, index):
    stages = ''.join(f'<p>{html(line)}</p>' for line in progression(run))
    evacuation = '<h3>封路重算与接应取证</h3>' + ''.join(
        f'<p>{html(line)}</p>' for line in evacuation_overview(run.evacuation)) if run.evacuation else ''
    items = ''.join(f'<li>{html(line)}</li>' for line in run.recommendations) or '<li>本场尚无冻结整改建议。</li>'
    scores = ''.join(f'<tr><th scope="row">{html(item.get("name", ""))}</th>'
        f'<td>{"不适用" if item.get("max_score") == 0 else html(item.get("score", "—"))}</td>'
        f'<td>{html(item.get("evidence", "—"))}</td></tr>' for item in run.details)
    events = ''.join(f'<tr id="run-{index}-event-{event.sequence}"><th scope="row">#{event.sequence}</th>'
        f'<td><time>{clock(event.seconds)}</time></td><td>{html(event.actor)}</td><td>{html(event.message)}</td></tr>'
        for event in run.events)
    return f'''<section id="run-{index}"><h2>{html(run.name)}</h2><p>{html(run.scene)}</p>
    <p>场次编号 {html(run.drill_id or '—')} · 证据截至 #{run.event_sequence}</p>
    <dl class="metrics"><div><dt>演练时长</dt><dd>{clock(run.elapsed)}</dd></div>
    <div><dt>时钟倍率</dt><dd>{run.time_scale:g}×</dd></div><div><dt>人口</dt><dd>{html(run.population if run.population is not None else '—')}</dd></div>
    <div><dt>最终评分</dt><dd>{html(run.score if run.score is not None else '—')}</dd></div></dl>
    <h3>指挥摘要</h3>{stages or '<p>本场暂无过程证据。</p>'}
    {patrol_section(run.patrol) if run.patrol else ''}
    {evacuation}
    <h3>评分与证据</h3><div class="table"><table><thead><tr><th>项目</th><th>得分</th><th>依据</th></tr></thead><tbody>{scores or '<tr><td colspan="3">暂无最终评分依据。</td></tr>'}</tbody></table></div>
    <h3>整改与复训</h3><ol>{items}</ol>
    <h3>事件时间线</h3><div class="table"><table><thead><tr><th>序号</th><th>演练时钟</th><th>岗位</th><th>事件</th></tr></thead>
    <tbody>{events or '<tr><td colspan="4">暂无事件记录。</td></tr>'}</tbody></table></div></section>'''


def render_html(report):
    title = f'{report.community} · 演练复盘'
    index = ''.join(f'<li><a href="#run-{i}">{html(run.name)}</a></li>' for i, run in enumerate(report.runs, start=1))
    sections = ''.join(run_section(run, i) for i, run in enumerate(report.runs, start=1))
    script_policy, script = chart_script() if 'data-patrol-chart=' in sections else ('', '')
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'{script_policy}">
    <title>{html(title)}</title><style>{STYLE}</style></head><body><main>
    <header><h1>{html(title)}</h1><p>报告编号 {report.reference}</p><small>证据摘要 SHA-256 {report.fingerprint()}</small>
    <nav aria-label="场次目录"><ol>{index}</ol></nav></header>{sections}</main>{script}</body></html>'''
