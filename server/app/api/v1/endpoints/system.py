"""Read-only integration health diagnostics endpoint."""

from fastapi import APIRouter, Depends, Request

from app.core.config import Settings, get_settings
from app.integrations.arxiv.client import ArxivClient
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


@router.get("/arxiv-status", response_model=ArxivDiagnostics)
async def get_arxiv_integration_status(
    arxiv_client: ArxivClient = Depends(get_arxiv_client),  # noqa: B008
) -> ArxivDiagnostics:
    """Return non-intrusive read-only diagnostics for the centralized arXiv client."""
    return arxiv_client.get_diagnostics()
