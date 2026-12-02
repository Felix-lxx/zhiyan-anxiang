"""Offline-only Chinese ONNX embeddings. Downloads are an explicit setup action."""
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
import json
import re
from pathlib import Path
from threading import Lock

MODEL = 'BAAI/bge-small-zh-v1.5'
MANIFEST = 'local-bge-manifest.json'
_lock = Lock()


def manifest(settings):
    if settings.knowledge_embedding_model != MODEL:
        raise ValueError('本地语义模型未配置为受支持的中文模型。')
    root = settings.knowledge_embedding_cache_dir.resolve()
    record = json.loads((root / MANIFEST).read_text(encoding='utf8'))
    if not isinstance(record,dict) or record.get('version')!=1 or record.get('model') != MODEL or record.get('fastembed_version') != version('fastembed'):
        raise ValueError('本地模型或运行库版本已变化，请重新准备模型并重建索引。')
    if not isinstance(record.get('model_path'),str) or not isinstance(record.get('files'),list) or not record['files']:
        raise ValueError('本地模型清单不完整，请重新准备模型。')
    if any(not isinstance(item,dict) or not isinstance(item.get('path'),str)
           or not isinstance(item.get('sha256'),str) or not re.fullmatch('[0-9a-f]{64}',item['sha256'])
           for item in record['files']):
        raise ValueError('本地模型文件清单格式不正确。')
    return root, record


def identity(settings):
    _, record = manifest(settings)
    return _identity(record)


def _identity(record):
    fingerprint = sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:16]
    return 'local-bge-zh-window-title-query-v2@' + fingerprint


def passage_text(title, content):
    # Provenance remains in the immutable chunk and citation. Avoid spending
    # a small model's context on source URLs and import timestamps.
    lines=[line for line in content.splitlines() if not re.match(r'^(原资料|发布日期|来源|资料核对日期)：',line)]
    return title+'\n'+'\n'.join(lines)


@lru_cache(maxsize=1)
def _load(root, fingerprint, threads):
    from fastembed import TextEmbedding
    root = Path(root)
    record = json.loads((root / MANIFEST).read_text(encoding='utf8'))
    if _identity(record)!=fingerprint:
        raise ValueError('本地模型配置正在更新，请稍后重新检索。')
    for item in record['files']:
        path = (root / item['path']).resolve()
        if not path.is_relative_to(root) or sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('本地模型文件校验失败，请重新准备模型。')
    model_path = (root / record['model_path']).resolve()
    if not model_path.is_relative_to(root):
        raise ValueError('本地模型路径不正确。')
    return TextEmbedding(MODEL, cache_dir=str(root), specific_model_path=str(model_path),
                         threads=threads, providers=['CPUExecutionProvider'], local_files_only=True)


def embed(settings, texts, *, query=False):
    if not texts or len(texts)>16 or any(not isinstance(text,str) or not text.strip() or len(text)>4000 for text in texts):
        raise ValueError('本地语义输入应为1至16段、每段不超过4000字的文本。')
    import numpy as np
    root, _ = manifest(settings)
    # Keep the tail of long Chinese chunks; a single 512-token truncation used
    # to discard it. The pooling algorithm is part of the index identity.
    windows, spans = [], []
    for text in texts:
        start=len(windows)
        prefix='为这个句子生成表示以用于检索相关文章：' if query else ''
        windows.extend(prefix+text[offset:offset+320] for offset in range(0,len(text),280))
        spans.append((start,len(windows)))
    if len(windows)>128:
        raise ValueError('本次本地语义输入超过计算预算。')
    with _lock:
        model=_load(str(root),identity(settings),settings.knowledge_embedding_threads)
        encoded=list(model.query_embed(windows,batch_size=16) if query else model.passage_embed(windows,batch_size=16))
    result=[]
    for start,end in spans:
        vector=np.mean(encoded[start:end],axis=0)
        length=float(np.linalg.norm(vector))
        if not np.isfinite(vector).all() or not length:
            raise ValueError('本地语义模型没有生成有效向量。')
        result.append((vector/length).tolist())
    return result
