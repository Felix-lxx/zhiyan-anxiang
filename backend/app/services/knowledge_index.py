"""Persistent Chinese BM25 postings, version-specific Wiki references and upgrade path."""
from collections import defaultdict
from datetime import UTC, datetime
from functools import lru_cache
import json
from pathlib import Path
import re

from sqlalchemy import insert, or_, select
from sqlalchemy.orm import defer

from app.models.knowledge import (KnowledgeChunk as Chunk, KnowledgeDocument as Document,
                                  KnowledgeTerm, KnowledgeVersion as Version, WikiReference)
from app.services.knowledge_ranking import terms


@lru_cache(maxsize=1)
def catalog():
    path = Path(__file__).parents[1] / 'data' / 'fire_knowledge.json'
    return {item['id']: item for item in json.loads(path.read_text(encoding='utf-8'))}


def index_chunks(session, rows):
    postings = []
    for chunk, title in rows:
        words = terms(title + ' ' + chunk.content)
        chunk.token_count = sum(words.values())
        postings.extend(dict(term=term, chunk_id=chunk.id, frequency=tf) for term, tf in words.items())
        if len(postings) >= 4000:
            session.execute(insert(KnowledgeTerm), postings)
            postings.clear()
    if postings:
        session.execute(insert(KnowledgeTerm), postings)


def index_links(session, version):
    titles = {title.strip() for _, text in version.pages
              for title in re.findall(r'\[\[([^\[\]\n]{2,200})\]\]', text) if title.strip()}
    if titles:
        session.execute(insert(WikiReference), [
            dict(version_id=version.id, target_title=title) for title in sorted(titles)])


def backfill(session):
    """Index old immutable chunks in place without changing IDs, hashes, vectors or text."""
    while True:
        rows = session.execute(select(Chunk, Document.title).options(defer(Chunk.vector))
            .join(Version, Version.id == Chunk.version_id).join(Document, Document.id == Version.document_id)
            .where(Chunk.token_count.is_(None)).order_by(Chunk.id).limit(200).with_for_update()).all()
        if not rows:
            break
        index_chunks(session, rows)
        first = [chunk.version_id for chunk, _ in rows if chunk.ordinal == 1]
        for version in session.scalars(select(Version).where(Version.id.in_(first))):
            index_links(session, version)
        session.flush()


def visible(owner, community_id, scenario):
    filters = [or_(Document.builtin.is_(True), Document.owner == owner),
               or_(Document.community_id.is_(None), Document.community_id == community_id)]
    if scenario != 'all':
        filters.append(Document.scenario.in_(['all', scenario]))
    return filters


def active(now):
    return [Version.status == 'published', or_(Version.valid_until.is_(None), Version.valid_until > now)]


def wiki_links(session, document, version_id, owner, community_id, scenario):
    """Resolve links against visible publications. Never guess which duplicate title was intended."""
    linked = set(catalog().get(document.id, {}).get('related', []))
    incoming = {key for key, item in catalog().items() if document.id in item.get('related', [])}
    targets = select(WikiReference.target_title).where(WikiReference.version_id == version_id)
    sources = select(WikiReference.version_id).where(WikiReference.target_title == document.title)
    pages = session.execute(select(Document.id, Document.title, Version.id).join(Version)
        .where(*visible(owner, community_id, scenario), *active(datetime.now(UTC)),
               or_(Document.id.in_(linked | incoming), Document.title == document.title,
                   Document.title.in_(targets), Version.id.in_(sources)))
        .order_by(Document.title, Document.id)).all()
    by_title, by_id = defaultdict(list), {}
    for did, title, vid in pages:
        by_title[title].append(did)
        by_id[did] = {'id': did, 'title': title, 'version_id': vid}

    unresolved = []
    for title in session.scalars(targets):
        if len(by_title[title]) == 1:
            linked.add(by_title[title][0])
        else:
            unresolved.append(title)

    if document.id not in by_id:
        incoming.clear()
    elif len(by_title[document.title]) == 1:
        incoming.update(session.scalars(select(Document.id).join(Version)
            .where(*visible(owner, community_id, scenario), *active(datetime.now(UTC)), Version.id.in_(sources))))
    return {'links': [page for key, page in by_id.items() if key != document.id and key in linked],
            'backlinks': [page for key, page in by_id.items() if key != document.id and key in incoming],
            'unresolved': sorted(unresolved)}
