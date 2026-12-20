"""Run one local Qwen speech model in its own Python environment."""
import argparse
import asyncio
import os
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
import numpy as np
import torch
import uvicorn


ASR_MODEL = 'Qwen/Qwen3-ASR-0.6B'
TTS_MODEL = 'Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice'
ASR_REVISION = '5eb144179a02acc5e5ba31e748d22b0cf3e303b0'
TTS_REVISION = '85e237c12c027371202489a0ec509ded67b5e4b5'


async def read_limited(request, limit):
    if request.headers.get('origin'):
        raise HTTPException(403, '请通过工作台的语音入口调用。')
    content = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                content.extend(chunk)
                if len(content) > limit:
                    raise HTTPException(413, '请求内容过长。')
    except TimeoutError as exc:
        raise HTTPException(408, '请求上传超时。') from exc
    return bytes(content)


def service(args):
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    torch.set_num_threads(args.threads)
    torch.set_num_interop_threads(1)
    from qwen_device import resolve
    args.device = resolve(torch, args.device)
    dtype = torch.bfloat16 if args.device == 'cuda' else torch.float32
    options = {'device_map': args.device, 'dtype': dtype, 'attn_implementation': 'sdpa', 'local_files_only': True}
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    slot = Lock()

    async def infer(function, data):
        if not slot.acquire(blocking=False):
            raise HTTPException(429, '千问语音服务正忙。')

        def run():
            try:
                with torch.inference_mode():
                    return function(data)
            finally:
                slot.release()

        return await run_in_threadpool(run)

    if args.kind == 'asr':
        from qwen_asr import Qwen3ASRModel
        model = Qwen3ASRModel.from_pretrained(str(args.model_dir), max_new_tokens=192, **options)

        def recognize(pcm):
            audio = np.frombuffer(pcm, dtype='<i2').astype(np.float32) / 32768
            if np.mean(np.square(audio)) < 1e-6:
                return ''
            return model.transcribe(audio=(audio, 16000), language='Chinese')[0].text.strip()

        @app.post('/transcribe')
        async def transcribe(request: Request):
            if request.headers.get('content-type') != 'audio/pcm':
                raise HTTPException(415, '请提交 PCM 音频。')
            pcm = await read_limited(request, 960000)
            if len(pcm) < 8000 or len(pcm) % 2:
                raise HTTPException(422, 'PCM 格式不正确。')
            text = await infer(recognize, pcm)
            return {'text': text, 'model': ASR_MODEL}
    else:
        from qwen_tts import Qwen3TTSModel
        model = Qwen3TTSModel.from_pretrained(str(args.model_dir), **options)
        if args.speaker.lower() not in {name.lower() for name in model.get_supported_speakers()}:
            raise ValueError('Unknown Qwen speaker')

        from qwen_stream import QwenVoice
        from fastapi.responses import StreamingResponse
        voice = QwenVoice(model, args.speaker, TTS_REVISION)
        if not args.no_prewarm:
            voice.prewarm()

        async def phrase(request: Request):
            if request.headers.get('content-type') != 'text/plain; charset=utf-8':
                raise HTTPException(415, '请提交 UTF-8 文字。')
            try:
                text = (await read_limited(request, 720)).decode('utf-8').strip()
            except UnicodeDecodeError as exc:
                raise HTTPException(422, '文字编码无效。') from exc
            if not 1 <= len(text) <= 180:
                raise HTTPException(422, '每次播报支持 1–180 个字符。')
            return text

        @app.post('/synthesize')
        async def synthesis(request: Request):
            return Response(await voice.wav(await phrase(request)), media_type='audio/wav',
                            headers={'Cache-Control': 'no-store'})

        @app.post('/synthesize/stream')
        async def streamed(request: Request):
            return StreamingResponse(voice.stream(await phrase(request)), media_type='application/x-ndjson',
                                     headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'})

    @app.get('/health')
    def health():
        return {'ready': True, 'model': ASR_MODEL if args.kind == 'asr' else TTS_MODEL,
                'revision': ASR_REVISION if args.kind == 'asr' else TTS_REVISION, 'device': args.device,
                **(voice.status() if args.kind == 'tts' else {})}

    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('kind', choices=['asr', 'tts'])
    parser.add_argument('--model-dir', type=Path, required=True)
    parser.add_argument('--port', type=int, required=True)
    parser.add_argument('--device', choices=['auto', 'cpu', 'cuda'], default='cpu')
    parser.add_argument('--threads', type=int, choices=range(1, 17), default=4)
    parser.add_argument('--speaker', default='Vivian')
    parser.add_argument('--no-prewarm', action='store_true')
    configuration = parser.parse_args()
    if not (configuration.model_dir / 'model.safetensors').is_file():
        parser.error('Local model weights are missing')
    uvicorn.run(service(configuration), host='127.0.0.1', port=configuration.port, access_log=False)
