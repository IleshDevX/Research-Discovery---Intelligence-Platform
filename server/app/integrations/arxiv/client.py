"""Centralized asynchronous HTTPX client for official arXiv Query API transport."""

import asyncio
import random
import time
from collections.abc import Sequence
from datetime import UTC, datetime

import defusedxml.ElementTree as DefusedET
import httpx
from defusedxml import DefusedXmlException
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.integrations.arxiv.coordinator import DistributedArxivCoordinator
from app.integrations.arxiv.exceptions import (
    ArxivIntegrationError,
    ArxivMalformedResponseError,
    ArxivQueryError,
    ArxivRateLimitError,
    ArxivResponseTooLargeError,
    ArxivTimeoutError,
    ArxivUnavailableError,
    ArxivValidationError,
)
from app.integrations.arxiv.scheduler import ArxivRequestScheduler
from app.integrations.arxiv.schemas import (
    ArxivDiagnostics,
    ArxivQueryParams,
    ArxivRawResponse,
    ArxivSortBy,
    ArxivSortOrder,
    validate_approved_arxiv_endpoint,
    validate_arxiv_identifier,
)

logger = get_logger(__name__)

ATOM_NS = "http://www.w3.org/2005/Atom"
ATOM_FEED_TAG = f"{{{ATOM_NS}}}feed"
ATOM_ENTRY_TAG = f"{{{ATOM_NS}}}entry"
ATOM_ID_TAG = f"{{{ATOM_NS}}}id"
ATOM_SUMMARY_TAG = f"{{{ATOM_NS}}}summary"
ARXIV_ERROR_ID_PREFIX = "http://arxiv.org/api/errors"
RETRYABLE_STATUS_CODES = frozenset({429, 502, 503, 504})


def _parse_retry_after(header_value: str | None) -> int | None:
    """Parse numeric Retry-After header seconds when present."""
    if not header_value:
        return None
    stripped = header_value.strip()
    if stripped.isdigit():
        return max(1, min(int(stripped), 120))
    return None


def _inspect_atom_envelope(raw_xml: bytes) -> None:
    """Verify XML safety/well-formedness and detect arXiv Atom error entries."""
    try:
        root = DefusedET.fromstring(raw_xml)
    except (DefusedXmlException, Exception) as exc:
        raise ArxivMalformedResponseError(
            f"Invalid or unsafe XML received from arXiv: {type(exc).__name__}"
        ) from exc

    if root.tag != ATOM_FEED_TAG:
        raise ArxivMalformedResponseError(
            f"Unexpected XML root element '{root.tag}'; expected Atom <feed>."
        )

    for entry in root.findall(ATOM_ENTRY_TAG):
        entry_id = (entry.findtext(ATOM_ID_TAG) or "").strip()
        if entry_id.startswith(ARXIV_ERROR_ID_PREFIX):
            summary = " ".join((entry.findtext(ATOM_SUMMARY_TAG) or "").split())
            raise ArxivQueryError(
                message=summary or "arXiv Query API returned an unspecified query error.",
                error_uri=entry_id,
            )


class ArxivClient:
    """Managed HTTPX transport client restricted to approved arXiv endpoints."""

    def __init__(
        self,
        settings: Settings | None = None,
        scheduler: ArxivRequestScheduler | None = None,
        coordinator: DistributedArxivCoordinator | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._endpoint = validate_approved_arxiv_endpoint(self._settings.arxiv_query_api_url)
        self._scheduler = scheduler or ArxivRequestScheduler(
            min_interval_seconds=self._settings.arxiv_min_interval_seconds
        )
        self._coordinator = coordinator
        self._custom_transport = transport
        self._client: httpx.AsyncClient | None = None

        self._total_requests = 0
        self._total_retries = 0
        self._total_failures = 0
        self._last_status_code: int | None = None
        self._last_latency_ms: float | None = None
        self._last_error_code: str | None = None
        self._last_checked_at: datetime | None = None

    async def startup(self) -> None:
        """Initialize the shared single-connection HTTPX AsyncClient."""
        if self._client is not None and not self._client.is_closed:
            return
        timeout = httpx.Timeout(
            connect=self._settings.arxiv_connect_timeout_seconds,
            read=self._settings.arxiv_read_timeout_seconds,
            write=10.0,
            pool=10.0,
        )
        limits = httpx.Limits(max_connections=1, max_keepalive_connections=1)
        headers = {
            "User-Agent": self._settings.arxiv_user_agent,
            "Accept": "application/atom+xml, application/xml;q=0.9",
        }
        self._client = httpx.AsyncClient(
            timeout=timeout,
            limits=limits,
            headers=headers,
            follow_redirects=False,
            transport=self._custom_transport,
        )

    async def aclose(self) -> None:
        """Close the underlying HTTPX connection pool cleanly."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
        self._client = None

    async def __aenter__(self) -> "ArxivClient":
        await self.startup()
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.aclose()

    def get_diagnostics(self) -> ArxivDiagnostics:
        """Return read-only health diagnostics for the arXiv integration service."""
        sched_stats = self._scheduler.stats
        return ArxivDiagnostics(
            endpoint=self._endpoint,
            allowlist_enforced=True,
            client_initialized=self._client is not None and not self._client.is_closed,
            min_interval_seconds=self._scheduler.min_interval_seconds,
            max_concurrent_connections=1,
            in_flight_requests=sched_stats.in_flight,
            total_requests=self._total_requests,
            total_retries=self._total_retries,
            total_failures=self._total_failures,
            total_throttle_wait_ms=sched_stats.total_wait_ms,
            last_status_code=self._last_status_code,
            last_latency_ms=self._last_latency_ms,
            last_error_code=self._last_error_code,
            last_checked_at=self._last_checked_at,
        )

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            await self.startup()
        assert self._client is not None
        return self._client

    def _compute_backoff(self, attempt: int, retry_after: int | None = None) -> float:
        if retry_after is not None:
            return float(retry_after)
        base = float(self._settings.arxiv_retry_base_delay_seconds * (2 ** (attempt - 1)))
        jitter = random.uniform(0.0, 0.25 * base)  # noqa: S311
        return float(min(base + jitter, 60.0))

    async def _read_bounded_body(self, response: httpx.Response) -> bytes:
        max_bytes = self._settings.arxiv_max_response_bytes
        content_length = response.headers.get("Content-Length")
        if content_length and content_length.isdigit() and int(content_length) > max_bytes:
            raise ArxivResponseTooLargeError(
                max_bytes=max_bytes, observed_bytes=int(content_length)
            )

        chunks: list[bytes] = []
        total_bytes = 0
        async for chunk in response.aiter_bytes():
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                raise ArxivResponseTooLargeError(max_bytes=max_bytes, observed_bytes=total_bytes)
            chunks.append(chunk)
        return b"".join(chunks)

    async def execute_query(self, params: ArxivQueryParams) -> ArxivRawResponse:
        """Execute a validated Query API request via the centralized scheduler and retry loop."""
        endpoint = validate_approved_arxiv_endpoint(self._endpoint)
        client = await self._ensure_client()
        http_params = params.to_http_params()
        max_attempts = self._settings.arxiv_max_retries + 1
        cumulative_wait_ms = 0.0

        for attempt in range(1, max_attempts + 1):
            self._total_requests += 1
            attempt_started = time.perf_counter()
            status_code: int | None = None
            error_code: str | None = None

            try:
                slot_cm = (
                    self._coordinator.acquire_slot(service="query_api")
                    if self._coordinator is not None
                    else self._scheduler.acquire()
                )
                async with slot_cm as wait_ms:
                    cumulative_wait_ms = round(cumulative_wait_ms + wait_ms, 2)
                    attempt_started = time.perf_counter()
                    async with client.stream("GET", endpoint, params=http_params) as response:
                        status_code = response.status_code

                        if 300 <= status_code < 400:
                            location = response.headers.get("Location", "")
                            raise ArxivUnavailableError(
                                f"Unexpected redirect ({status_code}) from arXiv to '{location}'.",
                                http_status=status_code,
                            )

                        if status_code in RETRYABLE_STATUS_CODES:
                            retry_after = _parse_retry_after(response.headers.get("Retry-After"))
                            if attempt < max_attempts:
                                self._total_retries += 1
                                delay = self._compute_backoff(attempt, retry_after)
                                logger.warning(
                                    "arxiv_retryable_status",
                                    target_service="query_api",
                                    endpoint=endpoint,
                                    http_status=status_code,
                                    attempt=attempt,
                                    backoff_seconds=round(delay, 2),
                                )
                                await asyncio.sleep(delay)
                                continue
                            if status_code == 429:
                                raise ArxivRateLimitError(retry_after_seconds=retry_after)
                            raise ArxivUnavailableError(
                                f"arXiv returned HTTP {status_code} after retries.",
                                http_status=status_code,
                            )

                        if status_code == 400:
                            body = await self._read_bounded_body(response)
                            snippet = body.decode("utf-8", errors="replace")[:300]
                            raise ArxivValidationError(
                                "arXiv rejected request parameters (HTTP 400).",
                                details={"upstream_excerpt": snippet},
                            )

                        if status_code != 200:
                            raise ArxivUnavailableError(
                                f"Unexpected HTTP {status_code} from arXiv Query API.",
                                http_status=status_code,
                            )

                        raw_xml = await self._read_bounded_body(response)
                        content_type = response.headers.get("Content-Type", "")

                _inspect_atom_envelope(raw_xml)
                latency_ms = round((time.perf_counter() - attempt_started) * 1000, 2)

                self._last_status_code = status_code
                self._last_latency_ms = latency_ms
                self._last_error_code = None
                self._last_checked_at = datetime.now(UTC)

                logger.info(
                    "arxiv_request_succeeded",
                    target_service="query_api",
                    endpoint=endpoint,
                    http_status=status_code,
                    latency_ms=latency_ms,
                    throttle_wait_ms=cumulative_wait_ms,
                    attempt=attempt,
                    response_bytes=len(raw_xml),
                )

                return ArxivRawResponse(
                    status_code=status_code,
                    endpoint=endpoint,
                    params=http_params,
                    raw_xml=raw_xml,
                    content_type=content_type,
                    byte_length=len(raw_xml),
                    latency_ms=latency_ms,
                    throttle_wait_ms=cumulative_wait_ms,
                    attempts=attempt,
                    fetched_at=self._last_checked_at,
                )

            except httpx.TimeoutException as exc:
                error_code = "ARXIV_UPSTREAM_TIMEOUT"
                if attempt < max_attempts:
                    self._total_retries += 1
                    delay = self._compute_backoff(attempt)
                    logger.warning(
                        "arxiv_request_timeout_retry",
                        target_service="query_api",
                        endpoint=endpoint,
                        attempt=attempt,
                        backoff_seconds=round(delay, 2),
                    )
                    await asyncio.sleep(delay)
                    continue
                self._record_failure(attempt_started, status_code, error_code)
                raise ArxivTimeoutError() from exc

            except httpx.TransportError as exc:
                error_code = "ARXIV_UNAVAILABLE"
                if attempt < max_attempts:
                    self._total_retries += 1
                    delay = self._compute_backoff(attempt)
                    logger.warning(
                        "arxiv_transport_error_retry",
                        target_service="query_api",
                        endpoint=endpoint,
                        attempt=attempt,
                        error_type=type(exc).__name__,
                    )
                    await asyncio.sleep(delay)
                    continue
                self._record_failure(attempt_started, status_code, error_code)
                raise ArxivUnavailableError(
                    f"Transport error communicating with arXiv: {type(exc).__name__}"
                ) from exc

            except ArxivIntegrationError as exc:
                self._record_failure(attempt_started, status_code, exc.code)
                raise

        raise ArxivUnavailableError("Exhausted arXiv retry attempts.")

    def _record_failure(
        self, attempt_started: float, status_code: int | None, error_code: str
    ) -> None:
        latency_ms = round((time.perf_counter() - attempt_started) * 1000, 2)
        self._total_failures += 1
        self._last_status_code = status_code
        self._last_latency_ms = latency_ms
        self._last_error_code = error_code
        self._last_checked_at = datetime.now(UTC)
        logger.error(
            "arxiv_request_failed",
            target_service="query_api",
            endpoint=self._endpoint,
            http_status=status_code,
            latency_ms=latency_ms,
            error_code=error_code,
        )

    async def fetch_search(
        self,
        search_query: str,
        *,
        id_list: Sequence[str] | None = None,
        start: int = 0,
        max_results: int = 10,
        sort_by: ArxivSortBy = "relevance",
        sort_order: ArxivSortOrder = "descending",
    ) -> ArxivRawResponse:
        """Retrieve Atom XML for a search_query (optionally filtered by id_list)."""
        try:
            params = ArxivQueryParams(
                search_query=search_query,
                id_list=list(id_list) if id_list is not None else None,
                start=start,
                max_results=max_results,
                sort_by=sort_by,
                sort_order=sort_order,
            )
        except ValidationError as exc:
            raise ArxivValidationError(
                "Invalid arXiv search parameters.", {"errors": exc.errors()}
            ) from exc
        return await self.execute_query(params)

    async def fetch_paper(self, arxiv_id: str) -> ArxivRawResponse:
        """Retrieve a single canonical or version-pinned paper via id_list."""
        try:
            validated_id = validate_arxiv_identifier(arxiv_id)
            params = ArxivQueryParams(id_list=[validated_id], start=0, max_results=1)
        except (ValueError, ValidationError) as exc:
            raise ArxivValidationError(f"Invalid arXiv identifier: '{arxiv_id}'.") from exc
        return await self.execute_query(params)

    async def fetch_papers(self, arxiv_ids: Sequence[str]) -> ArxivRawResponse:
        """Retrieve multiple canonical or version-pinned papers via id_list."""
        if not arxiv_ids:
            raise ArxivValidationError("arxiv_ids must contain at least one identifier.")
        try:
            validated_ids = [validate_arxiv_identifier(item) for item in arxiv_ids]
            params = ArxivQueryParams(
                id_list=validated_ids,
                start=0,
                max_results=min(len(validated_ids), 2000),
            )
        except (ValueError, ValidationError) as exc:
            raise ArxivValidationError("One or more arXiv identifiers are invalid.") from exc
        return await self.execute_query(params)
