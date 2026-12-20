"""ASGI middleware: correlation ID and one log event for each request."""

from __future__ import annotations

import logging
import time

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from talentmatch.core.correlation import (
    CORRELATION_HEADER,
    accept_correlation_id,
    correlation_scope,
)
from talentmatch.core.structured_logging import log_event

__all__ = ["RequestContextMiddleware"]

logger = logging.getLogger("talentmatch.api.http")


class RequestContextMiddleware:
    """Give each request a correlation ID, return it in a header, and log the result."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = accept_correlation_id(Headers(scope=scope).get(CORRELATION_HEADER))
        started = time.perf_counter()
        status_code = 500

        with correlation_scope(incoming) as correlation_id:

            async def send_with_header(message: Message) -> None:
                nonlocal status_code
                if message["type"] == "http.response.start":
                    status_code = message["status"]
                    MutableHeaders(scope=message)[CORRELATION_HEADER] = correlation_id
                await send(message)

            try:
                await self.app(scope, receive, send_with_header)
            except Exception:
                # Top-level boundary: log karke dobara raise karte hain (PY-08).
                logger.exception(
                    "http_request_failed",
                    extra={"fields": self._fields(scope, 500, started)},
                )
                raise

            log_event(
                logger,
                logging.INFO,
                "http_request",
                **self._fields(scope, status_code, started),
            )

    @staticmethod
    def _fields(scope: Scope, status_code: int, started: float) -> dict[str, object]:
        # Query string jaan-boojh kar nahi likhte, usme personal data aa sakta hai.
        return {
            "method": scope["method"],
            "path": scope["path"],
            "status_code": status_code,
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        }
