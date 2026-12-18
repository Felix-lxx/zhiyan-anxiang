"""Bounded lexical ranking and transparent match evidence for published chunks."""
from collections import Counter, defaultdict
from hashlib import sha256
import math
import re

from sqlalchemy import func

from app.models.knowledge import KnowledgeChunk as Chunk, KnowledgeDocument as Document, KnowledgeTerm

RANKING_REVISION = 'bm25-rrf-v4'
RRF_K = 60
CHANNEL_LIMIT = 80
QUESTION_PHRASES = ('能不能', '为什么', '有什么', '有没有', '有多少', '告诉我', '请问', '如何', '怎么办', '怎么做', '怎么',
                    '怎样', '什么', '哪些', '是否', '能否', '可以', '需要', '应该', '目前', '现在', '处理', '附近', '推荐')
CONCEPTS = {
    '老人': '老年人 重点人员 护送', '残障': '行动不便 重点人员',
    '堵了': '堵塞 疏散通道 消防车道 封锁道路 重新规划',
    '改道': '封锁道路 重新规划 路线 调整', '充电棚': '电动自行车 充电',
    '烟雾': '烟气 躲火避烟', '关门': '房门 防火门 控烟',
    '煤气': '燃气 阀门', '机器人': '广播 到位 任务', '没到': '集合清点 失联',
}
OPERATIONS = ('改道', '封路', '核验', '任务', '预演', '批准', '语音', '得分', '计划', '接续', '广播')
LEXICAL_ALIASES = {'煤气': '燃气', '烟雾': '烟气', '电动车': '电动自行车', '残障': '行动不便'}


def community_intent(query):
    """Require paired scene cues before expanding colloquial responsibility terms.

    These terms guide retrieval only; they never assert a resident's actual
    condition or mark a notification, action or verification as completed.
    """
    concepts = []
    if any(word in query for word in ('听不清', '听不见', '听力受限')) and any(word in query for word in ('通知', '广播', '撤离')):
        concepts.append('直接联系 重点人员 住户通知')
    if any(word in query for word in ('走得慢', '走不动', '行动受限', '轮椅')) and any(word in query for word in ('撤离', '疏散', '接应', '照应')):
        concepts.append('行动不便 重点人员 护送 家庭陪同')
    if (any(word in query for word in ('空地', '集合点', '集合', '到场'))
            and any(word in query for word in ('名单', '人数', '没找着', '没齐', '未到', '不齐', '少了'))
            and any(word in query for word in ('大家', '人员', '住户', '居民', '有人', '家人'))):
        concepts.append('集合清点 人员核验 失联 核对名单 缺员上报')
    if any(word in query for word in ('小车', '机器人')) and any(word in query for word in ('扩音', '广播', '播音', '喇叭')):
        concepts.append('机器人 到位 广播 责任任务 核验')
    if (any(word in query for word in ('封死', '封路', '路封了', '通道受阻', '通道堵塞'))
            and any(word in query for word in ('剩余', '重新安排', '接着', '改道', '调整', '未完成'))):
        concepts.append('封路 重新规划 接续 剩余任务 保留现场')
    if any(word in query for word in ('堵了', '改道', '封路')) and any(word in query for word in ('路', '通道', '充电棚')):
        concepts.append('封锁道路 重新规划 路线 阻塞')
    return ' '.join(concepts)


def terms(text):
    text = text.lower()
    tokens = re.findall(r'[a-z0-9_]+', text)
    for phrase in re.findall(r'[\u4e00-\u9fff]+', text):
        tokens.extend(phrase[index:index + 2] for index in range(len(phrase) - 1))
    return Counter(t if len(t) <= 64 else sha256(t.encode()).hexdigest() for t in tokens)


def canonical_query(query):
    for phrase, replacement in LEXICAL_ALIASES.items():
        query = query.replace(phrase, replacement)
    return query


def query_terms(query):
    normalized = canonical_query(query)
    for phrase in QUESTION_PHRASES:
        normalized = normalized.replace(phrase, ' ')
    return terms(normalized)


def matching_phrases(text, matched):
    """Join adjacent matching bigrams for people reading the evidence."""
    phrases = []
    for part in re.findall(r'[\u4e00-\u9fff]+|[a-z0-9_]+', text.lower()):
        if re.fullmatch(r'[a-z0-9_]+', part):
            if part in matched:
                phrases.append(part)
            continue
        start = None
        for index in range(len(part)):
            if part[index:index + 2] in matched:
                if start is None:
                    start = index
            elif start is not None:
                phrases.append(part[start:index + 1])
                start = None
    return list(dict.fromkeys(phrases))


def rank_chunks(session, scope, query, vectors, *, context_terms=(), vector_threshold=.5):
    """Score only matching postings. Both channels use the same authorized chunk scope."""
    original = query_terms(query)
    intent_text = community_intent(query)
    intent = terms(intent_text)
    expansion = ' '.join([*(value for key, value in CONCEPTS.items() if key in query),
                          intent_text, *context_terms])
    expanded = terms(expansion)
    wanted = sorted(original.keys() | expanded.keys())
    size, average = session.execute(scope.with_only_columns(func.count(Chunk.id), func.avg(Chunk.token_count))).one()
    if not size:
        return []
    average = max(1.0, float(average or 0))
    frequency, matches, candidates = Counter(), defaultdict(dict), {}
    # Keep parameter counts below SQLite's bind limit even on long questions.
    for offset in range(0, len(wanted), 800):
        statement = scope.join(KnowledgeTerm, KnowledgeTerm.chunk_id == Chunk.id).where(
            KnowledgeTerm.term.in_(wanted[offset:offset+800])).with_only_columns(
            KnowledgeTerm.term, KnowledgeTerm.frequency, Chunk.id, Chunk.token_count,
            Document.id, Document.title, Document.category, Chunk.ordinal)
        for term, tf, cid, length, did, title, category, ordinal in session.execute(statement):
            matches[cid][term] = tf
            frequency[term] += 1
            candidates[cid] = (did, ordinal, title, category, length)
    operational = any(word in query for word in OPERATIONS) or '接续' in intent_text or '机器人' in intent_text
    lexical = {}
    for cid, words in matches.items():
        _, _, title, category, length = candidates[cid]
        direct = original.keys() & words.keys()
        aliases = (expanded.keys() - original.keys()) & words.keys()
        enough = direct and (len(original) == 1 or len(direct) >= 2 or aliases)
        enough = enough or (aliases and any(key in query and len(query.strip('？?。 ')) <= len(key)+2 for key in CONCEPTS))
        if not (enough or context_terms and aliases or len(intent.keys() & words.keys()) >= 3):
            continue
        score = 0.
        for term, tf in sorted(words.items()):
            weight = 1. if term in original else .6 if term in intent else .2
            idf = math.log(1 + (size - frequency[term] + .5) / (frequency[term] + .5))
            score += weight * (idf * tf * 2.2 / (tf + 1.2 * (.25 + .75 * length / average))
                               + (.6 if term in title.lower() else 0))
        if operational and category == 'platform_guide':
            score *= 1.35
        lexical[cid] = score

    semantic = {cid: similarity for cid, similarity in vectors.items() if similarity > vector_threshold}
    # Vector-only candidates need a stable tie-break independent of random chunk UUIDs.
    missing = list(semantic.keys() - candidates.keys())
    for offset in range(0, len(missing), 800):
        for cid, did, ordinal in session.execute(scope.with_only_columns(Chunk.id, Document.id, Chunk.ordinal)
                .where(Chunk.id.in_(missing[offset:offset+800]))):
            candidates[cid] = (did, ordinal)

    def ranks(scores):
        ordered = sorted(scores.keys() & candidates.keys(), key=lambda c: (-scores[c], *candidates[c][:2]))
        return {cid: i for i, cid in enumerate(ordered[:CHANNEL_LIMIT], 1)}

    keywords, dense = ranks(lexical), ranks(semantic)
    fused = {cid: sum(1 / (RRF_K + channel[cid]) for channel in (keywords, dense) if cid in channel)
             for cid in keywords.keys() | dense.keys()}
    ranked = []
    for cid in sorted(fused, key=lambda c: (-fused[c], keywords.get(c, CHANNEL_LIMIT+1), *candidates[c][:2])):
        matched = matches[cid].keys()
        match = {'method': 'hybrid' if cid in keywords and cid in dense else 'semantic' if cid in dense else 'keyword',
                 'terms': matching_phrases(canonical_query(query), original.keys() & matched)[:8],
                 'expanded_terms': matching_phrases(expansion, (expanded.keys() - original.keys()) & matched)[:6],
                 'ranking_revision': RANKING_REVISION, 'keyword_rank': keywords.get(cid), 'semantic_rank': dense.get(cid),
                 'bm25': round(lexical[cid], 5) if cid in keywords else None,
                 'similarity': round(semantic[cid], 5) if cid in dense else None,
                 'rrf_k': RRF_K, 'rrf_score': round(fused[cid], 8),
                 **({'context_terms': list(context_terms)} if context_terms else {})}
        ranked.append((cid, candidates[cid][0], match))
    return ranked
