"""Connection-scoped, read-only projection for a director's latest goal plan.

The scene and plan have separate revisions: approval and cancellation can happen
while the scene clock is paused. Never cache this private projection in the
shared drill snapshot or send it to participant sockets.
"""
from hashlib import sha256

from app.services.agent_index import fetch_runs, recent_headers
from app.services.goal_roads import road_options


class AgentProjection:
    def __init__(self):
        self._key = None
        self._value = None

    def read(self, session, drill, username: str, data: dict):
        from app.services.agent_workflow import buildings_for, run_payload
        from app.services.community_priorities import responsibility_view

        headers = recent_headers(session, drill.id, username)
        key = (drill.id, username, data["state_version"], data["status"],
               tuple((run.id, run.revision, run.status, run.updated_at.isoformat()) for run in headers))
        if key == self._key:
            return self._value
        runs = fetch_runs(session, [row.id for row in headers])
        value = {"id": drill.id, "state_version": "agent:" + sha256(repr(key).encode()).hexdigest(),
                 "source_version": data["state_version"], "drill_status": data["status"],
                 "buildings": buildings_for(data), "roads":road_options(data), "runs": [run_payload(session, run, data) for run in runs],
                 "responsibilities": responsibility_view(data)}
        self._key, self._value = key, value
        return value
