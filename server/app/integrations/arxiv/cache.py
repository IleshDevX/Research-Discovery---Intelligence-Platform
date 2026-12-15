"""Redis response cache with deterministic query keys and stale-cache fallback."""

import hashlib
import json
import time
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.logging import get_logger
from app.integrations.arxiv.schemas import ArxivParsedFeedDTO, ArxivQueryParams

logger = get_logger(__name__)

CacheKind = Literal["search", "paper"]
FreshnessState = Literal["fresh", "stale"]


class CachedFeedEnvelope(BaseModel):
    """Serialized cache record storing fresh and stale expiration timestamps."""

    cache_key: str
    kind: CacheKind
    cached_at_epoch: float
    fresh_until_epoch: float
    stale_until_epoch: float
    feed: ArxivParsedFeedDTO


def normalize_query_for_cache(
    params: ArxivQueryParams,
    *,
    service: str = "query_api",
) -> dict[str, object]:
    """Produce canonical representation of query params for deterministic key hashing."""
    normalized_search = (
        " ".join(params.search_query.split()) if params.search_query is not None else None
    )
    normalized_ids = (
        sorted(set(params.id_list))
        if params.id_list and params.search_query is None
        else params.id_list
    )
    return {
        "service": service,
        "search_query": normalized_search,
        "id_list": normalized_ids,
        "start": params.start,
        "max_results": params.max_results,
        "sort_by": params.sort_by,
        "sort_order": params.sort_order,
    }


def build_cache_key(
    params: ArxivQueryParams,
    *,
    service: str = "query_api",
) -> tuple[str, CacheKind]:
    """Generate deterministic SHA-256 Redis cache key and infer TTL kind."""
    kind: CacheKind = "paper" if (params.search_query is None and params.id_list) else "search"
    canonical = normalize_query_for_cache(params, service=service)
    serialized = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    return f"arxiv:cache:{kind}:{digest}", kind


class ArxivRedisCache:
    """Async Redis cache supporting configurable fresh TTLs and stale-while-outage fallback."""

    def __init__(
        self,
        redis_client: Redis,
        *,
        search_ttl_seconds: int = 1800,
        paper_ttl_seconds: int = 86400,
        stale_grace_seconds: int = 604800,
    ) -> None:
        self._redis = redis_client
        self._search_ttl = search_ttl_seconds
        self._paper_ttl = paper_ttl_seconds
        self._stale_grace = stale_grace_seconds

    def ttl_for_kind(self, kind: CacheKind) -> int:
        """Return configured fresh TTL in seconds for search vs. paper metadata."""
        return self._paper_ttl if kind == "paper" else self._search_ttl

    async def get_entry(self, cache_key: str) -> tuple[CachedFeedEnvelope, FreshnessState] | None:
        """Fetch cached entry and classify freshness as 'fresh' or 'stale'."""
        try:
            raw = await self._redis.get(cache_key)
        except RedisError as exc:
            logger.warning("arxiv_cache_read_failed", cache_key=cache_key, error=type(exc).__name__)
            return None

        if raw is None:
            return None

        try:
            envelope = CachedFeedEnvelope.model_validate_json(raw)
        except Exception as exc:
            logger.warning("arxiv_cache_corrupt", cache_key=cache_key, error=type(exc).__name__)
            return None

        now = time.time()
        if now <= envelope.fresh_until_epoch:
            return envelope, "fresh"
        if now <= envelope.stale_until_epoch:
            return envelope, "stale"
        return None

    async def set_entry(
        self,
        cache_key: str,
        kind: CacheKind,
        feed: ArxivParsedFeedDTO,
    ) -> CachedFeedEnvelope | None:
        """Store parsed feed with fresh TTL + stale fallback retention window."""
        now = time.time()
        fresh_ttl = self.ttl_for_kind(kind)
        total_ttl = max(1, fresh_ttl + self._stale_grace)
        envelope = CachedFeedEnvelope(
            cache_key=cache_key,
            kind=kind,
            cached_at_epoch=now,
            fresh_until_epoch=now + fresh_ttl,
            stale_until_epoch=now + total_ttl,
            feed=feed,
        )
        try:
            await self._redis.set(cache_key, envelope.model_dump_json(), ex=total_ttl)
            return envelope
        except RedisError as exc:
            logger.warning(
                "arxiv_cache_write_failed", cache_key=cache_key, error=type(exc).__name__
            )
            return None

    @staticmethod
    def cached_at_datetime(envelope: CachedFeedEnvelope) -> datetime:
        """Convert stored epoch timestamp to UTC datetime."""
        return datetime.fromtimestamp(envelope.cached_at_epoch, tz=UTC)
