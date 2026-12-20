"""Progressive Qwen3 12 Hz speech delivery for a single local talker.

The pinned transformers implementation emits one frame of codec IDs per talker
step. Decode prefixes with a short lookahead and only publish the new PCM tail.
A final decode from the public API supplies the uncommitted tail. A caller can
cancel at the next model step even during the first decode.
"""
import asyncio
from base64 import b64encode
from contextlib import suppress
import json
from pathlib import Path
from threading import Event, Lock, Thread

import numpy as np
import torch

from speech_cache import AlertCache, phrases, wav_bytes
from qwen_graph import prepare, use_graph


class Cancelled(Exception):
    pass


def frames(pcm, rate):
    for offset in range(0, len(pcm), 24576):
        yield {'pcm': b64encode(pcm[offset:offset+24576]).decode('ascii'), 'rate': rate}


def wire(item):
    return (json.dumps(item, separators=(',', ':')) + '\n').encode('ascii')


class QwenVoice:
    def __init__(self, model, speaker, revision):
        self.model = model
        self.speaker = speaker
        self.alerts = phrases()
        self.cache = AlertCache(Path(__file__).resolve().parents[1]/'tmp'/'qwen-alerts',
                                revision, speaker, self.alerts)
        self.lock = Lock()
        self.preloading = Event()
        self.interrupt_preload = Event()
        self.accelerated = prepare(torch, model.model.talker)

    def status(self):
        return {'alert_count': len(self.alerts), 'alerts_ready': sum(self.cache.get(p) is not None for p in self.alerts),
                'speaker': self.speaker, 'streaming': True, 'cuda_graph': self.accelerated is not None}

    def prewarm(self):
        def worker():
            for text in self.alerts:
                while self.cache.get(text) is None:
                    with self.lock:
                        if self.cache.get(text):
                            break
                        self.interrupt_preload.clear()
                        self.preloading.set()
                        try:
                            self.generate(text, self.interrupt_preload)
                        except Cancelled:
                            pass
                        except Exception:
                            # Failure must not take down the ordinary /synthesize endpoint.
                            break
                        finally:
                            self.preloading.clear()
                    if self.interrupt_preload.is_set():
                        Event().wait(.45)
        Thread(target=worker, daemon=True, name='alert-warmup').start()

    @torch.inference_mode()
    def generate(self, text, cancel, publish=None):
        released = 0
        codes = []
        talker = self.model.model.talker
        eos = self.model.model.config.talker_config.codec_eos_token_id

        def check():
            if cancel.is_set():
                raise Cancelled

        def as_pcm(audio):
            return (np.clip(audio[0], -1, 1) * 32767).astype('<i2')

        def on_step(module, inputs, result):
            nonlocal released
            check()
            if publish is None:
                return
            frame = result.hidden_states[-1] if result.hidden_states else None
            if frame is None or int(frame[0, 0]) == eos:
                return
            codes.append(frame[0])
            stride = 12 if self.accelerated else 18
            if len(codes) < 14 or (len(codes)-14) % stride:
                return
            raw, rate = self.model.model.speech_tokenizer.decode([{'audio_codes': torch.stack(codes, dim=0)}])
            audio = as_pcm(raw)
            stop = len(audio)-rate//4
            if stop > released:
                check()
                publish(audio[released:stop].tobytes(), rate)
                released = stop

        handle = talker.register_forward_hook(on_step)
        try:
            check()
            with use_graph(talker, self.accelerated):
                audio, rate = self.model.generate_custom_voice(text=text, language='Chinese', speaker=self.speaker,
                    max_new_tokens=1024, do_sample=False, subtalker_dosample=False)
            check()
        finally:
            handle.remove()
        raw = as_pcm(audio)
        if not len(raw) or len(raw) < released or len(raw) > 1_999_978:
            raise ValueError('Invalid speech length')
        if text in self.cache.allowed and not released:
            # Retain 80 ms before the first audible sound. Only trim leading silence on fixed prompts.
            onset = np.flatnonzero(np.abs(raw.astype(np.int32)) > 200)
            if onset.size:
                raw = raw[max(0, int(onset[0])-int(rate*.08)):]
        if publish is not None:
            publish(raw[released:].tobytes(), rate)
        pcm = raw.tobytes()
        self.cache.put(text, pcm, rate)
        return pcm, rate

    async def reserve(self, text):
        cached = self.cache.get(text)
        if cached:
            return cached
        if self.preloading.is_set():
            self.interrupt_preload.set()
        # Bounded wait permits a cancelled playback to release the model slot.
        for attempt in range(30):
            if self.lock.acquire(blocking=False):
                if cached := self.cache.get(text):
                    self.lock.release()
                    return cached
                return None
            await asyncio.sleep(.04)
        from fastapi import HTTPException
        raise HTTPException(429, '千问语音服务正忙。')

    async def wav(self, text):
        cached = await self.reserve(text)
        if cached:
            return wav_bytes(*cached)
        cancel = Event()

        def work():
            try:
                return wav_bytes(*self.generate(text, cancel))
            finally:
                self.lock.release()
        task = asyncio.create_task(asyncio.to_thread(work))
        try:
            return await asyncio.shield(task)
        finally:
            cancel.set()

    async def stream(self, text):
        # Reserve within iteration so even a disconnect before iteration cannot leak a model slot.
        try:
            cached = await self.reserve(text)
        except Exception:
            yield wire({'error': 'busy'})
            return
        if cached:
            pcm, rate = cached
            for frame in frames(pcm, rate):
                yield wire(frame)
            yield wire({'done': True, 'samples': len(pcm)//2, 'cached': True})
            return
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        cancel = Event()

        def send(item):
            if not cancel.is_set():
                with suppress(RuntimeError):
                    loop.call_soon_threadsafe(queue.put_nowait, item)

        def publish(pcm, rate):
            for frame in frames(pcm, rate):
                send(frame)

        def work():
            try:
                pcm, _ = self.generate(text, cancel, publish)
                send({'done': True, 'samples': len(pcm)//2, 'cached': False})
            except Cancelled:
                pass
            except Exception:
                send({'error': 'generation_failed'})
            finally:
                self.lock.release()

        thread = Thread(target=work, name='qwen-stream', daemon=True)
        thread.start()
        try:
            while True:
                item = await queue.get()
                yield wire(item)
                if 'done' in item or 'error' in item:
                    break
        finally:
            cancel.set()
