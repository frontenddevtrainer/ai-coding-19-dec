from __future__ import annotations

import pytest

from talentmatch.auth.roles import (
    VacancyVisibility,
    can_read_audit,
    can_view_vacancy,
    vacancy_visibility,
)
from talentmatch.auth.user import AuthenticatedUser, Role

OWNER_ID = "22222222-2222-2222-2222-222222222222"
OTHER_ID = "33333333-3333-3333-3333-333333333333"


def user_with(*roles: Role, object_id: str = OWNER_ID) -> AuthenticatedUser:
    return AuthenticatedUser(object_id=object_id, roles=frozenset(roles))


@pytest.mark.parametrize(
    ("roles", "visibility"),
    [
        ((Role.RECRUITER,), VacancyVisibility.ALL),
        ((Role.HR_ADMIN,), VacancyVisibility.ALL),
        ((Role.HIRING_MANAGER,), VacancyVisibility.OWN),
        ((Role.IG_AUDITOR,), VacancyVisibility.NONE),
        ((), VacancyVisibility.NONE),
        ((Role.HIRING_MANAGER, Role.RECRUITER), VacancyVisibility.ALL),
        ((Role.HIRING_MANAGER, Role.IG_AUDITOR), VacancyVisibility.OWN),
    ],
)
def test_vacancy_visibility_of_each_role(
    roles: tuple[Role, ...], visibility: VacancyVisibility
) -> None:
    assert vacancy_visibility(user_with(*roles)) is visibility


@pytest.mark.parametrize(
    ("roles", "viewer_id", "expected"),
    [
        ((Role.HIRING_MANAGER,), OWNER_ID, True),
        ((Role.HIRING_MANAGER,), OTHER_ID, False),
        ((Role.RECRUITER,), OTHER_ID, True),
        ((Role.HR_ADMIN,), OTHER_ID, True),
        ((Role.IG_AUDITOR,), OWNER_ID, False),
        ((), OWNER_ID, False),
    ],
)
def test_vacancy_view_depends_on_role_and_owner(
    roles: tuple[Role, ...], viewer_id: str, expected: bool
) -> None:
    user = user_with(*roles, object_id=viewer_id)

    assert can_view_vacancy(user, owner_object_id=OWNER_ID) is expected


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        (Role.IG_AUDITOR, True),
        (Role.HR_ADMIN, True),
        (Role.RECRUITER, False),
        (Role.HIRING_MANAGER, False),
    ],
)
def test_only_ig_auditor_and_hr_admin_read_the_audit_trail(
    role: Role, expected: bool
) -> None:
    assert can_read_audit(user_with(role)) is expected


def test_user_without_roles_cannot_read_the_audit_trail() -> None:
    assert can_read_audit(user_with()) is False
