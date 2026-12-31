"""Durable materialized snapshots for fast reconnect and process restart recovery."""

from __future__ import annotations

from copy import deepcopy

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.operations import DrillEvent, DrillSession, DrillStateSnapshot
from app.services.snapshot_codec import encode_snapshot, decode_snapshot


SNAPSHOT_INTERVAL_SECONDS = 5
MAX_SNAPSHOTS_PER_DRILL = 120


def _latest_snapshot(
    session: Session, drill_id: str, *, through: int | None = None,
) -> DrillStateSnapshot | None:
    # MySQL can exhaust its sort buffer if it sorts the entire JSON payload.
    # Rank only IDs, then read the winning row in the same statement.
    ids = select(DrillStateSnapshot.id).where(DrillStateSnapshot.drill_session_id == drill_id)
    if through is not None:
        ids = ids.where(DrillStateSnapshot.elapsed_seconds <= through)
    latest_id = ids.order_by(
        DrillStateSnapshot.elapsed_seconds.desc(), DrillStateSnapshot.created_at.desc(),
    ).limit(1).scalar_subquery()
    return session.scalar(select(DrillStateSnapshot).where(DrillStateSnapshot.id == latest_id))


def persist_snapshot(
    session: Session,
    drill: DrillSession,
    payload: dict,
    *,
    force: bool = False,
) -> DrillStateSnapshot | None:
    version = payload.get("state_version")
    if not version:
        return None
    latest = _latest_snapshot(session, drill.id)
    if latest and latest.state_version == version:
        return latest
    elapsed = int(payload.get("elapsed_seconds", 0))
    if not force and latest and elapsed - latest.elapsed_seconds < SNAPSHOT_INTERVAL_SECONDS:
        return None
    world = payload.get("simulation", {}).get("world")
    # Static topology/population inputs already live in the immutable creation
    # event. Keep runtime snapshots compact instead of duplicating that world
    # in every five-second record (up to 120 copies per exercise).
    if world and world.get("schema_version", 0) >= 3:
        stored_payload = deepcopy({**payload, "simulation": {**payload["simulation"], "world": None}})
        stored_payload["_frozen_world_ref"] = True
    else:
        stored_payload = deepcopy(payload)
    if world and world.get("schema_version", 0) >= 3:
        from app.services.simulation_checkpoints import recall
        checkpoint = recall(world, elapsed)
        if checkpoint and checkpoint["now"] == elapsed:
            stored_payload["_engine_checkpoint"] = checkpoint
    record = DrillStateSnapshot(
        drill_session_id=drill.id,
        state_version=version,
        event_sequence=int(payload.get("latest_event_sequence", 0)),
        elapsed_seconds=elapsed,
        payload=encode_snapshot(stored_payload),
    )
    try:
        with session.begin_nested():
            session.add(record)
            session.flush()
    except IntegrityError:
        return session.scalar(select(DrillStateSnapshot).where(
            DrillStateSnapshot.drill_session_id == drill.id,
            DrillStateSnapshot.state_version == version,
        ))
    stale_ids = list(session.scalars(
        select(DrillStateSnapshot.id)
        .where(DrillStateSnapshot.drill_session_id == drill.id)
        .order_by(DrillStateSnapshot.elapsed_seconds.desc(), DrillStateSnapshot.created_at.desc())
        .offset(MAX_SNAPSHOTS_PER_DRILL)
    ))
    if stale_ids:
        session.execute(delete(DrillStateSnapshot).where(DrillStateSnapshot.id.in_(stale_ids)))
    return record


def load_snapshot(session: Session, drill_id: str, version: str | None = None) -> dict | None:
    if version:
        record = session.scalar(select(DrillStateSnapshot).where(
            DrillStateSnapshot.drill_session_id == drill_id,
            DrillStateSnapshot.state_version == version,
        ))
    else:
        record = _latest_snapshot(session, drill_id)
    if not record:
        return None
    payload = decode_snapshot(record.payload)
    if payload is None:
        return None
    payload.pop("_engine_checkpoint", None)
    if payload.pop("_frozen_world_ref", False):
        from app.services.exercise_world import frozen_world
        drill = session.get(DrillSession, drill_id)
        world = frozen_world(session, drill) if drill else None
        if not world:
            return None  # Rebuild rather than expose a partially restored snapshot.
        if world.get('scenario_contract', {}).get('code') == 'outdoor_patrol':
            # The immutable layout excludes live occupants, incidents and their
            # tasks. Restore exactly this receipt prefix, including same-second
            # actions on a paused drill, before returning it to sockets/replays.
            from app.services.map_director import observed_patrol_world, project_history
            events = list(session.scalars(select(DrillEvent).where(
                DrillEvent.drill_session_id == drill_id,
                DrillEvent.sequence <= record.event_sequence,
                DrillEvent.event_type.in_(('map.placed','map.incident','task.completed','fire.ignited')),
            ).order_by(DrillEvent.sequence)))
            patrol = world.pop('patrol', None)
            if patrol:
                observed_patrol_world(world, patrol, events, record.elapsed_seconds)
            project_history(world, events, record.elapsed_seconds)
        payload["simulation"]["world"] = world
    return payload


def restore_engine_checkpoint(session: Session, drill_id: str, world: dict, elapsed: int):
    """GET remains read-only; only existing engine snapshots seed the process cache."""
    from app.services.simulation_checkpoints import recall, remember
    if recall(world, elapsed) is not None:
        return
    record = _latest_snapshot(session, drill_id, through=elapsed)
    if record:
        payload = decode_snapshot(record.payload)
        if payload:
            remember(world, payload.get("_engine_checkpoint"))
