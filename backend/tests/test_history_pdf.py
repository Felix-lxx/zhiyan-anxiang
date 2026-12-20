from io import BytesIO
from types import SimpleNamespace

from pypdf import PdfReader
from sqlalchemy import func, select

from app.api.routes import operations
from app.api.routes.auth import get_current_identity
from app.models.operations import DrillEvent, DrillSession
from test_community_workspace import login


def test_pdf_reads_whole_ordered_history_and_preserves_evidence(client):
    headers = login(client)
    demo = client.post('/api/v1/communities/demo-ready', headers=headers).json()
    url = f"/api/v1/communities/{demo['community']['id']}/drill-history/report.pdf"
    created = client.post(f"/api/v1/scenes/{demo['scene_id']}/drills", headers=headers,
                          json={'name': '南侧通道夜班演练', 'time_scale': 1}).json()
    root = '/api/v1/drills/' + created['id']
    assert client.patch(root + '/state', headers=headers, json={'action': 'start'}).is_success
    assert client.patch(root + '/state', headers=headers, json={'action': 'end'}).is_success
    with operations.SessionLocal() as db:
        drill = db.get(DrillSession, demo['drill_id'])
        for i in range(64):
            db.add(DrillEvent(drill_session_id=drill.id, elapsed_seconds=i // 2, sequence=i+100,
                event_type='task.action_reported', actor='物业/网格员', message=f'记录项{i:03}',
                payload={'participant_token': 'TEST-SECRET', 'world': {'private': 'PRIVATE-WORLD'},
                         'evidence': '核对情况' * 800 + '长证据结束' if i == 32 else ''}))
        drill.status, drill.elapsed_seconds = 'paused', 32
        db.commit()
        count = db.scalar(select(func.count(DrillEvent.id)))
    result = client.post(url, headers=headers, json={'drill_ids': [created['id'], demo['drill_id']]})
    assert result.status_code == 200 and result.headers['content-type'] == 'application/pdf'
    assert 'no-store' in result.headers['cache-control']
    pdf = PdfReader(BytesIO(result.content))
    assert len(pdf.pages) >= 5 and len(pdf.outline) == 3
    body = ''.join(page.extract_text() for page in pdf.pages)
    assert '演练复盘总览' in body and '南侧通道夜班演练' in body
    assert '事件时间轴' in body and '分项得分' in body and '演练已暂停' in body
    assert '长证据结束' in body.replace('\n', '') and '00:00:31' in body
    assert 'TEST-SECRET' not in body and 'PRIVATE-WORLD' not in body
    assert body.count('记录项') == 64
    assert body.index('记录项000') < body.index('记录项001') < body.index('记录项063')
    ids = [created['id'], demo['drill_id']]
    for extension, mime in [('md', 'text/markdown'), ('html', 'text/html'), ('json', 'application/json')]:
        export = client.post(url.removesuffix('.pdf') + '.' + extension, headers=headers, json={'drill_ids': ids})
        assert export.status_code == 200 and export.headers['content-type'].startswith(mime)
        assert export.headers['content-disposition'].replace('.' + extension, '.pdf') == result.headers['content-disposition']
        assert 'TEST-SECRET' not in export.text and 'PRIVATE-WORLD' not in export.text
        assert all(f'记录项{i:03}' in export.text for i in range(64))
        if extension == 'json':
            assert [run['drill_id'] for run in export.json()['runs']] == ids
        single = client.get(root + '/report.' + extension, headers=headers)
        assert single.status_code == 200 and single.headers['content-type'].startswith(mime)
    with operations.SessionLocal() as db:
        assert db.scalar(select(func.count(DrillEvent.id))) == count
        assert db.get(DrillSession, demo['drill_id']).status == 'paused'


def test_pdf_rejects_wrong_owner_or_partial_page(client):
    headers = login(client)
    demo = client.post('/api/v1/communities/demo-ready', headers=headers).json()
    url = f"/api/v1/communities/{demo['community']['id']}/drill-history/report.pdf"
    ids = [demo['drill_id']]
    assert client.post(url, json={'drill_ids': ids}).status_code == 401
    for invalid in ([], ids * 2, list(map(str, range(21)))):
        assert client.post(url, headers=headers, json={'drill_ids': invalid}).status_code == 422
    assert client.post(url, headers=headers, json={'drill_ids': ids + ['absent']}).status_code == 404
    client.app.dependency_overrides[get_current_identity] = lambda: SimpleNamespace(username='different')
    assert client.post(url, headers=headers, json={'drill_ids': ids}).status_code == 404


def test_incident_log_does_not_leave_a_last_page_for_two_short_records():
    from datetime import UTC, datetime
    from reportlab.pdfgen.canvas import Canvas
    from app.services.history_pdf import HistoryPDF, _register_font
    from app.services.history_report import Entry, Report
    _register_font()
    result = BytesIO()
    doc = HistoryPDF(Canvas(result), Report('时刻复核', datetime.now(UTC), []))
    doc.page()
    doc.y = 295
    records = [Entry(n, n, 'drill.started', '总控', '第%d项' % n) for n in range(1, 50)]
    doc.timeline(SimpleNamespace(events=records))
    doc.c.save()
    pages = [p.extract_text() for p in PdfReader(BytesIO(result.getvalue())).pages]
    assert len(pages) == 3
    assert all(sum(f'#{n:03}' in body for body in pages) == 1 for n in range(1, 50))


def test_timeline_balances_tail_for_short_and_long_entries():
    from datetime import UTC, datetime
    from reportlab.pdfgen.canvas import Canvas
    from app.services.history_pdf import HistoryPDF, _register_font
    from app.services.history_report import Entry, Report
    _register_font()
    out = BytesIO()
    report = HistoryPDF(Canvas(out), Report('时刻复核', datetime.now(UTC), []))
    report.page()
    report.y = 500
    events = [Entry(n, n, 'drill.started', '导演', '演练状态变更') for n in range(1, 29)]
    report.timeline(SimpleNamespace(events=events))
    report.c.save()
    pages = [p.extract_text() for p in PdfReader(BytesIO(out.getvalue())).pages]
    assert len(pages) == 3
    assert min(p.count('演练状态变更') for p in pages) >= 6


def test_arrival_chart_distinguishes_wait_before_household_contact_from_later_interval():
    from app.services.review_graphics import movement_graphic
    run = SimpleNamespace(elapsed=100, evacuation={'residents': [
        {'notification': {'seconds': 20}, 'arrived_seconds': 75, 'rollcall': {'seconds': 90}}]})
    spans = [shape for shape in movement_graphic(run) if shape[0] == 'rect' and shape[-1] == 12]
    assert [round(s[-2] * 100/401) for s in spans] == [20, 55, 15]
    assert len({s[1] for s in spans}) == 3
