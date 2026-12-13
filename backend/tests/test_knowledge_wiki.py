from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import delete, event, func, select

from app.api.routes import operations
from app.api.routes.auth import get_current_identity
from app.evaluation.knowledge import evaluate
from app.main import app
from app.models.knowledge import KnowledgeChunk, KnowledgeTerm, KnowledgeVersion
from app.services.knowledge import seed_knowledge
from app.services.knowledge_index import catalog
from app.services.knowledge_ingestion import chunks
from test_knowledge import login, publish


ROOT = '/api/v1/knowledge'


def test_topic_catalog_and_expansion_questions(client):
    items = catalog()
    assert len(items) == len({v['title'] for v in items.values()}) == 66
    assert all(item['related'] and set(item['related']) <= items.keys() - {key} for key, item in items.items())
    headers = login(client)
    page = client.get(ROOT+'/documents', headers=headers).json()
    assert sum(page['topics'].values()) == 66 and len(page['topics']) == 9
    status = client.get(ROOT+'/status', headers=headers).json()
    assert status['indexed_chunks'] == 116 and status['builtin_count'] == 66
    match = client.get(ROOT+'/documents', params={'topic':'知识维护','title':'rrf'}, headers=headers).json()
    assert [doc['id'] for doc in match['items']] == ['builtin-guide-retrieve']
    result = evaluate([Path(__file__).parents[1]/'evaluation'/'wiki_cases.json'])
    assert result['case_count'] == 50 and result['hit_at_3'] == 1


def test_links_follow_visible_publication_and_preserve_historical_text(client):
    headers = login(client)
    client.get(ROOT+'/documents', headers=headers)
    target = client.get(ROOT+'/documents/builtin-guide-phone', headers=headers).json()

    def links(doc, **scope):
        res = client.get(ROOT+'/documents/'+doc['id']+'/wiki', headers=headers,
            params={'version_id':doc['versions'][0]['id'], **scope})
        assert res.status_code == 200, res.text
        return res.json()

    def referenced(doc, **scope):
        return any(other['id'] == doc['id'] for other in links(target, **scope)['backlinks'])

    payload = {'title':'青藤住户通知', 'scenario':'kitchen_fire',
               'content':f"## 电话回执\n请检查本户的联系情况，参阅 [[{target['title']}]] 和 [[未发布页面]]。"}
    doc = client.post(ROOT+'/documents', headers=headers, json=payload).json()
    assert links(doc)['links'][0]['version_id'] == target['versions'][0]['id']
    assert links(doc)['unresolved'] == ['未发布页面']
    assert not referenced(doc)
    publish(client, headers, doc)
    assert referenced(doc) and not referenced(doc, scenario='charging_shed')
    app.dependency_overrides[get_current_identity] = lambda: SimpleNamespace(username='outsider', role_codes=())
    try:
        assert not referenced(doc)
        assert client.get(ROOT+'/documents/'+doc['id']+'/wiki', headers=headers,
            params={'version_id':doc['versions'][0]['id']}).status_code == 404
    finally:
        app.dependency_overrides.pop(get_current_identity)
    payload['content'] = '新版只记录行动岗位与人员的核对时间，本轮不包含电话回执的链接。'
    new = client.post(ROOT+'/documents/'+doc['id']+'/versions', headers=headers, json=payload).json()
    assert referenced(doc)
    publish(client, headers, new)
    assert not referenced(doc) and links(doc)['links'] and not links(new)['links']


def test_ambiguous_and_expired_targets_do_not_create_false_links(client):
    headers = login(client)
    def create(title, content):
        return client.post(ROOT+'/documents', headers=headers, json={'title':title,'content':content}).json()
    text = '这是仅限本次训练的准备材料，发布之后才可从其他页面链接过来。'
    first = publish(client, headers, create('临时预案', text))
    second = publish(client, headers, create('临时预案', text))
    source = create('核对来源', text+'参阅 [[临时预案]]。')
    def links():
        return client.get(ROOT+'/documents/'+source['id']+'/wiki', headers=headers,
            params={'version_id':source['versions'][0]['id']}).json()
    assert not links()['links'] and links()['unresolved'] == ['临时预案']
    with operations.SessionLocal() as db:
        db.get(KnowledgeVersion, first['versions'][0]['id']).valid_until = datetime.now(UTC)-timedelta(hours=1)
        db.commit()
    assert [item['id'] for item in links()['links']] == [second['id']]


def test_semantic_boundaries_preserve_pages_sections_conditions_and_topics():
    a = '到户核查需要先核对住户的通知方式，等待电话回执。' * 3
    b = '供水中断后核查水源编号、车辆部署点及水带路径。'
    parts = chunks([('PDF 第 4 页', '## 住户通知\n'+a+'\n\n'+b+'\n## 确认\n本次报告待确认。')])
    assert len(parts) == 3
    assert all('PDF 第 4 页' in name for name, _ in parts)
    assert a in parts[0][1] and b == parts[1][1] and '确认' in parts[2][0]
    assert len(chunks([('正文', a+'\n\n否则需要等待，不能直接登记成功。')])) == 1


def test_old_immutable_chunk_backfills_once_and_keywords_never_read_vectors(client):
    headers = login(client)
    client.get(ROOT+'/documents', headers=headers)
    with operations.SessionLocal() as db:
        chunk = db.scalar(select(KnowledgeChunk))
        before = chunk.id, chunk.content_hash, chunk.content
        db.execute(delete(KnowledgeTerm).where(KnowledgeTerm.chunk_id == chunk.id))
        chunk.token_count = None
        db.commit()
        for _ in range(2):
            seed_knowledge(db)
            assert (chunk.id, chunk.content_hash, chunk.content) == before
            assert db.scalar(select(func.sum(KnowledgeTerm.frequency))
                .where(KnowledgeTerm.chunk_id == chunk.id)) == chunk.token_count > 0
        engine = db.get_bind()
    queries = []
    def capture(_conn, _cursor, statement, *_):
        queries.append(statement)
    event.listen(engine, 'before_cursor_execute', capture)
    try:
        response = client.post(ROOT+'/search', headers=headers, json={'query':'路口路段连接'}).json()
    finally:
        event.remove(engine, 'before_cursor_execute', capture)
    assert response['hits'] and any('knowledge_terms' in sql for sql in queries)
    assert not any('knowledge_chunks.vector' in sql or 'knowledge_versions.pages' in sql for sql in queries)


def test_rrf_ranks_are_reproducible_and_old_2000_chunk_limit_is_gone(client, monkeypatch):
    headers = login(client)
    text = '\n'.join(f'## 区域{i}\n值守记录编号 ZY{i}。' for i in range(2002))
    doc = client.post(ROOT+'/documents', headers=headers, json={'title':'岗位清单','content':text}).json()
    publish(client, headers, doc)
    chunks = doc['versions'][0]['chunks']
    assert len(chunks) == 2002
    scores = {chunks[1]['id']:.95, chunks[-1]['id']:.8}
    monkeypatch.setattr('app.services.knowledge_vectors.query_vectors', lambda *args:(scores,'hybrid',''))
    payload = {'query':'ZY2001', 'semantic':True}
    result = client.post(ROOT+'/search', headers=headers, json=payload).json()
    hit = result['hits'][0]
    assert hit['chunk_id'] == chunks[-1]['id']
    match = hit['match']
    assert (match['keyword_rank'], match['semantic_rank'], match['rrf_k']) == (1, 2, 60)
    assert match['rrf_score'] == pytest.approx(1/61 + 1/62)
    assert result['hits'][1]['match']['method'] == 'semantic'
