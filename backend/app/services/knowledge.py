"""Knowledge lifecycle, access-controlled retrieval and immutable citation snapshots."""
from collections import Counter
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer

from app.models.domain import Community
from app.models.knowledge import KnowledgeDocument, KnowledgeVersion, KnowledgeChunk, KnowledgeRetrieval
from app.services.knowledge_ingestion import chunks, digest
from app.services.knowledge_ranking import community_intent, rank_chunks
from app.services.knowledge_index import active, backfill, catalog, index_chunks, index_links, visible


def require_community(session: Session, community_id: str | None, owner: str):
    if community_id:
        community = session.get(Community, community_id)
        if not community or community.owner.username != owner:
            raise HTTPException(404, '未找到该社区。')


def allowed(document: KnowledgeDocument, owner: str) -> bool:
    return document.builtin or document.owner == owner


def require_document(session: Session, document_id: str, owner: str, write=False):
    document = session.get(KnowledgeDocument, document_id)
    if not document or not allowed(document, owner):
        raise HTTPException(404, '未找到该知识资料。')
    if write and (document.builtin or document.owner != owner):
        raise HTTPException(403, '内置资料只读，请复制为自己的资料后修改。')
    return document


def add_version(session, document, pages, filename='', extraction='text', failure='', valid_until=None):
    previous = session.scalar(select(KnowledgeVersion).where(KnowledgeVersion.document_id == document.id)
                              .order_by(KnowledgeVersion.number.desc()))
    version = KnowledgeVersion(document_id=document.id, number=(previous.number + 1 if previous else 1),
        status='failed' if failure else 'draft', filename=filename, extraction=extraction,
        pages=pages,
        valid_until=valid_until,
        content_hash=digest('\n'.join(text for _, text in pages)), failure=failure)
    session.add(version)
    session.flush()
    # Existing short curated summaries are single authored units with inline provenance.
    parts = chunks(pages)
    if extraction == 'curated_summary' and len(pages) == 1 and '## ' not in pages[0][1] and len(pages[0][1]) <= 700:
        parts = [(pages[0][0] + ' · 段 1', pages[0][1])]
    segments = [KnowledgeChunk(version_id=version.id, ordinal=n, anchor=anchor, content=text, content_hash=digest(text))
                for n, (anchor, text) in enumerate(parts, 1)]
    session.add_all(segments)
    session.flush()
    index_chunks(session, [(chunk, document.title) for chunk in segments])
    index_links(session, version)
    session.flush()
    return version


def seed_knowledge(session: Session):
    items = catalog()
    existing = set(session.scalars(select(KnowledgeDocument.id).where(KnowledgeDocument.id.in_(items.keys()))))
    for item in items.values():
        if item['id'] in existing:
            continue
        try:
            with session.begin_nested():
                document = KnowledgeDocument(id=item['id'], title=item['title'], category=item['category'],
                    scenario=item['scenario'], source_url=item['source_url'], publisher=item['publisher'], builtin=True)
                session.add(document)
                session.flush()
                content = item['content']
                if item.get('scope'):
                    # Source provenance belongs to the immutable version, so pinned
                    # citations keep their original scope and verification date.
                    content = (f"原资料：{item['source_title']}\n发布日期：{item['published_at']}\n"
                               f"来源：{item['source_url']}\n资料核对日期：{item['verified_at']}\n"
                               f"适用范围：{item['scope']}\n\n{content}")
                version = add_version(session, document, [('编写摘要／训练说明', content)], extraction='curated_summary')
                version.status = 'published'
                version.reviewer = '项目内置资料整理'
                version.reviewed_at = datetime.fromisoformat(item.get('verified_at', '2026-11-02')).replace(tzinfo=UTC)
        except IntegrityError:
            if not session.get(KnowledgeDocument, item['id']):
                raise
    backfill(session)
    session.commit()


def document_payload(session, document, detail=False, versions=None):
    if versions is None:
        versions = list(session.scalars(select(KnowledgeVersion).where(KnowledgeVersion.document_id == document.id)
                                        .order_by(KnowledgeVersion.number.desc())))
    value = {'id': document.id, 'title': document.title, 'category': document.category,
             'scenario': document.scenario, 'source_url': document.source_url, 'publisher': document.publisher,
             'community_id': document.community_id, 'builtin': document.builtin, 'versions': [],
             'topic': catalog().get(document.id, {}).get('topic', '其他资料' if document.builtin else '我的资料')}
    if detail and document.category == 'experience':
        from app.services.training_archive import experience_sources
        source = experience_sources(session, [document.id]).get(document.id)
        if source:
            value['experience'] = source
    segments = {}
    if detail:
        for row in session.scalars(select(KnowledgeChunk).options(defer(KnowledgeChunk.vector))
                .join(KnowledgeVersion).where(KnowledgeVersion.document_id == document.id)
                .order_by(KnowledgeChunk.ordinal)):
            segments.setdefault(row.version_id, []).append(row)
    for version in versions:
        data = {key: getattr(version, key) for key in ('id', 'number', 'status', 'filename', 'extraction',
            'failure', 'reviewer', 'reviewed_at', 'embedding_model', 'content_hash', 'created_at', 'valid_until')}
        expiry = version.valid_until
        expired = expiry is not None and expiry.replace(tzinfo=expiry.tzinfo or UTC) <= datetime.now(UTC)
        data['effective_status'] = 'expired' if version.status == 'published' and expired else version.status
        if detail:
            data['text'] = '\n\n'.join(text for _, text in version.pages)
            data['chunks'] = [{'id': c.id, 'anchor': c.anchor, 'content': c.content, 'content_hash': c.content_hash}
                for c in segments.get(version.id, [])]
        value['versions'].append(data)
    return value


def retrieve(session: Session, owner: str, query: str, *, community_id=None, scenario='all',
             drill_id=None, semantic=False, limit=5, situation=None, context_terms=()):
    require_community(session, community_id, owner)
    scope = select(KnowledgeChunk.id).select_from(KnowledgeChunk).join(
        KnowledgeVersion, KnowledgeChunk.version_id == KnowledgeVersion.id).join(
        KnowledgeDocument, KnowledgeVersion.document_id == KnowledgeDocument.id).where(
        *active(datetime.now(UTC)), *visible(owner, community_id, scenario))
    vectors, method, notice = {}, 'keyword', 'BM25 关键词检索，未调用语义向量服务。'
    if semantic:
        from app.services.knowledge_vectors import query_vectors

        def vector_rows(identity):
            return session.execute(scope.with_only_columns(KnowledgeChunk.id, KnowledgeChunk.vector)
                .where(KnowledgeVersion.embedding_model == identity))

        question = ' '.join(filter(None, [query, community_intent(query), *context_terms]))
        vectors, method, notice = query_vectors(question, vector_rows)
        if method == 'hybrid':
            notice += ' 采用 RRF 融合两路排名。'
    from app.core.config import get_settings
    settings = get_settings()
    threshold = settings.knowledge_embedding_local_min_similarity if settings.knowledge_embedding_provider == 'local' else .5
    ranked = rank_chunks(session, scope, query, vectors, context_terms=context_terms, vector_threshold=threshold)
    # Prefer distinct sources, then fill remaining slots with a second passage per document.
    selected, per_document = {}, Counter()
    for cap in (1, 2):
        for cid, did, match in ranked:
            if len(selected) >= limit:
                break
            if cid not in selected and per_document[did] < cap:
                selected[cid] = match
                per_document[did] += 1
    # Only hydrate final citations. Recheck publication and access after embedding.
    rows = {}
    if selected:
        statement = scope.with_only_columns(KnowledgeChunk, KnowledgeVersion, KnowledgeDocument).options(
            defer(KnowledgeChunk.vector), defer(KnowledgeVersion.pages)).where(
            KnowledgeChunk.id.in_(selected), *active(datetime.now(UTC)))
        rows = {row[0].id: row for row in session.execute(statement)}
    experience_ids = {document.id for _, _, document in rows.values() if document.category == 'experience'}
    from app.services.training_archive import experience_sources
    sources = experience_sources(session, experience_ids)
    from app.services.knowledge_applicability import assess_experience, assessment
    hits = []
    for cid, match in selected.items():
        if cid not in rows:
            continue
        chunk, version, document = rows[cid]
        hits.append({'id': f'K{len(hits) + 1}', 'document_id': document.id, 'version_id': version.id,
            'version': version.number, 'chunk_id': chunk.id, 'title': document.title, 'anchor': chunk.anchor,
            'content': chunk.content, 'content_hash': chunk.content_hash, 'source_url': document.source_url,
            'publisher': document.publisher, 'category': document.category, 'scenario': document.scenario, 'match': match})
        if document.category == 'experience':
            source = sources.get(document.id)
            if source:
                hits[-1]['experience'] = {key: source.get(key) for key in ('kind', 'archive_id', 'drill_name', 'result_kind', 'drill_id', 'run_id', 'revision', 'observed_at',
                    'population', 'predicted', 'actual', 'scene_version_id', 'intervention_count', 'parameters',
                    'forecast_engine_revision', 'observed_engine_revision')}
                hits[-1]['experience']['basis_hash'] = source['basis_hash']
            hits[-1]['applicability'] = assess_experience(source, situation)
        if len(hits) >= limit:
            break
    if not hits:
        notice += ' 未找到足够匹配的已发布资料，请补充具体设备、位置或处置事项。'
    record = KnowledgeRetrieval(owner=owner, community_id=community_id, drill_id=drill_id,
        query_hash=digest(query), method=method, notice=notice, hits=hits)
    session.add(record)
    session.flush()
    return {'retrieval_id': record.id, 'retrieved_at': record.created_at.isoformat(),
            'method': method, 'notice': notice, 'hits': hits, 'assessment': assessment(hits)}
