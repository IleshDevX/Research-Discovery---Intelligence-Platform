"""Validated request/response schemas and endpoint allowlists for arXiv Query API."""

import re
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator, model_validator

APPROVED_ARXIV_QUERY_ENDPOINT = "https://export.arxiv.org/api/query"
APPROVED_ARXIV_ENDPOINTS: frozenset[str] = frozenset({APPROVED_ARXIV_QUERY_ENDPOINT})

# Matches modern (YYMM.NNNN / YYMM.NNNNN) and legacy (archive[.subj]/YYMMNNN) IDs + optional vN
ARXIV_ID_RE = re.compile(r"^([a-z\-]+(\.[A-Z]{2})?/\d{7}|\d{4}\.\d{4,5})(v[1-9]\d*)?$")
ARXIV_CATEGORY_RE = re.compile(r"^[a-zA-Z\-]+(\.[a-zA-Z\-]+)?$")

ArxivSortBy = Literal["relevance", "lastUpdatedDate", "submittedDate"]
ArxivSortOrder = Literal["ascending", "descending"]
ArxivSearchField = Literal["all", "ti", "au", "abs", "co", "jr", "cat", "rn", "id"]
ArxivBooleanOperator = Literal["AND", "OR", "ANDNOT"]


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


def split_arxiv_identifier(raw_id: str) -> tuple[str, str | None]:
    """Split a validated arXiv identifier into (canonical_id, version_or_none)."""
    cleaned = validate_arxiv_identifier(raw_id)
    match = re.match(r"^(.+?)(v[1-9]\d*)$", cleaned)
    if match:
        return match.group(1), match.group(2)
    return cleaned, None


class QueryTermNode(BaseModel):
    """Leaf search term targeting a documented arXiv field prefix."""

    type: Literal["term"] = "term"
    field: ArxivSearchField = "all"
    value: str = Field(min_length=1, max_length=500)
    exact_phrase: bool = False

    @field_validator("value")
    @classmethod
    def validate_term_value(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Search term value cannot be blank.")
        return cleaned

    @model_validator(mode="after")
    def validate_field_specific_rules(self) -> "QueryTermNode":
        if self.field == "cat" and not ARXIV_CATEGORY_RE.match(self.value):
            raise ValueError(f"Invalid arXiv category code: '{self.value}'")
        if self.field == "id":
            validate_arxiv_identifier(self.value)
        return self


class QueryGroupNode(BaseModel):
    """Boolean group combining two or more child query nodes."""

    type: Literal["group"] = "group"
    operator: ArxivBooleanOperator
    children: list["QueryNode"] = Field(min_length=2, max_length=25)


QueryNode = Annotated[QueryTermNode | QueryGroupNode, Field(discriminator="type")]
QueryGroupNode.model_rebuild()


class ArxivStructuredQueryRequest(BaseModel):
    """High-level structured query request compiled into arXiv search_query syntax."""

    query_tree: QueryNode | None = None
    keywords: str | None = Field(default=None, min_length=1, max_length=500)
    title: str | None = Field(default=None, min_length=1, max_length=500)
    author: str | None = Field(default=None, min_length=1, max_length=250)
    abstract: str | None = Field(default=None, min_length=1, max_length=500)
    comments: str | None = Field(default=None, min_length=1, max_length=300)
    journal_ref: str | None = Field(default=None, min_length=1, max_length=300)
    report_number: str | None = Field(default=None, min_length=1, max_length=150)
    categories: list[str] | None = Field(default=None, min_length=1, max_length=20)
    exclude_terms: list[str] | None = Field(default=None, min_length=1, max_length=20)
    id_list: list[str] | None = Field(default=None, min_length=1, max_length=200)
    exact_phrase: bool = False

    submitted_date_from: datetime | date | None = None
    submitted_date_to: datetime | date | None = None

    start: int = Field(default=0, ge=0, le=29999)
    max_results: int = Field(default=10, ge=1, le=2000)
    sort_by: ArxivSortBy = Field(default="relevance")
    sort_order: ArxivSortOrder = Field(default="descending")

    @field_validator("categories")
    @classmethod
    def validate_categories(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for cat in value:
            code = cat.strip()
            if not ARXIV_CATEGORY_RE.match(code):
                raise ValueError(f"Invalid arXiv category code: '{cat}'")
            cleaned.append(code)
        return cleaned

    @field_validator("id_list")
    @classmethod
    def validate_id_list(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return [validate_arxiv_identifier(item) for item in value]

    @model_validator(mode="after")
    def validate_dates_and_bounds(self) -> "ArxivStructuredQueryRequest":
        if self.start + self.max_results > 30000:
            raise ValueError(
                "arXiv pagination bounds exceeded: start + max_results must be <= 30000."
            )

        min_arxiv_date = datetime(1991, 8, 1, 0, 0, tzinfo=UTC)
        dt_from = _coerce_utc_bound(self.submitted_date_from, is_end=False)
        dt_to = _coerce_utc_bound(self.submitted_date_to, is_end=True)

        if dt_from is not None and dt_from < min_arxiv_date:
            raise ValueError("submitted_date_from cannot precede arXiv launch (1991-08-01).")
        if dt_to is not None and dt_to < min_arxiv_date:
            raise ValueError("submitted_date_to cannot precede arXiv launch (1991-08-01).")
        if dt_from is not None and dt_to is not None and dt_from > dt_to:
            raise ValueError("submitted_date_from must be <= submitted_date_to.")

        has_search_clause = any(
            [
                self.query_tree is not None,
                self.keywords is not None,
                self.title is not None,
                self.author is not None,
                self.abstract is not None,
                self.comments is not None,
                self.journal_ref is not None,
                self.report_number is not None,
                bool(self.categories),
                dt_from is not None,
                dt_to is not None,
            ]
        )
        if not has_search_clause and not self.id_list:
            raise ValueError("Provide at least one search condition or id_list.")
        return self


def _coerce_utc_bound(value: datetime | date | None, *, is_end: bool) -> datetime | None:
    """Convert date or datetime into a UTC-aware datetime bound."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
    if is_end:
        return datetime(value.year, value.month, value.day, 23, 59, tzinfo=UTC)
    return datetime(value.year, value.month, value.day, 0, 0, tzinfo=UTC)


class ArxivQueryParams(BaseModel):
    """Validated parameters accepted by https://export.arxiv.org/api/query."""

    search_query: str | None = Field(default=None, min_length=1, max_length=4000)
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
    """Transport-level response DTO returned by ArxivClient (prior to parsing)."""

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


class ArxivAuthorDTO(BaseModel):
    """Normalized author entry preserving order and optional affiliations."""

    name: str
    position: int = Field(ge=1)
    affiliations: list[str] = Field(default_factory=list)


class ArxivLinkDTO(BaseModel):
    """Normalized Atom link element."""

    href: str
    rel: str | None = None
    type: str | None = None
    title: str | None = None


class ArxivPaperDTO(BaseModel):
    """Canonical normalized arXiv paper metadata DTO (missing fields stay None)."""

    arxiv_id: str
    versioned_id: str
    version: str | None = None
    title: str
    abstract: str
    authors: list[ArxivAuthorDTO]
    primary_category: str | None = None
    categories: list[str] = Field(default_factory=list)
    published_at: datetime
    updated_at: datetime
    doi: str | None = None
    journal_ref: str | None = None
    comments: str | None = None
    abs_url: str | None = None
    pdf_url: str | None = None
    links: list[ArxivLinkDTO] = Field(default_factory=list)
    provenance: Literal["arxiv_native_metadata"] = "arxiv_native_metadata"


class ArxivPaginationDTO(BaseModel):
    """OpenSearch pagination metadata extracted from Atom feed."""

    total_results: int = Field(ge=0)
    start_index: int = Field(ge=0)
    items_per_page: int = Field(ge=0)


class ArxivParsedFeedDTO(BaseModel):
    """Validated normalized Atom feed response."""

    feed_id: str | None = None
    feed_title: str | None = None
    feed_updated: datetime | None = None
    pagination: ArxivPaginationDTO
    entries: list[ArxivPaperDTO]
    is_empty: bool
    provenance: Literal["arxiv_native_metadata"] = "arxiv_native_metadata"
