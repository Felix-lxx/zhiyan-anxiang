"""Explicitly download, verify and prepare the optional local Chinese model."""
from hashlib import sha256
from importlib.metadata import version
import json

from app.core.config import get_settings
from app.services.local_knowledge_vectors import MODEL, MANIFEST


def main():
    from fastembed import TextEmbedding
    settings=get_settings()
    root=settings.knowledge_embedding_cache_dir.resolve()
    root.mkdir(parents=True,exist_ok=True)
    model=TextEmbedding(MODEL,cache_dir=str(root),threads=settings.knowledge_embedding_threads,
                        providers=['CPUExecutionProvider'])
    directory=model.model._model_dir.resolve()
    if not directory.is_relative_to(root):
        raise ValueError('模型缓存必须位于配置的本地缓存目录内。')
    files=[{'path':str(path.relative_to(root)),'sha256':sha256(path.read_bytes()).hexdigest()}
           for path in sorted(directory.rglob('*')) if path.is_file() and path.suffix in {'.onnx','.json','.txt'}]
    if not any(item['path'].endswith('.onnx') for item in files):
        raise ValueError('下载结果缺少ONNX模型。')
    vector=next(model.passage_embed(['社区火灾的住户核查与重点人员接应']))
    if len(vector)!=512:
        raise ValueError('本地模型向量维度不正确。')
    record={'version':1,'model':MODEL,'fastembed_version':version('fastembed'),
            'model_path':str(directory.relative_to(root)),'files':files}
    temporary=root/(MANIFEST+'.tmp')
    temporary.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
    temporary.replace(root/MANIFEST)
    print(json.dumps({'prepared':True,'model':MODEL,'dimensions':512,'files':len(files)}))


if __name__=='__main__':
    main()
