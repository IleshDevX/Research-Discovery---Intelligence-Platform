"""Validated request/response schemas and endpoint allowlists for arXiv Query API."""

import re
from datetime import datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator, model_validator

APPROVED_ARXIV_QUERY_ENDPOINT = "https://export.arxiv.org/api/query"
APPROVED_ARXIV_ENDPOINTS: frozenset[str] = frozenset({APPROVED_ARXIV_QUERY_ENDPOINT})

# Matches modern (YYMM.NNNN / YYMM.NNNNN) and legacy (archive[.subj]/YYMMNNN) IDs + optional vN
ARXIV_ID_RE = re.compile(r"^([a-z\-]+(\.[A-Z]{2})?/\d{7}|\d{4}\.\d{4,5})(v[1-9]\d*)?$")

ArxivSortBy = Literal["relevance", "lastUpdatedDate", "submittedDate"]
ArxivSortOrder = Literal["ascending", "descending"]


def validate_approved_arxiv_endpoint(url: str) -> str:
    """Ensure outgoing HTTP requests target only explicitly approved arXiv HTTPS endpoints."""
    normalized = url.strip()
    parsed = urlparse(normalized)
    if (
        parsed.scheme != "https"
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query != ""
        or parsed.fragment != ""
        or normalized not in APPROVED_ARXIV_ENDPOINTS
    ):
        from app.integrations.arxiv.exceptions import ArxivDisallowedEndpointError

        raise ArxivDisallowedEndpointError(url)
    return normalized


def validate_arxiv_identifier(raw_id: str) -> str:
    """Validate and normalize a canonical or version-pinned arXiv identifier."""
    cleaned = raw_id.strip()
    if not ARXIV_ID_RE.match(cleaned):
        raise ValueError(f"Invalid arXiv identifier format: '{raw_id}'")
    return cleaned


class ArxivQueryParams(BaseModel):
    """Validated parameters accepted by https://export.arxiv.org/api/query."""

    search_query: str | None = Field(default=None, min_length=1, max_length=2000)
    id_list: list[str] | None = Field(default=None, min_length=1, max_length=200)
    start: int = Field(default=0, ge=0, le=29999)
    max_results: int = Field(default=10, ge=1, le=2000)
    sort_by: ArxivSortBy = Field(default="relevance")
    sort_order: ArxivSortOrder = Field(default="descending")

    @field_validator("search_query")
    @classmethod
    def strip_search_query(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("search_query cannot be blank.")
        return stripped

    @field_validator("id_list")
    @classmethod
    def validate_ids(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return [validate_arxiv_identifier(item) for item in value]

    @model_validator(mode="after")
    def validate_query_constraints(self) -> "ArxivQueryParams":
        if self.search_query is None and not self.id_list:
            raise ValueError("At least one of 'search_query' or 'id_list' must be provided.")
        if self.start + self.max_results > 30000:
            raise ValueError(
                "arXiv pagination bounds exceeded: start + max_results must be <= 30000."
            )
        return self

    def to_http_params(self) -> dict[str, str | int]:
        """Serialize into exact official arXiv Query API URL query parameters."""
        params: dict[str, str | int] = {}
        if self.search_query is not None:
            params["search_query"] = self.search_query
        if self.id_list is not None:
            params["id_list"] = ",".join(self.id_list)
        params["start"] = self.start
        params["max_results"] = self.max_results
        params["sortBy"] = self.sort_by
        params["sortOrder"] = self.sort_order
        return params


class ArxivRawResponse(BaseModel):
    """Transport-level response DTO returned by ArxivClient (prior to Phase 07 parsing)."""

    status_code: int
    endpoint: str
    params: dict[str, str | int]
    raw_xml: bytes
    content_type: str
    byte_length: int
    latency_ms: float
    throttle_wait_ms: float
    attempts: int
    fetched_at: datetime


class ArxivDiagnostics(BaseModel):
    """Read-only diagnostics snapshot for integration health monitoring."""

    endpoint: str
    allowlist_enforced: bool
    client_initialized: bool
    min_interval_seconds: float
    max_concurrent_connections: int
    in_flight_requests: int
    total_requests: int
    total_retries: int
    total_failures: int
    total_throttle_wait_ms: float
    last_status_code: int | None = None
    last_latency_ms: float | None = None
    last_error_code: str | None = None
    last_checked_at: datetime | None = None
