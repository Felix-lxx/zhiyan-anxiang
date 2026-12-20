"""Speech transport must remain authenticated, bounded and scoped to the current drill."""
import asyncio
import base64
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from app.api.routes import speech as route, operations
from app.core.config import Settings
from test_community_workspace import login


def options():
    return Settings(_env_file=None, speech_provider='qwen_local', tts_provider='qwen_local',
                    speech_tts_url='http://127.0.0.1:18092', speech_asr_url='http://127.0.0.1:18091')


def test_stream_auth_cancellation_and_drill_audit(client, monkeypatch):
    monkeypatch.setattr(route, 'get_settings', options)
    headers = {**login(client), 'content-type': 'text/plain; charset=utf-8'}
    demo = client.post('/api/v1/communities/demo-ready', headers={k: v for k, v in headers.items()
                                                              if k != 'content-type'}).json()
    url = '/api/v1/speech/synthesize/stream?drill_id='
    data = '巡检车发现隐患，请核验。'.encode()
    assert client.post(url + demo['drill_id'], content=data).status_code == 401
    assert client.post(url + 'wrong', headers=headers, content=data).status_code == 404
    assert client.post(url + demo['drill_id'], headers=headers, content=b'x'*721).status_code == 413
    async def generate(settings, phrase):
        yield {'pcm': base64.b64encode(bytes(4800)).decode(), 'rate': 24000}
        yield {'done': True, 'samples': 2400}
    monkeypatch.setattr(route, 'stream_pcm', generate)
    for _ in range(2):
        reply = client.post(url + demo['drill_id'], headers=headers, content=data)
        assert reply.status_code == 200 and 'no-store' in reply.headers['cache-control']
        assert 'ndjson' in reply.headers['content-type']
        frames = [json.loads(row) for row in reply.text.splitlines()]
        assert frames[-1]['samples'] == 2400
    history = client.get('/api/v1/drills/' + demo['drill_id'] + '/speech-records', headers=headers).json()
    assert len(history['items']) == 2 and history['items'][0]['audio_ms'] == 100
    assert history['items'][0]['kind'] == 'tts' and history['items'][0]['status'] == 'completed'
    assert 'pcm' not in str(history) and 'participant_token' not in str(history)
    assert not route._speaking


def test_private_free_form_audio_not_cached_on_disk(tmp_path):
    import sys
    sys.path.insert(0, str(Path(__file__).parents[2] / 'scripts'))
    from speech_cache import AlertCache
    cache = AlertCache(tmp_path, 'revision', 'Vivian', {'道路封禁。'})
    cache.put('道路封禁。', b'\x10\x20' * 4800, 24000)
    cache.put('演练中的个人信息', b'\x11\x21' * 4800, 24000)
    restored = AlertCache(tmp_path, 'revision', 'Vivian', {'道路封禁。'})
    assert restored.get('演练中的个人信息') is None
    assert restored.get('道路封禁。') == (b'\x10\x20' * 4800, 24000)
    assert AlertCache(tmp_path, 'revision', 'Ethan', {'道路封禁。'}).get('道路封禁。') is None
    assert AlertCache(tmp_path, 'new-revision', 'Vivian', {'道路封禁。'}).get('道路封禁。') is None
    for path in tmp_path.glob('*.wav'):
        path.write_bytes(b'incomplete')
    assert AlertCache(tmp_path, 'revision', 'Vivian', {'道路封禁。'}).get('道路封禁。') is None


def test_stream_frames_reject_incomplete_oversize_or_rate_change():
    from app.services.speech import PCMFrames, SpeechError
    frame = {'pcm': base64.b64encode(b'xx'*8192).decode(), 'rate': 24000}
    for invalid in [{'pcm':'not-base64', 'rate':24000}, {'pcm':'eA==','rate':24000},
                    {**frame,'rate':8000}, {'done':True, 'samples':2}, {'content':'upstream secret'}]:
        with pytest.raises(SpeechError):
            PCMFrames().accept(invalid)
    valid = PCMFrames()
    valid.accept(frame)
    with pytest.raises(SpeechError):
        valid.accept({**frame,'rate':16000})
    assert valid.accept({'done':True,'samples':8192})['done']
    with pytest.raises(SpeechError):
        valid.accept(frame)
    full = PCMFrames()
    with pytest.raises(SpeechError):
        for _ in range(250):
            full.accept(frame)
