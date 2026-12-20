"""Drill-scoped voice receipts. Text and PCM do not enter the audit table."""
from hashlib import sha256
from time import monotonic

from fastapi import HTTPException
from sqlalchemy import select

from app.models.operations import DrillEvent, SpeechRecord
from app.services.command_lock import serialized_command


@serialized_command
def begin(drill_id, username, kind, provider, sequence=None):
    if not drill_id:
        return None
    from app.api.routes import operations
    with operations.SessionLocal() as session:
        drill = operations.require_drill(session, drill_id, username)
        if sequence is not None:
            event = session.scalar(select(DrillEvent.id).where(
                DrillEvent.drill_session_id == drill_id, DrillEvent.sequence == sequence))
            if not event:
                raise HTTPException(404, '未找到对应的语音提示事件。')
        return dict(drill_session_id=drill_id, kind=kind, provider=provider, source_sequence=sequence,
                    elapsed_seconds=operations.effective_elapsed(drill), start=monotonic())


@serialized_command
def finish(receipt, status, text='', audio_ms=0, first_frame_ms=None):
    if not receipt:
        return
    from app.api.routes import operations
    fields = dict(receipt)
    elapsed = round((monotonic() - fields.pop('start')) * 1000)
    with operations.SessionLocal() as session:
        session.add(SpeechRecord(**fields, total_ms=elapsed, first_frame_ms=first_frame_ms,
                                 status=status, characters=len(text), audio_ms=audio_ms,
                                 text_sha256=sha256(text.encode('utf8')).hexdigest() if text else None))
        session.commit()


@serialized_command
def history(drill_id, username):
    from app.api.routes import operations
    with operations.SessionLocal() as session:
        operations.require_drill(session, drill_id, username)
        rows = session.scalars(select(SpeechRecord).where(
            SpeechRecord.drill_session_id == drill_id).order_by(SpeechRecord.created_at.desc()).limit(100))
        return {'items': [{key: getattr(row, key) for key in ('id', 'created_at', 'elapsed_seconds',
                          'source_sequence', 'kind', 'provider', 'status', 'characters', 'audio_ms',
                          'first_frame_ms', 'total_ms')} for row in rows]}
