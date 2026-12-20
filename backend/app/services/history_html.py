"""Self-contained HTML derived from the same evidence as the A4 report."""

from base64 import b64encode
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from app.services.history_report import clock
from app.services.review_layout import blocks
from app.services.debrief_patrol import SAMPLE_HEADERS, samples_for_table
from app.services.history_graphics import as_svg
from app.services.report_columns import numeric_column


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


JOURNAL = """
:root{--ink:#172f32;--teal:#115c55;--mute:#526967}
body{color:var(--ink);line-height:1.8;background:#eff3f2;font-family:"Microsoft YaHei",system-ui,sans-serif}
main{max-width:1020px;padding:32px 24px}
header,main section{padding:30px clamp(18px,5vw,60px);border-radius:0;margin:0;border:0}
header{border-top:6px solid var(--teal);background:#133d3b;color:white}
header h1{font-size:24px;margin:0 0 .8em;color:inherit}header p{margin:0}header small,header a{color:#d6e7df;overflow-wrap:anywhere}
h2{font-size:22px;color:var(--ink);margin:.35em 0}h2+p{font-size:13px;color:var(--mute);overflow-wrap:anywhere}
.metrics{border-block:1px solid #bed1cb;padding:14px 0 16px;color:var(--teal)}dt{color:var(--mute);font-size:13px}dd{line-height:1.5}
.toc{display:flex;gap:4px 16px;flex-wrap:wrap;font-size:14px;margin-bottom:24px}
article{padding:8px 0 20px;scroll-margin-top:16px;border-top:2px solid var(--teal)}
article h3{margin:12px 0 14px;font-size:21px}article h4{font-size:17px;margin:1.35em 0 .45em;line-height:1.5}
article p{margin:.5em 0 .8em;overflow-wrap:anywhere}
article .headline{font-size:clamp(22px,3vw,30px);margin:.35em 0;color:#153a37;font-family:"Songti SC",SimSun,serif}
.lead{font-size:17px;color:#133e39;line-height:1.95;border-left:3px solid #438679;padding:2px 0 2px 18px}
.eyebrow,.note,.meta,.refs,.limits,figcaption small{color:var(--mute);font-size:14px;line-height:1.7}
.refs a{margin-right:.5em}.eyebrow{margin-top:24px;color:#13695c}.eyebrow+h4{margin-top:6px}
p.limits{margin-top:1.25em;border-top:1px solid #dce5df;padding-top:12px}
p.check strong{font-weight:600;color:var(--teal);margin-right:12px}
.figure{margin:18px auto 24px;break-inside:avoid}.figure>figcaption,.figcaption,table.three-line caption{text-align:center;font-size:15px;font-weight:600;color:#14594f;margin:8px 0}
.figure>figcaption small{display:block;font-weight:400;margin-top:4px}.charts-wrap{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));gap:12px}
.charts-wrap .charts{display:block;margin:12px 0 4px}.charts-wrap .charts figure{border:0;border-radius:0}
.table{margin:10px 0 22px}
table.three-line{border-block:2px solid var(--ink);font-size:14px;line-height:1.65;font-variant-numeric:tabular-nums}
.three-line thead{border-bottom:1px solid var(--ink)}
.three-line th,.three-line td,.three-line tbody tr:nth-child(even){border:0;background:transparent;padding:8px 10px}
.three-line .numeric{text-align:right}.three-line tr:target{background:#e3f1eb!important}
.three-line thead th{color:var(--ink);font-weight:600;white-space:nowrap}
.three-line td:first-child{min-width:64px}.three-line th:first-child{min-width:78px}
@media(max-width:640px){main{padding:0}main header,main section{padding:18px 16px}header h1{font-size:21px}h2{font-size:18px}.metrics{grid-template-columns:1fr 1fr}
.three-line th,.three-line td{font-size:13px;min-width:86px;padding:6px 7px}.three-line td:last-child{min-width:135px}.figure{margin:12px 0}dd{font-size:20px}}
@media print{body,main{background:white;font-size:10pt}main,header,main section{padding:0}header{background:white;color:var(--ink);padding-top:14px}
header small{color:var(--mute)}article h3,article h4,caption{break-after:avoid}p{orphans:3;widows:3}.three-line td,.three-line th{font-size:9pt;padding:4px}
.lead{font-size:11pt}.toc{display:none}details>summary{display:block}.note,.meta,.refs,.limits,figcaption small{font-size:9pt}.charts-wrap{display:block}}
"""


def evidence_table(headings, rows, caption='', index=0):
    def align(name):
        return ' class="numeric"' if numeric_column(name) else ''
    headers = ''.join(f'<th scope="col"{align(value)}>{html(value)}</th>' for value in headings)
    body = []
    for row in rows:
        anchor = f' id="run-{index}-{html(row[0])}"' if headings[0] == '索引' else ''
        cells = ''.join(f'<td{align(name)}>{html(cell)}</td>' for name, cell in zip(headings, row))
        body.append(f'<tr{anchor}>{cells}</tr>')
    title = f'<caption>{html(caption)}</caption>' if caption else ''
    return (f'<div class="table"><table class="three-line">{title}<thead><tr>{headers}</tr></thead>'
            + '<tbody>' + ''.join(body) + '</tbody></table></div>')


def render_block(item, index):
    kind, text = item.kind, html(item.text)
    if kind == 'table':
        return evidence_table(*item.data, caption=item.text, index=index)
    if kind in ('figure', 'flow'):
        shapes, note = item.data
        return (f'<figure class="figure"><div class="table">{as_svg(shapes)}</div>'
                f'<figcaption>{text}<small>{html(note)}</small></figcaption></figure>')
    if kind == 'plots':
        figures = ''.join(chart_figures(chart) for _, chart in item.data)
        return f'<div class="charts-wrap">{figures}</div><p class="figcaption">{text}</p>'
    if kind == 'refs':
        links = ''.join(f'<a href="#run-{index}-{html(key)}">{html(key)}</a>' for key in item.data)
        return f'<p class="refs">依据　{links}</p>'
    if kind in ('headline', 'subhead', 'decision', 'finding'):
        return f'<h4 class="{kind}">{text}</h4>'
    prefix = {'check': '<strong>复验</strong>', 'limits': '适用边界　'}.get(kind, '')
    return f'<p class="{kind}">{prefix}{text}</p>'


def run_section(run, index):
    title = f"场次 {index:02}    {html(run.name)}"
    scope = '已结束' if run.status == 'ended' else '过程截面'
    population = run.summary.get('total', run.population)
    sections, toc = [], []
    for item in blocks(run):
        if item.kind != 'chapter':
            sections.append(render_block(item, index))
            continue
        if toc:
            sections.append('</article>')
        anchor = f'run-{index}-chapter-{len(toc)+1}'
        toc.append(f'<a href="#{anchor}">{html(item.text)}</a>')
        sections.append(f'<article id="{anchor}"><h3>{html(item.text)}</h3>')
    sections.append('</article>')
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
    <details open><summary>附录　完整事件时间线</summary><div class="table"><table class="three-line"><thead><tr><th>序号</th><th>演练时钟</th><th>岗位</th><th>事件</th></tr></thead>
    <tbody>{events or '<tr><td colspan="4">暂无事件记录。</td></tr>'}</tbody></table></div></details></section>'''


def render_html(report):
    title = f'{report.community} · 演练复盘'
    index = ''.join(f'<li><a href="#run-{i}">{html(run.name)}</a></li>' for i, run in enumerate(report.runs, start=1))
    sections = ''.join(run_section(run, i) for i, run in enumerate(report.runs, start=1))
    script_policy, script = chart_script() if 'data-patrol-chart=' in sections else ('', '')
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'{script_policy}">
    <title>{html(title)}</title><style>{STYLE}{JOURNAL}</style></head><body><main>
    <header><h1>{html(title)}</h1><p>报告编号 {report.reference}</p><small>证据摘要 SHA-256 {report.fingerprint()}</small>
    {f'<nav aria-label="场次目录"><ol>{index}</ol></nav>' if len(report.runs) > 1 else ""}</header>{sections}</main>{script}</body></html>'''
