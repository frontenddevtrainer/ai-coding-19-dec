from __future__ import annotations

import io
import json
import logging
import time
from collections.abc import Callable, Iterator

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import SecretStr

from talentmatch.auth.user import Role
from talentmatch.auth.verifier import (
    EntraTokenVerifier,
    TokenVerifier,
    entra_issuer,
)
from talentmatch.core.settings import AppConfig, Secrets, Settings
from talentmatch.core.structured_logging import JsonFormatter

VALID_ENVIRONMENT = {
    "TALENTMATCH_KEY_VAULT_URL": "https://kv-example.vault.azure.net/",
    "TALENTMATCH_DATABASE_HOST": "db.example.internal",
    "TALENTMATCH_DATABASE_NAME": "talentmatch",
    "TALENTMATCH_DATABASE_USER": "talentmatch_app",
    "TALENTMATCH_SERVICE_BUS_NAMESPACE": "sb-example",
    "TALENTMATCH_STORAGE_ACCOUNT_NAME": "stexample",
    "TALENTMATCH_ENTRA_TENANT_ID": "00000000-0000-0000-0000-00000000aaaa",
    "TALENTMATCH_ENTRA_API_AUDIENCE": "api://synthetic-api",
    "TALENTMATCH_ENTRA_GROUP_RECRUITER": "00000000-0000-0000-0000-000000000001",
    "TALENTMATCH_ENTRA_GROUP_HIRING_MANAGER": "00000000-0000-0000-0000-000000000002",
    "TALENTMATCH_ENTRA_GROUP_HR_ADMIN": "00000000-0000-0000-0000-000000000003",
    "TALENTMATCH_ENTRA_GROUP_IG_AUDITOR": "00000000-0000-0000-0000-000000000004",
}

ROLE_GROUP_IDS = {
    Role.RECRUITER: "00000000-0000-0000-0000-000000000001",
    Role.HIRING_MANAGER: "00000000-0000-0000-0000-000000000002",
    Role.HR_ADMIN: "00000000-0000-0000-0000-000000000003",
    Role.IG_AUDITOR: "00000000-0000-0000-0000-000000000004",
}


@pytest.fixture
def valid_environment(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    for name, value in VALID_ENVIRONMENT.items():
        monkeypatch.setenv(name, value)
    return dict(VALID_ENVIRONMENT)


@pytest.fixture
def app_config() -> AppConfig:
    settings = Settings(
        key_vault_url="https://kv-example.vault.azure.net/",  # type: ignore[arg-type]  # str is parsed to HttpUrl
        database_host="db.example.internal",
        database_name="talentmatch",
        database_user="talentmatch_app",
        service_bus_namespace="sb-example",
        storage_account_name="stexample",
        entra_tenant_id="00000000-0000-0000-0000-00000000aaaa",  # type: ignore[arg-type]  # str is parsed to UUID
        entra_api_audience="api://synthetic-api",
        entra_group_recruiter=ROLE_GROUP_IDS[Role.RECRUITER],  # type: ignore[arg-type]  # str is parsed to UUID
        entra_group_hiring_manager=ROLE_GROUP_IDS[Role.HIRING_MANAGER],  # type: ignore[arg-type]  # str is parsed to UUID
        entra_group_hr_admin=ROLE_GROUP_IDS[Role.HR_ADMIN],  # type: ignore[arg-type]  # str is parsed to UUID
        entra_group_ig_auditor=ROLE_GROUP_IDS[Role.IG_AUDITOR],  # type: ignore[arg-type]  # str is parsed to UUID
    )
    return AppConfig(settings=settings, secrets=Secrets(SecretStr("synthetic-secret")))


@pytest.fixture
def log_lines() -> Iterator[Callable[[], list[dict[str, object]]]]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    package_logger = logging.getLogger("talentmatch")
    previous_level = package_logger.level
    package_logger.addHandler(handler)
    package_logger.setLevel(logging.INFO)

    def read() -> list[dict[str, object]]:
        return [json.loads(line) for line in stream.getvalue().splitlines()]

    try:
        yield read
    finally:
        package_logger.removeHandler(handler)
        package_logger.setLevel(previous_level)


TEST_KEY_ID = "synthetic-key-1"
TEST_OBJECT_ID = "11111111-1111-1111-1111-111111111111"


class LocalKeySource:
    """Signing key source with a local key. No network (see the auth tests)."""

    def __init__(self, public_key: rsa.RSAPublicKey) -> None:
        self._public_pem = public_key.public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    def get_signing_key(self, token: str) -> bytes:
        return self._public_pem


@pytest.fixture(scope="session")
def signing_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def token_verifier(
    app_config: AppConfig, signing_key: rsa.RSAPrivateKey
) -> TokenVerifier:
    settings = app_config.settings
    return EntraTokenVerifier(
        keys=LocalKeySource(signing_key.public_key()),
        issuer=entra_issuer(settings.entra_tenant_id),
        audience=settings.entra_api_audience,
        role_groups=settings.role_groups(),
    )


@pytest.fixture
def make_token(
    app_config: AppConfig, signing_key: rsa.RSAPrivateKey
) -> Callable[..., str]:
    """Return a function that signs a token. Keyword arguments replace claims.

    Pass `None` as a value to remove a claim. Pass `key=` to sign with another key.
    """
    settings = app_config.settings

    def build(*, key: rsa.RSAPrivateKey | None = None, **overrides: object) -> str:
        now = int(time.time())
        claims: dict[str, object] = {
            "iss": entra_issuer(settings.entra_tenant_id),
            "aud": settings.entra_api_audience,
            "nbf": now - 60,
            "exp": now + 3600,
            "oid": TEST_OBJECT_ID,
            "name": "Synthetic User",
        }
        claims.update(overrides)
        claims = {name: value for name, value in claims.items() if value is not None}
        return jwt.encode(
            claims,
            key or signing_key,
            algorithm="RS256",
            headers={"kid": TEST_KEY_ID},
        )

    return build


@pytest.fixture
def role_group_ids() -> dict[Role, str]:
    return dict(ROLE_GROUP_IDS)


@pytest.fixture
def object_id() -> str:
    return TEST_OBJECT_ID
