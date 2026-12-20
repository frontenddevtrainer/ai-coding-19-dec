from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from talentmatch.api.app import create_app
from talentmatch.api.auth import CurrentUser
from talentmatch.api.authz import (
    AuditReader,
    authorize_vacancy_view,
    require_roles,
)
from talentmatch.auth.user import AuthenticatedUser, Role
from talentmatch.auth.verifier import TokenVerifier
from talentmatch.core.settings import AppConfig

LogReader = Callable[[], list[dict[str, object]]]
TokenFactory = Callable[..., str]

# `make_token` fixture jo `oid` claim sign karta hai, yeh wahi value hai.
TEST_OBJECT_ID = "11111111-1111-1111-1111-111111111111"
OTHER_OWNER_ID = "44444444-4444-4444-4444-444444444444"
ALL_ROLES = list(Role)


def add_probe_routes(app: FastAPI) -> None:
    """Routes only for tests. Real endpoints come with later stories."""

    @app.get("/api/probe/recruiter-only")
    def recruiter_only(
        user: AuthenticatedUser = Depends(require_roles(Role.RECRUITER)),  # noqa: B008
    ) -> dict[str, str]:
        return {"object_id": user.object_id}

    @app.get("/api/probe/audit")
    def audit(user: AuditReader) -> dict[str, str]:
        return {"object_id": user.object_id}

    @app.get("/api/probe/vacancies/{owner_object_id}")
    def vacancy(owner_object_id: str, user: CurrentUser) -> dict[str, str]:
        authorize_vacancy_view(user, owner_object_id=owner_object_id)
        return {"owner": owner_object_id}


@pytest.fixture
def client(app_config: AppConfig, token_verifier: TokenVerifier) -> TestClient:
    app = create_app(app_config, token_verifier=token_verifier)
    add_probe_routes(app)
    return TestClient(app)


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def token_for(
    make_token: TokenFactory, role_group_ids: dict[Role, str]
) -> Callable[..., dict[str, str]]:
    def build(*roles: Role) -> dict[str, str]:
        return bearer(make_token(groups=[role_group_ids[role] for role in roles]))

    return build


# Matrix: role x capability. Own case mein hiring manager TEST_OBJECT_ID ka owner hai.
@pytest.mark.parametrize(
    ("roles", "path", "status"),
    [
        ((Role.RECRUITER,), "/api/me", 200),
        ((Role.HIRING_MANAGER,), "/api/me", 200),
        ((Role.HR_ADMIN,), "/api/me", 200),
        ((Role.IG_AUDITOR,), "/api/me", 200),
        ((), "/api/me", 200),
        ((Role.RECRUITER,), "/api/probe/recruiter-only", 200),
        ((Role.HIRING_MANAGER,), "/api/probe/recruiter-only", 403),
        ((Role.HR_ADMIN,), "/api/probe/recruiter-only", 403),
        ((Role.IG_AUDITOR,), "/api/probe/recruiter-only", 403),
        ((), "/api/probe/recruiter-only", 403),
        ((Role.RECRUITER,), "/api/probe/audit", 403),
        ((Role.HIRING_MANAGER,), "/api/probe/audit", 403),
        ((Role.HR_ADMIN,), "/api/probe/audit", 200),
        ((Role.IG_AUDITOR,), "/api/probe/audit", 200),
        ((), "/api/probe/audit", 403),
        ((Role.RECRUITER,), f"/api/probe/vacancies/{OTHER_OWNER_ID}", 200),
        ((Role.HIRING_MANAGER,), f"/api/probe/vacancies/{OTHER_OWNER_ID}", 404),
        ((Role.HIRING_MANAGER,), f"/api/probe/vacancies/{TEST_OBJECT_ID}", 200),
        ((Role.HR_ADMIN,), f"/api/probe/vacancies/{OTHER_OWNER_ID}", 200),
        ((Role.IG_AUDITOR,), f"/api/probe/vacancies/{TEST_OBJECT_ID}", 404),
        ((), f"/api/probe/vacancies/{TEST_OBJECT_ID}", 404),
    ],
)
def test_role_matrix_on_each_protected_route(
    roles: tuple[Role, ...],
    path: str,
    status: int,
    client: TestClient,
    token_for: Callable[..., dict[str, str]],
) -> None:
    response = client.get(path, headers=token_for(*roles))

    assert response.status_code == status


@pytest.mark.parametrize(
    "path",
    [
        "/api/probe/recruiter-only",
        "/api/probe/audit",
        f"/api/probe/vacancies/{TEST_OBJECT_ID}",
    ],
)
def test_protected_route_without_a_token_is_401_not_403(
    path: str, client: TestClient
) -> None:
    assert client.get(path).status_code == 401


@pytest.mark.parametrize("role", ALL_ROLES)
def test_me_returns_the_role_of_the_user(
    role: Role,
    client: TestClient,
    make_token: TokenFactory,
    token_for: Callable[..., dict[str, str]],
) -> None:
    response = client.get("/api/me", headers=token_for(role))

    assert response.json()["roles"] == [role.value]


def test_me_returns_several_roles_in_a_stable_order(
    client: TestClient,
    make_token: TokenFactory,
    token_for: Callable[..., dict[str, str]],
) -> None:
    headers = token_for(Role.RECRUITER, Role.HIRING_MANAGER)

    assert client.get("/api/me", headers=headers).json()["roles"] == [
        "hiring_manager",
        "recruiter",
    ]


@pytest.mark.parametrize(
    "groups",
    [
        ["00000000-0000-0000-0000-0000000000ff"],
        ["not-a-guid", 5, None],
        [],
        "00000000-0000-0000-0000-000000000003",
    ],
)
def test_unmapped_or_bad_groups_give_no_roles(
    groups: object, client: TestClient, make_token: TokenFactory
) -> None:
    response = client.get("/api/me", headers=bearer(make_token(groups=groups)))

    assert response.status_code == 200
    assert response.json()["roles"] == []


def test_token_without_a_groups_claim_gives_no_roles(
    client: TestClient, make_token: TokenFactory
) -> None:
    response = client.get("/api/me", headers=bearer(make_token()))

    assert response.json()["roles"] == []


def test_group_id_in_upper_case_gives_the_role(
    client: TestClient, make_token: TokenFactory, role_group_ids: dict[Role, str]
) -> None:
    group = role_group_ids[Role.HR_ADMIN].upper()

    response = client.get("/api/me", headers=bearer(make_token(groups=[group])))

    assert response.json()["roles"] == ["hr_admin"]


def test_group_overage_gives_no_roles_and_logs_a_reason_code(
    client: TestClient, make_token: TokenFactory, log_lines: LogReader
) -> None:
    token = make_token(
        _claim_names={"groups": "src1"},
        _claim_sources={"src1": {"endpoint": "https://graph.example.invalid/x"}},
    )

    response = client.get("/api/probe/audit", headers=bearer(token))

    events = [line for line in log_lines() if line["event"] == "roles_unavailable"]
    assert response.status_code == 403
    assert [event["reason"] for event in events] == ["group_overage"]


def test_forbidden_body_is_generic(
    client: TestClient,
    make_token: TokenFactory,
    token_for: Callable[..., dict[str, str]],
) -> None:
    audit = client.get("/api/probe/audit", headers=token_for())
    recruiter = client.get(
        "/api/probe/recruiter-only", headers=token_for(Role.IG_AUDITOR)
    )

    assert audit.json() == recruiter.json() == {"detail": "Forbidden."}


def test_hidden_vacancy_looks_like_a_missing_one(
    client: TestClient, token_for: Callable[..., dict[str, str]]
) -> None:
    hidden = client.get(
        f"/api/probe/vacancies/{OTHER_OWNER_ID}",
        headers=token_for(Role.HIRING_MANAGER),
    )
    no_rights = client.get(
        f"/api/probe/vacancies/{TEST_OBJECT_ID}", headers=token_for(Role.IG_AUDITOR)
    )

    assert hidden.status_code == no_rights.status_code == 404
    assert hidden.json() == no_rights.json() == {"detail": "Not found."}


def test_denial_is_logged_with_a_reason_code_only(
    client: TestClient,
    make_token: TokenFactory,
    log_lines: LogReader,
    token_for: Callable[..., dict[str, str]],
) -> None:
    client.get("/api/probe/audit", headers=token_for(Role.RECRUITER))

    events = [line for line in log_lines() if line["event"] == "access_denied"]
    assert [event["reason"] for event in events] == ["missing_role"]


def test_group_ids_and_tokens_never_appear_in_logs_on_denial(
    client: TestClient,
    make_token: TokenFactory,
    log_lines: LogReader,
    role_group_ids: dict[Role, str],
) -> None:
    token = make_token(groups=[role_group_ids[Role.RECRUITER]])
    client.get("/api/probe/audit", headers=bearer(token))
    client.get(f"/api/probe/vacancies/{OTHER_OWNER_ID}", headers=bearer(token))
    client.get("/api/probe/audit")

    logged = str(log_lines())
    assert token not in logged
    assert token.split(".")[1] not in logged
    assert all(group not in logged for group in role_group_ids.values())
    assert "access_denied" in logged
