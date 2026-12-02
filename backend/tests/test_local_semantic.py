from pathlib import Path

from app.core.config import Settings
from app.services import knowledge_vectors


def test_local_configuration_requires_a_prepared_model_and_never_calls_remote(monkeypatch,tmp_path):
    settings=Settings(_env_file=None,knowledge_embedding_provider='local',
        knowledge_embedding_model='BAAI/bge-small-zh-v1.5',knowledge_embedding_cache_dir=tmp_path)
    monkeypatch.setattr(knowledge_vectors,'get_settings',lambda:settings)
    monkeypatch.setattr(knowledge_vectors.httpx,'Client',lambda *a,**kw:(_ for _ in ()).throw(AssertionError('No cloud request allowed')))
    assert not knowledge_vectors.configured()
    from app.services import local_knowledge_vectors
    monkeypatch.setattr(local_knowledge_vectors,'embed',lambda s,texts,**kw:[[1.]*512 for _ in texts])
    assert len(knowledge_vectors.embed(['住户核查'])[0])==512


def test_missing_local_dependency_has_a_safe_unconfigured_state(monkeypatch):
    from app.services import local_knowledge_vectors
    settings=Settings(_env_file=None,knowledge_embedding_provider='local',knowledge_embedding_model='BAAI/bge-small-zh-v1.5')
    monkeypatch.setattr(knowledge_vectors,'get_settings',lambda:settings)
    def missing(_):raise ImportError('Missing optional model runtime')
    monkeypatch.setattr(local_knowledge_vectors,'manifest',missing)
    assert not knowledge_vectors.configured()
