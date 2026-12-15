"""Pydantic schemas for liveness and readiness health endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class LivenessResponse(BaseModel):
    """Response payload for GET /health."""

    status: Literal["ok"]
    service: str
    environment: str
    version: str
    timestamp: datetime


class DependencyCheck(BaseModel):
    """Real connection status for an individual infrastructure dependency."""

    status: Literal["up", "down"]
    latency_ms: float | None = None
    detail: str


class ReadinessResponse(BaseModel):
    """Response payload for GET /health/ready."""

    status: Literal["ready", "not_ready"]
    service: str
    environment: str
    version: str
    timestamp: datetime
    checks: dict[str, DependencyCheck]
