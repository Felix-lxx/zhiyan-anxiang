"""Self-contained HTML derived from the same evidence as the A4 report."""

from base64 import b64encode
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from app.services.history_charts import plot_groups
from app.services.history_report import clock
from app.services.debrief import review_sections
from app.services.debrief_patrol import SAMPLE_HEADERS, samples_for_table
from app.services.history_graphics import as_svg, diagrams


STYLE = '''
@page{size:A4;margin:16mm}
*{box-sizing:border-box}body{margin:0;background:#f1f5f2;color:#172c2a;font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif}
.evidence-chart{width:100%;display:block;margin:12px 0;break-inside:avoid}.analysis{padding:6px 0 13px;border-top:1px solid #dfe9e5}.analysis p{margin:0 0 .7em}
h3 span{font-size:.82em;margin-right:12px;color:#40736d}.toc{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:5px 20px}.toc a{text-decoration:none}.toc a:hover{text-decoration:underline}
details{margin:16px 0}summary{cursor:pointer;font-weight:650;color:#115c55}tbody tr:nth-child(even){background:#f7faf9}
@media(max-width:600px){main section,main header{padding:14px 12px}td,th{padding:5px;font-size:14px;min-width:70px}.evidence-chart{min-width:490px}}
@media print{.toc,details>summary{display:none}details>div{display:block!important}}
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
        figures.append(('distance', (charts.get('sensor','') + ' 探测距离（米）').strip(), ' · '.join(note)))
    if charts['coverageLimit'] is not None:
        figures.append(('coverage', '累计覆盖率（%）', '覆盖率按当前已覆盖面积占可巡检面积计算'))
    return '<div class="charts">' + ''.join(
        f'<figure class="{key}-chart" data-patrol-chart="{data}"><figcaption><strong>{html(title)}</strong>'
        f'<small>{note}</small></figcaption><div class="chart" role="img" aria-label="{html(title)}"></div></figure>'
        for key, title, note in figures
    ) + '</div>'


def evidence_table(headings, rows):
    headers = ''.join(f'<th scope="col">{html(value)}</th>' for value in headings)
    body = ''.join('<tr>' + ''.join(f'<td>{html(cell)}</td>' for cell in row) + '</tr>' for row in rows)
    return f'<div class="table"><table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div>'


def run_section(run, index):
    parts = review_sections(run)
    title = f"场次 {index:02}    {html(run.name)}"
    scope = '已结束' if run.status == 'ended' else '过程截面'
    population = run.summary.get('total', run.population)
    sections, toc = [], []
    for i, part in enumerate(parts, 1):
        anchor = f'run-{index}-section-{i}'
        toc.append(f'<a href="#{anchor}">{i:02}　{html(part["title"])}</a>')
        paragraphs = ''.join(f'<p>{html(p)}</p>' for p in part['paragraphs'])
        table = evidence_table(part['columns'], part['rows']) if part['rows'] else ''
        graphic = as_svg(diagrams(run, i))
        figures = f'<div class="table">{graphic}</div>' if graphic else ''
        if i == 6 and run.patrol:
            figures += ''.join(chart_figures(chart) for _, chart in plot_groups(run.patrol))
        sections.append(f'<div class="analysis" id="{anchor}"><h3><span>{i:02}</span>{html(part["title"])}</h3>'
                        f'{paragraphs}{figures}{table}</div>')
    samples = ''
    if run.patrol and run.patrol['samples']:
        samples = ('<details open><summary>附录　逐车采样明细</summary>' +
                   evidence_table(SAMPLE_HEADERS, samples_for_table(run.patrol)) + '</details>')
    events = ''.join(f'<tr id="run-{index}-event-{event.sequence}"><th scope="row">#{event.sequence}</th>'
        f'<td><time>{clock(event.seconds)}</time></td><td>{html(event.actor)}</td><td>{html(event.message)}</td></tr>'
        for event in run.events)
    return f'''<section id="run-{index}"><h2>{title}</h2>
    <p>{html(run.scene)}　{scope}　场次编号 {html(run.drill_id or '—')}　证据截至 #{run.event_sequence}</p>
    <dl class="metrics"><div><dt>演练时长</dt><dd>{clock(run.elapsed)}</dd></div>
    <div><dt>事件数量</dt><dd>{len(run.events)}</dd></div>
    <div><dt>居民人数</dt><dd>{html(population if population is not None else '—')}</dd></div>
    <div><dt>最终评分</dt><dd>{html(run.score if run.score is not None else '未评分')}</dd></div></dl>
    <nav aria-label="复盘目录" class="toc">{''.join(toc)}</nav>
    {''.join(sections)}{samples}
    <details open><summary>附录　完整事件时间线</summary><div class="table"><table><thead><tr><th>序号</th><th>演练时钟</th><th>岗位</th><th>事件</th></tr></thead>
    <tbody>{events or '<tr><td colspan="4">暂无事件记录。</td></tr>'}</tbody></table></div></details></section>'''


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
