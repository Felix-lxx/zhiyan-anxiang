from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.api.routes import operations
from app.api.routes.agent import knowledge_evaluator, _save_recommendation
from app.models.knowledge import KnowledgeRetrieval
from app.services.agent_knowledge import TaskKnowledgeQuery, merge_retrieval, resolve_target, targets
from app.services.agent_tool_planning import recommend
from test_agent_tool_planning import proposal, call
from test_exercise_world import exercise
from test_knowledge import publish


def request(target_id='house-1', **extra):
    return TaskKnowledgeQuery(query='听不清广播应如何联系住户', target_kind='household', target_id=target_id, **extra)


def result():
    return {'retrieval_id': 'retrieval-2', 'retrieved_at': '2026-12-03T00:00:00+00:00',
            'target': {'kind': 'household', 'id': 'house-1', 'label': '一单元301户'},
            'at_seconds': 10, 'event_sequence': 5, 'method': 'keyword', 'notice': '已检索发布资料',
            'hits': [{'id': 'K1', 'document_id': 'doc', 'version_id': 'version', 'chunk_id': 'chunk',
                      'content_hash': 'digest', 'title': '直接联系安排', 'content': '广播覆盖不是收到通知的回执。'}]}


def test_object_context_is_checked_against_scope_and_does_not_rewrite_facts():
    data = {'simulation': {'community': {'households': [
        {'id': 'house-1', 'resident_ids': ['r1'], 'direct_contact_required': True},
        {'id': 'house-2', 'resident_ids': ['r2']}]}},
        'tasks': [{'id': 'task-1', 'kind': 'gas_off', 'title': '燃气阀门处置'}]}
    before = deepcopy(data)
    scope = {'resident_ids': ['r1'], 'include_case_tasks': True}
    target, terms = resolve_target(data, scope, request())
    assert target['id'] == 'house-1' and '直接联系' in terms
    with pytest.raises(ValueError, match='UNKNOWN_TARGET'):
        resolve_target(data, scope, request('house-2'))
    task_request = TaskKnowledgeQuery(query='燃气处置前置条件', target_kind='task', target_id='task-1')
    assert resolve_target(data, scope, task_request)[1] == ['燃气切断']
    with pytest.raises(ValueError, match='UNKNOWN_TARGET'):
        resolve_target(data, {**scope, 'include_case_tasks': False}, task_request)
    assert data == before


def test_citations_keep_plan_identity_and_each_retrieval_mapping():
    original = {'hits': [{'id': 'K1', 'chunk_id': 'original', 'version_id': 'v1', 'content_hash': 'h1'}]}
    merged, search = merge_retrieval(original, result(), request())
    assert search['citation_ids'] == ['K2'] and search['citation_map'] == {'K1': 'K2'}
    repeated, again = merge_retrieval(merged, result(), request())
    assert len(repeated['hits']) == 2 and again['citation_ids'] == ['K2']
    assert len(original['hits']) == 1 and 'searches' not in original
    with pytest.raises(ValueError, match='EVIDENCE_LIMIT'):
        merge_retrieval({**merged, 'searches': [{}] * 8}, result(), request())


def test_model_search_requires_real_target_and_reassessment(monkeypatch):
    monkeypatch.setattr('app.services.agent_tool_planning.provider_status', lambda _: {'configured': True})
    source = proposal()
    source['responsibilities'] = {'households': [{'id': 'house-1', 'label': '一单元301户'}]}
    reads = [call(name)['tool_calls'][0] for name in ('observe_scene', 'search_knowledge', 'assess_knowledge', 'compare_candidates')]
    recommendation = {'candidate_id': 'candidate-1', 'explanation': '按资料核对通知回执，执行仍等待现场核验。 [K2]', 'citations': ['K2']}
    messages = iter([{'role': 'assistant', 'tool_calls': reads},
        call('search_task_knowledge', request('foreign-house').model_dump()),
        call('search_task_knowledge', request().model_dump()),
        call('recommend_candidate', recommendation), call('assess_knowledge'),
        call('recommend_candidate', recommendation)])
    monkeypatch.setattr('app.services.agent_tool_planning.call_tools', lambda *a, **k: next(messages))
    searches = []
    def search(query):
        searches.append(query)
        return result()
    report = recommend(source, True, search_task_knowledge=search)
    assert report['mode'] == 'model_tools' and len(searches) == 1
    assert report['knowledge_update']['hits'][-1]['id'] == 'K2'
    assert len([t for t in report['trace'] if t['status'] == 'rejected']) == 2
    assert source['knowledge']['hits'][0]['id'] == 'K1' and len(source['knowledge']['hits']) == 1


def test_new_incompatible_experience_is_masked_and_cannot_support_recommendation(monkeypatch):
    monkeypatch.setattr('app.services.agent_tool_planning.provider_status', lambda _: {'configured': True})
    source = proposal()
    source['responsibilities'] = {'households': [{'id': 'house-1', 'label': '301户'}]}
    found = result()
    found['hits'][0].update(category='experience', applicability={'status': 'different'},
                            content='另一场次节省99秒', experience={'gain': 99})
    reads = [call(name)['tool_calls'][0] for name in ('observe_scene', 'search_knowledge', 'assess_knowledge', 'compare_candidates')]
    messages = iter([{'role': 'assistant', 'tool_calls': reads},
        call('search_task_knowledge', request().model_dump()), call('assess_knowledge'),
        call('recommend_candidate', {'candidate_id': 'candidate-1', 'explanation': '采用另一场的节省结果。 [K2]', 'citations': ['K2']}),
        call('recommend_candidate', {'candidate_id': 'candidate-1', 'explanation': '经验条件有差异，本场仍按领域工具比较。', 'citations': []})])
    observed = []
    def respond(history, *args, **kwargs):
        observed.extend(m['content'] for m in history if m['role'] == 'tool')
        return next(messages)
    monkeypatch.setattr('app.services.agent_tool_planning.call_tools', respond)
    report = recommend(source, True, search_task_knowledge=lambda _: found)
    assert report['mode'] == 'model_tools' and not report['citations']
    assert report['knowledge_assessment']['excluded_citations'] == ['K2']
    assert not any('另一场次节省99秒' in text for text in observed)
    assert any(item['tool'] == 'recommend_candidate' and item['status'] == 'rejected' for item in report['trace'])


def test_task_search_uses_real_retrieval_and_survives_plan_reload(exercise):
    client, headers, demo, root, _, _, _, tick, _ = exercise
    snapshot = tick(0)
    person = snapshot['simulation']['residents'][0]['id']
    doc = client.post('/api/v1/knowledge/documents', headers=headers, json={
        'title': '本社区电源处置岗位依据', 'category': 'community_plan',
        'community_id': demo['community']['id'], 'scenario': 'charging_shed',
        'content': '切断充电棚电源由具备能力的值守岗位承担，先核对设备对象及安全接近条件，再报告实际处置结果。接收任务不表示已经断电。'}).json()
    publish(client, headers, doc)
    response = client.post(root+'/agent/runs', headers=headers, json={
        'request_id': 'task-knowledge-real-01', 'goal': '组织目标居民撤离并核验责任任务',
        'resident_ids': [person], 'include_case_tasks': True, 'use_model': False})
    assert response.status_code == 201, response.text
    plan = response.json()
    task = next(t for t in targets(plan) if t['kind'] == 'task')
    query = TaskKnowledgeQuery(query='切断充电棚电源由哪个岗位承担', target_kind='task', target_id=task['id'])
    identity = SimpleNamespace(username='admin')
    with operations.SessionLocal() as session:
        search = knowledge_evaluator(session, demo['drill_id'], plan, identity)
        found = search(query)
        assert not session.in_transaction(), 'No DB transaction while waiting for another model call'
        assert any(h['document_id'] == doc['id'] for h in found['hits'])
        evidence = session.get(KnowledgeRetrieval, found['retrieval_id'])
        assert evidence.owner == 'admin' and evidence.drill_id == demo['drill_id']
        session.rollback()
        merged, record = merge_retrieval(plan['knowledge'], found, query)
        report = {**plan['planning'], 'knowledge_update': merged, 'knowledge_searches': [record]}
        _save_recommendation(session, demo['drill_id'], plan['id'], plan['revision'], report, identity)
        with pytest.raises(ValueError, match='UNKNOWN_TARGET'):
            search(TaskKnowledgeQuery(query='任意资料', target_kind='task', target_id='foreign-task'))
        with pytest.raises(ValueError, match='RETRIEVAL_UNAVAILABLE'):
            knowledge_evaluator(session, demo['drill_id'], plan, SimpleNamespace(username='another-owner'))(query)
        stale = deepcopy(plan)
        stale['planning']['event_sequence'] -= 1
        with pytest.raises(ValueError, match='SCENE_CHANGED'):
            knowledge_evaluator(session, demo['drill_id'], stale, identity)(query)
        assert not session.in_transaction()
    restored = client.get(root+'/agent/runs', headers=headers).json()['runs'][0]
    assert restored['planning']['knowledge_searches'][0]['target']['id'] == task['id']
    hit = next(h for h in restored['knowledge']['hits'] if h['document_id'] == doc['id'])
    assert hit['chunk_id'] and hit['content_hash']
    assert client.get('/api/v1/knowledge/documents/'+doc['id'], headers=headers).status_code == 200
    # A discarded generated draft must not replace the old report's citation set.
    changed = deepcopy(restored['knowledge'])
    changed['notice'] = 'should-not-be-saved'
    report = {**deepcopy(restored['planning']), 'event_sequence': -1,
              'knowledge_update': changed, 'generated_candidates': [{'id': 'stale-draft'}]}
    with operations.SessionLocal() as session:
        saved = _save_recommendation(session, demo['drill_id'], plan['id'], plan['revision'], report, identity)
    assert saved['knowledge'] == restored['knowledge']
    assert not any(c['id'] == 'stale-draft' for c in saved['candidates'])
    assert '现场已变化' in saved['planning']['notice']
