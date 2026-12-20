"""Read secrets from Azure Key Vault."""

from __future__ import annotations

from typing import Protocol, Self

from azure.core.exceptions import AzureError
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

from talentmatch.core.errors import ConfigurationError

__all__ = ["KeyVaultSecretSource", "SecretSource"]


class SecretSource(Protocol):
    """Anything that can return a secret value by name."""

    def get_secret(self, name: str) -> str:
        """Return the value of a secret.

        Raises:
            ConfigurationError: The secret is missing, empty or unreadable.
        """
        ...


class _SecretValue(Protocol):
    @property
    def value(self) -> str | None: ...


class _SecretClient(Protocol):
    def get_secret(self, name: str) -> _SecretValue: ...


class KeyVaultSecretSource:
    """Secret source that reads from Key Vault with the managed identity."""

    def __init__(self, client: _SecretClient) -> None:
        self._client = client

    @classmethod
    def from_url(cls, vault_url: str) -> Self:
        """Connect with `DefaultAzureCredential` (managed identity, or `az login`)."""
        client = SecretClient(vault_url=vault_url, credential=DefaultAzureCredential())
        return cls(client)

    def get_secret(self, name: str) -> str:
        try:
            secret = self._client.get_secret(name)
        except AzureError as err:
            # Sirf type likhte hain, message mein token ya URL aa sakta hai.
            raise ConfigurationError(
                f"Cannot read secret '{name}' from Key Vault ({type(err).__name__})."
            ) from err
        if not secret.value:
            raise ConfigurationError(f"Secret '{name}' in Key Vault is empty.")
        return secret.value
