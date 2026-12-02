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
    second = client.post(sr+'/drills', headers=headers, json={'name':'同条件复验', 'time_scale':1})
    assert second.status_code == 201, second.text
    second_root = '/api/v1/drills/'+second.json()['id']
    assert client.patch(second_root+'/state', headers=headers, json={'action':'start'}).status_code == 200
    assert client.patch(second_root+'/state', headers=headers, json={'action':'end'}).status_code == 200
    query = {'baseline_id':demo['drill_id'], 'candidate_id':second.json()['id']}
    same = client.get(sr+'/outcome-comparison', headers=headers, params=query)
    assert same.status_code == 200, same.text
    assert same.json()['comparison']['comparability']['status'] == 'matched'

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
