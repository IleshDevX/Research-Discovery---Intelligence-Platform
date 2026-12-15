"""Centralized application configuration with strict environment validation."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Research Discovery & Intelligence Platform"
    app_version: str = "0.1.0"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    database_url: str = Field(
        default="postgresql+asyncpg://arxiv_user:change_me_local_dev_only@localhost:5432/arxiv_research",
        min_length=10,
    )
    redis_url: str = Field(default="redis://localhost:6379/0", min_length=6)
    celery_broker_url: str = Field(default="redis://redis:6379/1", min_length=6)
    celery_result_backend: str = Field(default="redis://redis:6379/2", min_length=6)

    jwt_secret_key: SecretStr = Field(
        default=SecretStr("dev-only-insecure-secret-override-in-env"),
    )
    backend_cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    arxiv_user_agent: str = "ResearchDiscoveryPlatform/0.1 (mailto:admin@example.edu)"
    arxiv_query_api_url: str = "https://export.arxiv.org/api/query"
    arxiv_min_interval_seconds: float = Field(default=3.0, ge=3.0)
    arxiv_connect_timeout_seconds: float = Field(default=10.0, gt=0.5, le=30.0)
    arxiv_read_timeout_seconds: float = Field(default=30.0, gt=1.0, le=120.0)
    arxiv_max_response_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)
    arxiv_max_retries: int = Field(default=3, ge=0, le=5)
    arxiv_retry_base_delay_seconds: float = Field(default=2.0, gt=0.0, le=30.0)
    arxiv_cache_search_ttl_seconds: int = Field(default=1800, ge=1, le=86400)
    arxiv_cache_paper_ttl_seconds: int = Field(default=86400, ge=1, le=604800)
    arxiv_cache_stale_grace_seconds: int = Field(default=604800, ge=0, le=2592000)
    arxiv_max_queue_depth: int = Field(default=20, ge=1, le=500)
    arxiv_queue_wait_timeout_seconds: float = Field(default=30.0, gt=0.1, le=180.0)
    arxiv_circuit_failure_threshold: int = Field(default=5, ge=1, le=50)
    arxiv_circuit_recovery_seconds: float = Field(default=60.0, gt=0.1, le=600.0)
    arxiv_user_rate_limit_requests: int = Field(default=30, ge=1, le=1000)
    arxiv_user_rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    readiness_check_timeout_seconds: float = Field(default=1.5, gt=0.1, le=10.0)

    ai_enabled: bool = False
    llm_provider: str = ""
    llm_api_key: SecretStr | None = None

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith(("postgresql+asyncpg://", "postgresql://")):
            raise ValueError("DATABASE_URL must use a postgresql scheme.")
        return value

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, value: str) -> str:
        if not value.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL must use redis:// or rediss:// scheme.")
        return value


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
