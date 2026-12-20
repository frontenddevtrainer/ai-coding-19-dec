"""The four roles of the API and the rules that say what each role can do."""

from __future__ import annotations

from enum import StrEnum

from talentmatch.auth.user import AuthenticatedUser, Role

__all__ = [
    "AUDIT_READER_ROLES",
    "VacancyVisibility",
    "can_read_audit",
    "can_view_vacancy",
    "vacancy_visibility",
]

AUDIT_READER_ROLES = frozenset({Role.IG_AUDITOR, Role.HR_ADMIN})

# Recruiter aur hr_admin ko sab vacancies dikhti hain. ig_auditor ko koi nahi.
_ALL_VACANCY_ROLES = frozenset({Role.RECRUITER, Role.HR_ADMIN})


class VacancyVisibility(StrEnum):
    """Which vacancies a user can see. Story #13 uses it to filter a list query."""

    ALL = "all"
    OWN = "own"
    NONE = "none"


def vacancy_visibility(user: AuthenticatedUser) -> VacancyVisibility:
    """Return the widest visibility that any role of the user gives."""
    if user.roles & _ALL_VACANCY_ROLES:
        return VacancyVisibility.ALL
    if Role.HIRING_MANAGER in user.roles:
        return VacancyVisibility.OWN
    return VacancyVisibility.NONE


def can_view_vacancy(user: AuthenticatedUser, *, owner_object_id: str) -> bool:
    """Say if the user can see one vacancy.

    Args:
        user: The authenticated user.
        owner_object_id: The Entra ID object ID of the owner of the vacancy.
    """
    visibility = vacancy_visibility(user)
    if visibility is VacancyVisibility.ALL:
        return True
    return visibility is VacancyVisibility.OWN and user.object_id == owner_object_id


def can_read_audit(user: AuthenticatedUser) -> bool:
    """Say if the user can read the audit trail."""
    return bool(user.roles & AUDIT_READER_ROLES)
