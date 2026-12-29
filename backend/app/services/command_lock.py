"""Process-local serialization of exercise commands and security writes."""
from contextvars import ContextVar
from functools import wraps
from inspect import signature
from threading import RLock

_command_lock = RLock()
_security_lock = RLock()
_command_times: ContextVar[dict | None] = ContextVar('command_times', default=None)


def command_elapsed(drill, read):
    times = _command_times.get()
    if times is None or drill.status != 'running':
        return read(drill)
    if drill.id not in times:
        times[drill.id] = read(drill)
    return times[drill.id]


def timed_command(function):
    """Pin the first projection until this command (including nested handlers) returns."""
    @wraps(function)
    def wrapped(*args, **kwargs):
        if _command_times.get() is not None:
            return function(*args, **kwargs)
        token = _command_times.set({})
        try:
            return function(*args, **kwargs)
        finally:
            _command_times.reset(token)
    wrapped.__signature__ = signature(function, eval_str=True)
    return wrapped


def serialized_security(function):
    """Keep admission and session writes ordered, independently of MySQL drill catch-up."""
    return serialized_command(function, security=True)


def serialized_command(function, *, security=False):
    # Reentrant: the workflow and command application may call the same handler.
    @wraps(function)
    def wrapped(*args, **kwargs):
        lock = _command_lock
        if security:
            from app.core.database import engine
            # SQLite still needs one writer gate, including session rotation.
            if engine.dialect.name == 'mysql':
                lock = _security_lock
        with lock:
            return function(*args, **kwargs)
    # Resolve postponed annotations in the decorated function's own module.
    # FastAPI otherwise resolves route types against this lock module after
    # extraction and may interpret model parameters as ordinary query fields.
    wrapped.__signature__ = signature(function, eval_str=True)
    return wrapped
