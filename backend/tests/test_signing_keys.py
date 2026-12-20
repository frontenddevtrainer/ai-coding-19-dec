"""Tests for `JwksSigningKeySource`. A fake client replaces the network."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt import PyJWKClient
from jwt.algorithms import RSAAlgorithm
from jwt.exceptions import PyJWKClientConnectionError

from talentmatch.auth.verifier import (
    JWKS_TIMEOUT_SECONDS,
    AuthenticationError,
    JwksSigningKeySource,
    RejectionReason,
)

KEY_ID = "synthetic-key-1"
JWKS_URL = "https://login.example.invalid/keys"


class FakeJwksClient(PyJWKClient):
    """Real `PyJWKClient` logic, but `fetch_data` does not use the network."""

    def __init__(self, fetch: Callable[[], object]) -> None:
        super().__init__(JWKS_URL)
        self._fetch = fetch

    def fetch_data(self) -> object:
        return self._fetch()


def jwks_with(public_key: rsa.RSAPublicKey, kid: str) -> dict[str, object]:
    jwk = json.loads(RSAAlgorithm.to_jwk(public_key))
    return {"keys": [{**jwk, "kid": kid, "use": "sig"}]}


def source_returning(body: object) -> JwksSigningKeySource:
    return JwksSigningKeySource(JWKS_URL, client=FakeJwksClient(lambda: body))


def raise_html_body() -> object:
    return json.loads("<html>Bad gateway</html>")


def raise_connection_error() -> object:
    raise PyJWKClientConnectionError("synthetic connection failure")


def token_with_header(signing_key: rsa.RSAPrivateKey, header: dict[str, object]) -> str:
    """Sign a token by hand. `jwt.encode` refuses a `kid` that is not a string."""
    segments = [
        base64url(json.dumps({"alg": "RS256", "typ": "JWT", **header})),
        base64url(json.dumps({"sub": "x"})),
    ]
    signing_input = ".".join(segments).encode("ascii")
    signature = RSAAlgorithm(RSAAlgorithm.SHA256).sign(signing_input, signing_key)
    return ".".join([*segments, base64url(signature)])


def base64url(value: str | bytes) -> str:
    raw = value.encode() if isinstance(value, str) else value
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def reason_of(source: JwksSigningKeySource, token: str) -> RejectionReason:
    with pytest.raises(AuthenticationError) as error:
        source.get_signing_key(token)
    return error.value.reason


def test_known_kid_returns_the_key(signing_key: rsa.RSAPrivateKey) -> None:
    source = source_returning(jwks_with(signing_key.public_key(), KEY_ID))

    key = source.get_signing_key(token_with_header(signing_key, {"kid": KEY_ID}))

    assert key.key_id == KEY_ID


@pytest.mark.parametrize("kid", [5, None, ["a"]], ids=["int", "null", "list"])
def test_kid_that_is_not_a_string_is_an_invalid_token(
    kid: object, signing_key: rsa.RSAPrivateKey
) -> None:
    source = source_returning(jwks_with(signing_key.public_key(), KEY_ID))

    assert (
        reason_of(source, token_with_header(signing_key, {"kid": kid}))
        is RejectionReason.INVALID_TOKEN
    )


def test_token_that_is_not_a_jwt_is_an_invalid_token(
    signing_key: rsa.RSAPrivateKey,
) -> None:
    source = source_returning(jwks_with(signing_key.public_key(), KEY_ID))

    assert reason_of(source, "not-a-token") is RejectionReason.INVALID_TOKEN


def test_unknown_kid_in_a_healthy_key_set_is_an_invalid_token(
    signing_key: rsa.RSAPrivateKey,
) -> None:
    source = source_returning(jwks_with(signing_key.public_key(), KEY_ID))

    token = token_with_header(signing_key, {"kid": "another-key"})

    assert reason_of(source, token) is RejectionReason.INVALID_TOKEN


@pytest.mark.parametrize(
    "body",
    [{}, {"keys": []}, ["not", "an", "object"]],
    ids=["empty_object", "no_keys", "json_array"],
)
def test_unusable_key_set_makes_the_signing_keys_unavailable(
    body: object, signing_key: rsa.RSAPrivateKey
) -> None:
    source = source_returning(body)

    token = token_with_header(signing_key, {"kid": KEY_ID})

    assert reason_of(source, token) is RejectionReason.SIGNING_KEY_UNAVAILABLE


@pytest.mark.parametrize(
    "fetch",
    [raise_html_body, raise_connection_error],
    ids=["html_body", "connection_error"],
)
def test_failed_fetch_makes_the_signing_keys_unavailable(
    fetch: Callable[[], object], signing_key: rsa.RSAPrivateKey
) -> None:
    source = JwksSigningKeySource(JWKS_URL, client=FakeJwksClient(fetch))

    token = token_with_header(signing_key, {"kid": KEY_ID})

    assert reason_of(source, token) is RejectionReason.SIGNING_KEY_UNAVAILABLE


def test_real_client_has_a_short_timeout_and_no_key_cache() -> None:
    client = JwksSigningKeySource(JWKS_URL)._client

    assert isinstance(client, PyJWKClient)
    assert client.timeout == JWKS_TIMEOUT_SECONDS == 3
    # cache_keys=True ka lru_cache bina expiry ke revoked key chalata rehta.
    assert "get_signing_key" not in vars(client)
