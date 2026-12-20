from __future__ import annotations

from uuid import UUID

import pytest
from azure.core.exceptions import ResourceNotFoundError

from talentmatch.auth.user import Role
from talentmatch.core.errors import ConfigurationError
from talentmatch.core.keyvault import KeyVaultSecretSource
from talentmatch.core.settings import load_auth_settings, load_config


class FakeSecretSource:
    def __init__(self, values: dict[str, str]) -> None:
        self._values = values

    def get_secret(self, name: str) -> str:
        return self._values[name]


def open_fake_source(_vault_url: str) -> FakeSecretSource:
    return FakeSecretSource({"database-password": "synthetic-secret"})


@pytest.mark.usefixtures("platform_environment")
def test_valid_environment_gives_settings_and_secrets() -> None:
    config = load_config(open_fake_source)

    assert config.settings.database_host == "db.example.internal"
    assert config.settings.database_port == 5432
    assert config.settings.log_level == "INFO"
    assert config.secrets.database_password.get_secret_value() == "synthetic-secret"


ENTRA_VARIABLES = [
    "TALENTMATCH_ENTRA_TENANT_ID",
    "TALENTMATCH_ENTRA_API_AUDIENCE",
    "TALENTMATCH_ENTRA_GROUP_RECRUITER",
    "TALENTMATCH_ENTRA_GROUP_HIRING_MANAGER",
    "TALENTMATCH_ENTRA_GROUP_HR_ADMIN",
    "TALENTMATCH_ENTRA_GROUP_IG_AUDITOR",
]


@pytest.mark.usefixtures("platform_environment")
def test_platform_config_loads_without_any_entra_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Worker aur migration job ko Entra variables nahi milte.
    for variable in ENTRA_VARIABLES:
        monkeypatch.delenv(variable, raising=False)

    config = load_config(open_fake_source)

    assert config.settings.database_host == "db.example.internal"


@pytest.mark.parametrize(
    "variable",
    [
        "TALENTMATCH_KEY_VAULT_URL",
        "TALENTMATCH_DATABASE_HOST",
        "TALENTMATCH_DATABASE_NAME",
        "TALENTMATCH_DATABASE_USER",
        "TALENTMATCH_SERVICE_BUS_NAMESPACE",
        "TALENTMATCH_STORAGE_ACCOUNT_NAME",
    ],
)
def test_missing_value_stops_startup_and_names_the_variable(
    variable: str, platform_environment: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(variable)

    with pytest.raises(ConfigurationError, match=variable):
        load_config(open_fake_source)


@pytest.mark.parametrize(
    ("variable", "bad_value"),
    [
        ("TALENTMATCH_DATABASE_PORT", "not-a-number"),
        ("TALENTMATCH_DATABASE_PORT", "70000"),
        ("TALENTMATCH_KEY_VAULT_URL", "not-a-url"),
        ("TALENTMATCH_LOG_LEVEL", "LOUD"),
        ("TALENTMATCH_DATABASE_HOST", ""),
    ],
)
def test_incorrect_value_stops_startup_and_names_the_variable(
    variable: str,
    bad_value: str,
    platform_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(variable, bad_value)

    with pytest.raises(ConfigurationError, match=variable):
        load_config(open_fake_source)


def test_all_problems_are_reported_together(
    platform_environment: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TALENTMATCH_DATABASE_HOST")
    monkeypatch.setenv("TALENTMATCH_LOG_LEVEL", "LOUD")

    with pytest.raises(ConfigurationError) as error:
        load_config(open_fake_source)

    assert "TALENTMATCH_DATABASE_HOST" in str(error.value)
    assert "TALENTMATCH_LOG_LEVEL" in str(error.value)


def test_invalid_value_is_not_repeated_in_the_error_message(
    platform_environment: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TALENTMATCH_DATABASE_PORT", "synthetic-bad-value")

    with pytest.raises(ConfigurationError) as error:
        load_config(open_fake_source)

    assert "synthetic-bad-value" not in str(error.value)


def test_secret_value_never_comes_from_the_environment(
    platform_environment: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TALENTMATCH_DATABASE_PASSWORD", "from-environment")

    config = load_config(open_fake_source)

    assert config.secrets.database_password.get_secret_value() == "synthetic-secret"


@pytest.mark.usefixtures("platform_environment")
def test_secret_value_is_hidden_when_the_config_is_printed() -> None:
    config = load_config(open_fake_source)

    assert "synthetic-secret" not in repr(config)


class ClientThatRaises:
    def get_secret(self, name: str) -> object:
        raise ResourceNotFoundError("synthetic message with a token")


class ClientWithEmptySecret:
    value = ""

    def get_secret(self, name: str) -> ClientWithEmptySecret:
        return self


def test_secret_missing_in_key_vault_stops_startup_without_leaking_the_message() -> (
    None
):
    source = KeyVaultSecretSource(ClientThatRaises())  # type: ignore[arg-type]  # fake client

    with pytest.raises(ConfigurationError) as error:
        source.get_secret("database-password")

    assert "database-password" in str(error.value)
    assert "synthetic message with a token" not in str(error.value)


def test_empty_secret_in_key_vault_stops_startup() -> None:
    source = KeyVaultSecretSource(ClientWithEmptySecret())

    with pytest.raises(ConfigurationError, match="empty"):
        source.get_secret("database-password")


def test_valid_environment_gives_auth_settings(
    auth_environment: dict[str, str],
) -> None:
    auth_settings = load_auth_settings()

    assert auth_settings.entra_tenant_id == UUID("00000000-0000-0000-0000-00000000aaaa")
    assert auth_settings.entra_api_audience == UUID(
        auth_environment["TALENTMATCH_ENTRA_API_AUDIENCE"]
    )


@pytest.mark.parametrize("variable", ENTRA_VARIABLES)
def test_missing_auth_value_stops_startup_and_names_the_variable(
    variable: str, auth_environment: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(variable)

    with pytest.raises(ConfigurationError, match=variable):
        load_auth_settings()


@pytest.mark.parametrize(
    ("variable", "bad_value"),
    [
        ("TALENTMATCH_ENTRA_TENANT_ID", "not-a-guid"),
        ("TALENTMATCH_ENTRA_API_AUDIENCE", ""),
        ("TALENTMATCH_ENTRA_API_AUDIENCE", "api://synthetic-api"),
        ("TALENTMATCH_ENTRA_GROUP_RECRUITER", "not-a-guid"),
        ("TALENTMATCH_ENTRA_GROUP_IG_AUDITOR", ""),
    ],
)
def test_incorrect_auth_value_stops_startup_and_names_the_variable(
    variable: str,
    bad_value: str,
    auth_environment: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(variable, bad_value)

    with pytest.raises(ConfigurationError, match=variable):
        load_auth_settings()


def test_all_missing_auth_values_are_reported_together(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for variable in ENTRA_VARIABLES:
        monkeypatch.delenv(variable, raising=False)

    with pytest.raises(ConfigurationError) as error:
        load_auth_settings()

    assert all(variable in str(error.value) for variable in ENTRA_VARIABLES)


def test_same_group_for_two_roles_stops_startup(
    auth_environment: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "TALENTMATCH_ENTRA_GROUP_HR_ADMIN",
        auth_environment["TALENTMATCH_ENTRA_GROUP_RECRUITER"],
    )

    with pytest.raises(ConfigurationError, match="TALENTMATCH_ENTRA_GROUP_"):
        load_auth_settings()


@pytest.mark.usefixtures("auth_environment")
def test_each_group_maps_to_its_role(role_group_ids: dict[Role, str]) -> None:
    auth_settings = load_auth_settings()

    assert auth_settings.role_groups() == {
        UUID(group_id): role for role, group_id in role_group_ids.items()
    }
