"""Bearer-token check for every API request, and the `current_user` dependency."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import Depends, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from talentmatch.auth.user import AuthenticatedUser
from talentmatch.auth.verifier import (
    AuthenticationError,
    RejectionReason,
    TokenVerifier,
)
from talentmatch.core.structured_logging import log_event

__all__ = ["AuthMiddleware", "CurrentUser", "current_user"]

logger = logging.getLogger("talentmatch.api.auth")

_BEARER_PREFIX = "bearer "
# Body mein detail nahi: attacker ko token ki galti ka pata nahi chalna chahiye.
_UNAUTHORIZED_BODY = {"detail": "Not authenticated."}


class AuthMiddleware:
    """Reject each request without a valid token. Only the open paths skip the check.

    Deny by default: a new route is protected without extra code.
    """

    def __init__(
        self, app: ASGIApp, *, verifier: TokenVerifier, open_paths: frozenset[str]
    ) -> None:
        self.app = app
        self._verifier = verifier
        self._open_paths = open_paths

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in self._open_paths:
            await self.app(scope, receive, send)
            return

        try:
            token = _bearer_token(Headers(scope=scope).get("authorization"))
            # Pehli baar JWKS network se aati hai, isliye event loop block nahi karte.
            user = await run_in_threadpool(self._verifier.verify, token)
        except AuthenticationError as err:
            log_event(logger, logging.WARNING, "auth_rejected", reason=err.reason.value)
            response = JSONResponse(
                _UNAUTHORIZED_BODY,
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return

        scope.setdefault("state", {})["user"] = user
        await self.app(scope, receive, send)


def _bearer_token(header: str | None) -> str:
    if header is None:
        raise AuthenticationError(RejectionReason.MISSING_TOKEN)
    if not header.lower().startswith(_BEARER_PREFIX):
        raise AuthenticationError(RejectionReason.MALFORMED_HEADER)
    token = header[len(_BEARER_PREFIX) :].strip()
    if not token:
        raise AuthenticationError(RejectionReason.MALFORMED_HEADER)
    return token


def current_user(request: Request) -> AuthenticatedUser:
    """FastAPI dependency: the user that `AuthMiddleware` authenticated."""
    user = request.state.user
    if not isinstance(user, AuthenticatedUser):
        # Middleware nahi chala matlab wiring galat hai. Chup-chaap allow nahi (U-03).
        raise TypeError("AuthMiddleware did not run for this request.")
    return user


CurrentUser = Annotated[AuthenticatedUser, Depends(current_user)]
