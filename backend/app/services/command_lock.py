"""Process-local serialization for the SQLite development transaction boundary."""
from contextvars import ContextVar
from functools import wraps
from inspect import signature
from threading import RLock

_command_lock = RLock()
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


def serialized_command(function):
    # Reentrant: the workflow and command application may call the same handler.
    @wraps(function)
    def wrapped(*args, **kwargs):
        with _command_lock:
            return function(*args, **kwargs)
    # Resolve postponed annotations in the decorated function's own module.
    # FastAPI otherwise resolves route types against this lock module after
    # extraction and may interpret model parameters as ordinary query fields.
    wrapped.__signature__ = signature(function, eval_str=True)
    return wrapped
