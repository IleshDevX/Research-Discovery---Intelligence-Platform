"""Liveness and infrastructure readiness health endpoints."""

import asyncio
import time
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response, status
from redis.asyncio import from_url as redis_from_url
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings, get_settings
from app.schemas.health import DependencyCheck, LivenessResponse, ReadinessResponse

router = APIRouter(tags=["Health"])


async def probe_postgres(settings: Settings) -> DependencyCheck:
    """Actually connect to PostgreSQL and run SELECT 1 with a bounded timeout."""
    started = time.perf_counter()
    engine = create_async_engine(
        settings.database_url,
        pool_pre_ping=False,
        connect_args={"timeout": settings.readiness_check_timeout_seconds},
    )
    try:
        async with asyncio.timeout(settings.readiness_check_timeout_seconds):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        latency = round((time.perf_counter() - started) * 1000, 2)
        return DependencyCheck(status="up", latency_ms=latency, detail="PostgreSQL reachable")
    except Exception as exc:
        return DependencyCheck(
            status="down",
            latency_ms=None,
            detail=f"PostgreSQL unavailable: {type(exc).__name__}",
        )
    finally:
        await engine.dispose()


async def probe_redis(settings: Settings) -> DependencyCheck:
    """Actually connect to Redis and run PING with a bounded timeout."""
    started = time.perf_counter()
    client = redis_from_url(
        settings.redis_url,
        socket_connect_timeout=settings.readiness_check_timeout_seconds,
        socket_timeout=settings.readiness_check_timeout_seconds,
    )
    try:
        async with asyncio.timeout(settings.readiness_check_timeout_seconds):
            pong = await client.ping()
        if not pong:
            return DependencyCheck(status="down", detail="Redis PING returned falsy")
        latency = round((time.perf_counter() - started) * 1000, 2)
        return DependencyCheck(status="up", latency_ms=latency, detail="Redis reachable")
    except Exception as exc:
        return DependencyCheck(
            status="down",
            latency_ms=None,
            detail=f"Redis unavailable: {type(exc).__name__}",
        )
    finally:
        await client.aclose()


@router.get("/health", response_model=LivenessResponse)
async def health_liveness(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> LivenessResponse:
    """Report backend process liveness."""
    return LivenessResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.app_env,
        version=settings.app_version,
        timestamp=datetime.now(UTC),
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
async def health_readiness(
    response: Response,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> ReadinessResponse:
    """Report actual readiness of PostgreSQL and Redis dependencies."""
    pg_check, redis_check = await asyncio.gather(
        probe_postgres(settings),
        probe_redis(settings),
    )
    checks = {"postgres": pg_check, "redis": redis_check}
    all_up = all(c.status == "up" for c in checks.values())

    if not all_up:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if all_up else "not_ready",
        service=settings.app_name,
        environment=settings.app_env,
        version=settings.app_version,
        timestamp=datetime.now(UTC),
        checks=checks,
    )
