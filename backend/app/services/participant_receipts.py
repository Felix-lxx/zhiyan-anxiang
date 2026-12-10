"""Retry identity for mobile receipts; authentication is always checked first."""
import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select

from app.models.operations import DrillEvent


def receipt_fields(payload, member, task_id=None):
    if not payload.request_id:
        return {}
    content = {'payload': payload.model_dump(exclude={'participant_token', 'request_id'}),
               'participant_id': member['participant_id'], 'task_id': task_id}
    digest = hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return {'request_id': payload.request_id, 'receipt_fingerprint': digest}


def receipt_replayed(session, drill, payload, member, task_id=None):
    fields = receipt_fields(payload, member, task_id)
    if not fields:
        return False
    events = session.scalars(select(DrillEvent).where(
        DrillEvent.drill_session_id == drill.id,
        DrillEvent.payload['request_id'].as_string() == payload.request_id))
    for event in events:
        if event.payload.get('receipt_fingerprint') != fields['receipt_fingerprint']:
            raise HTTPException(409, '本次回执编号已用于其他内容，请核对原回执，不可覆盖。')
        return True
    return False
