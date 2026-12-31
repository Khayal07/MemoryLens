"""Liveness + readiness probes. /readyz verifies the API can reach Postgres and
Redis; it returns 503 if a dependency is down so orchestrators hold traffic."""

import redis
from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text

from app.core import metrics
from app.core.config import get_settings
from app.core.errors import NotFoundError, UnauthorizedError
from app.core.rate_limit import client_ip
from app.core.security import token_matches
from app.infra.db import engine
from app.infra.redis import get_redis

router = APIRouter()


@router.get("/health")
async def health(request: Request) -> dict[str, str]:
    """After a deployment `your_address` shows if the limits see the visitor's own address
    or the one of a proxy, which all visitors would share."""
    return {"status": "ok", "your_address": client_ip(request)}


@router.get("/readyz")
def readyz() -> JSONResponse:
    checks = {"db": _check_db(), "redis": _check_redis()}
    ok = "down" not in checks.values()
    return JSONResponse(
        status_code=200 if ok else 503,
        content={"status": "ready" if ok else "degraded", "checks": checks},
    )


@router.get("/metrics")
def prometheus_metrics(x_metrics_token: str | None = Header(default=None)) -> Response:
    settings = get_settings()
    if settings.metrics_token:
        if not token_matches(x_metrics_token, settings.metrics_token):
            raise UnauthorizedError("Invalid or missing metrics token.")
    elif settings.is_production:
        raise NotFoundError("Not found.")  # open without a token only in development
    payload, content_type = metrics.render()
    return Response(content=payload, media_type=content_type)


def _check_db() -> str:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return "ok"
    except Exception:
        return "down"


def _check_redis() -> str:
    if not get_settings().redis_url:
        return "off"
    try:
        get_redis().ping()
        return "ok"
    except (redis.RedisError, OSError):
        return "down"
