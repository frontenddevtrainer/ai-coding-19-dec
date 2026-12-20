"""Role checks for routes. The API enforces each check on every request."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException

from talentmatch.api.auth import CurrentUser
from talentmatch.auth.roles import (
    AUDIT_READER_ROLES,
    can_view_vacancy,
)
from talentmatch.auth.user import AuthenticatedUser, Role
from talentmatch.core.structured_logging import log_event

__all__ = [
    "AuditReader",
    "authorize_vacancy_view",
    "require_audit_reader",
    "require_roles",
]

logger = logging.getLogger("talentmatch.api.authz")

# Body generic hai: client ko pata nahi chalna chahiye ki kaun se roles hain.
_FORBIDDEN_DETAIL = "Forbidden."
# Chhupi vacancy par 404: API ye na bataye ki vacancy maujood hai.
_NOT_FOUND_DETAIL = "Not found."


def _forbidden(reason: str) -> HTTPException:
    log_event(logger, logging.WARNING, "access_denied", reason=reason)
    return HTTPException(status_code=403, detail=_FORBIDDEN_DETAIL)


def _not_found(reason: str) -> HTTPException:
    log_event(logger, logging.WARNING, "access_denied", reason=reason)
    return HTTPException(status_code=404, detail=_NOT_FOUND_DETAIL)


def require_roles(*roles: Role) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """Make a dependency that returns the user, or raises 403 without a listed role.

    Args:
        roles: The roles that may use the route. One match is enough.
    """
    allowed = frozenset(roles)

    def dependency(user: CurrentUser) -> AuthenticatedUser:
        if not user.roles & allowed:
            raise _forbidden("missing_role")
        return user

    return dependency


require_audit_reader = require_roles(*sorted(AUDIT_READER_ROLES))
"""Dependency for the audit trail routes (story #26)."""

AuditReader = Annotated[AuthenticatedUser, Depends(require_audit_reader)]


def authorize_vacancy_view(user: AuthenticatedUser, *, owner_object_id: str) -> None:
    """Raise 404 if the user cannot see the vacancy. Story #13 calls this.

    The answer is the same as for a vacancy that does not exist. A 403 would show
    that the vacancy exists.

    Args:
        user: The authenticated user.
        owner_object_id: The Entra ID object ID of the owner of the vacancy.
    """
    if not can_view_vacancy(user, owner_object_id=owner_object_id):
        raise _not_found("vacancy_not_visible")
