"""Cross-format evidence and privacy regressions for the drill debrief."""
from io import BytesIO
from zipfile import ZipFile

from pypdf import PdfReader

from app.core.config import get_settings
from test_review_regressions import patrol_case  # noqa: F401


def test_independent_targets_and_fleet_survive_export_without_premature_disclosure(patrol_case):
    case = patrol_case(point=(90, 5), deadline=9, detector={'vehicle_count': 2},
                       additional_hazards=[{'ground_point': {'x': 5, 'y': 90},
                                            'hazard_type': 'battery', 'detection_deadline_s': 5}])
    case.tick(6)
    live = case.history()['runs'][0]
    assert all(s.get('robot_id') for s in live['patrol']['samples'])
    assert {o['hazard_id'] for s in live['patrol']['samples'] for o in s['observations']} == {'hazard-2'}
    assert 'target_xy_m' not in live['patrol']['samples'][0]
    assert 'distance_m' not in live['patrol']['samples'][0]
    case.tick(11)
    case.state('end')
    report = case.request('GET', '/report.json')
    run = report['runs'][0]
    assert [item['seconds'] for item in run['patrol']['outcomes']] == [5, 9]
    assert len(run['patrol']['samples']) == 10
    assert {s['robot_id'] for s in run['patrol']['samples']} == {'R-01', 'R-02'}
    assert all(len(s['observations']) == 2 for s in run['patrol']['samples'])
    assert len(run['review']) >= 20 and run['review'][6]['title'] == '发现与漏检原因'
    assert '超出量程' in str(run['review'][6])
    assert run['context']['bounds_m'] == [100, 100]
    assert run['drill_id'] == case.id and report['report_id'].startswith('ZA-')


def test_docx_and_print_formats_share_event_cut_and_sections(client, patrol_case):
    case = patrol_case(point=(90, 5), deadline=9)
    case.tick(11)
    case.state('end')
    cfg = get_settings()
    token = client.post('/api/v1/auth/login', json={'username': cfg.bootstrap_admin_username,
                        'password': cfg.bootstrap_admin_password}).json()['access_token']
    url = '/api/v1/drills/' + case.id + '/report.'
    headers = {'Authorization': 'Bearer ' + token}
    assert client.get(url + 'docx').status_code == 401
    docx = client.get(url + 'docx', headers=headers)
    assert docx.status_code == 200 and 'wordprocessingml' in docx.headers['content-type']
    assert 'no-store' in docx.headers['cache-control']
    with ZipFile(BytesIO(docx.content)) as bundle:
        assert not any('vbaProject' in name for name in bundle.namelist())
        word = bundle.read('word/document.xml').decode()
        assert 'w:tblHeader' in word and 'w:tbl' in word
    body = case.request('GET', '/report.json')
    pdf = client.get(url + 'pdf', headers=headers)
    printed = ''.join(page.extract_text() for page in PdfReader(BytesIO(pdf.content)).pages)
    html = client.get(url + 'html', headers=headers).text
    assert '<svg' in html and '累计覆盖' in html
    md = client.get(url + 'md', headers=headers).text
    for output in [word, printed, html, md]:
        assert body['report_id'] in output
        for part in body['runs'][0]['review']:
            assert part['title'] in output
        assert 'R-01' in output and 'participant_token' not in output


def test_escort_observed_intervals_never_substitute_forecasts():
    from app.services.debrief_motion import escort_intervals
    person = {'assignment': {'seconds': 13}, 'staff_started_s': 18, 'staff_arrived_s': 123,
              'meet_seconds': 125.5, 'escorted_departure_s': 131.5,
              'arrived_seconds': 280, 'rollcall': {'seconds': 333}}
    assert escort_intervals(person) == [5, 105, 2.5, 6, 148.5, 53]
    person.update(staff_arrived_s=None, rollcall={'seconds': 150})
    assert escort_intervals(person) == [5, None, None, 6, 148.5, None]
