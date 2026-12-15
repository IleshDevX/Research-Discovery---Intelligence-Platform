"""Application-level Redis sliding-window rate limiter per user/actor."""

import time
import uuid

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.integrations.arxiv.exceptions import (
    ArxivClientRateLimitedError,
    ArxivCoordinatorUnavailableError,
)


class UserRateLimiter:
    """Sliding-window per-user/IP rate limiter protecting backend & upstream quotas."""

    def __init__(
        self,
        redis_client: Redis,
        *,
        max_requests: int = 30,
        window_seconds: int = 60,
    ) -> None:
        self._redis = redis_client
        self._max_requests = max_requests
        self._window_seconds = window_seconds

    async def check_and_consume(self, actor_id: str) -> int:
        """Record a request for actor_id; return remaining quota or raise 429."""
        key = f"arxiv:ratelimit:actor:{actor_id}"
        now_ms = int(time.time() * 1000)
        window_start_ms = now_ms - (self._window_seconds * 1000)
        member = f"{now_ms}:{uuid.uuid4().hex[:8]}"

        try:
            pipe = self._redis.pipeline()
            pipe.zremrangebyscore(key, 0, window_start_ms)
            pipe.zcard(key)
            results = await pipe.execute()
            current_count = int(results[1])

            if current_count >= self._max_requests:
                raise ArxivClientRateLimitedError(retry_after_seconds=self._window_seconds)

            pipe2 = self._redis.pipeline()
            pipe2.zadd(key, {member: now_ms})
            pipe2.expire(key, self._window_seconds + 5)
            await pipe2.execute()
            return max(0, self._max_requests - (current_count + 1))
        except ArxivClientRateLimitedError:
            raise
        except RedisError as exc:
            raise ArxivCoordinatorUnavailableError(type(exc).__name__) from exc
