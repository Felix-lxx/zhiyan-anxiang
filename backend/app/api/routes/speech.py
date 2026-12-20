"""Authenticated, bounded audio intake. Audio is never written to disk."""
import asyncio
import json
from time import monotonic
from fastapi.responses import StreamingResponse
from contextlib import suppress
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.api.routes.auth import AuthenticatedIdentity, get_current_identity
from app.core.config import get_settings
from app.services.speech import MAX_AUDIO_BYTES, SpeechError, speech_status, synthesize, transcribe, stream_pcm
from app.services import speech_audit

router = APIRouter(tags=['speech'])
_guard = Lock()
_active: set[str] = set()
_speaking: set[str] = set()


@router.get('/speech/status')
def status(identity: AuthenticatedIdentity = Depends(get_current_identity)):
    return speech_status(get_settings())


async def read_audio_request(request: Request, limit: int, too_long: str) -> bytes:
    data = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                if len(data) + len(chunk) > limit:
                    raise HTTPException(413, too_long)
                data.extend(chunk)
    except TimeoutError:
        raise HTTPException(408, '语音请求上传超时，请重试。') from None
    return bytes(data)


async def until_disconnect(request: Request, operation):
    async def disconnected():
        while True:
            message = await request.receive()
            if message['type'] == 'http.disconnect':
                return
            await asyncio.sleep(.25)

    work = asyncio.create_task(operation)
    disconnect = asyncio.create_task(disconnected())
    try:
        done, _ = await asyncio.wait((work, disconnect), return_when=asyncio.FIRST_COMPLETED)
        if work not in done:
            raise HTTPException(499, '语音请求已取消。')
        return work.result()
    finally:
        for task in (work, disconnect):
            task.cancel()
        for task in (work, disconnect):
            with suppress(asyncio.CancelledError, Exception):
                await task


@router.post('/speech/transcribe')
async def recognize(request: Request, identity: AuthenticatedIdentity = Depends(get_current_identity), drill_id: str | None = None):
    settings = get_settings()
    if not speech_status(settings)['configured']:
        raise HTTPException(503, '语音听写尚未配置，请联系管理员。')
    if request.headers.get('content-type', '').split(';')[0].strip() != 'audio/pcm':
        raise HTTPException(415, '请使用平台录音入口提交 PCM 音频。')
    with _guard:
        if identity.username in _active or len(_active) >= 3:
            raise HTTPException(429, '语音服务正在处理录音，请稍后重试。')
        _active.add(identity.username)
    try:
        pcm = await read_audio_request(request, MAX_AUDIO_BYTES, '录音超过 30 秒，请缩短后重试。')
        if len(pcm) < 8000 or len(pcm) % 2:
            raise HTTPException(422, '录音太短或格式不正确，请重新录音。')
        receipt = await asyncio.to_thread(speech_audit.begin, drill_id, identity.username, 'asr', settings.speech_provider)
        text, status = '', 'cancelled'
        try:
            text = await until_disconnect(request, transcribe(settings, pcm))
            status = 'completed'
        except SpeechError as exc:
            status = 'failed'
            raise HTTPException(exc.status_code, str(exc)) from None
        finally:
            if receipt:
                await asyncio.to_thread(speech_audit.finish, receipt, status, text, round(len(pcm)/32))
        return {'text': text, 'provider': settings.speech_provider, 'duration_seconds': round(len(pcm) / 32000, 2)}
    finally:
        with _guard:
            _active.discard(identity.username)


@router.post('/speech/synthesize', response_class=Response)
async def speak(request: Request, identity: AuthenticatedIdentity = Depends(get_current_identity)):
    settings = get_settings()
    if not speech_status(settings)['tts_configured']:
        raise HTTPException(503, '千问语音播报尚未配置。')
    if request.headers.get('content-type', '').split(';')[0].strip() != 'text/plain':
        raise HTTPException(415, '请提交 UTF-8 文字。')
    with _guard:
        if identity.username in _speaking or len(_speaking) >= 3:
            raise HTTPException(429, '语音播报正在处理，请稍后重试。')
        _speaking.add(identity.username)
    try:
        try:
            text = (await read_audio_request(request, 720, '播报文字过长。')).decode('utf-8').strip()
        except UnicodeDecodeError:
            raise HTTPException(422, '请提交 UTF-8 文字。') from None
        if not 1 <= len(text) <= 180:
            raise HTTPException(422, '每次播报支持 1–180 个字符。')
        try:
            audio, rate = await until_disconnect(request, synthesize(settings, text))
        except SpeechError as exc:
            raise HTTPException(exc.status_code, str(exc)) from None
        return Response(audio, media_type='audio/wav', headers={
            'Cache-Control': 'private, no-store', 'X-Audio-Sample-Rate': str(rate),
            'X-Speech-Provider': settings.tts_provider,
        })
    finally:
        with _guard:
            _speaking.discard(identity.username)


@router.get('/drills/{drill_id}/speech-records')
def records(drill_id: str, response: Response, identity: AuthenticatedIdentity = Depends(get_current_identity)):
    response.headers['Cache-Control'] = 'private, no-store'
    return speech_audit.history(drill_id, identity.username)


@router.post('/speech/synthesize/stream')
async def stream(request: Request, identity: AuthenticatedIdentity = Depends(get_current_identity),
                 drill_id: str | None = None, sequence: int | None = None):
    settings = get_settings()
    if not speech_status(settings)['tts_configured']:
        raise HTTPException(503, '千问语音播报尚未配置。')
    if request.headers.get('content-type', '').split(';')[0].strip() != 'text/plain':
        raise HTTPException(415, '请提交 UTF-8 文字。')
    try:
        text = (await read_audio_request(request, 720, '播报文字过长。')).decode('utf-8').strip()
    except UnicodeDecodeError:
        raise HTTPException(422, '文字编码无效。') from None
    if not 1 <= len(text) <= 180:
        raise HTTPException(422, '每次播报支持 1–180 个字符。')
    receipt = await asyncio.to_thread(speech_audit.begin, drill_id, identity.username, 'tts',
                                      settings.tts_provider, sequence)
    with _guard:
        if identity.username in _speaking or len(_speaking) >= 3:
            raise HTTPException(429, '语音播报正在处理，请稍后重试。')
        _speaking.add(identity.username)

    async def deliver():
        started = monotonic()
        state, first_ms, audio_ms = 'cancelled', None, 0
        try:
            async for packet in stream_pcm(settings, text):
                if packet.get('pcm'):
                    if first_ms is None:
                        first_ms = round((monotonic() - started) * 1000)
                    rate = packet['rate']
                elif packet.get('done'):
                    audio_ms = round(packet['samples'] * 1000 / rate)
                    state = 'completed'
                yield (json.dumps(packet, separators=(',', ':')) + '\n').encode('ascii')
        except SpeechError as exc:
            state = 'failed'
            yield (json.dumps({'error': str(exc), 'code': exc.status_code}) + '\n').encode('ascii')
        finally:
            with _guard:
                _speaking.discard(identity.username)
            if receipt:
                await asyncio.shield(asyncio.to_thread(speech_audit.finish, receipt, state, text, audio_ms, first_ms))

    return StreamingResponse(deliver(), media_type='application/x-ndjson',
                             headers={'Cache-Control': 'private, no-store, no-transform',
                                      'X-Accel-Buffering': 'no', 'Content-Encoding': 'identity'})
