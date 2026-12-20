"""Searchable A4 drill reports with an interactive index and paginated evidence."""
from datetime import UTC, timedelta, timezone
from io import BytesIO
from pathlib import Path
from threading import Lock

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.textsplit import wordSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from app.core.config import get_settings
from app.services.review_layout import blocks
from app.services.history_report import Report, Run, clock
from app.services.debrief_patrol import SAMPLE_HEADERS, samples_for_table
from app.services.history_graphics import draw_diagram
from app.services.report_columns import numeric_column, widths


W, H = A4
LEFT, RIGHT, BOTTOM = 38, W - 38, H - 55
WIDTH = RIGHT - LEFT
INK, TEAL, GREEN = '#132f31', '#115c55', '#268579'
MUTED, LINE, PALE, AMBER = '#506b6b', '#d5e3df', '#edf5f1', '#a64e22'
STATUS = {'ready': '待开始', 'running': '进行中', 'paused': '已暂停', 'ended': '已结束'}
KINDS = {'drill': '场次', 'robot': '机器人', 'participant': '参演反馈', 'task': '任务',
         'inject': '突发事件', 'resident': '居民', 'agent': '助手', 'vehicle': '车辆'}
FONT = 'DrillChinese'
_font_lock = Lock()


def font_path():
    paths = [get_settings().report_font_path, 'C:/Windows/Fonts/msyh.ttc',
             '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
             '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
             '/System/Library/Fonts/STHeiti Light.ttc']
    path = next((p for p in paths if p and Path(p).is_file()), None)
    if not path:
        raise FileNotFoundError('Set REPORT_FONT_PATH to a Chinese TrueType font')
    return path


def _register_font():
    with _font_lock:
        if FONT in pdfmetrics.getRegisteredFontNames():
            return
        pdfmetrics.registerFont(TTFont(FONT, font_path()))


def stamp(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')


def wrap(text, width, size):
    clean = ' '.join(str(text).split())
    return [s for _, s in wordSplit(clean, width, FONT, size)] or ['']


def short(text, width, size):
    rows = wrap(text, width, size)
    return rows[0] if len(rows) == 1 else rows[0][:-1] + '…'


class HistoryPDF:
    def __init__(self, canvas: Canvas, report: Report):
        self.c = canvas
        self.report = report
        self.reference = report.reference
        self.section = ''
        self.y = 0

    def text(self, x, top, value, size=10, color=INK, right=False):
        self.c.setFillColor(HexColor(color))
        self.c.setFont(FONT, size)
        draw = self.c.drawRightString if right else self.c.drawString
        draw(x, H - top - size, str(value))

    def rect(self, x, top, w, h, color, radius=0):
        self.c.setFillColor(HexColor(color))
        self.c.roundRect(x, H - top - h, w, h, radius, stroke=0, fill=1)

    def page(self, continued=False):
        if self.y:
            self.c.showPage()
        self.rect(LEFT, 28, 4, 14, GREEN)
        self.text(LEFT + 11, 27, '智演安巷    /    演练复盘报告', 11, TEAL)
        self.text(RIGHT, 29, short('项目    ' + self.report.community, 330, 9), 9, MUTED, True)
        self.rect(LEFT, 53, WIDTH, .7, LINE)
        self.rect(LEFT, H - 43, WIDTH, .7, LINE)
        self.text(LEFT, H - 34, f'{self.reference}   /   {stamp(self.report.generated)}  北京时间', 8.5, MUTED)
        self.text(RIGHT, H - 35, f'第 {self.c.getPageNumber():02} 页', 9, TEAL, True)
        self.y = 68
        if continued:
            self.text(LEFT, self.y, short(self.section, WIDTH - 50, 13), 13, TEAL)
            self.text(RIGHT, self.y, '续页', 10, MUTED, True)
            self.y += 30

    def space(self, height):
        if self.y + height > BOTTOM:
            self.page(continued=True)

    def paragraph(self, value, size=10, color=INK):
        lines = wrap(value, WIDTH - 4, size)
        self.space(min(2, len(lines)) * (size+6))
        for line in lines:
            self.space(size + 6)
            self.text(LEFT, self.y, line, size, color)
            self.y += size + 6
        self.y += 4

    def heading(self, title):
        self.space(70)
        self.rect(LEFT, self.y + 5, 3, 14, GREEN)
        self.text(LEFT + 10, self.y + 2, title, 13, TEAL)
        self.y += 29

    def metrics(self, items):
        cell = WIDTH / len(items)
        self.rect(LEFT, self.y, WIDTH, 55, TEAL, 6)
        for i, (label, value) in enumerate(items):
            x = LEFT + i * cell
            if i:
                self.rect(x, self.y + 10, .6, 35, '#679b90')
            self.text(x + 14, self.y + 9, label, 9, '#c4e6dc')
            self.text(x + 14, self.y + 25, value, 16, '#ffffff')
        self.y += 65

    def bar(self, x, y, width, value, maximum):
        self.rect(x, y, width, 6, LINE, 3)
        if value and maximum:
            fraction = min(1, max(0, value / maximum))
            self.rect(x, y, width * fraction, 6, GREEN if fraction >= .6 else AMBER, min(3, width * fraction / 2))

    def index(self):
        self.page()
        runs = self.report.runs
        scores = [r.score for r in runs if r.score is not None]
        self.c.bookmarkPage('overview')
        self.c.addOutlineEntry('本页概览', 'overview')
        self.text(LEFT, self.y, '演练复盘总览', 24)
        self.y += 39
        self.paragraph('按导出时的列表顺序排列。点击场次查看完整时间轴，平均分仅统计已有最终评分的演练。', color=MUTED)
        self.y += 6
        self.metrics([('本页场次', len(runs)), ('已结束', sum(r.status == 'ended' for r in runs)),
                      ('记录事件', sum(len(r.events) for r in runs)),
                      ('平均得分', f'{sum(scores)/len(scores):.1f}' if scores else '暂无')])
        for offset, label in [(0, '序号'), (33, '演练名称'), (187, '创建时间'), (265, '状态'), (311, '演练时长'), (371, '事件'), (414, '最终得分')]:
            self.text(LEFT + offset, self.y, label, 9, MUTED)
        self.y += 18
        for i, run in enumerate(runs, 1):
            y = self.y
            self.rect(LEFT, y, WIDTH, .6, LINE)
            self.text(LEFT, y + 7, f'{i:02}', 10, GREEN)
            self.text(LEFT + 33, y + 7, short(run.name, 144, 10))
            self.text(LEFT + 187, y + 7, stamp(run.created)[5:16], 9, MUTED)
            self.text(LEFT + 265, y + 7, STATUS.get(run.status, '未知'), 9, MUTED)
            self.text(LEFT + 311, y + 7, clock(run.elapsed), 9)
            self.text(LEFT + 371, y + 7, len(run.events), 9)
            if run.score is not None:
                self.bar(LEFT + 414, y + 11, 72, run.score, 100)
                self.text(RIGHT, y + 7, run.score, 10, TEAL, True)
            else:
                self.text(LEFT + 414, y + 7, '未评分', 9, MUTED)
            self.c.linkRect('', f'run{i}', (LEFT, H - y - 26, RIGHT, H - y), relative=0, thickness=0)
            self.y += 26

    def timeline(self, run):
        label = '附录    完整事件时间轴'
        entries = [wrap(f'{event.actor}  ·  {event.message}', WIDTH - 155, 10) for event in run.events]
        heights = [max(34, 14 + 15 * len(lines)) for lines in entries]
        # Start with room for at least three ordinary records. Keep the last two
        # pages balanced when only a few entries would spill onto the final page.
        self.space(29 + min(160, sum(heights[:3])))
        self.heading(label)
        capacity = BOTTOM - 98 - 29
        remaining = sum(heights)
        if not run.events:
            self.paragraph('本场暂无已记录的事件。', color=MUTED)
        for index, event in enumerate(run.events):
            family = event.kind.partition('.')[0]
            kind = KINDS.get(family, '现场')
            if event.kind in ('indoor.detector_alarm', 'robot.alarm_confirmed'):
                kind = '火情告警'
            accent = AMBER if family == 'inject' or event.kind == 'task.overdue' else TEAL
            rows = entries[index]
            # Keep ordinary entries together and repeat time and sequence
            # when unusually long user evidence spans more than one page.
            need = heights[index]
            room = BOTTOM - self.y
            if index and (need > room or room < remaining <= capacity / 2):
                self.page(continued=True)
                self.heading(label)
            remaining -= need
            while rows:
                count = int((BOTTOM - self.y - 14) // 15)
                batch, rows = rows[:count], rows[count:]
                height = max(34, 14 + 15 * len(batch))
                y = self.y
                self.rect(LEFT + 64, y, 1, height, LINE)
                self.rect(LEFT + 61, y + 12, 7, 7, accent, 3.5)
                self.text(LEFT, y + 6, clock(event.seconds), 10, TEAL)
                self.text(LEFT, y + 19, f'#{event.sequence:03}', 8, MUTED)
                self.rect(LEFT + 78, y + 6, 56, 19, PALE if accent == TEAL else '#faede5', 4)
                self.text(LEFT + 84, y + 9, kind, 9, accent)
                for j, line in enumerate(batch):
                    self.text(LEFT + 148, y + 7 + j * 15, line)
                self.y += height
                self.rect(LEFT + 78, self.y, WIDTH - 78, .5, LINE)
                if rows:
                    self.page(continued=True)
                    self.heading('事件时间轴（接上页）')
        self.y += 14

    def table(self, columns, rows, label):
        widths_pt = [WIDTH * n / 100 for n in widths(columns)]
        size, line = 9, 13.5
        numeric = [numeric_column(name) for name in columns]

        def lines(row):
            return [wrap(str(item), width-12, size) or [''] for item, width in zip(row, widths_pt)]

        def band(values, color):
            start = LEFT
            for i, cell in enumerate(values):
                x = start + (widths_pt[i]-6 if numeric[i] else 6)
                for n, value in enumerate(cell):
                    self.text(x, self.y+3+line*n, value, size, color, numeric[i])
                start += widths_pt[i]
            self.y += max(map(len, values))*line + 8

        head = lines(columns)
        header_height = max(map(len, head))*line + 8
        started = False

        def top(continued):
            if continued:
                self.rect(LEFT, self.y, WIDTH, 1.1, INK)
                self.page(continued=True)
            caption = label + ('（续）' if continued else '')
            self.text(LEFT, self.y, caption, 10, TEAL)
            self.y += 19
            self.rect(LEFT, self.y, WIDTH, 1.1, INK)
            band(head, INK)
            self.rect(LEFT, self.y, WIDTH, .5, INK)

        for row in rows:
            cells = lines(row)
            height = max(map(len, cells))*line + 8
            if not started:
                self.space(21+header_height+min(360, height))
                top(False)
                started = True
            elif self.y + min(height, 360) + 2 > BOTTOM:
                top(True)
            while any(cells):
                capacity = int((BOTTOM-self.y-10)//line)
                if capacity <= 0:
                    top(True)
                    continue
                band([cell[:capacity] for cell in cells], INK)
                cells = [cell[capacity:] for cell in cells]
        if started:
            self.rect(LEFT, self.y, WIDTH, 1.1, INK)
            self.y += 16

    def review(self, run):
        for item in blocks(run):
            kind, title = item.kind, item.text
            if kind == 'table':
                self.table(*item.data, title)
            elif kind in ('flow', 'figure'):
                graphic, caption = item.data
                self.space(graphic[0][-1]+60)
                draw_diagram(self, graphic, LEFT, H)
                self.paragraph(title, 10, TEAL)
                self.paragraph(caption, 8.5, MUTED)
                self.y += 6
            elif kind == 'plots':
                for start in range(0, len(item.data), 2):
                    self.space(187)
                    pair = item.data[start:start+2]
                    width = (WIDTH - 10) / 2 if len(pair) == 2 else WIDTH
                    for offset, (key, chart) in enumerate(pair):
                        self.patrol_plot(chart, key, LEFT + (width+10)*offset, width)
                    self.y += 158
                    self.paragraph(title + ('（续）' if start else ''), 10, TEAL)
            elif kind == 'chapter':
                self.space(151)
                self.y += 8
                self.rect(LEFT, self.y, WIDTH, 1, TEAL)
                self.y += 9
                self.paragraph(title, 15, TEAL)
            elif kind in ('finding', 'decision', 'subhead', 'headline'):
                self.space(80)
                self.y += 5
                self.paragraph(title, 16 if kind == 'headline' else 11.5, TEAL if kind != 'headline' else INK)
            elif kind == 'meta' and len(wrap(title, WIDTH - 120, 9)) == 1:
                self.text(RIGHT, self.y - 21, title, 9, MUTED, True)
            elif kind in ('meta', 'refs', 'note', 'eyebrow', 'limits'):
                if kind == 'eyebrow':
                    self.space(105)
                self.paragraph(('适用边界　' if kind == 'limits' else '') + title, 9, MUTED)
            elif kind == 'check':
                self.paragraph('复验　' + title, 10, INK)
            else:
                self.paragraph(title, 11 if kind == 'lead' else 10)
        if run.patrol and run.patrol['samples']:
            self.table(SAMPLE_HEADERS, samples_for_table(run.patrol), '附录    逐车采样明细')

    def patrol_plot(self, data, key, panel_x, panel_width):
        distance = key == 'distance'
        maximum = data['distanceLimit' if distance else 'coverageLimit']
        top = self.y
        self.rect(panel_x, top, panel_width, 148, '#f5faf7', 5)
        self.text(panel_x + 11, top + 7, (data.get('sensor', '') + '  探测距离（米）') if distance else '累计覆盖率（%）', 10, TEAL)
        if distance:
            note = '绿点命中 · 橙点未命中'
            if data['radius'] is not None:
                note += f" · 横虚线量程 {data['radius']:g} 米"
        else:
            last = next(point for point in reversed(data['points']) if point['coverage'] is not None)
            note = f"末次有效覆盖 {last['covered']} / {last['eligible']} 平方米"
        self.text(panel_x + 11, top + 22, note, 8, MUTED)
        x0, x1 = panel_x + 35, panel_x + panel_width - 18
        y0, y1 = H - top - 111, H - top - 45
        seconds_limit = data['timeLimit']
        c = self.c
        c.saveState()
        c.setLineWidth(.55)
        c.setStrokeColor(HexColor(LINE))
        for step in range(5):
            ratio = step / 4
            y = y0 + ratio * (y1 - y0)
            c.line(x0, y, x1, y)
            self.text(x0 - 5, H - y - 4, f'{maximum * ratio:g}', 7, MUTED, True)
        for step in range(5):
            seconds = round(seconds_limit * step / 4, 6)
            if not seconds.is_integer():
                continue
            x = x0 + seconds / seconds_limit * (x1 - x0)
            c.line(x, y0 - 3, x, y0)
            self.text(x + 2, H - y0 + 4, f'{seconds:g}', 7, MUTED, True)
        self.text(x1, H - y0 + 15, '演练秒', 7, MUTED, True)
        c.setDash(2, 2)
        if distance and data['radius'] is not None:
            y = y0 + data['radius'] / maximum * (y1 - y0)
            c.setStrokeColor(HexColor(MUTED))
            c.line(x0, y, x1, y)
        c.setStrokeColor(HexColor(AMBER))
        for outcome in data['outcomes']:
            x = x0 + outcome['seconds'] / seconds_limit * (x1 - x0)
            c.line(x, y0, x, y1)
        c.setDash()
        c.setStrokeColor(HexColor(GREEN))
        c.setLineWidth(1.45)
        previous = None
        last_label_x = x0 - 14
        for point in data['points']:
            value = point[key]
            if value is None:
                previous = None
                continue
            x = x0 + point['seconds'] / seconds_limit * (x1 - x0)
            y = y0 + value / maximum * (y1 - y0)
            if previous:
                c.line(*previous, x, y)
            c.setFillColor(HexColor(AMBER if distance and not point['hit'] else GREEN))
            c.circle(x, y, 2.5, stroke=0, fill=1)
            if distance and point['hit'] and point['streak'] is not None and x - last_label_x >= 14:
                self.text(x + 4, H - y - 12, point['streak'], 7, TEAL)
                last_label_x = x
            previous = x, y
        c.restoreState()
        notes = [f"纵虚线 第 {item['seconds']} 秒{item['label']}" for item in data['outcomes']]
        if distance and data['requiredHits'] is not None:
            notes.append(f"绿点标注连续次数（需 {data['requiredHits']} 次）")
        if notes:
            self.text(panel_x + 11, top + 128, short('   '.join(notes), panel_width-20, 7.5), 7.5, MUTED)

    def run(self, i: int, run: Run):
        self.page()
        self.section = f'{i:02}    {run.name}'
        self.c.bookmarkPage(f'run{i}')
        self.c.addOutlineEntry(self.section, f'run{i}')
        self.text(LEFT, self.y, f'场次 {i:02}   /   {STATUS.get(run.status, "未知")}', 10, GREEN)
        if len(self.report.runs) > 1:
            self.text(RIGHT, self.y, '返回总览', 9, TEAL, True)
            self.c.linkRect('', 'overview', (RIGHT - 54, H - self.y - 15, RIGHT, H - self.y), relative=0, thickness=0)
        self.y += 20
        self.paragraph(run.name, size=19)
        self.paragraph(f'场景    {run.scene}', color=MUTED)
        end = f'      结束于 {stamp(run.ended)}' if run.ended else ''
        self.paragraph(f'创建于 {stamp(run.created)}{end}      演练倍率 {run.time_scale:g} 倍', size=9, color=MUTED)
        self.y += 4
        population = run.summary.get('total', run.population)
        self.metrics([('演练时长', clock(run.elapsed)), ('居民人数', population if population is not None else '未记录'),
                      ('事件总数', len(run.events)), ('最终得分', run.score if run.score is not None else '未评分')])
        self.review(run)
        self.timeline(run)


def render_report(report: Report) -> bytes:
    _register_font()
    output = BytesIO()
    canvas = Canvas(output, pagesize=A4, pageCompression=1)
    canvas.setTitle('智演安巷 · 演练分析报表')
    canvas.setAuthor('智演安巷')
    pdf = HistoryPDF(canvas, report)
    if len(report.runs) > 1:
        pdf.index()
    for i, run in enumerate(report.runs, 1):
        pdf.run(i, run)
    canvas.save()
    return output.getvalue()
