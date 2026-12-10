import json
from copy import deepcopy
import pytest

from app.services.agent_household_schedule import order_departures
from app.services.agent_household_schedule import evaluate_order
from test_community_training import community_run
from test_exercise_world import exercise  # noqa: F401


def test_legacy_snapshot_without_continuous_residents_keeps_read_only_projection():
    from app.services.community_priorities import responsibility_view
    view = responsibility_view({'simulation': {}, 'tasks': [], 'elapsed_seconds': 0})
    assert view['households'] == [] and view['counts']['households'] == 0


def test_model_order_cannot_add_foreign_households_or_reverse_confirmed_priorities():
    data = {'simulation': {'residents': [{'id': 'a'}, {'id': 'b'}], 'community': {'households': [
        {'id': 'h1', 'resident_ids': ['a']}, {'id': 'h2', 'resident_ids': ['b']}]}}}
    scope = {'resident_ids': ['a', 'b'], 'priority_household_ids': ['h1']}
    with pytest.raises(ValueError, match='UNKNOWN_HOUSEHOLD'):
        evaluate_order(None, None, data, scope, {}, ['foreign'])
    with pytest.raises(ValueError, match='GOAL_CONFLICT'):
        evaluate_order(None, None, data, scope, {}, ['h2', 'h1'])


def test_household_scope_is_confirmed_and_foreign_priority_never_pauses(community_run):
    client, headers, root, data, _, _, _ = community_run
    house = data['simulation']['community']['households'][0]
    payload = {'request_id': 'house-scope-001', 'goal': '疏散本户居民并安排护送',
               'household_ids': [house['id']], 'priority_household_ids': [house['id']], 'pause_for_review': True}
    review = client.post(root + '/agent/goal-review', headers=headers, json=payload)
    assert review.status_code == 200, review.text
    assert set(review.json()['contract']['resident_ids']) == set(house['resident_ids'])
    assert review.json()['contract']['priority_household_ids'] == [house['id']]
    invalid = client.post(root + '/agent/runs', headers=headers,
        json={**payload, 'request_id': 'house-scope-foreign', 'priority_household_ids': ['foreign-house']})
    assert invalid.status_code == 422
    assert client.get(root, headers=headers).json()['status'] == 'running'
    created = client.post(root + '/agent/runs', headers=headers,
                         json={**payload, 'goal_review_fingerprint': review.json()['fingerprint']})
    assert created.status_code == 201, created.text
    assert set(created.json()['scope']['resident_ids']) == set(house['resident_ids'])
    assert client.post(root + '/agent/runs', headers=headers,
        json={**payload, 'goal_review_fingerprint': review.json()['fingerprint']}).json()['id'] == created.json()['id']


def test_priority_never_puts_unconfirmed_house_ahead_of_ready_escort():
    data = {'simulation': {'residents': [{'id': 'a'}, {'id': 'b'}], 'community': {'households': [
        {'id': 'unconfirmed', 'label': '301户', 'resident_ids': ['a'], 'notification_state': 'sent'},
        {'id': 'ready', 'label': '302户', 'resident_ids': ['b'], 'notification_state': 'confirmed'}]}}}
    groups = [{'id': 'one', 'resident_ids': ['a'], 'exit': 'south', 'label': '护送 · 1 人',
               'notification_household_id': 'unconfirmed', 'action': 'priority_assist'},
              {'id': 'two', 'resident_ids': ['b'], 'exit': 'south', 'label': '护送 · 1 人', 'action': 'priority_assist'}]
    before = deepcopy(groups)
    ordered = order_departures(groups, data, {'resident_ids': ['a', 'b'],
        'priority_household_ids': ['unconfirmed']}, {'south': {'a': {}, 'b': {}}})
    assert ordered[0]['resident_ids'] == ['b']
    assert ordered[1]['notification_household_id'] == 'unconfirmed'
    assert groups == before


@pytest.mark.parametrize('community_run', [{'population_profile': {
    'mobility_count': 3, 'direct_contact_count': 0, 'sleeping_count': 0,
}}], indirect=True)
def test_model_computes_new_candidate_then_approval_executes_saved_order(community_run, monkeypatch):
    client, headers, root, data, _, _, _ = community_run
    for house in data['simulation']['community']['households']:
        for action in ('household_notified', 'household_confirmed'):
            response = client.post(root + '/participant-actions', headers=headers, json={
                'role': '物业/网格员', 'name': '接应协调员', 'action': action, 'household_id': house['id'],
                'channel': 'phone', 'message': '已电话联系本户并核对收到通知'})
            assert response.status_code == 200, response.text
    monkeypatch.setattr('app.services.agent_tool_planning.provider_status', lambda _: {'configured': True})
    calls = []
    def model(messages, tools, **kwargs):
        index = len(calls)
        calls.append(deepcopy(messages))
        if index < 4:
            name, args = ['observe_scene', 'search_knowledge', 'assess_knowledge', 'compare_candidates'][index], {}
        elif index == 4:
            observed = json.loads(next(m['content'] for m in messages if m['role'] == 'tool'))
            compare = json.loads(messages[-1]['content'])
            source = next(c for c in compare['candidates'] if c['can_apply'])
            name, args = 'evaluate_household_order', {'candidate_id': source['id'],
                'household_order': [h['id'] for h in reversed(observed['households'])]}
        elif index == 5:
            computed = json.loads(messages[-1]['content'])
            assert 'id' in computed, computed
            name, args = 'inspect_candidate', {'candidate_id': computed['id']}
        else:
            inspected = json.loads(messages[-1]['content'])
            name, args = 'recommend_candidate', {'candidate_id': inspected['candidate_id'],
                'explanation': '按当前真实住户重排接应顺序，保留通知和岗位条件，等待组织者批准。', 'citations': []}
        return {'role': 'assistant', 'tool_calls': [{'id': f'call-{index}', 'type': 'function',
                'function': {'name': name, 'arguments': args}}]}
    monkeypatch.setattr('app.services.agent_tool_planning.call_tools', model)
    payload = {'request_id': 'model-household-order-001', 'goal': '疏散居民并护送重点人员',
               'pause_for_review': True, 'use_model': True}
    review = client.post(root + '/agent/goal-review', headers=headers, json=payload).json()
    response = client.post(root + '/agent/runs', headers=headers,
        json={**payload, 'goal_review_fingerprint': review['fingerprint']})
    assert response.status_code == 201, response.text
    plan = response.json()
    assert len(calls) == 7, calls[-1][-1]['content'] if calls else plan['planning']
    generated = next(c for c in plan['candidates'] if c['id'].startswith('model-order-'))
    assert generated['draft_validation']['valid']
    assert generated['household_schedule']['origin'] == 'model_proposed'
    assert plan['planning']['recommended_candidate_id'] == generated['id']
    assert any(check['candidate_id'] == generated['id'] and check['valid'] for check in plan['planning']['checks'])
    original = next(c for c in plan['candidates'] if c['id'] == generated['household_schedule']['baseline_candidate_id'])
    assert [(p['id'], p['exit']) for p in generated['assignments']] == [(p['id'], p['exit']) for p in original['assignments']]
    reread = client.get(root + '/agent/runs', headers=headers).json()['runs'][0]
    assert any(c['id'] == generated['id'] for c in reread['candidates'])
    approved = client.post(root + '/agent/runs/' + plan['id'] + '/actions', headers=headers,
        json={'action': 'approve', 'revision': plan['revision'], 'candidate_id': generated['id']})
    assert approved.status_code == 200, approved.text
    assert approved.json()['decision']['household_schedule']['origin'] == 'model_proposed'
    assert approved.json()['decision']['forecast_schedule'] == generated['forecast_schedule']
    assert [s['resident_ids'] for s in approved.json()['steps'] if s['kind'] == 'residents.assign'] == [
        s['resident_ids'] for s in generated['groups'] if s.get('action') in {'evacuate', 'priority_assist'}]
