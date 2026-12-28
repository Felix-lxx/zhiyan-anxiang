from copy import deepcopy

from app.services.outcome_comparison import assess_comparability
from test_exercise_world import exercise


def test_comparison_cannot_infer_improvement_from_changed_or_unknown_conditions():
    basis = {'parameters': {'resident_count': 12}, 'models': {'scoring': 4},
             'engine': 'fixed', 'space': 'space', 'population': 'people',
             'resources': 'staff', 'tasks': 'tasks', 'start': None}
    assert assess_comparability(basis, deepcopy(basis))['status'] == 'matched'
    other = deepcopy(basis)
    other['parameters']['resident_count'] = 8
    result = assess_comparability(basis, other)
    assert result['status'] == 'different'
    assert '场景参数、人数或训练模式' in result['differences']
    other = {**basis, 'engine': None}
    assert assess_comparability(other, other)['status'] == 'unverified'
    assert assess_comparability(None, basis)['status'] == 'unverified'


def test_comparison_checks_real_frozen_configuration_not_only_scene_id(exercise):
    client, headers, demo, root, _, _, _, tick, start = exercise
    start()
    tick(10)
    first = client.patch(root+'/state', headers=headers, json={'action':'end'})
    assert first.status_code == 200, first.text
    sr = '/api/v1/scenes/'+demo['scene_id']
    second = client.post(sr+'/drills', headers=headers, json={
        'name':'同条件复验', 'time_scale':1, 'retrain_from_id': demo['drill_id']})
    assert second.status_code == 201, second.text
    second_root = '/api/v1/drills/'+second.json()['id']
    source = second.json()['retraining']
    assert source['drill_id'] == demo['drill_id']
    assert source['score'] == first.json()['score']['total_score']
    assert source['focus']['score'] < source['focus']['max_score']
    assert client.get(second_root, headers=headers).json()['retraining'] == source
    pending = client.post(sr+'/drills', headers=headers, json={
        'name':'未结束不可用作基线', 'retrain_from_id':second.json()['id']})
    assert pending.status_code == 422
    assert client.patch(second_root+'/state', headers=headers, json={'action':'start'}).status_code == 200
    assert client.patch(second_root+'/state', headers=headers, json={'action':'end'}).status_code == 200
    query = {'baseline_id':demo['drill_id'], 'candidate_id':second.json()['id']}
    same = client.get(sr+'/outcome-comparison', headers=headers, params=query)
    assert same.status_code == 200, same.text
    paired = same.json()['comparison']
    assert paired['comparability']['status'] == 'matched'
    assert not paired['comparability']['can_rank']
    assert paired['improvements'] == paired['regressions'] == []
    assert '提前结束' in paired['verdict']

    scenes = client.get('/api/v1/communities/'+demo['community']['id']+'/scenes', headers=headers).json()
    parameters = next(s for s in scenes if s['id']==demo['scene_id'])['versions'][-1]['parameters']
    parameters['resident_count'] += 1
    changed = client.patch(sr+'/parameters', headers=headers, json=parameters)
    assert changed.status_code == 200, changed.text
    assert client.post(sr+'/publish', headers=headers).status_code == 200
    third = client.post(sr+'/drills', headers=headers, json={'name':'人数变化复验', 'time_scale':1})
    assert third.status_code == 201, third.text
    third_root = '/api/v1/drills/'+third.json()['id']
    assert client.patch(third_root+'/state', headers=headers, json={'action':'start'}).status_code == 200
    assert client.patch(third_root+'/state', headers=headers, json={'action':'end'}).status_code == 200
    result = client.get(sr+'/outcome-comparison', headers=headers,
                        params={**query,'candidate_id':third.json()['id']}).json()['comparison']
    assert result['comparability']['status'] == 'different'
    assert result['improvements'] == result['regressions'] == []
    assert '暂不判定' in result['verdict']
    assert result['delta']['score'] == result['candidate']['score'] - result['baseline']['score']


def test_early_exit_is_not_ranked_as_a_faster_response():
    from app.services.outcome_comparison import qualify_comparison
    full = dict(summary=dict(total=8, evacuated=8, counted=8), tasks=dict(completed=2, total=2),
                ending=dict(blockers=[], fire_intensity=100, survey_only=False))
    conditions = {'status': 'matched'}
    assert qualify_comparison(conditions, full, full)['can_rank']
    for key in ['counted', 'evacuated']:
        incomplete = {**full, 'summary': {**full['summary'], key: 5}}
        assert not qualify_comparison(conditions, full, incomplete)['can_rank']
        assert not qualify_comparison(conditions, incomplete, full)['can_rank']
    for partial in [dict(tasks=dict(completed=1, total=2)),
                    dict(ending={**full['ending'], 'blockers': ['1 项定时事件未触发']}),
                    dict(ending={**full['ending'], 'fire_intensity': 0}),
                    dict(ending={**full['ending'], 'survey_only': True})]:
        assert not qualify_comparison(conditions, full, {**full, **partial})['can_rank']
    assert not qualify_comparison({'status': 'different'}, full, full)['can_rank']


def test_end_command_is_receipted_before_archiving_and_old_archives_stay_frozen(exercise):
    from app.api.routes.operations import SessionLocal
    from app.services.outcome_comparison import ending_evidence

    client, headers, demo, root, _, _, _, tick, start = exercise
    start()
    tick(12)
    request = dict(command_id='freeze-end-once', kind='state', arguments={'action': 'end'})
    response = client.post(root+'/commands', headers=headers, json=request)
    assert response.status_code == 200, response.text
    final = response.json()
    archive = client.get(root+'/archive', headers=headers).json()['archive']
    data = archive['data']
    assert data['completion_blockers'] == final['journey']['completion']['blockers']
    assert '1 条指令尚未结束' not in data['completion_blockers']
    assert data['experience_basis']['event_sequence_to'] == final['latest_event_sequence']
    assert final['events'][0]['event_type'] == 'command.accepted'
    assert final['commands'][0]['status'] == 'completed'
    assert client.post(root+'/commands', headers=headers, json=request).status_code == 200
    assert client.get(root+'/archive', headers=headers).json()['archive']['content_hash'] == archive['content_hash']

    # Reconstruct the old boundary in memory only. Preserve all genuine checks.
    old = deepcopy(data)
    old['experience_basis']['event_sequence_to'] -= 1
    old['completion_blockers'].append('1 条指令尚未结束')
    legacy = deepcopy(old)
    with SessionLocal() as session:
        def blockers():
            return ending_evidence(session, demo['drill_id'], {}, old)['blockers']
        assert blockers() == data['completion_blockers']
        assert old == legacy
        old['events'][-1]['id'] = 'unrelated-end'
        assert blockers() == legacy['completion_blockers']
        old = deepcopy(legacy)
        old['completion_blockers'][-1] = '2 条指令尚未结束'
        assert blockers() == old['completion_blockers']
