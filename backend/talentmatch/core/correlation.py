"""Correlation IDs. One ID follows one request or one queue job through the system."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import uuid4

__all__ = [
    "CORRELATION_HEADER",
    "accept_correlation_id",
    "correlation_scope",
    "current_correlation_id",
    "propagation_headers",
]

CORRELATION_HEADER = "X-Correlation-ID"

# Bahar se aane wali ID log mein jaati hai, isliye sirf safe characters allow hain.
_VALID_ID = re.compile(r"[A-Za-z0-9-]{8,64}")

_current: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def current_correlation_id() -> str | None:
    """Return the correlation ID of the running request or job, if there is one."""
    return _current.get()


def accept_correlation_id(candidate: str | None) -> str | None:
    """Return the candidate if it is a safe ID, and `None` if it is not.

    The ID comes from outside the system, so it is validated before it enters a log.
    """
    if candidate is not None and _VALID_ID.fullmatch(candidate):
        return candidate
    return None


@contextmanager
def correlation_scope(correlation_id: str | None = None) -> Iterator[str]:
    """Run a block with a correlation ID. Make a new ID if none is given.

    Use this at each boundary: the HTTP middleware, and the start of a queue job.
    A queue job passes the ID that the publisher put in the message.
    """
    resolved = accept_correlation_id(correlation_id) or uuid4().hex
    token = _current.set(resolved)
    try:
        yield resolved
    finally:
        _current.reset(token)


def propagation_headers() -> dict[str, str]:
    """Return the headers that carry the ID on an outgoing call or queue message."""
    correlation_id = current_correlation_id()
    if correlation_id is None:
        return {}
    return {CORRELATION_HEADER: correlation_id}
