"""A single narrative and figure order for Word, PDF, HTML and Markdown."""
from dataclasses import dataclass

from app.services.debrief import review_sections
from app.services.history_charts import plot_groups
from app.services.history_graphics import map_graphic, risk_graphic
from app.services.review_facts import detection_windows, forecast_rows, patrol_only, rollcall_intervals, study_values
from app.services.review_graphics import (accumulation_graphic, flow_graphic, fmt, movement_graphic, paired_graphic,
                                          reason_graphic, score_graphic)


@dataclass
class Block:
    kind: str
    text: str
    data: object = None
    series: str = ''


NOTICES = {
    'running': '模型正在分析本场证据。完成后重新下载，即可取得完整报告。',
    'pending': '复盘已排队。完成后重新下载，即可取得完整报告。',
    'unconfigured': '未配置深度模型。本版仅收录演练数据与图表。',
    'idle': '此场次尚未进行模型分析，可在复盘页发起。',
    'failed': '深度模型未返回可用的完整结论，可在复盘页重试。',
}


def review_opening(run, sections):
    analysis = run.analysis or {}
    yield Block('chapter', 'AI 专业结论')
    if analysis.get('status') != 'ready':
        yield Block('meta', ' · '.join(x['title'] for x in sections[16:19]))
    if run.status != 'ended':
        yield Block('note', '过程截面仅列已公开的记录，结束后方可分析。')
        return
    if analysis.get('status') != 'ready':
        if analysis.get('failure') == 'verification':
            yield Block('note', '本次回答未通过证据或格式核验，已停止发布。可在复盘页重新分析。')
        else:
            yield Block('note', NOTICES.get(analysis.get('status'), NOTICES['idle']))
        return
    review = analysis['review']
    meta = f"第 {analysis['revision']} 版    /    {analysis.get('model') or '深度模型'}    /    截至事件 #{run.event_sequence}"
    yield Block('meta', meta)
    yield Block('headline', review['title'])
    yield Block('lead', review['lead'])
    yield Block('eyebrow', sections[16]['title'])
    for item in review['findings']:
        yield Block('finding', item['title'])
        yield Block('body', item['analysis'])
        yield Block('refs', '依据　' + '   '.join(item['evidence']), item['evidence'])
    yield Block('decision', sections[17]['title'] + '与' + sections[18]['title'])
    yield Block('lead', review['decision'])
    for item in review['findings']:
        yield Block('check', item['check'], item['title'])
    yield Block('limits', review['limits'])


def evidence_rows(analysis):
    if analysis.get('status') != 'ready':
        return
    cited = {key for item in analysis['review']['findings'] for key in item['evidence']}
    for key, item in sorted(analysis['facts'].items()):
        if key in cited:
            label = item['label'].split('。')[0]
            if name := analysis.get('trace', {}).get(key):
                label += ' · ' + name
            values = '，'.join(f'{name} {fmt(n)}' for name, n in item['values'].items())
            yield key, label, values


def blocks(run):
    sections = review_sections(run)
    analysis = run.analysis or {}
    evac = run.evacuation or {}
    table_no = figure_no = 0

    def table(title, columns, rows):
        nonlocal table_no
        if rows:
            table_no += 1
            yield Block('table', f'表 {table_no}　{title}', (columns, rows))

    def part(i, *, hide_heading=False):
        p = sections[i-1]
        if not hide_heading and (p['paragraphs'] or not p['rows']):
            yield Block('subhead', p['title'])
        if p['paragraphs']:
            for line in p['paragraphs']:
                yield Block('body', line)
        yield from table(p['title'], p['columns'], p['rows'])

    def figure(title, generator, note, *, kind='figure', series=''):
        nonlocal figure_no
        shapes = list(generator)
        if shapes:
            figure_no += 1
            yield Block(kind, f'图 {figure_no}　{title}', (shapes, note), series)

    yield from review_opening(run, sections)
    yield Block('chapter', '演练进程与现场条件')
    yield from part(2)
    yield from figure('演练流程', flow_graphic(run),
                      '按模拟时间排列，重复事件取首次。箭头表示阅读顺序，同秒事件不推断因果，间距不代表时长。', kind='flow')
    yield from part(1)
    yield from part(3)
    yield from part(4)
    yield Block('chapter', '巡检范围与发现条件')
    yield from part(5)
    yield from figure('巡检轨迹、累计覆盖与空间障碍', map_graphic(run),
                      '路线连接离散观测点。阴影仅表示采样时可见的地面区域。', series='route')
    yield from part(6)
    if run.patrol:
        plots = list(plot_groups(run.patrol))
        if plots:
            figure_no += 1
            yield Block('plots', f'图 {figure_no}　累计覆盖与逐车观测', plots)
    yield from part(7)
    yield from figure('有效观测的判定分布', reason_graphic(run),
                      '每车、每目标、每采样时刻分别计次，停计后的记录不参与分母。', series='reasons')
    windows = list(detection_windows(run))
    if windows:
        values = [[f"隐患 {row['目标序号']}", *[fmt(row[k]) for k in (
                  '起点最近距离米', '最早首帧秒', '最晚首帧秒', '最早确认秒', '设定截止秒', '时限余量秒')]] for row in windows]
        yield from table('按巡检设定速度估算的连续识别窗口',
                         ('目标序号', '初距（米）', '首帧最早', '首帧最迟', '最早确认', '时限', '余量'), values)
        speed = fmt(windows[0]['设定车速米每秒'])
        yield Block('note', f'时间列单位为秒。按 {speed} 米/秒从最近起点直线接近，将进入量程且信号激活的时刻向上对齐到采样帧，'
                    '再加连续命中所需跨度。余量为时限减最早确认时刻。计算忽略道路、遮挡、朝向和信号中断，'
                    '未代入人工改派的速度。横线表示时限内容不下完整的采样序列。')
    yield from part(8)
    yield from figure('模拟火势及烟气范围的变化', risk_graphic(run), '横轴为模拟秒。折线连接相邻样本，左、右图纵轴单位不同。', series='risk')

    yield Block('chapter', '方案预测与联合处置')
    if evac.get('plans'):
        yield from part(9)
        yield from part(10)
        data = [[f"V{row['版本']}", *[fmt(row[key]) for key in
                 ('比较起点秒', '覆盖人数', '预计历时秒', '实际历时秒', '实减预估秒')]] for row in forecast_rows(evac)]
        if data:
            yield from table('获批方案与回放的历时偏差', ('决策版本', '起点（秒）', '人数', '预计（秒）', '实际（秒）', '偏差（秒）'), data)
            yield Block('note', '从各版比较时刻起，统计该版分配对象中末人抵达所需时间。偏差为实际减预计，缺少抵达记录时不计算。')
    else:
        yield Block('subhead', 'AI 决策与方案修订 · 多方案量化比较')
        yield Block('note', '本场未保存获批前的方案预演数据。')
    yield from part(13)
    if patrol_only(run):
        yield Block('subhead', '居民疏散路径 · 高层与特殊人员接应 · 拥堵与资源瓶颈')
        yield Block('note', '本场未进入疏散阶段，以上项目不适用。')
    else:
        yield from part(11)
        yield from figure('抵达前的阶段与到场后等待', movement_graphic(run),
                          '深色竖线标记抵达。绿色段从接上时刻起计，无接应分段时从通知确认起计，两者均缺则从开场计。包含等待，最多展示最后抵达的八人。', series='arrival')
        yield from part(12)
        yield from part(15)
        yield from figure('集合点抵达与清点进度', accumulation_graphic(run),
                          '阶梯上升表示新增记录。两条曲线间的面积为已抵达尚未清点的累计等待人秒。', series='counts')
        if times := rollcall_intervals(evac.get('residents', [])):
            yield from table('等待与清点的时间分解', ('统计阶段', '起点（秒）', '终点（秒）', '历时（秒）', '等待（人秒）'), [
                ['首人至末人抵达', *[fmt(times[k]) for k in
                               ('first_arrival_s', 'last_arrival_s', 'arrival_spread_s', 'before_all_person_s')]],
                ['到齐至清点完成', *[fmt(times[k]) for k in
                               ('last_arrival_s', 'last_count_s', 'tail_s', 'after_all_person_s')]]])
            yield Block('note', '逐人从到场计至本人清点，以末人到场时刻为界。已提前清点者不再累积等待。')

    studies = analysis.get('study', [])
    if studies:
        yield Block('chapter', '对照推演')
    for study in studies:
        if path := study.get('path_check'):
            yield from table('原场行驶里程与对目标的净接近',
                             ('截至（秒）', '里程（米）', '净接近（米）', '量程缺口（米）', '峰速（米/秒）'),
                             [[fmt(path[k]) for k in ('核算时刻秒', '累计行驶米', '直线净接近米',
                                                      '距量程还差米', '行驶峰值米每秒')]])
            yield Block('note', f"从起点计至最晚首帧（第 {fmt(path['最晚首帧秒'])} 秒）或此前的末次采样。"
                        f"初始距离至少需缩短 {fmt(path['起点至少需接近米'])} 米才能进入量程。"
                        "净接近为初距减核算时刻距离，负数表示远离。峰速取行驶路段最高均速。")
        yield Block('subhead', study['label'])
        yield Block('body', study['method'])
        rows = list(study_values(study))
        yield from figure(study['label'] + '的指标对照', paired_graphic(rows),
                          '每行按该项较大值定标，长度仅供同一行比较。条件对照不写回原场。')
        values = [[label, fmt(a), fmt(b), fmt(diff)] for label, a, b, diff in rows]
        yield from table('同一截止时刻下的两组结果', ('观测指标', '原场回放', '条件对照', '对照减原场'), values)
        source = '、'.join(f'#{i}' for i in sorted(study['source']))
        yield Block('note', f"截至第 {fmt(study['cutoff_s'])} 秒，所涉事件 {source}。{study['limit']}")
    yield Block('chapter', '评分与证据追溯')
    yield from figure('各评分项的达成程度', score_graphic(run), '各行以本项满分为分母，不适用项不作图。以冻结总分为准。', series='scores')
    yield from part(16)
    yield from part(14)
    refs = list(evidence_rows(analysis))
    if refs:
        yield from table('模型引用的事实与统计口径', ('索引', '统计对象', '原始值与派生量'), refs)
    yield from part(20)
