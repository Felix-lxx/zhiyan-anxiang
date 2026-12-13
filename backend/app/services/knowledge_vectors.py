"""Optional explicit Embedding integration; never substitutes fabricated vectors."""
import base64
import math
import hashlib
from urllib.parse import urlsplit
import httpx
from app.core.config import get_settings


def configured():
    s = get_settings()
    if s.knowledge_embedding_provider == 'local':
        try:
            from app.services.local_knowledge_vectors import manifest
            manifest(s)
            return True
        except (OSError, ValueError, ImportError):
            return False
    return bool(s.knowledge_embedding_url and s.knowledge_embedding_model)


def index_identity():
    s = get_settings()
    if s.knowledge_embedding_provider == 'local':
        from app.services.local_knowledge_vectors import identity
        return identity(s)
    fingerprint = hashlib.sha256(s.knowledge_embedding_url.encode()).hexdigest()[:12]
    return s.knowledge_embedding_model[:150] + '@' + fingerprint


def embed(texts):
    settings = get_settings()
    if settings.knowledge_embedding_provider == 'local':
        from app.services.local_knowledge_vectors import embed as local_embed
        return local_embed(settings,texts)
    url = urlsplit(settings.knowledge_embedding_url)
    if url.scheme != 'https' or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('Embedding 地址必须为不带查询参数的 HTTPS 接口。')
    headers = {'Content-Type': 'application/json'}
    if settings.knowledge_embedding_key.get_secret_value():
        headers['Authorization'] = 'Bearer ' + settings.knowledge_embedding_key.get_secret_value()
    with httpx.Client(timeout=15, follow_redirects=False) as client:
        with client.stream('POST', settings.knowledge_embedding_url, headers=headers,
                           json={'model': settings.knowledge_embedding_model, 'input': texts}) as response:
            response.raise_for_status()
            raw = bytearray()
            for part in response.iter_bytes():
                raw.extend(part)
                if len(raw) > 4_000_000:
                    raise ValueError('向量结果过大。')
    import json
    data = sorted(json.loads(raw)['data'], key=lambda row: row['index'])
    if [row['index'] for row in data] != list(range(len(texts))):
        raise ValueError('向量结果数量或顺序不正确。')
    vectors = [row['embedding'] for row in data]
    dimension = len(vectors[0]) if vectors else 0
    if not 8 <= dimension <= 8192 or any(len(v) != dimension or any(
            isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in v)
            or sum(x*x for x in v) == 0 for v in vectors):
        raise ValueError('向量格式或维度不正确。')
    return vectors


def stored_vector(vector):
    """Local BGE produces unit vectors. Avoid parsing 512 JSON decimals on every read."""
    if get_settings().knowledge_embedding_provider != 'local':
        return vector
    import numpy as np
    values = np.asarray(vector, dtype='<f4')
    norm = np.linalg.norm(values)
    if values.shape != (512,) or not np.isfinite(norm) or not norm:
        raise ValueError('本地向量维度或数值不正确。')
    return {'unit_f32_le': base64.b64encode((values / norm).astype('<f4').tobytes()).decode('ascii')}


def _local_scores(eligible, vector):
    import numpy as np
    query = np.asarray(vector, dtype=np.float32)
    scores = {}
    for start in range(0, len(eligible), 512):
        batch = eligible[start:start+512]
        matrix = np.empty((len(batch), len(query)), dtype=np.float32)
        for i, (_, data) in enumerate(batch):
            if isinstance(data, dict):
                raw = base64.b64decode(data['unit_f32_le'], validate=True)
                if len(raw) != 4 * len(query):
                    raise ValueError('向量维度已变化。')
                matrix[i] = np.frombuffer(raw, dtype='<f4')
            else:
                # Older installations stored ordinary JSON number arrays.
                if len(data) != len(query):
                    raise ValueError('向量维度已变化。')
                matrix[i] = np.asarray(data) / np.linalg.norm(data)
        values = matrix @ query
        if not np.isfinite(values).all():
            raise ValueError('向量索引无效。')
        scores.update((cid, float(score)) for (cid, _), score in zip(batch, values))
    return scores


def query_vectors(query, rows):
    if not configured():
        return {}, 'keyword', ('本地中文语义模型尚未准备完成或配置不可读，本次使用关键词检索。'
            if get_settings().knowledge_embedding_provider=='local' else '未配置 Embedding 服务，本次使用关键词检索。')
    try:
        current_identity = index_identity()
        eligible = [(cid, data) for cid, data in rows(current_identity) if data]
        if not eligible:
            return {}, 'keyword', '资料尚未建立当前模型的语义索引，本次使用关键词检索。'
        if get_settings().knowledge_embedding_provider == 'local':
            from app.services.local_knowledge_vectors import embed as local_embed
            vector = local_embed(get_settings(), [query], query=True)[0]
            scores = _local_scores(eligible, vector)
        else:
            vector = embed([query])[0]
            length = math.sqrt(sum(x*x for x in vector))
            scores = {cid: sum(a*b for a, b in zip(data, vector)) /
                      (length * math.sqrt(sum(x*x for x in data)))
                      for cid, data in eligible if len(data) == len(vector)}
        if not scores:
            raise ValueError('向量维度已变化，请重建索引。')
        notice=(f'本地中文向量与关键词混合检索；语义召回门槛 {get_settings().knowledge_embedding_local_min_similarity:g}，不向外部向量服务发送问题。'
                if get_settings().knowledge_embedding_provider=='local' else '关键词与语义向量混合检索。')
        return scores, 'hybrid', notice
    except Exception:
        return {}, 'keyword', '语义服务暂不可用或维度变化，已回退关键词检索。'
