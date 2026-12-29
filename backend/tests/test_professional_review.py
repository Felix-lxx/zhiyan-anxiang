"""Professional reviews are model-authored, scoped and reproducible across exports."""
from io import BytesIO
from zipfile import ZipFile

from docx import Document
from pypdf import PdfReader
import pytest

from app.core.config import get_settings
from test_review_regressions import patrol_case  # noqa: F401


def intercepted(case):
    case.tick(1)
    case.command('robot.command', command='move', x=48, y=38, target='中部路口')
    case.tick(31)
    case.state('end')


def test_replay_only_counterfactual_does_not_mutate_live_drill(patrol_case):
    case = patrol_case()
    intercepted(case)
    before = case.request('GET')
    from app.services.review_lab import patrol_variant
    from app.api.routes import operations
    from app.models.operations import DrillSession
    from app.services.agent_workflow import events_for
    with operations.SessionLocal() as db:
        drill = db.get(DrillSession, case.id)
        world = operations.frozen_world(db, drill)
        result = patrol_variant(world, events_for(db, drill), 30)
    assert result['kind'] == 'keep_patrol'
    assert result['actual']['detected'] == 0
    assert result['alternative']['detected'] == 1
    assert result['alternative']['first_seconds'] <= 30
    after = case.request('GET')
    assert after['latest_event_sequence'] == before['latest_event_sequence']
    assert after['score'] == before['score']
    assert after['simulation']['patrol']['state'] == 'ignited'


def test_rollcall_tail_excludes_the_wait_for_other_residents():
    from app.services.review_facts import rollcall_intervals
    people = [{'arrived_seconds': 20, 'rollcall': {'seconds': 70}},
              {'arrived_seconds': 65, 'rollcall': {'seconds': 70}}]
    assert rollcall_intervals(people) == {
        'first_arrival_s': 20, 'last_arrival_s': 65, 'last_count_s': 70,
        'arrival_spread_s': 45, 'tail_s': 5, 'total_wait_person_s': 55,
        'before_all_person_s': 45, 'after_all_person_s': 10}
    people[0]['rollcall']['seconds'] = 24
    result = rollcall_intervals(people)
    assert result['before_all_person_s'] == 4 and result['after_all_person_s'] == 5
    people[1]['rollcall'] = None
    assert rollcall_intervals(people) is None


def answer(index=1):
    return {'title': '观察窗口改变了结论', 'lead': '现场记录与对照推演需要分开核查。',
            'findings': [{'title': '回放差异', 'analysis': '核对两条轨迹中进入有效视场的时刻。',
                          'evidence': ['F01'], 'check': '固定初始条件，只调整改派时刻。'}],
            'decision': '下轮对照不同改派时点。' if index == 1 else '改用成对回放检验判断。',
            'limits': '单场结果只适用于本次教学模拟。'}


def test_proof_rejects_unreferenced_claims_and_fake_metrics():
    from app.services.review_model import checked_review
    valid = answer()
    facts = {'F01': {'label': '场次', 'values': {'人数': 2}}}
    assert checked_review(valid, facts)['title'] == valid['title']
    for field, bad in [('evidence', ['F66']), ('analysis', '到场共计99999人。'),
                       ('analysis', '<script>unsafe()</script>'), ('analysis', '请联系 https://example.com')]:
        item = answer()
        item['findings'][0][field] = bad
        with pytest.raises(ValueError):
            checked_review(item, facts)


@pytest.fixture
def deep_config(monkeypatch):
    from pydantic import SecretStr
    cfg = get_settings()
    monkeypatch.setattr(cfg, 'assistant_provider', 'compatible')
    monkeypatch.setattr(cfg, 'assistant_base_url', 'https://example.invalid')
    monkeypatch.setattr(cfg, 'assistant_api_key', SecretStr('test-only'))
    monkeypatch.setattr(cfg, 'assistant_deep_model', 'deep-verification')
    return cfg


def test_end_via_command_queues_review_at_final_receipt(patrol_case, monkeypatch, deep_config):
    from app.services import review_jobs, review_model

    monkeypatch.setattr(review_model, 'infer', lambda settings, facts: (answer(), 'deep-verification'))
    case = patrol_case()
    case.tick(1)
    final = case.command('state', action='end')
    receipt = max(final['events'], key=lambda event: event['sequence'])
    assert receipt['event_type'] == 'command.accepted'
    job = case.request('GET', '/professional-review')
    assert job['status'] == 'pending'
    assert job['source_sequence'] == receipt['sequence'] == final['latest_event_sequence']
    assert review_jobs.process_one()
    review = case.request('GET', '/report.json')['runs'][0]['analysis']
    assert review['status'] == 'ready' and review['review'] == answer()
    assert not review_jobs.process_one()


def test_new_model_call_for_each_revision_and_shared_exports(client, patrol_case, monkeypatch, deep_config):
    from app.services import review_model, review_jobs
    cfg = deep_config
    calls = []
    def infer(settings, facts):
        assert settings.assistant_model_for('deep') == 'deep-verification'
        assert 'scene_id' not in str(facts) and 'participant_token' not in str(facts)
        assert '演练' in str(facts) and '评审核查' not in str(facts)
        calls.append(facts)
        return answer(len(calls)), 'deep-verification'
    monkeypatch.setattr(review_model, 'infer', infer)
    case = patrol_case()
    case.request('POST', '/professional-review', {}, expected_error=409)
    intercepted(case)
    path = '/professional-review'
    assert case.request('GET', path)['status'] == 'pending'
    assert case.request('POST', path, {})['revision'] == 1
    assert review_jobs.process_one()
    first = case.request('GET', '/report.json')
    run = first['runs'][0]
    assert run['analysis']['status'] == 'ready' and run['analysis']['model'] == 'deep-verification'
    assert run['analysis']['study'][0]['actual']['detected'] == 0
    assert run['analysis']['review'] == answer()
    assert not review_jobs.process_one()
    assert len(calls) == 1
    assert case.request('POST', path, {})['revision'] == 2
    assert review_jobs.process_one() and len(calls) == 2
    updated = case.request('GET', '/report.json')
    assert updated['evidence_sha256'] == first['evidence_sha256']
    assert updated['runs'][0]['analysis']['review'] == answer(2)
    headers = {'Authorization': 'Bearer ' + client.post('/api/v1/auth/login',json={
        'username':cfg.bootstrap_admin_username, 'password':cfg.bootstrap_admin_password}).json()['access_token']}
    url = '/api/v1/drills/' + case.id
    assert client.get(url + path).status_code == 401
    def get(ext):
        response = client.get(url + '/report.' + ext,headers=headers)
        assert response.is_success
        return response
    html, md = get('html').text, get('md').text
    pdf = ''.join(page.extract_text() for page in PdfReader(BytesIO(get('pdf').content)).pages)
    raw = get('docx').content
    with ZipFile(BytesIO(raw)) as pack:
        word = pack.read('word/document.xml').decode()
    for output in (html,md,pdf,word):
        assert 'AI 专业结论' in output and answer(2)['decision'] in output and 'deep-verification' in output
    assert len(calls) == 2
    assert '三线表' not in html and 'class="three-line"' in html
    assert '演练流程' in html and 'flowchart' in md
    assert 'xychart-beta' in md and '覆盖率（%）' in md and '█' in md
    assert len(Document(BytesIO(raw)).inline_shapes) >= 3
    assert 'w:insideV w:val="nil"' in word and 'w:bottom w:val="single"' in word


def test_failed_analysis_is_never_published_as_model_output(patrol_case, monkeypatch, deep_config):
    from app.services import review_model, review_jobs
    def fail(*args):
        raise TimeoutError('untrusted gateway diagnostics')
    monkeypatch.setattr(review_model, 'infer', fail)
    case = patrol_case()
    intercepted(case)
    assert review_jobs.process_one()
    result = case.request('GET','/professional-review')
    assert result['status'] == 'failed' and not result.get('review')
    assert 'untrusted' not in str(result) and not review_jobs.process_one()


def test_optimistic_window_respects_whole_frames_and_each_deadline():
    from types import SimpleNamespace
    from app.services.review_facts import detection_windows
    survey = {'settings': {'radius_m': 8, 'sample_period_s': 2, 'speed_mps': 2,
              'vehicle_count': 2, 'required_hits': 3},
              'samples': [{'seconds': 0, 'robot_id': 'car' + str(n),
                           'observations': [{'hazard_id': 'a', 'distance_m': 61.71 + n*5},
                                            {'hazard_id': 'b', 'distance_m': 8}]} for n in (0, 1)]}
    ctx = {'hazards': [{'id': 'a', 'deadline_s': 25, 'latent_s': 0},
                       {'id': 'b', 'deadline_s': 6, 'latent_s': 1}]}
    run = SimpleNamespace(patrol=survey, status='ended', context=ctx)
    a, b = list(detection_windows(run))
    assert (a['最早首帧秒'], a['最晚首帧秒'], a['最早确认秒'], a['时限余量秒']) == (28, 20, 32, -7)
    assert a['最小平均接近速度米每秒'] == 2.69
    assert (b['最早首帧秒'], b['最晚首帧秒'], b['最早确认秒'], b['时限余量秒']) == (2, 2, 6, 0)
    survey['samples'].pop()
    assert not list(detection_windows(run))
    run.status = 'running'
    assert not list(detection_windows(run))


def test_model_scope_and_trace_are_separate_and_anonymous():
    from types import SimpleNamespace
    from app.services.review_facts import facts_for, local_trace
    p = {'id': 'private-resident', 'label': '住户保密', 'arrived_seconds': 9,
         'rollcall': {'seconds': 10}, 'household': 'private-unit', 'age': 99}
    run = SimpleNamespace(context={}, patrol={'samples': []}, status='ended', elapsed=10, score=100,
                          population=1, tasks={}, summary={'counted': 1, 'evacuated': 1},
                          details=[{'name': '疏散与灭火处置', 'max_score': 0}],
                          events=[], evacuation={'residents': [p]})
    prevention = facts_for(run, [])
    assert '未触发' in str(prevention) and '抵达人数' not in str(prevention)
    run.details = []
    facts = facts_for(run, [])
    assert not any(tag in str(facts) for tag in ('private', '住户保密', 'household', '99'))
    trace = local_trace(run, facts)
    assert list(trace.values()) == ['住户保密']
    assert all(facts[k]['label'].startswith('匿名轨迹') for k in trace)


def test_replay_isolates_line_of_sight_and_counts_deadline_frame():
    from types import SimpleNamespace
    from app.services.review_lab import detector_variant
    rows = [{'sequence': 4+i, 'seconds': 2*i, 'robot_id': 'R-01', 'observations': [{
        'hazard_id': 'a', 'counting': True, 'in_range': True, 'in_fov': True,
        'signal_present': True, 'reason': 'occluded', 'hit': False, 'consecutive_hits': 0}]} for i in range(3)]
    run = SimpleNamespace(status='ended', elapsed=4, patrol={'samples': rows, 'outcomes': [],
        'settings': {'required_hits': 3, 'sample_period_s': 2, 'deadline_s': 4, 'vehicle_count': 1}})
    study = detector_variant(run)
    assert study['kind'] == 'line_of_sight'
    assert study['actual']['detected'] == 0 and study['alternative']['first_seconds'] == 4
    rows[1]['observations'][0]['signal_present'] = False
    assert detector_variant(run)['alternative']['detected'] == 0
    rows.pop(1)
    assert detector_variant(run) is None


def test_single_sample_dropout_sweep_checks_reacquisition_not_just_the_first_three():
    from types import SimpleNamespace
    from app.services.review_lab import detector_variant
    rows = [{'sequence': 1+i, 'seconds': 2*i, 'robot_id': 'R-01', 'observations': [{
        'hazard_id': 'a', 'counting': i<3, 'in_range': True, 'in_fov': True,
        'signal_present': True, 'reason': 'hit', 'hit': True, 'consecutive_hits': min(i+1,3)}]} for i in range(4)]
    run = SimpleNamespace(status='ended', elapsed=6, patrol={'samples': rows,
        'outcomes': [{'kind': 'hazard.detected', 'seconds': 4, 'hazard_id': 'a'}],
        'settings': {'required_hits': 3, 'sample_period_s': 2, 'deadline_s': 10, 'vehicle_count': 1}})
    study = detector_variant(run)
    assert study['kind'] == 'one_lost_hit' and study['cutoff_s'] == 6
    assert study['actual']['confirmations'] == 3 and study['alternative']['confirmations'] == 1
    assert study['alternative']['latest_confirmed_s'] == 6
    assert rows[0]['observations'][0]['hit']
    run.status = 'running'
    assert detector_variant(run) is None


def test_retask_path_compares_road_length_with_net_approach_and_checks_all_anchors():
    from app.services.review_lab import movement_budget
    route = [{'at': 0, 'xy': (0, 0)}, {'at': 2, 'xy': (0, 6)},
             {'at': 4, 'xy': (0, 0)}, {'at': 8, 'xy': (8, 0)}]
    readings = [{'seconds': 2*i, 'sensor_xy_m': pos, 'distance_m': d}
                for i, (pos, d) in enumerate([((0, 0), 10), ((0, 6), 136**.5), ((0, 0), 10),
                                              ((4, 0), 6), ((8, 0), 2)])]
    detector = {'sample_period_s': 2, 'required_hits': 2, 'radius_m': 4, 'deadline_s': 9}
    data = movement_budget(route, readings, detector, 9)
    assert data['核算时刻秒'] == 6 and data['最晚首帧秒'] == 6
    assert data['累计行驶米'] == 16 and data['直线净接近米'] == 4 and data['距量程还差米'] == 2
    assert data['行驶峰值米每秒'] == 3 and data['起点至少需接近米'] == 6
    assert movement_budget(route, readings[:3], detector, 4)['核算时刻秒'] == 4
    readings[1]['sensor_xy_m'] = (3, 6)
    assert movement_budget(route, readings, detector, 9) is None


def test_model_does_not_queue_with_only_a_model_name(patrol_case, deep_config, monkeypatch):
    from app.services.review_jobs import process_one
    from pydantic import SecretStr
    monkeypatch.setattr(deep_config, 'assistant_api_key', SecretStr(''))
    case = patrol_case()
    intercepted(case)
    assert case.request('GET', '/professional-review')['status'] == 'unconfigured'
    assert not process_one()


def test_late_worker_cannot_publish_after_its_lease_was_reassigned(patrol_case, deep_config, monkeypatch):
    from datetime import UTC, datetime, timedelta
    from app.services import review_jobs, review_model
    from app.api.routes import operations
    case = patrol_case()
    intercepted(case)

    def expired(*args):
        with operations.SessionLocal.begin() as db:
            pending = review_jobs.latest(db, case.id)
            assert pending.status == 'running'
            assert not review_jobs._claim(db)
            pending.started_at = datetime.now(UTC) - timedelta(days=1)
        with operations.SessionLocal.begin() as db:
            assert review_jobs._claim(db)
        return answer(), 'stale-reply'

    monkeypatch.setattr(review_model, 'infer', expired)
    assert review_jobs.process_one()
    current = case.request('GET', '/professional-review')
    assert current['status'] == 'running' and 'review' not in current
    assert case.request('POST','/professional-review', {})['revision'] == 1
    with operations.SessionLocal.begin() as db:
        review_jobs.latest(db, case.id).started_at = datetime.now(UTC) - timedelta(days=1)
    monkeypatch.setattr(review_model, 'infer', lambda *_: (answer(2), 'fresh-reply'))
    assert review_jobs.process_one()
    current = case.request('GET', '/professional-review')
    assert current['status'] == 'ready' and current['model'] == 'fresh-reply'
    assert current['review'] == answer(2)


def test_unrelated_legacy_problem_does_not_hide_sensor_trial(monkeypatch):
    from types import SimpleNamespace
    from app.services import review_lab
    def unavailable(*_):
        raise KeyError('legacy map')
    monkeypatch.setattr(review_lab, 'patrol_variant', unavailable)
    monkeypatch.setattr(review_lab, 'escort_variant', lambda *_: None)
    monkeypatch.setattr(review_lab, 'detector_variant', lambda *_: {'kind':'line_of_sight'})
    assert review_lab.compare({'version':1}, [], SimpleNamespace(status='ended', elapsed=5)) == [
        {'kind':'line_of_sight'}]


def test_another_account_cannot_read_or_regenerate_review(client, patrol_case, deep_config):
    from types import SimpleNamespace
    from app.api.routes.auth import get_current_identity
    case = patrol_case()
    intercepted(case)
    path = '/api/v1/drills/' + case.id + '/professional-review'
    client.app.dependency_overrides[get_current_identity] = lambda: SimpleNamespace(username='unrelated-account')
    assert client.get(path).status_code == 404
    assert client.post(path, json={}).status_code == 404
