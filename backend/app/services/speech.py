"""Bounded PCM recognition and playback from configured speech providers."""
import asyncio
import base64
import hashlib
import hmac
import json
from contextlib import suppress
from datetime import UTC, datetime
from email.utils import format_datetime
from urllib.parse import urlencode
from io import BytesIO
import wave

import httpx
from websockets.asyncio.client import connect

from app.core.config import Settings
from app.core.loopback import loopback_url

MAX_AUDIO_SECONDS = 30
MAX_AUDIO_BYTES = MAX_AUDIO_SECONDS * 16000 * 2
HOST = 'iat.xf-yun.com'


class SpeechError(Exception):
    """Safe public error; never includes provider URLs or credentials."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def speech_status(settings: Settings) -> dict:
    xfyun = settings.speech_provider == 'xfyun_iat_v1' and bool(
        settings.speech_app_id and settings.speech_api_key.get_secret_value()
        and settings.speech_api_secret.get_secret_value())
    local_asr = settings.speech_provider == 'qwen_local' and bool(settings.speech_asr_url)
    local_tts = settings.tts_provider == 'qwen_local' and bool(settings.speech_tts_url)
    return {'configured': xfyun or local_asr, 'provider': '千问本地语音识别' if local_asr else '讯飞语音听写 V1.0' if xfyun else None,
            'asr_model': settings.speech_asr_model if local_asr else None, 'max_seconds': MAX_AUDIO_SECONDS,
            'tts_configured': local_tts, 'tts_model': settings.speech_tts_model if local_tts else None,
            'tts_speaker': settings.speech_tts_speaker if local_tts else None}


async def local_speech(settings, url, path, body, media_type, expected, limit):
    timeout = settings.speech_local_timeout_seconds
    content = bytearray()
    try:
        async with asyncio.timeout(timeout), httpx.AsyncClient(
                timeout=httpx.Timeout(timeout, connect=2), trust_env=False, follow_redirects=False) as client:
            async with client.stream('POST', loopback_url(url) + path, content=body,
                                     headers={'Content-Type': media_type}) as response:
                if response.status_code == 429:
                    raise SpeechError('千问语音正在处理上一条请求。', 429)
                response.raise_for_status()
                if response.headers.get('content-type', '').split(';')[0] != expected:
                    raise ValueError('Unexpected response type')
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > limit:
                        raise ValueError('Speech response exceeded its limit')
    except TimeoutError as exc:
        raise SpeechError('千问语音处理超时。', 504) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise SpeechError('千问本地语音暂不可用，请继续使用文字。') from exc
    return bytes(content)


async def synthesize(settings: Settings, text: str):
    if not speech_status(settings)['tts_configured']:
        raise SpeechError('千问语音播报尚未配置。', 503)
    content = await local_speech(settings, settings.speech_tts_url, '/synthesize', text.encode('utf-8'),
                                 'text/plain; charset=utf-8', 'audio/wav', 4_000_000)
    try:
        with wave.open(BytesIO(content), 'rb') as wav:
            rate = wav.getframerate()
            if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or not (16000 <= rate <= 48000):
                raise ValueError('Invalid audio format')
            if not wav.getnframes() or len(wav.readframes(wav.getnframes())) != wav.getnframes() * 2:
                raise ValueError('Incomplete audio')
    except (wave.Error, EOFError, ValueError) as exc:
        raise SpeechError('千问播报返回了无效音频。') from exc
    return content, rate


def signed_url(settings: Settings, now: datetime | None = None) -> str:
    date = format_datetime((now or datetime.now(UTC)).astimezone(UTC), usegmt=True)
    original = f'host: {HOST}\ndate: {date}\nGET /v1 HTTP/1.1'
    signature = base64.b64encode(hmac.new(settings.speech_api_secret.get_secret_value().encode(),
                                         original.encode(), hashlib.sha256).digest()).decode()
    authorization = (f'api_key="{settings.speech_api_key.get_secret_value()}", '
                     'algorithm="hmac-sha256", headers="host date request-line", '
                     f'signature="{signature}"')
    return f'wss://{HOST}/v1?' + urlencode({'host': HOST, 'date': date,
        'authorization': base64.b64encode(authorization.encode()).decode()})


class Transcript:
    def __init__(self):
        self.parts: dict[int, str] = {}

    def accept(self, message: dict) -> bool:
        header = message.get('header', {})
        code = header.get('code', 0)
        if code != 0:
            raise SpeechError(f'讯飞听写失败（错误码 {int(code)}），请检查服务开通、额度和密钥。')
        result = message.get('payload', {}).get('result', {})
        if result.get('text'):
            data = json.loads(base64.b64decode(result['text'], validate=True))
            if data.get('ret', 0) != 0:
                raise SpeechError('讯飞未能完成本次听写，请重试。')
            if data.get('pgs') == 'rpl':
                start, end = data['rg']
                for sn in list(self.parts):
                    if start <= sn <= end:
                        del self.parts[sn]
            text = ''.join(word.get('cw', [{}])[0].get('w', '') for word in data.get('ws', []) if word.get('cw'))
            self.parts[int(data['sn'])] = text
        return header.get('status') == 2 or result.get('status') == 2

    def text(self) -> str:
        return ''.join(self.parts[key] for key in sorted(self.parts)).strip()


async def transcribe(settings: Settings, pcm: bytes) -> str:
    if not speech_status(settings)['configured']:
        raise SpeechError('语音听写尚未配置。')
    if not 8000 <= len(pcm) <= MAX_AUDIO_BYTES or len(pcm) % 2:
        raise SpeechError('请提供 0.25–30 秒、16kHz 单声道的 PCM 录音。')
    if settings.speech_provider == 'qwen_local':
        content = await local_speech(settings, settings.speech_asr_url, '/transcribe', pcm,
                                     'audio/pcm', 'application/json', 20000)
        try:
            result = json.loads(content)
            if result.get('model') != settings.speech_asr_model:
                raise ValueError('Unexpected ASR model')
            text = result['text'].strip()
        except (AttributeError, KeyError, ValueError) as exc:
            raise SpeechError('千问返回了无效的听写结果。') from exc
        if not text:
            raise SpeechError('没有识别到说话内容，请靠近麦克风后重试。', 422)
        if len(text) > 4000:
            raise SpeechError('识别文字过长，请缩短录音。', 422)
        return text

    async def send_audio(socket):
        for index, offset in enumerate(range(0, len(pcm), 1280)):
            status = 0 if index == 0 else 1
            frame = {'header': {'app_id': settings.speech_app_id, 'status': status},
                     'payload': {'audio': {'encoding': 'raw', 'sample_rate': 16000, 'channels': 1,
                         'bit_depth': 16, 'seq': index + 1, 'status': status,
                         'audio': base64.b64encode(pcm[offset:offset + 1280]).decode()}}}
            if index == 0:
                frame['parameter'] = {'iat': {'domain': 'slm', 'language': 'zh_cn', 'accent': 'mandarin',
                    'dwa': 'wpgs', 'result': {'encoding': 'utf8', 'compress': 'raw', 'format': 'json'}}}
            await socket.send(json.dumps(frame))
            await asyncio.sleep(0.04)
        await socket.send(json.dumps({'header': {'app_id': settings.speech_app_id, 'status': 2},
            'payload': {'audio': {'encoding': 'raw', 'sample_rate': 16000, 'channels': 1, 'bit_depth': 16,
                                 'seq': (len(pcm) + 1279) // 1280 + 1, 'status': 2, 'audio': ''}}}))

    async def receive(socket):
        transcript = Transcript()
        async for raw in socket:
            if transcript.accept(json.loads(raw)):
                text = transcript.text()
                if not text:
                    raise SpeechError('没有识别到说话内容，请靠近麦克风后重试。')
                if len(text) > 4000:
                    raise SpeechError('识别文字过长，请缩短录音。')
                return text
        raise SpeechError('语音连接提前结束，请重试。')

    try:
        async with asyncio.timeout(50):
            # Explicit fixed provider; do not expose signed URLs to browsers or logs.
            async with connect(signed_url(settings), open_timeout=10, close_timeout=2,
                               max_size=256_000, proxy=None) as socket:
                sender = asyncio.create_task(send_audio(socket))
                receiver = asyncio.create_task(receive(socket))
                try:
                    done, _ = await asyncio.wait((sender, receiver), return_when=asyncio.FIRST_COMPLETED)
                    if receiver in done:
                        return receiver.result()
                    await sender
                    return await receiver
                finally:
                    for task in (sender, receiver):
                        task.cancel()
                    for task in (sender, receiver):
                        with suppress(asyncio.CancelledError, Exception):
                            await task
    except SpeechError:
        raise
    except TimeoutError:
        raise SpeechError('语音听写超时，请检查网络后重试。') from None
    except Exception:
        raise SpeechError('无法连接讯飞听写，请检查服务权限、密钥和后端网络。') from None


class PCMFrames:
    """Validate the producer stream before sending any audio bytes to the browser."""
    def __init__(self):
        self.rate = self.samples = 0
        self.done = False

    def accept(self, packet):
        invalid = SpeechError('千问语音流不完整，请查看文字。')
        if self.done or not isinstance(packet, dict):
            raise invalid
        if packet.get('error') == 'busy':
            raise SpeechError('千问正在处理其他语音，请稍后重试。', 429)
        if packet.get('done') is True:
            if not self.samples or packet.get('samples') != self.samples:
                raise invalid
            self.done = True
            return {'done': True, 'samples': self.samples, 'cached': packet.get('cached') is True}
        pcm, rate = packet.get('pcm'), packet.get('rate')
        if not isinstance(pcm, str) or len(pcm) > 49152 or type(rate) is not int or not 16000 <= rate <= 48000:
            raise invalid
        try:
            size = len(base64.b64decode(pcm, validate=True))
        except ValueError:
            raise invalid from None
        if not size or size % 2 or (self.rate and self.rate != rate) or self.samples * 2 + size > 4_000_000:
            raise invalid
        self.rate, self.samples = rate, self.samples + size // 2
        return {'pcm': pcm, 'rate': rate}


async def stream_pcm(settings: Settings, text: str):
    timeout = settings.speech_local_timeout_seconds
    frames = PCMFrames()
    try:
        async with asyncio.timeout(timeout), httpx.AsyncClient(
                timeout=httpx.Timeout(timeout, connect=2), trust_env=False, follow_redirects=False) as client:
            async with client.stream('POST', loopback_url(settings.speech_tts_url) + '/synthesize/stream',
                                     content=text.encode('utf-8'),
                                     headers={'Content-Type': 'text/plain; charset=utf-8'}) as response:
                if response.status_code == 429:
                    raise SpeechError('千问语音服务正忙。', 429)
                response.raise_for_status()
                if response.headers.get('content-type', '').split(';')[0] != 'application/x-ndjson':
                    raise ValueError()
                pending = bytearray()
                async for chunk in response.aiter_bytes():
                    pending.extend(chunk)
                    while (end := pending.find(b'\n')) >= 0:
                        if end > 50000:
                            raise ValueError()
                        packet = json.loads(bytes(pending[:end]))
                        del pending[:end+1]
                        yield frames.accept(packet)
                    if len(pending) > 50000:
                        raise ValueError()
                if pending or not frames.done:
                    raise SpeechError('千问语音连接提前结束。')
    except TimeoutError:
        raise SpeechError('千问语音流超时，请继续使用文字。', 504) from None
    except (httpx.HTTPError, ValueError, RecursionError):
        raise SpeechError('千问语音流暂不可用，请继续使用文字。') from None
