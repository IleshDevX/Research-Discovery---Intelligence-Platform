"""FastAPI application factory and foundation lifecycle wiring."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import from_url as redis_from_url

from app.api.v1.endpoints.health import router as health_router
from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import RequestContextMiddleware
from app.db.session import dispose_engine
from app.integrations.arxiv.gateway import ArxivGateway


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Create and configure the modular FastAPI application."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)
    logger = get_logger(__name__)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncGenerator[None, None]:
        redis_client = redis_from_url(settings.redis_url, decode_responses=False)
        arxiv_gateway = ArxivGateway(redis_client=redis_client, settings=settings)
        await arxiv_gateway.startup()
        app_instance.state.redis_client = redis_client
        app_instance.state.arxiv_gateway = arxiv_gateway
        app_instance.state.arxiv_client = arxiv_gateway.client
        logger.info("arxiv_gateway_started", endpoint=settings.arxiv_query_api_url)
        try:
            yield
        finally:
            await arxiv_gateway.aclose()
            await redis_client.aclose()
            await dispose_engine()
            logger.info("application_resources_closed")

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url="/redoc" if settings.app_env != "production" else None,
        lifespan=lifespan,
    )

    if settings_override is not None:
        app.dependency_overrides[get_settings] = lambda: settings_override

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.backend_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    register_exception_handlers(app)

    # Root health endpoints (/health, /health/ready) and /api/v1/* prefix
    app.include_router(health_router)
    app.include_router(api_v1_router, prefix="/api/v1")

    logger.info("fastapi_app_initialized", app_env=settings.app_env, version=settings.app_version)
    return app


app = create_app()
