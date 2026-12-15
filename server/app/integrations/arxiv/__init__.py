"""Centralized arXiv integration package."""

from app.integrations.arxiv.client import ArxivClient
from app.integrations.arxiv.exceptions import (
    ArxivDisallowedEndpointError,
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
    APPROVED_ARXIV_ENDPOINTS,
    APPROVED_ARXIV_QUERY_ENDPOINT,
    ArxivDiagnostics,
    ArxivQueryParams,
    ArxivRawResponse,
    validate_approved_arxiv_endpoint,
    validate_arxiv_identifier,
)

__all__ = [
    "APPROVED_ARXIV_ENDPOINTS",
    "APPROVED_ARXIV_QUERY_ENDPOINT",
    "ArxivClient",
    "ArxivDiagnostics",
    "ArxivDisallowedEndpointError",
    "ArxivIntegrationError",
    "ArxivMalformedResponseError",
    "ArxivQueryError",
    "ArxivQueryParams",
    "ArxivRateLimitError",
    "ArxivRawResponse",
    "ArxivRequestScheduler",
    "ArxivResponseTooLargeError",
    "ArxivTimeoutError",
    "ArxivUnavailableError",
    "ArxivValidationError",
    "validate_approved_arxiv_endpoint",
    "validate_arxiv_identifier",
]
