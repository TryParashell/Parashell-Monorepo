import hashlib
import os
import time

from fastapi import HTTPException
from upstash_ratelimit import Ratelimit, SlidingWindow
from upstash_redis import Redis


class UserRateLimiter:
    def __init__(self, service: str, max_requests: int, window_seconds: int) -> None:
        self._ratelimit = Ratelimit(
            redis=Redis.from_env(),
            limiter=SlidingWindow(max_requests=max_requests, window=window_seconds),
            prefix=f"parashell:{service}:ratelimit",
        )

    def check(self, workos_user_id: str) -> None:
        identifier = hashlib.sha256(workos_user_id.encode("utf-8")).hexdigest()
        result = self._ratelimit.limit(identifier)
        if result.allowed:
            return
        raise HTTPException(
            status_code=429,
            detail="rate limit exceeded",
            headers={
                "Retry-After": str(max(1, int(result.reset - time.time()))),
                "X-RateLimit-Limit": str(result.limit),
                "X-RateLimit-Remaining": str(result.remaining),
                "X-RateLimit-Reset": str(int(result.reset)),
            },
        )


def build_rate_limiter(
    service: str, max_requests: int, window_seconds: int
) -> UserRateLimiter | None:
    if not os.environ.get("UPSTASH_REDIS_REST_URL"):
        return None
    return UserRateLimiter(service, max_requests, window_seconds)
