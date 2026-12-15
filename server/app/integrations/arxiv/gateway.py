"""Production arXiv gateway combining caching, coalescing, coordination, and circuit breaker."""

import asyncio
import time
import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.rate_limit import UserRateLimiter
from app.integrations.arxiv.cache import ArxivRedisCache, build_cache_key
from app.integrations.arxiv.circuit_breaker import ArxivCircuitBreaker, CircuitState
from app.integrations.arxiv.client import ArxivClient
from app.integrations.arxiv.coordinator import DistributedArxivCoordinator
from app.integrations.arxiv.exceptions import (
    ArxivCircuitOpenError,
    ArxivCoordinatorUnavailableError,
    ArxivIntegrationError,
    ArxivQueueFullError,
    ArxivQueueTimeoutError,
    ArxivRateLimitError,
    ArxivTimeoutError,
    ArxivUnavailableError,
)
from app.integrations.arxiv.parser import parse_arxiv_atom_feed
from app.integrations.arxiv.schemas import ArxivParsedFeedDTO, ArxivQueryParams

logger = get_logger(__name__)

CacheStatus = Literal["hit_fresh", "hit_stale", "miss", "coalesced"]

_STALE_FALLBACK_EXCEPTIONS = (
    ArxivCircuitOpenError,
    ArxivCoordinatorUnavailableError,
    ArxivQueueFullError,
    ArxivQueueTimeoutError,
    ArxivRateLimitError,
    ArxivTimeoutError,
    ArxivUnavailableError,
)


class ArxivGatewayResponse(BaseModel):
    """Unified gateway response including parsed feed and cache freshness provenance."""

    cache_key: str
    cache_status: CacheStatus
    is_stale: bool
    cached_at: datetime | None = None
    stale_reason: str | None = None
    latency_ms: float
    throttle_wait_ms: float
    feed: ArxivParsedFeedDTO


class ArxivGatewayMetrics(BaseModel):
    """Operational telemetry snapshot for caching, queuing, throttling, and failures."""

    total_gateway_requests: int
    cache_hits_fresh: int
    cache_hits_stale: int
    cache_misses: int
    coalesced_requests: int
    upstream_requests: int
    upstream_retries: int
    upstream_failures: int
    queue_rejections: int
    queue_timeouts: int
    coordinator_errors: int
    cancellations: int
    avg_latency_ms: float
    last_throttle_wait_ms: float
    current_queue_depth: int
    circuit_state: CircuitState | Literal["unknown"]


class ArxivGateway:
    """Centralized production coordinator for all arXiv Query API operations."""

    def __init__(
        self,
        redis_client: Redis,
        *,
        settings: Settings | None = None,
        client: ArxivClient | None = None,
        cache: ArxivRedisCache | None = None,
        coordinator: DistributedArxivCoordinator | None = None,
        circuit_breaker: ArxivCircuitBreaker | None = None,
        user_rate_limiter: UserRateLimiter | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._redis = redis_client
        self._coordinator = coordinator or DistributedArxivCoordinator(
            redis_client,
            min_interval_seconds=self._settings.arxiv_min_interval_seconds,
            max_queue_depth=self._settings.arxiv_max_queue_depth,
            queue_wait_timeout_seconds=self._settings.arxiv_queue_wait_timeout_seconds,
        )
        self._client = client or ArxivClient(
            settings=self._settings,
            coordinator=self._coordinator,
        )
        self._cache = cache or ArxivRedisCache(
            redis_client,
            search_ttl_seconds=self._settings.arxiv_cache_search_ttl_seconds,
            paper_ttl_seconds=self._settings.arxiv_cache_paper_ttl_seconds,
            stale_grace_seconds=self._settings.arxiv_cache_stale_grace_seconds,
        )
        self._circuit_breaker = circuit_breaker or ArxivCircuitBreaker(
            redis_client,
            failure_threshold=self._settings.arxiv_circuit_failure_threshold,
            recovery_seconds=self._settings.arxiv_circuit_recovery_seconds,
        )
        self._user_limiter = user_rate_limiter or UserRateLimiter(
            redis_client,
            max_requests=self._settings.arxiv_user_rate_limit_requests,
            window_seconds=self._settings.arxiv_user_rate_limit_window_seconds,
        )

        # In-process singleflight map keyed by cache_key
        self._inflight: dict[str, asyncio.Future[ArxivGatewayResponse]] = {}
        self._inflight_lock = asyncio.Lock()

        # Metrics counters
        self._total_gateway_requests = 0
        self._cache_hits_fresh = 0
        self._cache_hits_stale = 0
        self._cache_misses = 0
        self._coalesced_requests = 0
        self._latency_sum_ms = 0.0

    @property
    def client(self) -> ArxivClient:
        return self._client

    @property
    def coordinator(self) -> DistributedArxivCoordinator:
        return self._coordinator

    async def startup(self) -> None:
        """Initialize underlying HTTPX transport."""
        await self._client.startup()

    async def aclose(self) -> None:
        """Close underlying HTTPX transport cleanly."""
        await self._client.aclose()

    async def get_metrics(self) -> ArxivGatewayMetrics:
        """Return merged cache, queue, circuit-breaker, and transport telemetry."""
        client_diag = self._client.get_diagnostics()
        coord_metrics = self._coordinator.metrics
        queue_depth = await self._coordinator.current_queue_depth()
        try:
            cb_state: CircuitState | Literal["unknown"] = await self._circuit_breaker.get_state()
        except ArxivCoordinatorUnavailableError:
            cb_state = "unknown"

        avg_latency = (
            round(self._latency_sum_ms / self._total_gateway_requests, 2)
            if self._total_gateway_requests > 0
            else 0.0
        )

        return ArxivGatewayMetrics(
            total_gateway_requests=self._total_gateway_requests,
            cache_hits_fresh=self._cache_hits_fresh,
            cache_hits_stale=self._cache_hits_stale,
            cache_misses=self._cache_misses,
            coalesced_requests=self._coalesced_requests,
            upstream_requests=client_diag.total_requests,
            upstream_retries=client_diag.total_retries,
            upstream_failures=client_diag.total_failures,
            queue_rejections=coord_metrics.queue_rejections,
            queue_timeouts=coord_metrics.queue_timeouts,
            coordinator_errors=coord_metrics.coordinator_errors,
            cancellations=coord_metrics.cancellations,
            avg_latency_ms=avg_latency,
            last_throttle_wait_ms=coord_metrics.last_throttle_wait_ms,
            current_queue_depth=queue_depth,
            circuit_state=cb_state,
        )

    async def query(
        self,
        params: ArxivQueryParams,
        *,
        actor_id: str | None = None,
        bypass_cache: bool = False,
    ) -> ArxivGatewayResponse:
        """Execute a Query API request with rate limits, caching, coalescing, and fallback."""
        started = time.perf_counter()
        self._total_gateway_requests += 1

        if actor_id is not None:
            await self._user_limiter.check_and_consume(actor_id)

        cache_key, kind = build_cache_key(params, service="query_api")
        stale_candidate = None

        if not bypass_cache:
            cached = await self._cache.get_entry(cache_key)
            if cached is not None:
                envelope, freshness = cached
                if freshness == "fresh":
                    self._cache_hits_fresh += 1
                    latency_ms = round((time.perf_counter() - started) * 1000, 2)
                    self._latency_sum_ms += latency_ms
                    logger.info("arxiv_cache_hit_fresh", cache_key=cache_key, latency_ms=latency_ms)
                    return ArxivGatewayResponse(
                        cache_key=cache_key,
                        cache_status="hit_fresh",
                        is_stale=False,
                        cached_at=self._cache.cached_at_datetime(envelope),
                        latency_ms=latency_ms,
                        throttle_wait_ms=0.0,
                        feed=envelope.feed,
                    )
                stale_candidate = envelope

        # In-process singleflight deduplication
        is_leader = False
        async with self._inflight_lock:
            existing_future = self._inflight.get(cache_key)
            if existing_future is None:
                loop = asyncio.get_running_loop()
                leader_future: asyncio.Future[ArxivGatewayResponse] = loop.create_future()
                self._inflight[cache_key] = leader_future
                is_leader = True
            else:
                leader_future = existing_future

        if not is_leader:
            result = await asyncio.shield(leader_future)
            self._coalesced_requests += 1
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            self._latency_sum_ms += latency_ms
            return result.model_copy(
                update={
                    "cache_status": "coalesced",
                    "latency_ms": latency_ms,
                }
            )

        # Leader executes cross-worker singleflight + upstream fetch
        try:
            response = await self._execute_with_distributed_singleflight(
                params=params,
                cache_key=cache_key,
                kind=kind,
                stale_candidate=stale_candidate,
                started=started,
                bypass_cache=bypass_cache,
            )
            if not leader_future.done():
                leader_future.set_result(response)
            return response
        except BaseException as exc:
            if not leader_future.done():
                leader_future.set_exception(exc)
            raise
        finally:
            async with self._inflight_lock:
                self._inflight.pop(cache_key, None)

    async def _execute_with_distributed_singleflight(
        self,
        *,
        params: ArxivQueryParams,
        cache_key: str,
        kind: Literal["search", "paper"],
        stale_candidate: object,
        started: float,
        bypass_cache: bool,
    ) -> ArxivGatewayResponse:
        from app.integrations.arxiv.cache import CachedFeedEnvelope

        stale_env = stale_candidate if isinstance(stale_candidate, CachedFeedEnvelope) else None
        sf_key = f"arxiv:sf:{cache_key}"
        sf_token = uuid.uuid4().hex
        sf_lease_ms = int((self._settings.arxiv_queue_wait_timeout_seconds + 35.0) * 1000)

        # Cross-worker singleflight lease (fail-closed if Redis unavailable!)
        try:
            acquired_sf = await self._redis.set(sf_key, sf_token, nx=True, px=sf_lease_ms)
        except RedisError as exc:
            if stale_env is not None:
                return self._build_stale_response(
                    cache_key, stale_env, started, reason="coordinator_unavailable"
                )
            raise ArxivCoordinatorUnavailableError(type(exc).__name__) from exc

        if not acquired_sf and not bypass_cache:
            # Another worker is fetching this exact key; wait for cache population
            wait_deadline = time.monotonic() + self._settings.arxiv_queue_wait_timeout_seconds
            while time.monotonic() < wait_deadline:
                await asyncio.sleep(0.05)
                cached = await self._cache.get_entry(cache_key)
                if cached is not None and cached[1] == "fresh":
                    envelope = cached[0]
                    self._coalesced_requests += 1
                    latency_ms = round((time.perf_counter() - started) * 1000, 2)
                    self._latency_sum_ms += latency_ms
                    return ArxivGatewayResponse(
                        cache_key=cache_key,
                        cache_status="coalesced",
                        is_stale=False,
                        cached_at=self._cache.cached_at_datetime(envelope),
                        latency_ms=latency_ms,
                        throttle_wait_ms=0.0,
                        feed=envelope.feed,
                    )
                try:
                    still_running = await self._redis.exists(sf_key)
                    if not still_running:
                        break
                except RedisError:
                    break

        try:
            await self._circuit_breaker.ensure_allows_request()
            raw = await self._client.execute_query(params)
            parsed = parse_arxiv_atom_feed(raw.raw_xml, requested_ids=params.id_list)
            await self._circuit_breaker.record_success()

            stored = await self._cache.set_entry(cache_key, kind, parsed)
            cached_at = (
                self._cache.cached_at_datetime(stored) if stored is not None else datetime.now(UTC)
            )
            self._cache_misses += 1
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            self._latency_sum_ms += latency_ms
            return ArxivGatewayResponse(
                cache_key=cache_key,
                cache_status="miss",
                is_stale=False,
                cached_at=cached_at,
                latency_ms=latency_ms,
                throttle_wait_ms=raw.throttle_wait_ms,
                feed=parsed,
            )
        except _STALE_FALLBACK_EXCEPTIONS as exc:
            if isinstance(
                exc,
                (ArxivUnavailableError, ArxivTimeoutError, ArxivRateLimitError),
            ):
                await self._circuit_breaker.record_failure()

            if stale_env is not None:
                return self._build_stale_response(
                    cache_key, stale_env, started, reason=exc.code.lower()
                )
            raise
        except ArxivIntegrationError:
            raise
        finally:
            if acquired_sf:
                try:
                    cur = await self._redis.get(sf_key)
                    if cur is not None:
                        decoded = cur.decode("utf-8") if isinstance(cur, bytes) else str(cur)
                        if decoded == sf_token:
                            await self._redis.delete(sf_key)
                except RedisError:
                    pass

    def _build_stale_response(
        self,
        cache_key: str,
        envelope: object,
        started: float,
        *,
        reason: str,
    ) -> ArxivGatewayResponse:
        from app.integrations.arxiv.cache import CachedFeedEnvelope

        assert isinstance(envelope, CachedFeedEnvelope)
        self._cache_hits_stale += 1
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        self._latency_sum_ms += latency_ms
        logger.warning(
            "arxiv_stale_cache_fallback",
            cache_key=cache_key,
            stale_reason=reason,
            latency_ms=latency_ms,
        )
        return ArxivGatewayResponse(
            cache_key=cache_key,
            cache_status="hit_stale",
            is_stale=True,
            cached_at=self._cache.cached_at_datetime(envelope),
            stale_reason=reason,
            latency_ms=latency_ms,
            throttle_wait_ms=0.0,
            feed=envelope.feed,
        )
