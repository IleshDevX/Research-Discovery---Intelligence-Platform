"""Integration tests for ArxivClient transport, retries, security, and diagnostics."""

from pathlib import Path

import httpx
import pytest
from app.core.config import Settings
from app.integrations.arxiv import (
    ArxivClient,
    ArxivDisallowedEndpointError,
    ArxivMalformedResponseError,
    ArxivQueryError,
    ArxivRateLimitError,
    ArxivRequestScheduler,
    ArxivResponseTooLargeError,
    ArxivTimeoutError,
    ArxivUnavailableError,
    ArxivValidationError,
)
from app.main import create_app
from httpx import ASGITransport, AsyncClient

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "arxiv"


def load_fixture(name: str) -> bytes:
    return (FIXTURES_DIR / name).read_bytes()


def test_settings_rejects_unapproved_arxiv_endpoint() -> None:
    settings = Settings(app_env="test", arxiv_query_api_url="https://evil.example.com/query")
    with pytest.raises(ArxivDisallowedEndpointError):
        ArxivClient(settings=settings)


async def test_client_search_and_id_list_with_recorded_fixtures() -> None:
    captured_requests: list[httpx.Request] = []
    search_xml = load_fixture("search_cs_ai_transformer.xml")
    id_xml = load_fixture("id_list_modern_and_legacy.xml")

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        if "search_query" in request.url.params:
            return httpx.Response(
                200,
                content=search_xml,
                headers={"Content-Type": "application/atom+xml; charset=utf-8"},
            )
        return httpx.Response(
            200,
            content=id_xml,
            headers={"Content-Type": "application/atom+xml; charset=utf-8"},
        )

    settings = Settings(
        app_env="test",
        arxiv_user_agent="ResearchDiscoveryPlatform-Test/0.1",
        arxiv_min_interval_seconds=3.0,
    )
    scheduler = ArxivRequestScheduler(min_interval_seconds=0.0)
    transport = httpx.MockTransport(handler)

    async with ArxivClient(settings=settings, scheduler=scheduler, transport=transport) as client:
        res_search = await client.fetch_search(
            "cat:cs.AI AND ti:transformer",
            start=0,
            max_results=2,
            sort_by="submittedDate",
            sort_order="descending",
        )
        assert res_search.status_code == 200
        assert res_search.attempts == 1
        assert b"2612.21220v1" in res_search.raw_xml

        res_single = await client.fetch_paper("1706.03762v5")
        assert res_single.status_code == 200
        assert b"Attention Is All You Need" in res_single.raw_xml

        res_multi = await client.fetch_papers(["1706.03762v5", "hep-th/9901001"])
        assert res_multi.status_code == 200
        assert b"hep-th/9901001v3" in res_multi.raw_xml

        diag = client.get_diagnostics()
        assert diag.total_requests == 3
        assert diag.total_failures == 0
        assert diag.allowlist_enforced is True
        assert diag.last_status_code == 200

    assert len(captured_requests) == 3
    assert captured_requests[0].headers["User-Agent"] == "ResearchDiscoveryPlatform-Test/0.1"
    assert captured_requests[2].url.params["id_list"] == "1706.03762v5,hep-th/9901001"


async def test_client_retries_429_and_503_then_succeeds() -> None:
    calls = 0
    ok_xml = load_fixture("search_cs_ai_transformer.xml")

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        if calls == 2:
            return httpx.Response(503)
        return httpx.Response(200, content=ok_xml)

    settings = Settings(
        app_env="test",
        arxiv_max_retries=3,
        arxiv_retry_base_delay_seconds=0.01,
    )
    scheduler = ArxivRequestScheduler(min_interval_seconds=0.0)
    async with ArxivClient(
        settings=settings, scheduler=scheduler, transport=httpx.MockTransport(handler)
    ) as client:
        res = await client.fetch_search("cat:cs.AI", max_results=1)
        assert res.attempts == 3
        assert client.get_diagnostics().total_retries == 2


async def test_client_raises_rate_limit_and_timeout_when_exhausted() -> None:
    def always_429(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "1"})

    settings = Settings(app_env="test", arxiv_max_retries=1, arxiv_retry_base_delay_seconds=0.01)
    scheduler = ArxivRequestScheduler(min_interval_seconds=0.0)

    async with ArxivClient(
        settings=settings, scheduler=scheduler, transport=httpx.MockTransport(always_429)
    ) as client:
        with pytest.raises(ArxivRateLimitError):
            await client.fetch_paper("1706.03762")
        assert client.get_diagnostics().total_failures == 1
        assert client.get_diagnostics().last_error_code == "ARXIV_RATE_LIMITED"

    def always_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    async with ArxivClient(
        settings=settings, scheduler=scheduler, transport=httpx.MockTransport(always_timeout)
    ) as client:
        with pytest.raises(ArxivTimeoutError):
            await client.fetch_paper("1706.03762")
        assert client.get_diagnostics().last_error_code == "ARXIV_UPSTREAM_TIMEOUT"


async def test_client_blocks_redirects_oversized_xxe_malformed_and_atom_errors() -> None:
    scheduler = ArxivRequestScheduler(min_interval_seconds=0.0)
    settings = Settings(app_env="test", arxiv_max_retries=0, arxiv_max_response_bytes=1024)

    # 1. Redirect blocked
    async with ArxivClient(
        settings=settings,
        scheduler=scheduler,
        transport=httpx.MockTransport(
            lambda _r: httpx.Response(302, headers={"Location": "https://evil.example.com"})
        ),
    ) as client:
        with pytest.raises(ArxivUnavailableError):
            await client.fetch_paper("1706.03762")

    # 2. Oversized payload blocked
    async with ArxivClient(
        settings=settings,
        scheduler=scheduler,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, content=b"x" * 2048)),
    ) as client:
        with pytest.raises(ArxivResponseTooLargeError):
            await client.fetch_paper("1706.03762")

    # 3. XXE XML bomb blocked by defusedxml
    xxe = load_fixture("xxe_attack.xml")
    async with ArxivClient(
        settings=settings,
        scheduler=scheduler,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, content=xxe)),
    ) as client:
        with pytest.raises(ArxivMalformedResponseError):
            await client.fetch_paper("1706.03762")

    # 4. Malformed XML rejected
    malformed = load_fixture("malformed.xml")
    async with ArxivClient(
        settings=settings,
        scheduler=scheduler,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, content=malformed)),
    ) as client:
        with pytest.raises(ArxivMalformedResponseError):
            await client.fetch_paper("1706.03762")

    # 5. Atom error entry raised as typed ArxivQueryError
    err_xml = load_fixture("atom_error_entry.xml")
    async with ArxivClient(
        settings=settings,
        scheduler=scheduler,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, content=err_xml)),
    ) as client:
        with pytest.raises(ArxivQueryError, match="incorrect id format"):
            await client.fetch_paper("1706.03762")

    # 6. Invalid client identifier rejected before network call
    async with ArxivClient(
        settings=settings,
        scheduler=scheduler,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, content=b"")),
    ) as client:
        with pytest.raises(ArxivValidationError):
            await client.fetch_paper("not-an-arxiv-id")


async def test_system_arxiv_status_diagnostics_endpoint() -> None:
    app = create_app(Settings(app_env="test"))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/system/arxiv-status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["endpoint"] == "https://export.arxiv.org/api/query"
        assert body["allowlist_enforced"] is True
        assert body["min_interval_seconds"] >= 3.0
        assert body["max_concurrent_connections"] == 1
