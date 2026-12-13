"""Prepare missing built-in vectors on the local CPU. Never upload or index user documents."""
import argparse
import json

from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.database import SessionLocal, initialize_schema
from app.models.knowledge import KnowledgeChunk as Chunk, KnowledgeDocument as Document, KnowledgeVersion as Version
from app.services import knowledge_vectors
from app.services.knowledge import seed_knowledge
from app.services.knowledge_index import catalog
from app.services.local_knowledge_vectors import passage_text


def index_builtins(session, *, force=False):
    if get_settings().knowledge_embedding_provider != 'local' or not knowledge_vectors.configured():
        raise ValueError('请先准备本地中文模型并启用 local，批量索引不会调用远程服务。')
    identity = knowledge_vectors.index_identity()
    query = (select(Chunk.id, Chunk.content, Version.id, Document.title)
             .join(Version, Version.id == Chunk.version_id).join(Document, Document.id == Version.document_id)
             .where(Document.builtin.is_(True), Document.id.in_(catalog().keys()), Version.status == 'published')
             .order_by(Document.id, Chunk.ordinal))
    if not force:
        query = query.where(Version.embedding_model.is_distinct_from(identity))
    rows = session.execute(query).all()
    session.rollback()
    version_ids = {row[2] for row in rows}
    if not version_ids:
        return {'versions': 0, 'chunks': 0, 'model': identity}
    updates = []
    for offset in range(0, len(rows), 16):
        batch = rows[offset:offset + 16]
        vectors = knowledge_vectors.embed([passage_text(title, text) for _, text, _, title in batch])
        updates.extend({'id': row[0], 'vector': knowledge_vectors.stored_vector(vector)} for row, vector in zip(batch, vectors, strict=True))
    versions = list(session.scalars(select(Version).where(Version.id.in_(version_ids),
        Version.status == 'published').with_for_update()))
    if len(versions) != len(version_ids) or identity != knowledge_vectors.index_identity():
        raise ValueError('索引期间模型或发布版本已变化，原索引未覆盖。')
    session.execute(update(Chunk), updates)
    for version in versions:
        version.embedding_model = identity
    session.commit()
    return {'versions': len(versions), 'chunks': len(rows), 'model': identity}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force', action='store_true', help='Rebuild even if the model identity is unchanged.')
    args = parser.parse_args()
    if not initialize_schema():
        raise RuntimeError('数据库连接失败。')
    with SessionLocal() as session:
        seed_knowledge(session)
        print(json.dumps(index_builtins(session, force=args.force)))
