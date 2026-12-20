"""Validate an Entra ID access token (OIDC, v2.0 tokens)."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from enum import StrEnum
from typing import Protocol
from uuid import UUID

import jwt
from jwt import PyJWKClient, PyJWKClientError

from talentmatch.auth.user import AuthenticatedUser, Role
from talentmatch.core.errors import TalentMatchError
from talentmatch.core.structured_logging import log_event

__all__ = [
    "AuthenticationError",
    "EntraTokenVerifier",
    "JwksSigningKeySource",
    "RejectionReason",
    "SigningKeySource",
    "TokenVerifier",
    "entra_issuer",
    "entra_jwks_url",
]

# Entra sirf RS256 se sign karta hai. Ek hi algorithm allow: alg confusion se bachav.
_ALGORITHMS = ["RS256"]
# Server clock thoda aage-peeche ho sakta hai. Zyada leeway expired token chalata hai.
_CLOCK_SKEW_SECONDS = 30
_REQUIRED_CLAIMS = ["exp", "nbf", "iss", "aud", "oid"]

logger = logging.getLogger("talentmatch.auth.verifier")


class RejectionReason(StrEnum):
    """Fixed reason codes. They are safe to log. The client never sees them."""

    MISSING_TOKEN = "missing_token"
    MALFORMED_HEADER = "malformed_header"
    INVALID_TOKEN = "invalid_token"
    BAD_SIGNATURE = "bad_signature"
    EXPIRED = "expired"
    NOT_YET_VALID = "not_yet_valid"
    WRONG_AUDIENCE = "wrong_audience"
    WRONG_ISSUER = "wrong_issuer"
    MISSING_CLAIM = "missing_claim"
    SIGNING_KEY_UNAVAILABLE = "signing_key_unavailable"


class AuthenticationError(TalentMatchError):
    """The request has no valid access token.

    The message is the reason code only. It never has token text or claims.
    """

    def __init__(self, reason: RejectionReason) -> None:
        super().__init__(reason.value)
        self.reason = reason


class TokenVerifier(Protocol):
    """Anything that turns a raw access token into the authenticated user."""

    def verify(self, token: str) -> AuthenticatedUser:
        """Return the user of a valid token.

        Raises:
            AuthenticationError: The token is not valid for this API.
        """
        ...


class SigningKeySource(Protocol):
    """Anything that gives the public key that signed a token."""

    def get_signing_key(self, token: str) -> jwt.PyJWK | str | bytes:
        """Return the key for the `kid` in the token header.

        Raises:
            AuthenticationError: The key is not available.
        """
        ...


def entra_issuer(tenant_id: UUID) -> str:
    """Return the `iss` claim of v2.0 tokens for a tenant."""
    return f"https://login.microsoftonline.com/{tenant_id}/v2.0"


def entra_jwks_url(tenant_id: UUID) -> str:
    """Return the URL of the public signing keys of a tenant."""
    return f"https://login.microsoftonline.com/{tenant_id}/discovery/v2.0/keys"


class JwksSigningKeySource:
    """Signing keys from the tenant JWKS endpoint. `PyJWKClient` caches them."""

    def __init__(self, jwks_url: str) -> None:
        self._client = PyJWKClient(jwks_url, cache_keys=True)

    def get_signing_key(self, token: str) -> jwt.PyJWK:
        try:
            return self._client.get_signing_key_from_jwt(token)
        except PyJWKClientError as err:
            raise AuthenticationError(RejectionReason.SIGNING_KEY_UNAVAILABLE) from err
        except jwt.DecodeError as err:
            raise AuthenticationError(RejectionReason.INVALID_TOKEN) from err


class EntraTokenVerifier:
    """Check signature, `exp`, `nbf`, issuer and audience of an access token."""

    def __init__(
        self,
        *,
        keys: SigningKeySource,
        issuer: str,
        audience: str,
        role_groups: Mapping[UUID, Role],
    ) -> None:
        self._keys = keys
        self._issuer = issuer
        self._audience = audience
        self._role_groups = role_groups

    def verify(self, token: str) -> AuthenticatedUser:
        key = self._keys.get_signing_key(token)
        try:
            claims = jwt.decode(
                token,
                key=key,
                algorithms=_ALGORITHMS,
                audience=self._audience,
                issuer=self._issuer,
                leeway=_CLOCK_SKEW_SECONDS,
                options={"require": _REQUIRED_CLAIMS},
            )
        except jwt.ExpiredSignatureError as err:
            raise AuthenticationError(RejectionReason.EXPIRED) from err
        except jwt.ImmatureSignatureError as err:
            raise AuthenticationError(RejectionReason.NOT_YET_VALID) from err
        except jwt.InvalidAudienceError as err:
            raise AuthenticationError(RejectionReason.WRONG_AUDIENCE) from err
        except jwt.InvalidIssuerError as err:
            raise AuthenticationError(RejectionReason.WRONG_ISSUER) from err
        except jwt.InvalidSignatureError as err:
            raise AuthenticationError(RejectionReason.BAD_SIGNATURE) from err
        except jwt.MissingRequiredClaimError as err:
            raise AuthenticationError(RejectionReason.MISSING_CLAIM) from err
        except jwt.InvalidTokenError as err:
            raise AuthenticationError(RejectionReason.INVALID_TOKEN) from err

        return _user_from_claims(claims, self._role_groups)


def _user_from_claims(
    claims: dict[str, object], role_groups: Mapping[UUID, Role]
) -> AuthenticatedUser:
    object_id = claims["oid"]
    if not isinstance(object_id, str) or not object_id:
        raise AuthenticationError(RejectionReason.MISSING_CLAIM)
    display_name = claims.get("name")
    return AuthenticatedUser(
        object_id=object_id,
        display_name=display_name if isinstance(display_name, str) else None,
        roles=_roles_from_claims(claims, role_groups),
    )


def _roles_from_claims(
    claims: dict[str, object], role_groups: Mapping[UUID, Role]
) -> frozenset[Role]:
    groups = claims.get("groups")
    if not isinstance(groups, list):
        if "groups" in _overage_claim_names(claims):
            # Overage: token mein list nahi. Graph call nahi karte (known limit).
            log_event(
                logger, logging.WARNING, "roles_unavailable", reason="group_overage"
            )
        return frozenset()
    roles: set[Role] = set()
    for group in groups:
        group_id = _parse_group_id(group)
        if group_id is not None and group_id in role_groups:
            roles.add(role_groups[group_id])
    return frozenset(roles)


def _overage_claim_names(claims: dict[str, object]) -> dict[str, object]:
    names = claims.get("_claim_names")
    return names if isinstance(names, dict) else {}


def _parse_group_id(value: object) -> UUID | None:
    if not isinstance(value, str):
        return None
    try:
        return UUID(value)
    except ValueError:
        return None
