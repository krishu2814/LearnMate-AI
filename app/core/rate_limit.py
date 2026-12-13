from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from app.core.config import settings
from app.core.exceptions import RateLimitException
from app.core.logging import logger
from app.db.redis import get_redis_client

# Atomic Lua script increments counter, sets TTL on initial hit, and returns {count, ttl}
_RATE_LIMIT_LUA = """
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("EXPIRE", KEYS[1], tonumber(ARGV[1]))
end
local ttl = redis.call("TTL", KEYS[1])
if ttl < 0 then
    redis.call("EXPIRE", KEYS[1], tonumber(ARGV[1]))
    ttl = tonumber(ARGV[1])
end
return {current, ttl}
"""


def extract_client_ip(request: Request) -> str:
    """Determine client IP address respecting X-Forwarded-For proxy headers."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        first_hop = forwarded_for.split(",")[0].strip()
        if first_hop:
            return first_hop
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _resolve_scope_limit(scope: str, explicit_limit: int | None) -> int:
    if explicit_limit is not None:
        return explicit_limit
    if scope == "auth":
        return settings.RATE_LIMIT_AUTH_PER_MINUTE
    if scope == "ai":
        return settings.RATE_LIMIT_AI_PER_MINUTE
    return settings.RATE_LIMIT_DEFAULT_PER_MINUTE


def rate_limit(
    scope: str = "default",
    max_requests: int | None = None,
    window_seconds: int = 60,
) -> Callable[[Request, Response], Awaitable[None]]:
    """
    Create a FastAPI dependency enforcing fixed-window Redis rate limits.
    Sets X-RateLimit-Limit, X-RateLimit-Remaining, and X-RateLimit-Reset headers.
    """

    async def _rate_limit_dependency(request: Request, response: Response) -> None:
        if not settings.RATE_LIMIT_ENABLED:
            return

        limit = _resolve_scope_limit(scope, max_requests)
        client_id = extract_client_ip(request)
        key = f"rl:{scope}:{client_id}"

        try:
            client = get_redis_client()
            result = await client.eval(_RATE_LIMIT_LUA, 1, key, window_seconds)  # type: ignore[misc]
            current_count = int(result[0])
            ttl_remaining = max(1, int(result[1]))
        except Exception as exc:  # noqa: BLE001
            # Fail-open if Redis is temporarily unavailable to keep core API responsive
            logger.warning("redis_rate_limit_failed", key=key, error=str(exc))
            return

        remaining = max(0, limit - current_count)
        rl_headers = {
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(ttl_remaining),
        }
        response.headers.update(rl_headers)
        request.state.rate_limit_headers = rl_headers

        if current_count > limit:
            logger.warning(
                "rate_limit_exceeded",
                scope=scope,
                client_ip=client_id,
                count=current_count,
                limit=limit,
            )
            raise RateLimitException(
                message=f"Rate limit exceeded for '{scope}'. Retry in {ttl_remaining}s.",
                retry_after=ttl_remaining,
            )

    return _rate_limit_dependency
