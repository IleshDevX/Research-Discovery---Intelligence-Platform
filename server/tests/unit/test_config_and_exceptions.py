"""Unit tests for configuration validation, security headers, and exception envelope."""

import pytest
from app.core.config import Settings
from app.core.exceptions import AppError
from app.main import create_app
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError


def test_settings_rejects_arxiv_interval_below_three_seconds() -> None:
    with pytest.raises(ValidationError):
        Settings(arxiv_min_interval_seconds=2.5)


def test_settings_rejects_invalid_database_scheme() -> None:
    with pytest.raises(ValidationError):
        Settings(database_url="mysql://user:pass@localhost:3306/db")


def test_settings_rejects_invalid_redis_scheme() -> None:
    with pytest.raises(ValidationError):
        Settings(redis_url="http://localhost:6379/0")


def test_settings_defaults_llm_disabled_and_masks_secrets() -> None:
    settings = Settings()
    assert settings.ai_enabled is False
    assert settings.arxiv_min_interval_seconds >= 3.0
    assert "dev-only-insecure-secret" not in str(settings.jwt_secret_key)


async def test_global_exception_handler_and_security_headers() -> None:
    app = create_app(Settings(app_env="test"))
    test_router = APIRouter()

    @test_router.get("/boom-app")
    async def boom_app() -> None:
        raise AppError(code="TEST_DOMAIN_ERR", message="Domain failure", status_code=409)

    @test_router.get("/boom-unhandled")
    async def boom_unhandled() -> None:
        raise RuntimeError("sensitive internal trace")

    app.include_router(test_router)

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res1 = await client.get("/boom-app", headers={"X-Request-ID": "req_custom_123"})
        assert res1.status_code == 409
        assert res1.headers["X-Request-ID"] == "req_custom_123"
        assert res1.headers["X-Content-Type-Options"] == "nosniff"
        assert res1.headers["X-Frame-Options"] == "DENY"
        body1 = res1.json()
        assert body1["error"]["code"] == "TEST_DOMAIN_ERR"
        assert body1["error"]["request_id"] == "req_custom_123"

        res2 = await client.get("/boom-unhandled")
        assert res2.status_code == 500
        body2 = res2.json()
        assert body2["error"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "sensitive internal trace" not in res2.text
