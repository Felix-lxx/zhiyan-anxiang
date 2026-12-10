import asyncio
import json
from threading import Event

import httpx
from pydantic import SecretStr
import pytest

from app.api.routes import assistant
from app.core.config import Settings
from app.services.assistant_stream import stream_model, start_stream, StreamCancelled
from test_exercise_world import exercise


def packets(response):
    assert response.status_code == 200, response.text
    return [(frame.split('\n')[0][7:], json.loads(next(line[6:] for line in frame.split('\n') if line.startswith('data: '))))
            for frame in response.text.split('\n\n') if frame.startswith('event: ')]


@pytest.mark.parametrize('provider', ['compatible', 'ollama'])
def test_real_stream_parser_handles_fragmented_utf8_and_provider_protocol(monkeypatch, provider):
    settings = Settings(_env_file=None, assistant_provider=provider, assistant_model='test',
        assistant_base_url='https://model.example/v1' if provider == 'compatible' else 'http://127.0.0.1:11434',
        assistant_api_key=SecretStr('test-only'))
    content = ('data: {"choices":[{"delta":{"content":"现场"}}]}\r\n\r\n'
               'data: {"choices":[{"delta":{"content":"已核对"},"finish_reason":"stop"}]}\n\n'
               'data: [DONE]\n\n') if provider == 'compatible' else (
               '{"message":{"content":"现场"},"done":false}\n{"message":{"content":"已核对"},"done":true}\n')
    class Chunks(httpx.SyncByteStream):
        def __iter__(self):
            raw = content.encode()
            for i in range(0, len(raw), 3):
                yield raw[i:i + 3]
    real_client = httpx.Client
    def handle(request):
        assert json.loads(request.content)['stream'] is True
        return httpx.Response(200, stream=Chunks())
    monkeypatch.setattr('app.services.assistant_stream.httpx.Client', lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    events = []
    assert stream_model(settings, '现场情况', [], {'residents': []}, lambda k, v: events.append((k, v)), Event()) == '现场已核对'
    assert ''.join(v['text'] for k, v in events if k == 'delta') == '现场已核对'


@pytest.mark.parametrize('terminal', ['stop', 'done', 'ollama'])
def test_delta_is_emitted_before_completion_and_terminal_does_not_wait_for_http_close(monkeypatch, terminal):
    settings = Settings(_env_file=None, assistant_provider='ollama' if terminal == 'ollama' else 'compatible',
        assistant_model='test', assistant_base_url='https://model.example/v1', assistant_api_key=SecretStr('test-only'))
    events, closed = [], []
    first = ('{"message":{"content":"先显示"},"done":false}\n' if terminal == 'ollama'
             else 'data: {"choices":[{"delta":{"content":"先显示"}}]}\n\n')
    ending = ('{"message":{},"done":true}\n' if terminal == 'ollama' else 'data: [DONE]\n\n' if terminal == 'done'
              else 'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n')
    class Chunks(httpx.SyncByteStream):
        def __iter__(self):
            yield first.encode()
            assert events == [('delta', {'text': '先显示'})], 'Text must be emitted before the next provider packet'
            yield (ending+'ignored after completion\n').encode()
            raise AssertionError('The parser must not wait for HTTP EOF after a terminal marker')
        def close(self):
            closed.append(True)
    real_client = httpx.Client
    monkeypatch.setattr('app.services.assistant_stream.httpx.Client', lambda **kwargs: real_client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, stream=Chunks())), **kwargs))
    assert stream_model(settings, '现场情况', [], {'residents': []}, lambda k,v: events.append((k,v)), Event()) == '先显示'
    assert closed


def test_offline_stream_saves_once_and_retry_reads_same_final_receipt(exercise):
    client, headers, _, root, *_ = exercise
    body = {'message': '现场情况', 'request_id': 'stream-offline-001', 'conversation_generation': 0}
    first = packets(client.post(root + '/assistant/stream', headers=headers, json=body))
    assert [v['stage'] for k, v in first if k == 'stage'] == ['facts', 'knowledge', 'save']
    assert not any(k == 'delta' for k, _ in first)
    reply = first[-1][1]
    assert first[-1][0] == 'done' and reply['mode'] == 'offline'
    again = packets(client.post(root + '/assistant/stream', headers=headers, json=body))
    assert again == [('done', reply)]
    history = client.get(root + '/assistant/conversation', headers=headers).json()
    assert len(history['items']) == 1
    assert client.post(root + '/assistant/stream', json=body).status_code == 401


def test_bad_stream_citation_discards_partial_and_saves_only_fallback(exercise, monkeypatch):
    client, headers, _, root, *_ = exercise
    settings = Settings(_env_file=None, assistant_provider='compatible', assistant_model='test',
        assistant_base_url='https://model.example/v1', assistant_api_key=SecretStr('test-only'))
    monkeypatch.setattr(assistant, 'get_settings', lambda: settings)
    def fake(settings, question, history, context, emit, cancelled):
        emit('delta', {'text': '伪造引用回答[K999]'})
        return '伪造引用回答[K999]'
    monkeypatch.setattr(assistant, 'stream_model', fake)
    result = packets(client.post(root + '/assistant/stream', headers=headers,
        json={'message': '现场情况', 'use_model': True, 'request_id': 'stream-bad-cite-001'}))
    assert any(k == 'delta' for k, _ in result) and any(k == 'reset' for k, _ in result)
    assert result[-1][1]['mode'] == 'offline'
    history = client.get(root + '/assistant/conversation', headers=headers).json()
    assert 'K999' not in json.dumps(history)


def test_cancelled_model_never_becomes_fallback_or_saved_exchange(exercise, monkeypatch):
    client, headers, _, root, *_ = exercise
    settings = Settings(_env_file=None, assistant_provider='compatible', assistant_model='test',
        assistant_base_url='https://model.example/v1', assistant_api_key=SecretStr('test-only'))
    monkeypatch.setattr(assistant, 'get_settings', lambda: settings)
    def cancelled(*args):
        raise StreamCancelled()
    monkeypatch.setattr(assistant, 'stream_model', cancelled)
    result = packets(client.post(root + '/assistant/stream', headers=headers, json={'message': '现场情况', 'use_model': True}))
    assert not any(k == 'done' for k, _ in result)
    assert client.get(root + '/assistant/conversation', headers=headers).json()['items'] == []


def test_clearing_conversation_while_model_runs_rejects_late_final_write(exercise, monkeypatch):
    from app.api.routes import operations
    from app.services.assistant_conversations import clear_conversation
    client, headers, demo, root, *_ = exercise
    settings = Settings(_env_file=None, assistant_provider='compatible', assistant_model='test',
        assistant_base_url='https://model.example/v1', assistant_api_key=SecretStr('test-only'))
    monkeypatch.setattr(assistant, 'get_settings', lambda: settings)
    def fake(settings, question, history, context, emit, cancelled):
        emit('delta', {'text': '尚未提交的回答'})
        with operations.SessionLocal() as session:
            clear_conversation(session, demo['drill_id'], 'admin', 0)
        return '根据本场快照回答。[S1]'
    monkeypatch.setattr(assistant, 'stream_model', fake)
    result = packets(client.post(root + '/assistant/stream', headers=headers,
        json={'message': '现场情况', 'use_model': True, 'conversation_generation': 0}))
    assert result[-1][0] == 'error' and result[-1][1]['status'] == 409
    assert not any(k == 'done' for k, _ in result)
    saved = client.get(root + '/assistant/conversation', headers=headers).json()
    assert saved['generation'] == 1 and saved['items'] == []


def test_stream_job_disconnect_releases_owner_and_rejects_late_save():
    saved = []
    def execute(job):
        job.stage('facts', '核对现场')
        job.cancelled.wait(2)
        return job.save(lambda: saved.append(True))
    job = start_stream('cancel-test-owner', execute)
    async def disconnect():
        iterator = job.events()
        assert 'facts' in await anext(iterator)
        await iterator.aclose()
    asyncio.run(disconnect())
    assert job.finished.wait(2)
    assert saved == []
    next_job = start_stream('cancel-test-owner', lambda _: {'answer': 'final'})
    assert next_job.finished.wait(2)


def test_verified_object_context_assists_ambiguous_retrieval_without_redirecting_explicit_query(exercise):
    client, headers, _, root, *_ = exercise
    assert client.get('/api/v1/knowledge/documents', headers=headers).status_code == 200
    state = client.get(root, headers=headers).json()
    hydrant = next(o for o in state['simulation']['world']['objects'] if o['type'] == 'fire_hydrant')
    focus = {'kind': 'object', 'id': hydrant['id'], 'label': '假标签', 'detail': '假描述'}
    response = client.post(root + '/assistant/chat', headers=headers, json={'message': '这个怎么处理？', 'selection_context': focus})
    assert response.status_code == 200, response.text
    value = response.json()
    assert value['context']['selection']['label'] == hydrant['name']
    assert any(hit['match'].get('context_terms') == ['消火栓', '水源', '供水'] for hit in value['knowledge']['hits']), value['knowledge']
    explicit = client.post(root + '/assistant/chat', headers=headers, json={'message': '如何办理护照？', 'selection_context': focus}).json()
    assert explicit['knowledge']['hits'] == []
    unknown = client.post(root + '/assistant/chat', headers=headers,
        json={'message': '这个怎么处理？', 'selection_context': {**focus, 'id': 'foreign-object'}})
    assert unknown.status_code == 422
