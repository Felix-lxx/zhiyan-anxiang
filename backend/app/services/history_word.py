"""Native editable headings and tables. Never insert HTML or field codes from input."""
from io import BytesIO
import re

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor

from app.services.report_figure import render
from app.services.review_layout import blocks
from app.services.review_graphics import patrol_panels
from app.services.debrief_patrol import SAMPLE_HEADERS, samples_for_table
from app.services.history_report import clock
from app.services.report_columns import numeric_column, widths


def plain(value):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', '', str(value))


def element(tag, **attrs):
    node = OxmlElement('w:' + tag)
    for name, value in attrs.items():
        node.set(qn('w:' + name), str(value))
    return node


def prepare(doc, ref):
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(22)
    section.top_margin = section.bottom_margin = Mm(20)
    section.header_distance, section.footer_distance = Mm(10), Mm(10)
    header = section.header.paragraphs[0]
    header.style = doc.styles['Header']
    mark = header.add_run('智演安巷　  /　  应急教学演练研究')
    mark.font.size, mark.font.color.rgb = Pt(9), RGBColor.from_string('115C55')
    doc.core_properties.author = '智演安巷'
    doc.core_properties.last_modified_by = '智演安巷'
    doc.core_properties.title = '演练复盘报告'
    doc.core_properties.comments = ''
    doc.styles.add_style('Evidence', WD_STYLE_TYPE.PARAGRAPH)
    for name, size in [('Normal', 11), ('Title', 20), ('Heading 1', 16), ('Heading 2', 14), ('Heading 3', 12),
                       ('Evidence', 9.5), ('Footer', 9), ('Caption', 10)]:
        style = doc.styles[name]
        style.font.name = 'Times New Roman'
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string('14594F' if name in ('Heading 2', 'Caption') else '142D30')
        style.font.bold = name in ['Title', 'Heading 1', 'Heading 2', 'Heading 3']
        style.font.italic = False
        fonts = style.element.get_or_add_rPr().rFonts
        for key in list(fonts.attrib):
            if 'theme' in key.lower():
                del fonts.attrib[key]
        fonts.set(qn('w:eastAsia'), '宋体' if not style.font.bold else '黑体')
        p = style.paragraph_format
        p.line_spacing = 1.15 if name == 'Normal' else 1.05
        p.space_before = Pt(12 if name.startswith('Heading') else 0)
        p.space_after = Pt(2 if name == 'Evidence' else 6)
        p.keep_with_next = bool(style.font.bold)
        p.widow_control = True
        if name == 'Title':
            prop = style.element.get_or_add_pPr()
            for border in list(prop.findall(qn('w:pBdr'))):
                prop.remove(border)
    p = section.footer.paragraphs[0]
    p.style = doc.styles['Footer']
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.add_run('智演安巷　' + ref)
    p.add_run()._r.append(element('ptab', alignment='right', relativeTo='margin', leader='none'))
    p.add_run('第 ')
    p._p.append(element('fldSimple', instr='PAGE'))
    p.add_run(' 页')


def table(doc, headings, data):
    grid = doc.add_table(rows=0, cols=len(headings))
    grid.autofit = False
    sizes = [Inches(6.50 * n / 100) for n in widths(headings)]
    for col, size in zip(grid.columns, sizes):
        col.width = size
    props = grid._tbl.tblPr
    border = element('tblBorders')
    for key in ['top', 'bottom', 'left', 'right', 'insideH', 'insideV']:
        if key in ('top', 'bottom'):
            border.append(element(key, val='single', sz=10, color='1D3433'))
        else:
            border.append(element(key, val='nil'))
    props.append(border)
    margins = element('tblCellMar')
    for key in ['top', 'bottom', 'left', 'right']:
        margins.append(element(key, w=64, type='dxa'))
    props.append(margins)

    def add(values, header=False):
        row = grid.add_row()
        if header:
            row._tr.get_or_add_trPr().append(element('tblHeader'))
        if all(len(str(v)) < 128 for v in values):
            row._tr.get_or_add_trPr().append(element('cantSplit'))
        for i, (cell, value, size) in enumerate(zip(row.cells, values, sizes)):
            cell.width = size
            if header:
                rules = element('tcBorders')
                rules.append(element('bottom', val='single', sz=5, color='1D3433'))
                cell._tc.get_or_add_tcPr().append(rules)
            p = cell.paragraphs[0]
            p.style = doc.styles['Evidence']
            p.paragraph_format.keep_with_next = header
            if numeric_column(headings[i]):
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.add_run(plain(value)).bold = header
    add(headings, header=True)
    for row in data:
        add(row)
    gap = doc.add_paragraph()
    gap.paragraph_format.space_after = Pt(0)
    gap.paragraph_format.line_spacing = Pt(3)


def caption(doc, title, *, keep=True):
    p = doc.add_paragraph(plain(title), style='Caption')
    p.paragraph_format.keep_with_next = keep
    p.paragraph_format.keep_together = True
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return p


def picture(doc, shapes, title, note=''):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.0
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    shape = p.add_run().add_picture(render(shapes), width=Inches(6.48))
    shape._inline.docPr.set('descr', plain(title + '。' + note))
    caption(doc, title, keep=bool(note))
    if note:
        hint = doc.add_paragraph(plain(note), style='Evidence')
        hint.paragraph_format.space_after = Pt(8)


def render_block(doc, item):
    kind, text = item.kind, plain(item.text)
    if kind == 'table':
        caption(doc, text)
        table(doc, *item.data)
    elif kind in ('figure', 'flow'):
        shapes, note = item.data
        picture(doc, shapes, text, note)
    elif kind == 'plots':
        for i in range(0, len(item.data), 2):
            picture(doc, list(patrol_panels(item.data[i:i+2])), text + ('（续）' if i else ''))
    elif kind in ('chapter', 'decision', 'finding', 'subhead', 'headline'):
        h = doc.add_heading(text, level=2 if kind == 'chapter' else 3)
        if kind == 'headline':
            h.runs[0].font.size = Pt(15)
    elif kind in ('meta', 'note', 'refs', 'eyebrow', 'limits'):
        p = doc.add_paragraph(('适用边界　' if kind == 'limits' else '') + text, style='Evidence')
        p.paragraph_format.keep_with_next = kind in ('meta', 'eyebrow')
        p.paragraph_format.space_after = Pt(5)
        p.runs[0].font.color.rgb = RGBColor.from_string('475F62')
    else:
        p = doc.add_paragraph()
        if kind == 'check':
            p.add_run('复验　').bold = True
        p.add_run(text)
        if kind == 'lead':
            p.paragraph_format.left_indent = Pt(10)
            p.runs[0].font.color.rgb = RGBColor.from_string('134F49')


def render_word(report):
    doc = Document()
    prepare(doc, report.reference)
    doc.add_heading(plain(report.community) + ' · 演练复盘报告', level=0)
    doc.add_paragraph('报告编号 ' + report.reference)
    for i, run in enumerate(report.runs, 1):
        title = doc.add_heading(f'场次 {i:02}　' + plain(run.name), level=1)
        if i > 1:
            title.paragraph_format.page_break_before = True
        population = run.summary.get('total', run.population)
        summary = [f'演练时长 {clock(run.elapsed)}', f'事件 {len(run.events)} 条']
        if population is not None:
            summary.append(f'居民 {population} 人')
        if run.score is not None:
            summary.append(f'最终得分 {run.score} 分')
        doc.add_paragraph('，'.join(summary) + '。')
        for item in blocks(run):
            render_block(doc, item)
        if run.patrol and run.patrol['samples']:
            doc.add_heading('附录　逐车采样明细', level=2)
            table(doc, SAMPLE_HEADERS, samples_for_table(run.patrol))
        if run.events:
            doc.add_heading('附录　完整事件时间线', level=2)
            table(doc, ('序号', '演练时钟', '岗位', '事件'),
                  ((f'#{e.sequence}', clock(e.seconds), e.actor, e.message) for e in run.events))
    doc.add_paragraph('证据摘要 SHA-256　' + report.fingerprint(), style='Evidence')
    out = BytesIO()
    doc.save(out)
    return out.getvalue()
