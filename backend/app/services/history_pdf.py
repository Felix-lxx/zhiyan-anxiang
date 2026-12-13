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
from app.services.history_report import Report, Run, clock, progression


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


def _register_font():
    with _font_lock:
        if FONT in pdfmetrics.getRegisteredFontNames():
            return
        paths = [get_settings().report_font_path, 'C:/Windows/Fonts/msyh.ttc',
                 '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
                 '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
                 '/System/Library/Fonts/STHeiti Light.ttc']
        path = next((p for p in paths if p and Path(p).is_file()), None)
        if not path:
            raise FileNotFoundError('Set REPORT_FONT_PATH to a Chinese TrueType font')
        pdfmetrics.registerFont(TTFont(FONT, path))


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
        self.text(LEFT + 11, 27, '智演安巷    /    演练分析报表', 11, TEAL)
        self.text(RIGHT, 29, short('项目    ' + self.report.community, 330, 9), 9, MUTED, True)
        self.rect(LEFT, 53, WIDTH, .7, LINE)
        self.rect(LEFT, H - 43, WIDTH, .7, LINE)
        self.text(LEFT, H - 34, f'生成于 {stamp(self.report.generated)}  北京时间     /     时间轴采用演练时钟', 8.5, MUTED)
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
        for line in wrap(value, WIDTH - 4, size):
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
        self.rect(LEFT, self.y, WIDTH, 62, TEAL, 6)
        for i, (label, value) in enumerate(items):
            x = LEFT + i * cell
            if i:
                self.rect(x, self.y + 13, .6, 36, '#679b90')
            self.text(x + 14, self.y + 9, label, 9, '#c4e6dc')
            self.text(x + 14, self.y + 25, value, 16, '#ffffff')
        self.y += 77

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
        self.heading('事件时间轴')
        if not run.events:
            self.paragraph('本场暂无已记录的事件。', color=MUTED)
        for event in run.events:
            family = event.kind.partition('.')[0]
            kind = KINDS.get(family, '现场')
            if event.kind in ('indoor.detector_alarm', 'robot.alarm_confirmed'):
                kind = '火情告警'
            accent = AMBER if family == 'inject' or event.kind == 'task.overdue' else TEAL
            rows = wrap(f'{event.actor}  ·  {event.message}', WIDTH - 155, 10)
            # Keep ordinary entries together and repeat time and sequence
            # when unusually long user evidence spans more than one page.
            if self.y + max(39, 14 + 15 * len(rows)) > BOTTOM:
                self.page(continued=True)
                self.heading('事件时间轴')
            while rows:
                count = int((BOTTOM - self.y - 14) // 15)
                batch, rows = rows[:count], rows[count:]
                height = max(39, 14 + 15 * len(batch))
                y = self.y
                self.rect(LEFT + 64, y, 1, height, LINE)
                self.rect(LEFT + 61, y + 12, 7, 7, accent, 3.5)
                self.text(LEFT, y + 6, clock(event.seconds), 10, TEAL)
                self.text(LEFT, y + 21, f'#{event.sequence:03}', 8, MUTED)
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

    def analysis(self, run):
        if run.details:
            self.space(min(70 + len(run.details) * 24, 300))
            self.heading('分项得分')
            for item in run.details:
                self.space(24)
                value, maximum = item.get('score'), item.get('max_score')
                self.text(LEFT, self.y, short(item['name'], 140, 10))
                if maximum and value is not None:
                    self.bar(LEFT + 145, self.y + 5, WIDTH - 220, value, maximum)
                    label = f'{value} / {maximum}'
                else:
                    label = '不适用'
                self.text(RIGHT, self.y, label, 10, TEAL, True)
                self.y += 24
        if run.recommendations:
            self.heading('复盘要点')
            for i, note in enumerate(run.recommendations, 1):
                self.paragraph(f'{i:02}    {note}')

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
        self.y += 7
        population = run.summary.get('total', run.population)
        self.metrics([('演练时长', clock(run.elapsed)), ('居民人数', population if population is not None else '未记录'),
                      ('事件总数', len(run.events)), ('最终得分', run.score if run.score is not None else '未评分')])
        for line in progression(run):
            self.paragraph(line, color=TEAL)
        self.y += 7
        self.timeline(run)
        self.analysis(run)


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
