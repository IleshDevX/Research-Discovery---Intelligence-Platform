"""Distributed Redis request coordinator enforcing global arXiv limits across workers."""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from typing import Literal

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.logging import get_logger
from app.integrations.arxiv.exceptions import (
    ArxivCoordinatorUnavailableError,
    ArxivQueueFullError,
    ArxivQueueTimeoutError,
)

logger = get_logger(__name__)

ArxivServiceType = Literal["query_api", "oai_pmh", "rss"]

# Shared across ALL backend workers and ALL arXiv services (Query API, OAI-PMH, RSS)
KEY_GLOBAL_LOCK = "arxiv:coord:global_lock"
KEY_LAST_END_MS = "arxiv:coord:last_end_ms"
KEY_TICKET_SEQ = "arxiv:coord:ticket_seq"
KEY_WAITERS_ZSET = "arxiv:coord:waiters"


@dataclass(slots=True)
class CoordinatorMetrics:
    """In-process metrics snapshot merged with Redis state for observability."""

    slots_acquired: int = 0
    queue_rejections: int = 0
    queue_timeouts: int = 0
    cancellations: int = 0
    coordinator_errors: int = 0
    total_wait_ms: float = 0.0
    last_throttle_wait_ms: float = 0.0


class DistributedArxivCoordinator:
    """Fair FIFO, bounded-queue, single-connection distributed coordinator using Redis ZSET.

    Fail-closed guarantee: If Redis fails at any point during queue admission or
    lock acquisition, raises ArxivCoordinatorUnavailableError so upstream arXiv
    requests are NEVER executed unthrottled.
    """

    def __init__(
        self,
        redis_client: Redis,
        *,
        min_interval_seconds: float = 3.0,
        max_queue_depth: int = 20,
        queue_wait_timeout_seconds: float = 30.0,
        lock_lease_seconds: float = 60.0,
    ) -> None:
        if min_interval_seconds < 0:
            raise ValueError("min_interval_seconds must be non-negative.")
        self._redis = redis_client
        self._min_interval_ms = int(round(min_interval_seconds * 1000))
        self._max_queue_depth = max_queue_depth
        self._wait_timeout = queue_wait_timeout_seconds
        self._lock_lease_ms = max(5000, int(round(lock_lease_seconds * 1000)))
        self._metrics = CoordinatorMetrics()

    @property
    def metrics(self) -> CoordinatorMetrics:
        return self._metrics

    async def current_queue_depth(self) -> int:
        """Read current distributed queue depth safely."""
        try:
            return int(await self._redis.zcard(KEY_WAITERS_ZSET))
        except RedisError:
            return -1

    @asynccontextmanager
    async def acquire_slot(
        self,
        *,
        service: ArxivServiceType = "query_api",
    ) -> AsyncIterator[float]:
        """Join bounded FIFO queue, wait for turn, acquire global mutex, and enforce spacing."""
        started = time.perf_counter()
        owner_token = f"{service}:{uuid.uuid4().hex}"
        ticket_member: str | None = None
        lock_held = False

        try:
            # 1. Bounded queue check + FIFO ticket assignment (fail-closed on Redis error)
            try:
                current_depth = int(await self._redis.zcard(KEY_WAITERS_ZSET))
                if current_depth >= self._max_queue_depth:
                    self._metrics.queue_rejections += 1
                    raise ArxivQueueFullError(max_depth=self._max_queue_depth)

                ticket = int(await self._redis.incr(KEY_TICKET_SEQ))
                ticket_member = f"{ticket}:{owner_token}"
                await self._redis.zadd(KEY_WAITERS_ZSET, {ticket_member: float(ticket)})
                await self._redis.expire(KEY_WAITERS_ZSET, 300)

                # Re-check rank in case concurrent admissions raced across workers
                rank = await self._redis.zrank(KEY_WAITERS_ZSET, ticket_member)
                if isinstance(rank, int) and rank >= self._max_queue_depth:
                    self._metrics.queue_rejections += 1
                    raise ArxivQueueFullError(max_depth=self._max_queue_depth)
            except ArxivQueueFullError:
                raise
            except RedisError as exc:
                self._metrics.coordinator_errors += 1
                raise ArxivCoordinatorUnavailableError(type(exc).__name__) from exc

            deadline = time.monotonic() + self._wait_timeout

            # 2. Wait until head of FIFO ZSET AND acquire exclusive global mutex
            while True:
                if time.monotonic() > deadline:
                    self._metrics.queue_timeouts += 1
                    raise ArxivQueueTimeoutError(self._wait_timeout)

                try:
                    head_items = await self._redis.zrange(KEY_WAITERS_ZSET, 0, 0)
                    head = (
                        head_items[0].decode("utf-8")
                        if head_items and isinstance(head_items[0], bytes)
                        else (str(head_items[0]) if head_items else None)
                    )
                    if head == ticket_member:
                        acquired = await self._redis.set(
                            KEY_GLOBAL_LOCK,
                            owner_token,
                            nx=True,
                            px=self._lock_lease_ms,
                        )
                        if acquired:
                            lock_held = True
                            break
                except RedisError as exc:
                    self._metrics.coordinator_errors += 1
                    raise ArxivCoordinatorUnavailableError(type(exc).__name__) from exc

                await asyncio.sleep(0.01)

            # 3. Enforce global >= min_interval_ms across ALL workers and ALL services
            if self._min_interval_ms > 0:
                try:
                    last_end_raw = await self._redis.get(KEY_LAST_END_MS)
                except RedisError as exc:
                    self._metrics.coordinator_errors += 1
                    raise ArxivCoordinatorUnavailableError(type(exc).__name__) from exc

                if last_end_raw is not None:
                    now_ms = int(time.time() * 1000)
                    elapsed_ms = now_ms - int(last_end_raw)
                    remaining_ms = self._min_interval_ms - elapsed_ms
                    if remaining_ms > 0:
                        await asyncio.sleep(remaining_ms / 1000.0)

            wait_ms = round((time.perf_counter() - started) * 1000, 2)
            self._metrics.slots_acquired += 1
            self._metrics.last_throttle_wait_ms = wait_ms
            self._metrics.total_wait_ms = round(self._metrics.total_wait_ms + wait_ms, 2)
            yield wait_ms

        except asyncio.CancelledError:
            self._metrics.cancellations += 1
            raise
        finally:
            if lock_held:
                try:
                    await self._redis.set(KEY_LAST_END_MS, str(int(time.time() * 1000)), ex=3600)
                    current_owner = await self._redis.get(KEY_GLOBAL_LOCK)
                    if current_owner is not None:
                        decoded = (
                            current_owner.decode("utf-8")
                            if isinstance(current_owner, bytes)
                            else str(current_owner)
                        )
                        if decoded == owner_token:
                            await self._redis.delete(KEY_GLOBAL_LOCK)
                except RedisError:
                    pass
            if ticket_member is not None:
                with suppress(RedisError):
                    await self._redis.zrem(KEY_WAITERS_ZSET, ticket_member)
