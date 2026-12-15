"""Integration tests for liveness and readiness health endpoints."""

from app.api.v1.endpoints import health as health_mod
from app.core.config import Settings
from app.main import create_app
from app.schemas.health import DependencyCheck
from httpx import ASGITransport, AsyncClient


async def test_health_liveness_returns_ok() -> None:
    app = create_app(Settings(app_env="test"))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for path in ("/health", "/api/v1/health"):
            resp = await client.get(path)
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"
            assert data["environment"] == "test"
            assert "version" in data


async def test_health_ready_returns_200_when_dependencies_up(monkeypatch) -> None:
    async def fake_pg_up(_settings: Settings) -> DependencyCheck:
        return DependencyCheck(status="up", latency_ms=1.2, detail="PostgreSQL reachable")

    async def fake_redis_up(_settings: Settings) -> DependencyCheck:
        return DependencyCheck(status="up", latency_ms=0.8, detail="Redis reachable")

    monkeypatch.setattr(health_mod, "probe_postgres", fake_pg_up)
    monkeypatch.setattr(health_mod, "probe_redis", fake_redis_up)

    app = create_app(Settings(app_env="test"))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health/ready")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ready"
        assert data["checks"]["postgres"]["status"] == "up"
        assert data["checks"]["redis"]["status"] == "up"


async def test_health_ready_returns_503_when_dependency_down(monkeypatch) -> None:
    async def fake_pg_down(_settings: Settings) -> DependencyCheck:
        return DependencyCheck(status="down", latency_ms=None, detail="PostgreSQL unavailable")

    async def fake_redis_up(_settings: Settings) -> DependencyCheck:
        return DependencyCheck(status="up", latency_ms=0.8, detail="Redis reachable")

    monkeypatch.setattr(health_mod, "probe_postgres", fake_pg_down)
    monkeypatch.setattr(health_mod, "probe_redis", fake_redis_up)

    app = create_app(Settings(app_env="test"))
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health/ready")
        assert resp.status_code == 503
        data = resp.json()
        assert data["status"] == "not_ready"
        assert data["checks"]["postgres"]["status"] == "down"
        assert data["checks"]["redis"]["status"] == "up"


async def test_real_probes_report_down_cleanly_on_closed_ports() -> None:
    settings = Settings(
        app_env="test",
        database_url="postgresql+asyncpg://user:pass@127.0.0.1:59991/none",
        redis_url="redis://127.0.0.1:59992/0",
        readiness_check_timeout_seconds=0.3,
    )
    pg_res = await health_mod.probe_postgres(settings)
    redis_res = await health_mod.probe_redis(settings)
    assert pg_res.status == "down"
    assert redis_res.status == "down"
