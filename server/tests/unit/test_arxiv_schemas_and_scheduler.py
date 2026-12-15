"""Unit tests for arXiv schemas, identifier validation, endpoint allowlist, and scheduler."""

import asyncio
import time

import pytest
from app.integrations.arxiv import (
    APPROVED_ARXIV_QUERY_ENDPOINT,
    ArxivDisallowedEndpointError,
    ArxivQueryParams,
    ArxivRequestScheduler,
    validate_approved_arxiv_endpoint,
    validate_arxiv_identifier,
)
from pydantic import ValidationError


def test_approved_endpoint_allowlist_blocks_ssrf_and_unapproved_urls() -> None:
    assert validate_approved_arxiv_endpoint(APPROVED_ARXIV_QUERY_ENDPOINT) == (
        APPROVED_ARXIV_QUERY_ENDPOINT
    )
    disallowed = [
        "http://export.arxiv.org/api/query",
        "https://export.arxiv.org/api/query?search_query=all:ai",
        "https://evil.example.com/api/query",
        "http://127.0.0.1:8000/health",
        "https://user:pass@export.arxiv.org/api/query",
        "https://arxiv.org/pdf/1706.03762",
    ]
    for bad_url in disallowed:
        with pytest.raises(ArxivDisallowedEndpointError):
            validate_approved_arxiv_endpoint(bad_url)


def test_arxiv_identifier_supports_canonical_legacy_and_versioned() -> None:
    valid_ids = [
        "1706.03762",
        "1706.03762v5",
        "0710.3491",
        "hep-th/9901001",
        "hep-th/9901001v3",
        "math.QA/0309123v1",
    ]
    for item in valid_ids:
        assert validate_arxiv_identifier(f" {item} ") == item

    invalid_ids = ["", "2303.08774v0", "1706.03762v", "http://arxiv.org/abs/1706.03762", "bad!id"]
    for bad in invalid_ids:
        with pytest.raises(ValueError):
            validate_arxiv_identifier(bad)


def test_query_params_validation_and_serialization() -> None:
    params = ArxivQueryParams(
        search_query="cat:cs.AI AND ti:transformer",
        id_list=["1706.03762v5", "hep-th/9901001"],
        start=10,
        max_results=25,
        sort_by="submittedDate",
        sort_order="ascending",
    )
    assert params.to_http_params() == {
        "search_query": "cat:cs.AI AND ti:transformer",
        "id_list": "1706.03762v5,hep-th/9901001",
        "start": 10,
        "max_results": 25,
        "sortBy": "submittedDate",
        "sortOrder": "ascending",
    }

    with pytest.raises(ValidationError):
        ArxivQueryParams()

    with pytest.raises(ValidationError):
        ArxivQueryParams(search_query="all:ml", start=29500, max_results=1000)

    with pytest.raises(ValidationError):
        ArxivQueryParams(search_query="all:ml", max_results=2001)


async def test_scheduler_enforces_single_concurrency_and_interval() -> None:
    interval = 0.08
    scheduler = ArxivRequestScheduler(min_interval_seconds=interval)
    active = 0
    max_active = 0
    timestamps: list[float] = []

    async def simulated_call() -> None:
        nonlocal active, max_active
        async with scheduler.acquire():
            active += 1
            max_active = max(max_active, active)
            timestamps.append(time.monotonic())
            await asyncio.sleep(0.01)
            active -= 1

    await asyncio.gather(simulated_call(), simulated_call(), simulated_call())

    assert max_active == 1
    assert scheduler.stats.total_slots_acquired == 3
    assert scheduler.stats.in_flight == 0
    assert timestamps[1] - timestamps[0] >= interval - 0.015
    assert timestamps[2] - timestamps[1] >= interval - 0.015
