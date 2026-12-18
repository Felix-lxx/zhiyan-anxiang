from copy import deepcopy

import pytest

from app.schemas.agent import PlanAction
from app.services.agent_contract import rank_candidate
from app.services.community_priorities import responsibility_view
from test_exercise_world import exercise
from test_community_training import community_run


def test_goal_review_is_read_only_and_confirmation_keeps_broadcast_on_retry(exercise):
    client, headers, _, root, _, _, _, tick, _ = exercise
    before = tick(0)
    person = next(p for p in before['simulation']['residents'] if not p['vulnerable'])
    payload = {'request_id': 'review-broadcast-001', 'goal': '疏散选中居民，安排机器人到位广播',
               'resident_ids': [person['id']], 'include_case_tasks': True, 'pause_for_review': True}
    response = client.post(root + '/agent/goal-review', headers=headers, json=payload)
    assert response.status_code == 200, response.text
    review = response.json()
    assert review['scope']['robot_broadcast'] is True
    assert review['summary']['total'] == 1
    after = tick(0)
    assert after['status'] == before['status']
    assert after['latest_event_sequence'] == before['latest_event_sequence']
    assert client.get(root + '/agent/runs', headers=headers).json()['runs'] == []
    payload['goal_review_fingerprint'] = review['fingerprint']
    created = client.post(root + '/agent/runs', headers=headers, json=payload)
    assert created.status_code == 201, created.text
    plan = created.json()
    assert plan['scope']['robot_broadcast'] is True
    assert plan['scope']['goal_contract']['resident_ids'] == [person['id']]
    retried = client.post(root + '/agent/runs', headers=headers, json=payload)
    assert retried.status_code == 201, retried.text
    assert retried.json()['id'] == plan['id']


def test_changed_goal_contract_rejects_without_committed_pause_or_plan(exercise):
    client, headers, _, root, _, _, _, tick, _ = exercise
    data = tick(0)
    payload = {'request_id': 'review-change-001', 'goal': '疏散选中居民并降低暴露',
               'resident_ids': [data['simulation']['residents'][0]['id']], 'pause_for_review': True}
    review = client.post(root + '/agent/goal-review', headers=headers, json=payload).json()
    payload.update(goal_review_fingerprint=review['fingerprint'], forbidden_exits=['north'])
    assert client.patch(root + '/state', headers=headers, json={'action': 'start'}).status_code == 200
    response = client.post(root + '/agent/runs', headers=headers, json=payload)
    assert response.status_code == 409, response.text
    assert client.get(root, headers=headers).json()['status'] == 'running'
    assert client.get(root + '/agent/runs', headers=headers).json()['runs'] == []
    assert client.post(root + '/agent/goal-review', json=payload).status_code == 401


def test_planning_semantic_retrieval_requires_explicit_authorization(exercise, monkeypatch):
    client, headers, _, root, _, _, _, tick, _ = exercise
    data = tick(0)
    calls = []
    def vectors(query, rows):
        calls.append(query)
        return {}, 'keyword', '本次使用隔离的向量协议检查。'
    monkeypatch.setattr('app.services.knowledge_vectors.query_vectors', vectors)
    payload = {'request_id': 'review-semantic-001', 'goal': '疏散目标居民',
               'resident_ids': [data['simulation']['residents'][0]['id']], 'semantic_retrieval': True}
    review = client.post(root + '/agent/goal-review', headers=headers, json=payload).json()
    assert calls == []
    payload['goal_review_fingerprint'] = review['fingerprint']
    response = client.post(root + '/agent/runs', headers=headers, json=payload)
    assert response.status_code == 201, response.text
    assert calls == [payload['goal']]
    with pytest.raises(ValueError):
        PlanAction(action='approve', revision=1, semantic_retrieval=True)


def test_responsibility_projection_keeps_notice_and_arrival_evidence_separate():
    data = {'elapsed_seconds': 12, 'tasks': [{'id': 'task', 'title': '断气核验', 'status': 'executing',
            'can_report': True}], 'simulation': {
        'residents': [{'id': 'a', 'vulnerable': True, 'status': 'waiting'},
                      {'id': 'b', 'status': 'evacuated', 'counted': False}],
        'community': {'households': [{'id': 'h', 'resident_ids': ['a'], 'notification_state': 'sent',
                                    'direct_contact_required': True}]},
        'environment': {'response_staff': [{'id': 's1', 'state': 'task'}, {'id': 's2', 'state': 'available'}]}}}
    before = deepcopy(data)
    view = responsibility_view(data)
    assert view['counts']['unconfirmed'] == view['counts']['direct_contact'] == 1
    assert view['counts']['assistance'] == view['counts']['uncounted'] == 1
    assert view['counts']['staff_available'] == 1
    assert view['issues'][0]['target_id'] == 'task'
    scoped = responsibility_view(data, ['b'])
    assert scoped['counts']['households'] == scoped['counts']['assistance'] == 0
    assert data == before


def test_low_exposure_uses_actual_cumulative_dose_to_break_threshold_count_ties():
    lower = {'can_apply': True, 'metrics': {'score': 80, 'exposed': 1, 'cumulative_exposure': 7,
             'arrived': 3, 'queue_seconds': 12}}
    higher = deepcopy(lower)
    higher['metrics'].update(cumulative_exposure=14, queue_seconds=0)
    assert rank_candidate(lower, 'low_exposure') < rank_candidate(higher, 'low_exposure')
    assert rank_candidate(lower, 'balanced') < rank_candidate(higher, 'balanced')


def test_new_optional_fields_preserve_existing_request_idempotency_digest():
    import hashlib
    import json
    from app.api.routes.agent import request_fingerprint
    from app.schemas.agent import GoalCreate
    request = GoalCreate(request_id='legacy-request-001', goal='疏散居民')
    # Freeze the original wire format independently of newly added optional fields.
    legacy = request.model_dump(include={'goal','building_id','resident_ids','priority_assist','robot_broadcast',
                                         'use_model','floors','objective','forbidden_exits','pause_for_review',
                                         'include_case_tasks'})
    expected = hashlib.sha256(json.dumps(legacy, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    assert request_fingerprint(request) == expected


def test_household_report_updates_shared_gaps_only_after_real_confirmation(community_run):
    client, headers, root, data, _, _, _ = community_run
    house = next(h for h in data['simulation']['community']['households'] if h['direct_contact_required'])
    before = client.get(root + '/agent/runs', headers=headers).json()['responsibilities']
    def report(action):
        return client.post(root + '/participant-actions', headers=headers, json={
            'role': '物业/网格员', 'action': action, 'channel': 'phone', 'household_id': house['id'],
            'message': '电话联系本户居民并记录收到通知的现场回执'})
    assert report('household_notified').status_code == 200
    sent = client.get(root + '/agent/runs', headers=headers).json()['responsibilities']
    assert sent['counts']['unconfirmed'] == before['counts']['unconfirmed']
    assert report('household_confirmed').status_code == 200
    received = client.get(root + '/agent/runs', headers=headers).json()['responsibilities']
    assert received['counts']['unconfirmed'] == before['counts']['unconfirmed'] - 1
    assert received['counts']['direct_contact'] == before['counts']['direct_contact'] - 1
