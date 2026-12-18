"""Read-only requests to the local, open-weight decision model."""
import json
import time
from threading import BoundedSemaphore

import httpx

from app.core.loopback import loopback_url


_slot = BoundedSemaphore(1)


def local_completion(settings, messages, result_type, max_tokens):
    if not _slot.acquire(blocking=False):
        raise ValueError('本地模型正忙')
    start = time.monotonic()
    timeout = settings.decision_intent_timeout_seconds
    try:
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=2), trust_env=False, follow_redirects=False) as client:
            raw = bytearray()
            with client.stream('POST', loopback_url(settings.decision_intent_url) + '/v1/chat/completions', json={
                'model': settings.decision_intent_model,
                'messages': messages,
                'max_tokens': max_tokens,
                'temperature': 0,
                'response_format': {'type': 'json_schema', 'json_schema': {'name': result_type.__name__,
                                    'strict': True, 'schema': result_type.model_json_schema()}},
            }) as response:
                response.raise_for_status()
                for part in response.iter_bytes():
                    raw.extend(part)
                    if len(raw) > 32000 or time.monotonic() - start > timeout:
                        raise ValueError('本地模型响应超出限制')
        data = json.loads(raw)
        if data['model'] != settings.decision_intent_model or data['choices'][0]['finish_reason'] != 'stop':
            raise ValueError('本地模型版本或输出状态不符')
        result = result_type.model_validate_json(data['choices'][0]['message']['content'])
        return result, {'model': data['model'], 'revision': settings.decision_intent_revision or None,
                        'elapsed_ms': round((time.monotonic() - start) * 1000)}
    finally:
        _slot.release()
