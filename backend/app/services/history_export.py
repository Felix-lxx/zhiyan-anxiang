from dataclasses import asdict
import json
from typing import Literal

from fastapi import HTTPException, Response

from app.services.history_report import Report
from app.services.debrief import review_sections


ReportFormat = Literal['pdf', 'md', 'html', 'json', 'docx']


def report_response(report: Report, filetype: ReportFormat) -> Response:
    if filetype == 'docx':
        from app.services.history_word import render_word
        try:
            content = render_word(report)
        except FileNotFoundError as exc:
            raise HTTPException(503, '服务器缺少图表所需的中文字体，请配置报告字体后重试。') from exc
        media_type = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    elif filetype == 'html':
        from app.services.history_html import render_html
        content, media_type = render_html(report), 'text/html'
    elif filetype == 'md':
        from app.services.history_markdown import render_markdown
        content, media_type = render_markdown(report), 'text/markdown'
    elif filetype == 'json':
        content = json.dumps({
            'schema_version': 1,
            'report_id': report.reference,
            'evidence_sha256': report.fingerprint(),
            'community': report.community,
            'generated_at': report.generated,
            'runs': [{**asdict(run), 'review': review_sections(run)} for run in report.runs],
        }, ensure_ascii=False, default=str, indent=2)
        media_type = 'application/json'
    else:
        from app.services.history_pdf import render_report
        try:
            content, media_type = render_report(report), 'application/pdf'
        except FileNotFoundError as exc:
            raise HTTPException(503, '服务器缺少中文字体，请配置 PDF 中文字体后重试。') from exc
    return Response(content, media_type=media_type, headers={
        'Content-Disposition': f'attachment; filename="{report.reference}.{filetype}"',
        'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff',
    })
