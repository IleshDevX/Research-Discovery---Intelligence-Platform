"""Read-only integration health and gateway metrics endpoints."""

from fastapi import APIRouter, Depends, Request

from app.core.config import Settings, get_settings
from app.integrations.arxiv.client import ArxivClient
from app.integrations.arxiv.gateway import ArxivGateway, ArxivGatewayMetrics
from app.integrations.arxiv.schemas import ArxivDiagnostics

router = APIRouter(prefix="/system", tags=["System"])


def get_arxiv_client(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> ArxivClient:
    """Return the managed ArxivClient from app.state (lazily initializing if needed)."""
    client: ArxivClient | None = getattr(request.app.state, "arxiv_client", None)
    if client is None:
        client = ArxivClient(settings=settings)
        request.app.state.arxiv_client = client
    return client


def get_arxiv_gateway(
    request: Request,
) -> ArxivGateway | None:
    """Return the managed ArxivGateway from app.state if configured."""
    gateway: ArxivGateway | None = getattr(request.app.state, "arxiv_gateway", None)
    return gateway


@router.get("/arxiv-status", response_model=ArxivDiagnostics)
async def get_arxiv_integration_status(
    arxiv_client: ArxivClient = Depends(get_arxiv_client),  # noqa: B008
) -> ArxivDiagnostics:
    """Return non-intrusive read-only diagnostics for the centralized arXiv client."""
    return arxiv_client.get_diagnostics()


@router.get("/arxiv-metrics", response_model=ArxivGatewayMetrics)
async def get_arxiv_gateway_metrics(
    gateway: ArxivGateway | None = Depends(get_arxiv_gateway),  # noqa: B008
    arxiv_client: ArxivClient = Depends(get_arxiv_client),  # noqa: B008
) -> ArxivGatewayMetrics:
    """Return cache-hit, queue-length, latency, throttling, and failure metrics."""
    if gateway is not None:
        return await gateway.get_metrics()
    diag = arxiv_client.get_diagnostics()
    return ArxivGatewayMetrics(
        total_gateway_requests=0,
        cache_hits_fresh=0,
        cache_hits_stale=0,
        cache_misses=0,
        coalesced_requests=0,
        upstream_requests=diag.total_requests,
        upstream_retries=diag.total_retries,
        upstream_failures=diag.total_failures,
        queue_rejections=0,
        queue_timeouts=0,
        coordinator_errors=0,
        cancellations=0,
        avg_latency_ms=diag.last_latency_ms or 0.0,
        last_throttle_wait_ms=diag.total_throttle_wait_ms,
        current_queue_depth=-1,
        circuit_state="unknown",
    )
