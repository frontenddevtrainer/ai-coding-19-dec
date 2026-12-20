from __future__ import annotations

import io
import json
import logging
from collections.abc import Callable, Iterator

import pytest
from pydantic import SecretStr

from talentmatch.core.settings import AppConfig, Secrets, Settings
from talentmatch.core.structured_logging import JsonFormatter

VALID_ENVIRONMENT = {
    "TALENTMATCH_KEY_VAULT_URL": "https://kv-example.vault.azure.net/",
    "TALENTMATCH_DATABASE_HOST": "db.example.internal",
    "TALENTMATCH_DATABASE_NAME": "talentmatch",
    "TALENTMATCH_DATABASE_USER": "talentmatch_app",
    "TALENTMATCH_SERVICE_BUS_NAMESPACE": "sb-example",
    "TALENTMATCH_STORAGE_ACCOUNT_NAME": "stexample",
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
