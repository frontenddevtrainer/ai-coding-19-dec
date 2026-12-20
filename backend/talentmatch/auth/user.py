"""The caller that the API has authenticated."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

__all__ = ["AuthenticatedUser", "Role"]


class Role(StrEnum):
    """The four roles. The value is the name that the API shows to clients."""

    RECRUITER = "recruiter"
    HIRING_MANAGER = "hiring_manager"
    HR_ADMIN = "hr_admin"
    IG_AUDITOR = "ig_auditor"


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Identity fields from a valid access token.

    `roles` is empty when the user is in no mapped group.
    """

    object_id: str
    display_name: str | None = None
    roles: frozenset[Role] = frozenset()
