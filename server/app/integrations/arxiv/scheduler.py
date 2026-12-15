"""Shared request scheduler enforcing arXiv rate-limit and single-connection rules."""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass


@dataclass(slots=True)
class SchedulerStats:
    """In-process telemetry counters maintained by ArxivRequestScheduler."""

    in_flight: int = 0
    total_slots_acquired: int = 0
    total_wait_ms: float = 0.0


class ArxivRequestScheduler:
    """Serializes outbound arXiv requests and enforces minimum inter-request spacing.

    Phase 06 implements process-local async locking (max 1 concurrent request and
    min_interval_seconds spacing). Phase 08 extends this boundary with Redis
    distributed coordination across multiple workers.
    """

    def __init__(self, min_interval_seconds: float = 3.0) -> None:
        if min_interval_seconds < 0:
            raise ValueError("min_interval_seconds must be non-negative.")
        self._min_interval_seconds = min_interval_seconds
        self._lock = asyncio.Lock()
        self._last_request_started: float | None = None
        self._stats = SchedulerStats()

    @property
    def min_interval_seconds(self) -> float:
        """Configured minimum interval between consecutive outbound requests."""
        return self._min_interval_seconds

    @property
    def stats(self) -> SchedulerStats:
        """Return current scheduler counters."""
        return self._stats

    @asynccontextmanager
    async def acquire(self) -> AsyncIterator[float]:
        """Acquire exclusive single-connection slot and sleep for remaining cooldown.

        Yields the throttle wait time in milliseconds.
        """
        async with self._lock:
            wait_ms = 0.0
            now = time.monotonic()
            if self._last_request_started is not None:
                elapsed = now - self._last_request_started
                remaining = self._min_interval_seconds - elapsed
                if remaining > 0:
                    wait_started = time.perf_counter()
                    await asyncio.sleep(remaining)
                    wait_ms = round((time.perf_counter() - wait_started) * 1000, 2)

            self._last_request_started = time.monotonic()
            self._stats.in_flight += 1
            self._stats.total_slots_acquired += 1
            self._stats.total_wait_ms = round(self._stats.total_wait_ms + wait_ms, 2)
            try:
                yield wait_ms
            finally:
                self._stats.in_flight -= 1
                self._last_request_started = time.monotonic()
