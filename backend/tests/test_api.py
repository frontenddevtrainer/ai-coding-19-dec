from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from talentmatch.api.app import create_app
from talentmatch.auth.verifier import TokenVerifier
from talentmatch.core.correlation import CORRELATION_HEADER, accept_correlation_id
from talentmatch.core.settings import AppConfig


@pytest.fixture
def client(app_config: AppConfig, token_verifier: TokenVerifier) -> TestClient:
    return TestClient(create_app(app_config, token_verifier=token_verifier))


def test_health_answers_ok(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_response_has_a_new_correlation_id_when_the_request_has_none(
    client: TestClient,
) -> None:
    first = client.get("/api/health").headers[CORRELATION_HEADER]
    second = client.get("/api/health").headers[CORRELATION_HEADER]

    assert accept_correlation_id(first) == first
    assert first != second


def test_response_returns_the_correlation_id_of_the_request(client: TestClient) -> None:
    response = client.get(
        "/api/health", headers={CORRELATION_HEADER: "caller-id-12345"}
    )

    assert response.headers[CORRELATION_HEADER] == "caller-id-12345"


def test_response_replaces_an_unsafe_correlation_id(client: TestClient) -> None:
    response = client.get("/api/health", headers={CORRELATION_HEADER: "bad id!"})

    assert response.headers[CORRELATION_HEADER] != "bad id!"


def test_each_request_is_logged_with_its_correlation_id(
    client: TestClient, log_lines: Callable[[], list[dict[str, object]]]
) -> None:
    client.get(
        "/api/health?email=synthetic@example.invalid",
        headers={CORRELATION_HEADER: "logged-id-12345"},
    )

    event = log_lines()[-1]
    assert event["event"] == "http_request"
    assert event["correlation_id"] == "logged-id-12345"
    assert event["path"] == "/api/health"
    assert event["status_code"] == 200


def test_query_string_is_not_logged(
    client: TestClient, log_lines: Callable[[], list[dict[str, object]]]
) -> None:
    client.get("/api/health?email=synthetic@example.invalid")

    assert "synthetic@example.invalid" not in str(log_lines())
