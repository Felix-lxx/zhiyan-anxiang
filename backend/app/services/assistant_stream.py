"""Bounded authenticated chat streaming. Partial text is never an exchange."""
import asyncio
import codecs
import json
from queue import Empty, Full, Queue
from threading import BoundedSemaphore, Event, Lock, Thread
import time

import httpx
from fastapi import HTTPException

from app.services.scene_assistant import ModelAnswer, model_request


class StreamCancelled(Exception):
    pass


def stream_model(settings, question, history, context, emit, cancelled, *, answer_mode='standard'):
    path, headers, body = model_request(settings, question, history, context, stream=True, answer_mode=answer_mode)
    return stream_request(settings, path, headers, body, emit, cancelled, answer_mode=answer_mode)


def stream_request(settings, path, headers, body, emit, cancelled, *, answer_mode='standard'):
    headers['Accept-Encoding'] = 'identity'
    if settings.assistant_provider != 'ollama':
        headers['Accept'] = 'text/event-stream'
    text, buffer, received, complete = '', '', 0, False
    upstream_model = None
    decoder = codecs.getincrementaldecoder('utf-8')()
    deadline = time.monotonic() + settings.assistant_timeout_seconds

    def line(value):
        nonlocal text, complete, upstream_model
        if cancelled.is_set():
            raise StreamCancelled()
        value = value.strip()
        if not value or value.startswith((':', 'event:', 'id:')):
            return
        if settings.assistant_provider != 'ollama':
            if not value.startswith('data:'):
                return
            value = value[5:].strip()
        if value == '[DONE]':
            complete = True
            return
        packet = json.loads(value)
        if packet.get('error'):
            raise ValueError('供应商流式响应失败')
        upstream_model = packet.get('model') or upstream_model
        if settings.assistant_provider == 'ollama':
            content = (packet.get('message') or {}).get('content') or ''
            complete = bool(packet.get('done')) or complete
        else:
            choice = (packet.get('choices') or [{}])[0]
            content = (choice.get('delta') or {}).get('content') or ''
            reason = choice.get('finish_reason')
            if reason and reason != 'stop':
                raise ValueError('模型生成未完整结束')
            complete = reason == 'stop' or complete
        if not isinstance(content, str):
            raise ValueError('模型文本格式不正确')
        if content:
            text += content
            if len(text) > 8000:
                raise ValueError('模型文本过长')
            emit('delta', {'text': content})

    read_timeout = settings.assistant_timeout_seconds if answer_mode == 'deep' else min(15, settings.assistant_timeout_seconds)
    timeout = httpx.Timeout(connect=5, read=read_timeout, write=10, pool=5)
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        with client.stream('POST', settings.assistant_base_url.rstrip('/') + path, headers=headers, json=body) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                if cancelled.is_set():
                    raise StreamCancelled()
                received += len(chunk)
                if received > 256_000 or time.monotonic() > deadline:
                    raise ValueError('流式响应超出预算')
                buffer += decoder.decode(chunk)
                while '\n' in buffer:
                    value, buffer = buffer.split('\n', 1)
                    line(value)
                    if complete:
                        break
                if complete:
                    # The provider's terminal marker completes the answer even
                    # when its HTTP connection stays open. Do not wait for EOF.
                    break
            if not complete:
                buffer += decoder.decode(b'', final=True)
                if buffer.strip():
                    line(buffer)
    if cancelled.is_set():
        raise StreamCancelled()
    if not complete or not text.strip():
        raise ValueError('模型流未完整结束')
    return ModelAnswer(text.strip(), upstream_model)


_slots = BoundedSemaphore(4)
_guard = Lock()
_owners = set()


class ChatStream:
    def __init__(self, owner):
        self.owner = owner
        self.cancelled, self.finished = Event(), Event()
        self.queue = Queue(maxsize=64)
        self.commit_lock = Lock()

    def emit(self, kind, value):
        while not self.cancelled.is_set():
            try:
                self.queue.put((kind, value), timeout=.1)
                return
            except Full:
                pass
        raise StreamCancelled()

    def stage(self, kind, label):
        self.emit('stage', {'stage': kind, 'label': label})

    def save(self, callback):
        with self.commit_lock:
            if self.cancelled.is_set():
                raise StreamCancelled()
            return callback()

    def cancel(self):
        # Never block the event loop on a database commit. If final storage has
        # already begun it may finish; unfinished generation cannot enter save.
        self.cancelled.set()

    async def events(self):
        heartbeat = time.monotonic()
        try:
            while True:
                try:
                    kind, value = await asyncio.to_thread(self.queue.get, True, .5)
                except Empty:
                    if self.finished.is_set():
                        break
                    if time.monotonic() - heartbeat >= 10:
                        yield ': keepalive\n\n'
                        heartbeat = time.monotonic()
                    continue
                yield 'event: ' + kind + '\ndata: ' + json.dumps(value, ensure_ascii=False) + '\n\n'
                if kind in {'done', 'error'}:
                    break
        finally:
            self.cancel()




def start_stream(owner, callback):
    with _guard:
        if owner in _owners:
            raise HTTPException(429, '上一条流式问答仍在结束，请稍后再试。')
        if not _slots.acquire(blocking=False):
            raise HTTPException(429, '助手繁忙，请稍后再试。')
        _owners.add(owner)
    job = ChatStream(owner)

    def work():
        try:
            job.emit('done', callback(job))
        except StreamCancelled:
            pass
        except Exception as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else '助手处理失败，请重试或使用离线解读。'
            message = detail if isinstance(detail, str) else detail.get('message', '请求未完成。') if isinstance(detail, dict) else '请求未完成。'
            try:
                job.emit('reset', {})
                job.emit('error', {'message': message, 'status': exc.status_code if isinstance(exc, HTTPException) else 503})
            except StreamCancelled:
                pass
        finally:
            with _guard:
                _owners.discard(owner)
                _slots.release()
            job.finished.set()
    try:
        Thread(target=work, daemon=True, name='assistant-stream').start()
    except Exception:
        with _guard:
            _owners.discard(owner)
            _slots.release()
        raise
    return job
