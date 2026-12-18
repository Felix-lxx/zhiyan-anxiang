"""Native editable headings and tables. Never insert HTML or field codes from input."""
from io import BytesIO
import re

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from app.services.debrief import review_sections
from app.services.debrief_patrol import SAMPLE_HEADERS, samples_for_table
from app.services.history_report import clock
from app.services.report_columns import widths


def plain(value):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', '', str(value))


def element(tag, **attrs):
    node = OxmlElement('w:' + tag)
    for name, value in attrs.items():
        node.set(qn('w:' + name), str(value))
    return node


def prepare(doc, ref):
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Inches(1)
    doc.core_properties.author = '智演安巷'
    doc.core_properties.last_modified_by = '智演安巷'
    doc.core_properties.title = '演练复盘报告'
    doc.core_properties.comments = ''
    doc.styles.add_style('Evidence', WD_STYLE_TYPE.PARAGRAPH)
    for name, size in [('Normal', 12), ('Title', 19), ('Heading 1', 15), ('Heading 2', 13),
                       ('Evidence', 10), ('Footer', 9)]:
        style = doc.styles[name]
        style.font.name = 'Times New Roman'
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string('111111')
        style.font.bold = name in ['Title', 'Heading 1', 'Heading 2']
        fonts = style.element.get_or_add_rPr().rFonts
        for key in list(fonts.attrib):
            if 'theme' in key.lower():
                del fonts.attrib[key]
        fonts.set(qn('w:eastAsia'), '宋体' if not style.font.bold else '黑体')
        p = style.paragraph_format
        p.line_spacing = 1.1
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
        border.append(element(key, val='single', sz=4, color='D9D9D9'))
    props.append(border)
    margins = element('tblCellMar')
    for key in ['top', 'bottom', 'left', 'right']:
        margins.append(element(key, w=64, type='dxa'))
    props.append(margins)

    def add(values, header=False, tint=False):
        row = grid.add_row()
        if header:
            row._tr.get_or_add_trPr().append(element('tblHeader'))
        if all(len(str(v)) < 128 for v in values):
            row._tr.get_or_add_trPr().append(element('cantSplit'))
        for i, (cell, value, size) in enumerate(zip(row.cells, values, sizes)):
            cell.width = size
            if header or tint:
                cell._tc.get_or_add_tcPr().append(element('shd', fill='E2EBEF' if header else 'F5F8F8'))
            p = cell.paragraphs[0]
            p.style = doc.styles['Evidence']
            p.paragraph_format.keep_with_next = header
            if re.search(r'秒|耗时|人数|量程|路程|暴露|排队|会合|占岗|至|距离|次数|时刻|时钟|得分|命中', headings[i]):
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.add_run(plain(value)).bold = header
    add(headings, header=True)
    for i, row in enumerate(data):
        add(row, tint=bool(i % 2))


def render_word(report):
    doc = Document()
    prepare(doc, report.reference)
    doc.add_heading(plain(report.community) + '演练复盘报告', level=0)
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
        for index, part in enumerate(review_sections(run), 1):
            doc.add_heading(f"{index:02}　{part['title']}", level=2)
            for line in part['paragraphs']:
                doc.add_paragraph(plain(line))
            if part['rows']:
                table(doc, part['columns'], part['rows'])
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
