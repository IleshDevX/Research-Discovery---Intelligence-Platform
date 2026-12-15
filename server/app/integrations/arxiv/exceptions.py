"""Typed exceptions for the centralized arXiv integration service."""

from typing import Any

from fastapi import status

from app.core.exceptions import AppError


class ArxivIntegrationError(AppError):
    """Base exception for all arXiv upstream integration failures."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code=code, message=message, status_code=status_code, details=details)


class ArxivDisallowedEndpointError(ArxivIntegrationError):
    """Raised when an outgoing request targets any unapproved URL or redirect."""

    def __init__(self, endpoint: str) -> None:
        super().__init__(
            code="ARXIV_DISALLOWED_ENDPOINT",
            message="Outgoing request blocked: endpoint is not in the approved arXiv allowlist.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"endpoint": endpoint},
        )


class ArxivValidationError(ArxivIntegrationError):
    """Raised when Query API parameters or arXiv identifiers fail validation."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            code="ARXIV_INVALID_PARAMETERS",
            message=message,
            status_code=422,
            details=details,
        )


class ArxivQueryError(ArxivIntegrationError):
    """Raised when arXiv returns an Atom error entry (http://arxiv.org/api/errors#...)."""

    def __init__(self, message: str, error_uri: str | None = None) -> None:
        super().__init__(
            code="ARXIV_QUERY_ERROR",
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"error_uri": error_uri} if error_uri else {},
        )


class ArxivTimeoutError(ArxivIntegrationError):
    """Raised when arXiv upstream exceeds configured connect/read timeouts."""

    def __init__(self, message: str = "Upstream arXiv request timed out.") -> None:
        super().__init__(
            code="ARXIV_UPSTREAM_TIMEOUT",
            message=message,
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        )


class ArxivRateLimitError(ArxivIntegrationError):
    """Raised when arXiv responds with HTTP 429 and retries are exhausted."""

    def __init__(self, retry_after_seconds: int | None = None) -> None:
        details = {"retry_after_seconds": retry_after_seconds} if retry_after_seconds else {}
        super().__init__(
            code="ARXIV_RATE_LIMITED",
            message="Upstream arXiv rate limit reached. Please retry shortly.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class ArxivUnavailableError(ArxivIntegrationError):
    """Raised when arXiv is unreachable or returns persistent 5xx errors."""

    def __init__(
        self,
        message: str = "Official arXiv service is temporarily unavailable.",
        http_status: int | None = None,
    ) -> None:
        details = {"upstream_status": http_status} if http_status is not None else {}
        super().__init__(
            code="ARXIV_UNAVAILABLE",
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class ArxivResponseTooLargeError(ArxivIntegrationError):
    """Raised when an upstream response exceeds arxiv_max_response_bytes."""

    def __init__(self, max_bytes: int, observed_bytes: int) -> None:
        super().__init__(
            code="ARXIV_RESPONSE_TOO_LARGE",
            message="Upstream arXiv response exceeded the configured maximum payload size.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            details={"max_bytes": max_bytes, "observed_bytes": observed_bytes},
        )


class ArxivMalformedResponseError(ArxivIntegrationError):
    """Raised when arXiv returns invalid XML, unsafe DTD/XXE content, or unexpected structure."""

    def __init__(self, message: str = "Upstream arXiv returned malformed Atom XML.") -> None:
        super().__init__(
            code="ARXIV_MALFORMED_RESPONSE",
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
        )


class ArxivQueueFullError(ArxivIntegrationError):
    """Raised when the bounded arXiv request queue is at capacity."""

    def __init__(self, max_depth: int) -> None:
        super().__init__(
            code="ARXIV_QUEUE_FULL",
            message="arXiv request queue is full. Please retry shortly.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details={"max_queue_depth": max_depth},
        )


class ArxivQueueTimeoutError(ArxivIntegrationError):
    """Raised when a queued request times out waiting for the distributed slot."""

    def __init__(self, wait_timeout_seconds: float) -> None:
        super().__init__(
            code="ARXIV_QUEUE_TIMEOUT",
            message="Timed out waiting in the arXiv request coordination queue.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details={"wait_timeout_seconds": wait_timeout_seconds},
        )


class ArxivCircuitOpenError(ArxivIntegrationError):
    """Raised when the arXiv circuit breaker is OPEN due to persistent upstream failures."""

    def __init__(self, recovery_seconds: float) -> None:
        super().__init__(
            code="ARXIV_CIRCUIT_OPEN",
            message="arXiv upstream circuit breaker is open; live calls are temporarily paused.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details={"recovery_seconds": recovery_seconds},
        )


class ArxivCoordinatorUnavailableError(ArxivIntegrationError):
    """Raised when Redis/coordinator fails; blocks uncontrolled upstream arXiv traffic."""

    def __init__(self, reason: str = "Redis coordination backend unavailable.") -> None:
        super().__init__(
            code="ARXIV_COORDINATOR_UNAVAILABLE",
            message="Distributed arXiv rate coordinator is unavailable; upstream call blocked.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details={"reason": reason},
        )


class ArxivClientRateLimitedError(AppError):
    """Raised when an application user/IP exceeds per-user request quotas."""

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            code="CLIENT_RATE_LIMITED",
            message="Too many requests. Please slow down and try again shortly.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details={"retry_after_seconds": retry_after_seconds},
        )
