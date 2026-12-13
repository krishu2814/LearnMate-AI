import json
from typing import Any

from app.core.config import settings
from app.core.logging import logger
from app.db.redis import get_redis_client


async def cache_get_json(key: str) -> Any | None:
    """Retrieve and deserialize a JSON payload from Redis cache, failing open on errors."""
    if not settings.CACHE_ENABLED:
        return None
    try:
        client = get_redis_client()
        raw = await client.get(key)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception as exc:  # noqa: BLE001
        logger.warning("redis_cache_get_failed", key=key, error=str(exc))
        return None


async def cache_set_json(
    key: str,
    value: Any,
    ttl_seconds: int | None = None,
) -> None:
    """Serialize value as JSON and store it in Redis with TTL, failing open on errors."""
    if not settings.CACHE_ENABLED:
        return
    ttl = ttl_seconds if ttl_seconds is not None else settings.CACHE_TTL_SECONDS
    try:
        client = get_redis_client()
        serialized = json.dumps(value, default=str)
        await client.set(key, serialized, ex=ttl)
    except Exception as exc:  # noqa: BLE001
        logger.warning("redis_cache_set_failed", key=key, error=str(exc))


async def cache_delete(key: str) -> None:
    """Remove a specific key from Redis cache."""
    if not settings.CACHE_ENABLED:
        return
    try:
        client = get_redis_client()
        await client.delete(key)
    except Exception as exc:  # noqa: BLE001
        logger.warning("redis_cache_delete_failed", key=key, error=str(exc))


async def cache_delete_pattern(pattern: str) -> int:
    """Scan and delete all keys matching a glob pattern (e.g. 'cache:leaderboard:*')."""
    if not settings.CACHE_ENABLED:
        return 0
    deleted = 0
    try:
        client = get_redis_client()
        cursor = 0
        while True:
            cursor, keys = await client.scan(cursor=cursor, match=pattern, count=100)
            if keys:
                deleted += int(await client.delete(*keys))
            if cursor == 0:
                break
    except Exception as exc:  # noqa: BLE001
        logger.warning("redis_cache_invalidate_failed", pattern=pattern, error=str(exc))
    return deleted

