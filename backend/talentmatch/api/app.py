"""FastAPI application factory."""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel

from talentmatch.api.auth import AuthMiddleware, CurrentUser
from talentmatch.api.middleware import RequestContextMiddleware
from talentmatch.auth.user import Role
from talentmatch.auth.verifier import (
    EntraTokenVerifier,
    JwksSigningKeySource,
    TokenVerifier,
    entra_issuer,
    entra_jwks_url,
)
from talentmatch.core.settings import AppConfig, load_auth_settings, load_config
from talentmatch.core.structured_logging import configure_logging, log_event

__all__ = ["API_PREFIX", "build_app", "create_app"]

# App Gateway /api/* path ko is app par bhejta hai, bina prefix hataye.
API_PREFIX = "/api"

logger = logging.getLogger(__name__)


class HealthStatus(BaseModel):
    status: Literal["ok"]


class Me(BaseModel):
    object_id: str
    display_name: str | None
    roles: list[Role]


router = APIRouter(prefix=API_PREFIX)
HEALTH_PATH = f"{API_PREFIX}/health"


# async: sync route threadpool use karta, jahan JWKS fetch atak sakta hai.
@router.get("/health")
async def get_health() -> HealthStatus:
    """Answer the liveness and readiness probes of the container platform."""
    return HealthStatus(status="ok")


@router.get("/me")
def get_me(user: CurrentUser) -> Me:
    """Return the identity of the signed-in user. The SPA uses it after sign-in."""
    return Me(
        object_id=user.object_id,
        display_name=user.display_name,
        roles=sorted(user.roles),
    )


def create_app(config: AppConfig, *, token_verifier: TokenVerifier) -> FastAPI:
    """Build the application from a configuration that is already loaded.

    Args:
        config: The loaded configuration.
        token_verifier: Checks the access token of each request. Tests give a
            verifier with a local key.
    """
    app = FastAPI(title="TalentMatch API", openapi_url=f"{API_PREFIX}/openapi.json")
    app.state.config = config
    # Last add_middleware sabse bahar hota hai: correlation ID 401 par bhi lagta hai.
    app.add_middleware(
        AuthMiddleware,
        verifier=token_verifier,
        open_paths=frozenset({HEALTH_PATH}),
    )
    app.add_middleware(RequestContextMiddleware)
    app.include_router(router)
    return app


def build_app() -> FastAPI:
    """Entry point for `uvicorn --factory`. Stops if the configuration is bad."""
    config = load_config()
    configure_logging(config.settings.log_level)
    log_event(logger, logging.INFO, "api_starting")
    # Entra settings sirf API ko chahiye: worker aur migration job ko nahi.
    auth_settings = load_auth_settings()
    verifier = EntraTokenVerifier(
        keys=JwksSigningKeySource(entra_jwks_url(auth_settings.entra_tenant_id)),
        issuer=entra_issuer(auth_settings.entra_tenant_id),
        audience=str(auth_settings.entra_api_audience),
        role_groups=auth_settings.role_groups(),
    )
    return create_app(config, token_verifier=verifier)
