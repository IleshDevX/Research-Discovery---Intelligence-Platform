"""Redis-backed distributed circuit breaker for arXiv upstream resilience."""

import time
from typing import Literal

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.logging import get_logger
from app.integrations.arxiv.exceptions import (
    ArxivCircuitOpenError,
    ArxivCoordinatorUnavailableError,
)

logger = get_logger(__name__)

CircuitState = Literal["closed", "open", "half_open"]

KEY_CB_STATE = "arxiv:cb:state"
KEY_CB_FAILURES = "arxiv:cb:failures"
KEY_CB_OPENED_AT = "arxiv:cb:opened_at_ms"


class ArxivCircuitBreaker:
    """Shared circuit breaker protecting upstream arXiv during persistent outages."""

    def __init__(
        self,
        redis_client: Redis,
        *,
        failure_threshold: int = 5,
        recovery_seconds: float = 60.0,
    ) -> None:
        self._redis = redis_client
        self._failure_threshold = failure_threshold
        self._recovery_seconds = recovery_seconds

    async def get_state(self) -> CircuitState:
        """Inspect current distributed circuit state (closed | open | half_open)."""
        try:
            raw_state = await self._redis.get(KEY_CB_STATE)
            if raw_state is None:
                return "closed"
            state_str = (
                raw_state.decode("utf-8") if isinstance(raw_state, bytes) else str(raw_state)
            )
            if state_str == "open":
                opened_raw = await self._redis.get(KEY_CB_OPENED_AT)
                if opened_raw is not None:
                    elapsed_s = (time.time() * 1000 - float(opened_raw)) / 1000.0
                    if elapsed_s >= self._recovery_seconds:
                        await self._redis.set(KEY_CB_STATE, "half_open", ex=3600)
                        return "half_open"
                return "open"
            if state_str == "half_open":
                return "half_open"
            return "closed"
        except RedisError as exc:
            raise ArxivCoordinatorUnavailableError(type(exc).__name__) from exc

    async def ensure_allows_request(self) -> CircuitState:
        """Verify circuit permits an upstream call, raising ArxivCircuitOpenError if open."""
        state = await self.get_state()
        if state == "open":
            raise ArxivCircuitOpenError(self._recovery_seconds)
        return state

    async def record_success(self) -> None:
        """Reset failure counter and close circuit on upstream success."""
        try:
            await self._redis.delete(KEY_CB_FAILURES, KEY_CB_OPENED_AT)
            await self._redis.set(KEY_CB_STATE, "closed", ex=3600)
        except RedisError as exc:
            logger.warning("arxiv_cb_success_record_failed", error=type(exc).__name__)

    async def record_failure(self) -> CircuitState:
        """Increment failure counter; open circuit if threshold reached or probe fails."""
        try:
            state = await self.get_state()
            failures = int(await self._redis.incr(KEY_CB_FAILURES))
            await self._redis.expire(KEY_CB_FAILURES, 3600)
            if state == "half_open" or failures >= self._failure_threshold:
                now_ms = str(int(time.time() * 1000))
                await self._redis.set(KEY_CB_STATE, "open", ex=3600)
                await self._redis.set(KEY_CB_OPENED_AT, now_ms, ex=3600)
                logger.warning("arxiv_circuit_opened", failures=failures)
                return "open"
            return "closed"
        except RedisError as exc:
            logger.warning("arxiv_cb_failure_record_failed", error=type(exc).__name__)
            return "open"
