from app.evaluation.knowledge import evaluate
from app.services.knowledge_ranking import matching_phrases
from test_knowledge import login


def test_fixed_corpus_retrieves_expected_sources_and_abstains_from_unrelated_questions():
    result = evaluate()
    assert result['case_count'] == 22
    assert result['hit_at_3'] == 1, [case for case in result['cases'] if case['expected'] and (case['rank'] is None or case['rank'] > 3)]
    assert result['negative_empty_rate'] == 1, [case for case in result['cases'] if not case['expected'] and case['retrieved']]


def test_alias_questions_and_match_provenance_survive_retrieval_history(client):
    headers = login(client)
    client.get('/api/v1/knowledge/documents', headers=headers)
    for question in ['煤气漏了怎么办', '电动车在楼梯间停放']:
        response = client.post('/api/v1/knowledge/search', headers=headers, json={'query': question}).json()
        assert response['hits'], question
        hit = response['hits'][0]
        assert hit['match']['method'] == 'keyword'
        assert hit['match']['ranking_revision'] == 'bm25-rrf-v4'
        assert hit['match']['terms'] or hit['match']['expanded_terms']
        stored = client.get('/api/v1/knowledge/retrievals/' + response['retrieval_id'], headers=headers).json()
        assert stored['hits'][0]['match'] == hit['match']
    response = client.post('/api/v1/knowledge/search', headers=headers, json={'query': '小区附近有什么餐厅推荐？'}).json()
    assert response['hits'] == []
    assert '未找到足够匹配' in response['notice']


def test_match_labels_rejoin_adjacent_terms_without_inventing_phrases():
    assert matching_phrases('燃气泄漏与房门', {'燃气', '气泄', '泄漏', '房门'}) == ['燃气泄漏', '房门']


def test_community_colloquial_queries_use_responsibility_context_without_unrelated_expansion(client):
    headers = login(client)
    client.get('/api/v1/knowledge/documents', headers=headers)
    cases = [
        ('撤离时轮椅住户怎么接应？', 'builtin-family-priority-assistance-01'),
        ('老人听不见通知，怎么让他知道撤离安排？', 'builtin-family-priority-assistance-01'),
        ('集合点居民人数不齐，怎么复核？', 'builtin-assembly-accountability-case-01'),
        ('机器人喇叭没响，到了就算广播完成吗？', 'builtin-platform-charging-01'),
        ('通道受阻，未完成的安排怎么调整？', 'builtin-platform-revision-01'),
    ]
    for query, expected in cases:
        response = client.post('/api/v1/knowledge/search', headers=headers, json={'query': query})
        assert response.status_code == 200, response.text
        hits = response.json()['hits']
        assert expected in [hit['document_id'] for hit in hits[:3]], (query, hits)
        assert any(hit['match']['expanded_terms'] for hit in hits)
    for query in ('小车的轮毂改装应该怎么选？', '在空地给餐厅核对菜单', '路封了以后怎样订外卖？'):
        response = client.post('/api/v1/knowledge/search', headers=headers, json={'query': query})
        assert response.status_code == 200, response.text
        assert response.json()['hits'] == [], (query, response.json()['hits'])
