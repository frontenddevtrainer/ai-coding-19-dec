"""FastAPI application factory."""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel

from talentmatch.api.middleware import RequestContextMiddleware
from talentmatch.core.settings import AppConfig, load_config
from talentmatch.core.structured_logging import configure_logging, log_event

__all__ = ["API_PREFIX", "build_app", "create_app"]

# App Gateway /api/* path ko is app par bhejta hai, bina prefix hataye.
API_PREFIX = "/api"

logger = logging.getLogger(__name__)


class HealthStatus(BaseModel):
    status: Literal["ok"]


router = APIRouter(prefix=API_PREFIX)


@router.get("/health")
def get_health() -> HealthStatus:
    """Answer the liveness and readiness probes of the container platform."""
    return HealthStatus(status="ok")


def create_app(config: AppConfig) -> FastAPI:
    """Build the application from a configuration that is already loaded."""
    app = FastAPI(title="TalentMatch API", openapi_url=f"{API_PREFIX}/openapi.json")
    app.state.config = config
    app.add_middleware(RequestContextMiddleware)
    app.include_router(router)
    return app


def build_app() -> FastAPI:
    """Entry point for `uvicorn --factory`. Stops if the configuration is bad."""
    config = load_config()
    configure_logging(config.settings.log_level)
    log_event(logger, logging.INFO, "api_starting")
    return create_app(config)
