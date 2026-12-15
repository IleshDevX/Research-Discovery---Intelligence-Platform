"""Integration & concurrency tests for Phase 08 Redis caching, coordination, and circuit breaker."""

import asyncio
import time
from pathlib import Path

import fakeredis.aioredis as fakeredis_async
import httpx
import pytest
from app.core.config import Settings
from app.core.rate_limit import UserRateLimiter
from app.integrations.arxiv import (
    ArxivCircuitBreaker,
    ArxivCircuitOpenError,
    ArxivClient,
    ArxivClientRateLimitedError,
    ArxivCoordinatorUnavailableError,
    ArxivGateway,
    ArxivQueryParams,
    ArxivQueueFullError,
    ArxivRedisCache,
    ArxivUnavailableError,
    DistributedArxivCoordinator,
    build_cache_key,
)
from app.main import create_app
from fakeredis import FakeServer
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "arxiv"


def load_fixture(name: str) -> bytes:
    return (FIXTURES_DIR / name).read_bytes()


def make_fake_redis(server: FakeServer) -> Redis:
    return fakeredis_async.FakeRedis(server=server)  # type: ignore[return-value]


async def test_deterministic_cache_keys_and_fresh_hit() -> None:
    server = FakeServer()
    redis = make_fake_redis(server)

    p1 = ArxivQueryParams(search_query="  cat:cs.AI   AND  ti:transformer ")
    p2 = ArxivQueryParams(search_query="cat:cs.AI AND ti:transformer")
    k1, kind1 = build_cache_key(p1)
    k2, kind2 = build_cache_key(p2)
    assert k1 == k2
    assert kind1 == "search" and kind2 == "search"

    id1 = ArxivQueryParams(id_list=["hep-th/9901001", "1706.03762v5"])
    id2 = ArxivQueryParams(id_list=["1706.03762v5", "hep-th/9901001"])
    ik1, ikind1 = build_cache_key(id1)
    ik2, ikind2 = build_cache_key(id2)
    assert ik1 == ik2
    assert ikind1 == "paper" and ikind2 == "paper"

    upstream_calls = 0
    xml_bytes = load_fixture("search_cs_ai_transformer.xml")

    def handler(_req: httpx.Request) -> httpx.Response:
        nonlocal upstream_calls
        upstream_calls += 1
        return httpx.Response(200, content=xml_bytes)

    settings = Settings(app_env="test", arxiv_min_interval_seconds=3.0)
    coord = DistributedArxivCoordinator(redis, min_interval_seconds=0.0)
    client = ArxivClient(
        settings=settings, coordinator=coord, transport=httpx.MockTransport(handler)
    )
    gw = ArxivGateway(redis, settings=settings, client=client, coordinator=coord)

    async with gw.client:
        r1 = await gw.query(p1)
        r2 = await gw.query(p2)

    assert r1.cache_status == "miss"
    assert r1.is_stale is False
    assert r2.cache_status == "hit_fresh"
    assert r2.is_stale is False
    assert r2.feed.entries[0].arxiv_id == "2612.21220"
    assert upstream_calls == 1

    metrics = await gw.get_metrics()
    assert metrics.cache_misses == 1
    assert metrics.cache_hits_fresh == 1
    await redis.aclose()


async def test_cache_expiration_and_stale_fallback_on_outage() -> None:
    server = FakeServer()
    redis = make_fake_redis(server)
    xml_bytes = load_fixture("search_cs_ai_transformer.xml")

    fail_upstream = False

    def handler(_req: httpx.Request) -> httpx.Response:
        if fail_upstream:
            return httpx.Response(503)
        return httpx.Response(200, content=xml_bytes)

    settings = Settings(
        app_env="test",
        arxiv_max_retries=0,
        arxiv_cache_search_ttl_seconds=1,
        arxiv_cache_stale_grace_seconds=60,
        arxiv_circuit_failure_threshold=2,
    )
    coord = DistributedArxivCoordinator(redis, min_interval_seconds=0.0)
    cache = ArxivRedisCache(redis, search_ttl_seconds=1, stale_grace_seconds=60)
    client = ArxivClient(
        settings=settings, coordinator=coord, transport=httpx.MockTransport(handler)
    )
    gw = ArxivGateway(redis, settings=settings, client=client, cache=cache, coordinator=coord)

    params = ArxivQueryParams(search_query="cat:cs.AI")
    cache_key, _ = build_cache_key(params)

    async with gw.client:
        r1 = await gw.query(params)
        assert r1.cache_status == "miss"

        # Backdate fresh_until_epoch in Redis to simulate TTL expiry while within stale grace
        raw = await redis.get(cache_key)
        assert raw is not None
        decoded = raw.decode("utf-8").replace(
            '"fresh_until_epoch":', '"fresh_until_epoch":1.0,"unused":'
        )
        # Cleanly mutate using Pydantic model
        from app.integrations.arxiv.cache import CachedFeedEnvelope

        env = CachedFeedEnvelope.model_validate_json(raw)
        env.fresh_until_epoch = time.time() - 10.0
        await redis.set(cache_key, env.model_dump_json(), ex=60)
        _ = decoded

        fail_upstream = True
        r2 = await gw.query(params)

    assert r2.cache_status == "hit_stale"
    assert r2.is_stale is True
    assert r2.stale_reason == "arxiv_unavailable"
    assert len(r2.feed.entries) == 1
    assert (await gw.get_metrics()).cache_hits_stale == 1
    await redis.aclose()


async def test_multi_worker_distributed_rate_limit_across_all_services() -> None:
    server = FakeServer()
    r1, r2, r3 = make_fake_redis(server), make_fake_redis(server), make_fake_redis(server)

    interval = 0.08
    w1 = DistributedArxivCoordinator(r1, min_interval_seconds=interval)
    w2 = DistributedArxivCoordinator(r2, min_interval_seconds=interval)
    w3 = DistributedArxivCoordinator(r3, min_interval_seconds=interval)

    active = 0
    max_active = 0
    events: list[tuple[str, float, float]] = []

    async def call_service(coord: DistributedArxivCoordinator, service: str) -> None:
        nonlocal active, max_active
        async with coord.acquire_slot(service=service):  # type: ignore[arg-type]
            active += 1
            max_active = max(max_active, active)
            start_t = time.monotonic()
            await asyncio.sleep(0.01)
            end_t = time.monotonic()
            events.append((service, start_t, end_t))
            active -= 1

    await asyncio.gather(
        call_service(w1, "query_api"),
        call_service(w2, "oai_pmh"),
        call_service(w3, "rss"),
        call_service(w1, "query_api"),
        call_service(w2, "oai_pmh"),
        call_service(w3, "rss"),
    )

    assert max_active == 1
    assert len(events) == 6
    for i in range(1, len(events)):
        prev_end = events[i - 1][2]
        curr_start = events[i][1]
        assert curr_start - prev_end >= interval - 0.025

    await asyncio.gather(r1.aclose(), r2.aclose(), r3.aclose())


async def test_duplicate_request_coalescing_in_process_and_cross_worker() -> None:
    server = FakeServer()
    redis_a = make_fake_redis(server)
    redis_b = make_fake_redis(server)
    xml_bytes = load_fixture("search_cs_ai_transformer.xml")

    upstream_calls = 0

    async def slow_handler(_req: httpx.Request) -> httpx.Response:
        nonlocal upstream_calls
        upstream_calls += 1
        await asyncio.sleep(0.12)
        return httpx.Response(200, content=xml_bytes)

    settings = Settings(app_env="test")
    coord_a = DistributedArxivCoordinator(redis_a, min_interval_seconds=0.0)
    coord_b = DistributedArxivCoordinator(redis_b, min_interval_seconds=0.0)
    client_a = ArxivClient(
        settings=settings, coordinator=coord_a, transport=httpx.MockTransport(slow_handler)
    )
    client_b = ArxivClient(
        settings=settings, coordinator=coord_b, transport=httpx.MockTransport(slow_handler)
    )
    gw_a = ArxivGateway(redis_a, settings=settings, client=client_a, coordinator=coord_a)
    gw_b = ArxivGateway(redis_b, settings=settings, client=client_b, coordinator=coord_b)

    params = ArxivQueryParams(search_query="ti:coalesce_test")
    async with gw_a.client, gw_b.client:
        results = await asyncio.gather(
            *[gw_a.query(params) for _ in range(5)],
            *[gw_b.query(params) for _ in range(3)],
        )

    assert upstream_calls == 1
    statuses = [r.cache_status for r in results]
    assert statuses.count("miss") == 1
    assert statuses.count("coalesced") == 7
    await asyncio.gather(redis_a.aclose(), redis_b.aclose())


async def test_bounded_queue_overflow_fifo_and_cancellation() -> None:
    server = FakeServer()
    redis = make_fake_redis(server)
    coord = DistributedArxivCoordinator(
        redis,
        min_interval_seconds=0.0,
        max_queue_depth=3,
        queue_wait_timeout_seconds=5.0,
    )

    entered_order: list[int] = []
    gate = asyncio.Event()

    async def holder(idx: int) -> None:
        async with coord.acquire_slot(service="query_api"):
            entered_order.append(idx)
            if idx == 0:
                await gate.wait()

    t0 = asyncio.create_task(holder(0))
    await asyncio.sleep(0.02)
    t_cancel = asyncio.create_task(holder(1))
    await asyncio.sleep(0.02)
    t2 = asyncio.create_task(holder(2))
    await asyncio.sleep(0.02)

    # 4th waiter exceeds max_queue_depth=3
    with pytest.raises(ArxivQueueFullError):
        async with coord.acquire_slot(service="query_api"):
            pass

    # Cancel head waiter (idx=1) before t0 releases; queue must still advance to idx=2 cleanly
    t_cancel.cancel()
    with pytest.raises(asyncio.CancelledError):
        await t_cancel

    gate.set()
    await asyncio.gather(t0, t2)

    assert entered_order == [0, 2]
    assert coord.metrics.queue_rejections == 1
    assert coord.metrics.cancellations == 1
    assert await coord.current_queue_depth() == 0
    await redis.aclose()


async def test_circuit_breaker_open_and_half_open_recovery() -> None:
    server = FakeServer()
    redis = make_fake_redis(server)
    xml_bytes = load_fixture("search_cs_ai_transformer.xml")
    should_fail = True

    def handler(_req: httpx.Request) -> httpx.Response:
        if should_fail:
            return httpx.Response(503)
        return httpx.Response(200, content=xml_bytes)

    settings = Settings(
        app_env="test",
        arxiv_max_retries=0,
        arxiv_circuit_failure_threshold=2,
        arxiv_circuit_recovery_seconds=0.15,
    )
    coord = DistributedArxivCoordinator(redis, min_interval_seconds=0.0)
    cb = ArxivCircuitBreaker(redis, failure_threshold=2, recovery_seconds=0.15)
    client = ArxivClient(
        settings=settings, coordinator=coord, transport=httpx.MockTransport(handler)
    )
    gw = ArxivGateway(
        redis, settings=settings, client=client, coordinator=coord, circuit_breaker=cb
    )

    async with gw.client:
        for i in range(2):
            with pytest.raises(ArxivUnavailableError):
                await gw.query(ArxivQueryParams(search_query=f"all:fail{i}"))

        assert await cb.get_state() == "open"
        with pytest.raises(ArxivCircuitOpenError):
            await gw.query(ArxivQueryParams(search_query="all:blocked"))

        # Wait past recovery window -> half_open probe succeeds -> closed
        await asyncio.sleep(0.2)
        should_fail = False
        res = await gw.query(ArxivQueryParams(search_query="all:recovered"))
        assert res.cache_status == "miss"
        assert await cb.get_state() == "closed"

    await redis.aclose()


async def test_redis_failure_blocks_upstream_traffic_fail_closed() -> None:
    # Point to an unreachable Redis port to simulate Redis outage
    broken_redis = Redis.from_url(
        "redis://127.0.0.1:59993/0",
        socket_connect_timeout=0.2,
        socket_timeout=0.2,
    )
    upstream_calls = 0

    def handler(_req: httpx.Request) -> httpx.Response:
        nonlocal upstream_calls
        upstream_calls += 1
        return httpx.Response(200, content=load_fixture("search_cs_ai_transformer.xml"))

    settings = Settings(app_env="test", arxiv_max_retries=0)
    coord = DistributedArxivCoordinator(broken_redis, min_interval_seconds=0.0)
    client = ArxivClient(
        settings=settings, coordinator=coord, transport=httpx.MockTransport(handler)
    )
    gw = ArxivGateway(broken_redis, settings=settings, client=client, coordinator=coord)

    with pytest.raises((ArxivCoordinatorUnavailableError, RedisConnectionError)):
        await gw.query(ArxivQueryParams(search_query="all:never_uncontrolled"))

    assert upstream_calls == 0
    await broken_redis.aclose()


async def test_per_user_rate_limit_and_metrics_endpoint() -> None:
    server = FakeServer()
    redis = make_fake_redis(server)
    limiter = UserRateLimiter(redis, max_requests=2, window_seconds=60)

    assert await limiter.check_and_consume("user-1") == 1
    assert await limiter.check_and_consume("user-1") == 0
    with pytest.raises(ArxivClientRateLimitedError):
        await limiter.check_and_consume("user-1")
    # Independent user retains quota
    assert await limiter.check_and_consume("user-2") == 1

    app = create_app(Settings(app_env="test"))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        resp = await http_client.get("/api/v1/system/arxiv-metrics")
        assert resp.status_code == 200
        data = resp.json()
        assert "cache_hits_fresh" in data
        assert "circuit_state" in data
        assert "current_queue_depth" in data

    await redis.aclose()
