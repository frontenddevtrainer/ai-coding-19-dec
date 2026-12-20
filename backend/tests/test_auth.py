from __future__ import annotations

import time
from collections.abc import Callable

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from talentmatch.api.app import create_app
from talentmatch.auth.verifier import TokenVerifier
from talentmatch.core.correlation import CORRELATION_HEADER
from talentmatch.core.settings import AppConfig

LogReader = Callable[[], list[dict[str, object]]]
TokenFactory = Callable[..., str]


@pytest.fixture
def client(app_config: AppConfig, token_verifier: TokenVerifier) -> TestClient:
    return TestClient(create_app(app_config, token_verifier=token_verifier))


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_valid_token_gives_the_identity_of_the_user(
    client: TestClient, make_token: TokenFactory, object_id: str
) -> None:
    response = client.get("/api/me", headers=bearer(make_token()))

    assert response.status_code == 200
    assert response.json() == {
        "object_id": object_id,
        "display_name": "Synthetic User",
        "roles": [],
    }


def test_display_name_is_null_when_the_token_has_no_name(
    client: TestClient, make_token: TokenFactory, object_id: str
) -> None:
    response = client.get("/api/me", headers=bearer(make_token(name=None)))

    assert response.json() == {
        "object_id": object_id,
        "display_name": None,
        "roles": [],
    }


def test_health_stays_open_without_a_token(client: TestClient) -> None:
    assert client.get("/api/health").status_code == 200


def test_request_without_a_token_is_rejected(client: TestClient) -> None:
    response = client.get("/api/me")

    assert response.status_code == 401


def test_unknown_path_without_a_token_is_rejected(client: TestClient) -> None:
    # Deny by default: a path without a route must not show that it is missing.
    assert client.get("/api/not-a-route").status_code == 401
    assert client.get("/api/openapi.json").status_code == 401


def test_expired_token_is_rejected(
    client: TestClient, make_token: TokenFactory
) -> None:
    now = int(time.time())
    token = make_token(nbf=now - 7200, exp=now - 3600)

    assert client.get("/api/me", headers=bearer(token)).status_code == 401


def test_token_that_is_not_valid_yet_is_rejected(
    client: TestClient, make_token: TokenFactory
) -> None:
    now = int(time.time())
    token = make_token(nbf=now + 3600, exp=now + 7200)

    assert client.get("/api/me", headers=bearer(token)).status_code == 401


def test_token_for_another_audience_is_rejected(
    client: TestClient, make_token: TokenFactory
) -> None:
    token = make_token(aud="api://another-api")

    assert client.get("/api/me", headers=bearer(token)).status_code == 401


def test_token_from_another_issuer_is_rejected(
    client: TestClient, make_token: TokenFactory
) -> None:
    token = make_token(
        iss="https://login.microsoftonline.com/00000000-0000-0000-0000-00000000bbbb/v2.0"
    )

    assert client.get("/api/me", headers=bearer(token)).status_code == 401


def test_token_with_a_bad_signature_is_rejected(
    client: TestClient, make_token: TokenFactory
) -> None:
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    token = make_token(key=other_key)

    assert client.get("/api/me", headers=bearer(token)).status_code == 401


def test_unsigned_token_is_rejected(client: TestClient) -> None:
    now = int(time.time())
    token = jwt.encode(
        {"iss": "x", "aud": "x", "exp": now + 3600, "nbf": now, "oid": "x"},
        key="",
        algorithm="none",
    )

    assert client.get("/api/me", headers=bearer(token)).status_code == 401


@pytest.mark.parametrize("missing_claim", ["exp", "nbf", "oid"])
def test_token_without_a_required_claim_is_rejected(
    missing_claim: str, client: TestClient, make_token: TokenFactory
) -> None:
    token = make_token(**{missing_claim: None})

    assert client.get("/api/me", headers=bearer(token)).status_code == 401


@pytest.mark.parametrize(
    "authorization",
    ["Bearer", "Bearer ", "Basic abc", "Bearer not-a-token", "token-only"],
)
def test_malformed_authorization_header_is_rejected(
    authorization: str, client: TestClient
) -> None:
    response = client.get("/api/me", headers={"Authorization": authorization})

    assert response.status_code == 401


def test_rejection_has_a_bearer_challenge_and_a_generic_body(
    client: TestClient, make_token: TokenFactory
) -> None:
    expired = make_token(exp=int(time.time()) - 3600)
    wrong_audience = make_token(aud="api://another-api")

    first = client.get("/api/me", headers=bearer(expired))
    second = client.get("/api/me", headers=bearer(wrong_audience))
    third = client.get("/api/me")

    assert first.headers["WWW-Authenticate"] == "Bearer"
    assert first.json() == {"detail": "Not authenticated."}
    assert first.json() == second.json() == third.json()


def test_rejection_carries_a_correlation_id(client: TestClient) -> None:
    response = client.get("/api/me", headers={CORRELATION_HEADER: "caller-id-12345"})

    assert response.headers[CORRELATION_HEADER] == "caller-id-12345"


@pytest.mark.parametrize(
    ("claims", "reason"),
    [
        ({"exp": int(time.time()) - 3600}, "expired"),
        ({"aud": "api://another-api"}, "wrong_audience"),
        ({"oid": None}, "missing_claim"),
    ],
)
def test_rejection_is_logged_with_a_reason_code_only(
    claims: dict[str, object],
    reason: str,
    client: TestClient,
    make_token: TokenFactory,
    log_lines: LogReader,
) -> None:
    client.get("/api/me", headers=bearer(make_token(**claims)))

    events = [line for line in log_lines() if line["event"] == "auth_rejected"]
    assert len(events) == 1
    assert events[0]["reason"] == reason


def test_token_and_claims_never_appear_in_logs(
    client: TestClient,
    make_token: TokenFactory,
    log_lines: LogReader,
    object_id: str,
) -> None:
    accepted = make_token()
    expired = make_token(exp=int(time.time()) - 3600)
    wrong_audience = make_token(aud="api://another-api")

    client.get("/api/me", headers=bearer(accepted))
    client.get("/api/me", headers=bearer(expired))
    client.get("/api/me", headers=bearer(wrong_audience))
    client.get("/api/me", headers=bearer(accepted[:-4] + "AAAA"))

    logged = str(log_lines())
    for secret in (accepted, expired, wrong_audience):
        assert secret not in logged
        assert secret.split(".")[1] not in logged
    assert "Synthetic User" not in logged
    assert object_id not in logged
