"""Typed settings. The application reads them one time, at startup (U-04)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import Field, HttpUrl, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from talentmatch.auth.user import Role
from talentmatch.core.errors import ConfigurationError
from talentmatch.core.keyvault import KeyVaultSecretSource, SecretSource

__all__ = [
    "AppConfig",
    "AuthSettings",
    "LogLevel",
    "Secrets",
    "Settings",
    "load_auth_settings",
    "load_config",
]

ENV_PREFIX = "TALENTMATCH_"
DATABASE_PASSWORD_SECRET = "database-password"

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class Settings(BaseSettings):
    """Non-secret values. Each one comes from an environment variable.

    The variable name is the field name in upper case, with the prefix
    `TALENTMATCH_`. Example: `database_host` is `TALENTMATCH_DATABASE_HOST`.
    """

    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, frozen=True)

    key_vault_url: HttpUrl
    database_host: str = Field(min_length=1)
    database_port: int = Field(default=5432, ge=1, le=65535)
    database_name: str = Field(min_length=1)
    database_user: str = Field(min_length=1)
    service_bus_namespace: str = Field(min_length=1)
    storage_account_name: str = Field(min_length=1)
    log_level: LogLevel = "INFO"


class AuthSettings(BaseSettings):
    """Sign-in values. Only the API loads them. The worker and the job do not.

    The variable name is the field name in upper case, with the prefix
    `TALENTMATCH_`.
    """

    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, frozen=True)

    # Tenant ID aur audience public values hain, secret nahi.
    entra_tenant_id: UUID
    # v2.0 token mein aud API ka client ID (GUID) hota hai, api:// URI nahi.
    entra_api_audience: UUID
    # Har role ke Entra ID security group ka object ID (GUID).
    entra_group_recruiter: UUID
    entra_group_hiring_manager: UUID
    entra_group_hr_admin: UUID
    entra_group_ig_auditor: UUID

    def role_groups(self) -> dict[UUID, Role]:
        """Return the role that each configured group ID gives."""
        return {
            self.entra_group_recruiter: Role.RECRUITER,
            self.entra_group_hiring_manager: Role.HIRING_MANAGER,
            self.entra_group_hr_admin: Role.HR_ADMIN,
            self.entra_group_ig_auditor: Role.IG_AUDITOR,
        }


@dataclass(frozen=True, slots=True)
class Secrets:
    """Secret values. They come from Key Vault and never from the environment."""

    database_password: SecretStr


@dataclass(frozen=True, slots=True)
class AppConfig:
    """The one configuration object of the application."""

    settings: Settings
    secrets: Secrets


def load_config(
    open_secret_source: Callable[[str], SecretSource] = KeyVaultSecretSource.from_url,
) -> AppConfig:
    """Read all configuration. Call this one time, at startup.

    Args:
        open_secret_source: Gets the Key Vault URL and returns the secret source.
            Tests give a fake here.

    Raises:
        ConfigurationError: A value is missing or invalid, or a secret is unreadable.
            The application must stop. The message never shows a secret.
    """
    try:
        settings = Settings()  # type: ignore[call-arg]  # required values env se aate hain
    except ValidationError as err:
        raise ConfigurationError(_describe_invalid_settings(err)) from err

    source = open_secret_source(str(settings.key_vault_url))
    secrets = Secrets(
        database_password=SecretStr(source.get_secret(DATABASE_PASSWORD_SECRET)),
    )
    return AppConfig(settings=settings, secrets=secrets)


def load_auth_settings() -> AuthSettings:
    """Read the sign-in values. Call this one time, at startup, in the API only.

    Raises:
        ConfigurationError: A value is missing or invalid, or two roles share one
            group. The API must stop. The message never shows a value.
    """
    try:
        auth_settings = AuthSettings()  # type: ignore[call-arg]  # required values env se aate hain
    except ValidationError as err:
        raise ConfigurationError(_describe_invalid_settings(err)) from err

    _require_distinct_role_groups(auth_settings)
    return auth_settings


def _require_distinct_role_groups(settings: AuthSettings) -> None:
    # Ek group do roles de to zyada access mil sakta hai. Startup par rokte hain.
    if len(settings.role_groups()) != len(Role):
        raise ConfigurationError(
            "Invalid configuration. Each TALENTMATCH_ENTRA_GROUP_* variable "
            "needs a different group ID."
        )


def _describe_invalid_settings(err: ValidationError) -> str:
    # Hum input value nahi dikhate, sirf variable ka naam aur problem.
    problems = [
        f"{ENV_PREFIX}{'_'.join(str(part) for part in issue['loc']).upper()}: "
        f"{issue['msg']}"
        for issue in err.errors()
    ]
    return "Invalid configuration. " + "; ".join(problems)
