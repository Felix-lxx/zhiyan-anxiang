"""Evaluate retrieval against the shipped corpus using a fresh in-memory store."""
import argparse
import json
import hashlib
from pathlib import Path
from statistics import median
from time import perf_counter

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models.domain  # noqa: F401
import app.models.knowledge  # noqa: F401
import app.models.operations  # noqa: F401
import app.models.agent  # noqa: F401
import app.models.auth  # noqa: F401
import app.models.account  # noqa: F401
import app.models.tasks  # noqa: F401
from app.core.database import Base
from app.services.knowledge import retrieve, seed_knowledge


def evaluate(case_paths=None, *, semantic=False):
    paths = [Path(p) for p in case_paths] if case_paths else [Path(__file__).parents[2] / 'evaluation' / 'knowledge_cases.json']
    raw_cases = [path.read_bytes() for path in paths]
    cases = [case for raw in raw_cases for case in json.loads(raw)]
    if not cases or any(not isinstance(c, dict) or not isinstance(c.get('query'), str)
            or not isinstance(c.get('scenario'), str) or not isinstance(c.get('expected'), list) for c in cases):
        raise ValueError('评估集必须包含有效query、scenario和expected，且不能为空。')
    signatures = [(c['query'], c['scenario']) for c in cases]
    if len(set(signatures)) != len(signatures):
        raise ValueError('评估集包含重复问题与案例，不能重复计数。')
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    results = []
    try:
        with Session(engine) as session:
            seed_knowledge(session)
            model_identity = None
            if semantic:
                from app.core.config import get_settings
                from app.services import knowledge_vectors
                from app.services.local_knowledge_vectors import passage_text
                from app.models.knowledge import KnowledgeChunk, KnowledgeVersion, KnowledgeDocument
                if get_settings().knowledge_embedding_provider != 'local' or not knowledge_vectors.configured():
                    raise ValueError('混合评估要求已准备的本地中文模型，不自动下载或调用收费向量服务。')
                model_identity = knowledge_vectors.index_identity()
                rows = list(session.execute(select(KnowledgeChunk, KnowledgeVersion, KnowledgeDocument).join(
                    KnowledgeVersion, KnowledgeChunk.version_id == KnowledgeVersion.id).join(
                    KnowledgeDocument, KnowledgeVersion.document_id == KnowledgeDocument.id).where(
                    KnowledgeVersion.status == 'published', KnowledgeDocument.builtin.is_(True))))
                for start in range(0, len(rows), 16):
                    batch = rows[start:start + 16]
                    vectors = knowledge_vectors.embed([passage_text(doc.title, chunk.content) for chunk, _, doc in batch])
                    for (chunk, version, _), vector in zip(batch, vectors):
                        chunk.vector, version.embedding_model = vector, model_identity
                session.flush()
            for case in cases:
                start = perf_counter()
                response = retrieve(session, 'retrieval-evaluation', case['query'], scenario=case['scenario'], semantic=semantic)
                elapsed = (perf_counter() - start) * 1000
                ids = [hit['document_id'] for hit in response['hits']]
                rank = next((index + 1 for index, identifier in enumerate(ids) if identifier in case['expected']), None)
                results.append({**case, 'retrieved': ids, 'rank': rank, 'method': response['method'],
                                'latency_ms': round(elapsed, 3)})
        positive = [item for item in results if item['expected']]
        negative = [item for item in results if not item['expected']]
        catalog = Path(__file__).parents[1] / 'data' / 'fire_knowledge.json'
        return {'corpus': 'shipped builtins only', 'corpus_hash': hashlib.sha256(catalog.read_bytes()).hexdigest(),
                'case_hash': hashlib.sha256(b'\n'.join(raw_cases)).hexdigest(),
                'case_files': [path.name for path in paths], 'scope': 'retrieval_only',
                'semantic_service': semantic, 'embedding_identity': model_identity,
                'semantic_fallbacks': sum(semantic and item['method'] != 'hybrid' for item in results), 'case_count': len(cases),
                'positive_count': len(positive), 'negative_count': len(negative),
                'hit_at_3': round(sum(item['rank'] is not None and item['rank'] <= 3 for item in positive) / len(positive), 4) if positive else None,
                'mrr_at_5': round(sum(1 / item['rank'] if item['rank'] else 0 for item in positive) / len(positive), 4) if positive else None,
                'negative_empty_rate': round(sum(not item['retrieved'] for item in negative) / len(negative), 4) if negative else None,
                'median_local_ms': round(median(item['latency_ms'] for item in results), 3), 'cases': results}
    finally:
        engine.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--cases', nargs='+', type=Path, help='One or more versioned evaluation sets; duplicates are rejected.')
    parser.add_argument('--mode', choices=['keyword', 'hybrid', 'compare'], default='keyword')
    args = parser.parse_args()
    result = ({'mode': 'compare', 'keyword': evaluate(args.cases), 'hybrid': evaluate(args.cases, semantic=True)}
              if args.mode == 'compare' else evaluate(args.cases, semantic=args.mode == 'hybrid'))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    summary = ({key: {k: v for k, v in value.items() if k != 'cases'} if isinstance(value, dict) else value
                for key, value in result.items()} if args.mode == 'compare' else
               {key: value for key, value in result.items() if key != 'cases'})
    print(json.dumps(summary, ensure_ascii=False))
