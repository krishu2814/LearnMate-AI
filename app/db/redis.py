import asyncio

import redis.asyncio as aioredis

from app.core.config import settings

# Track Redis pools per running event loop ID so async test suites creating fresh
# function-scoped event loops never collide with closed-loop connection pools.
_redis_pools: dict[int, aioredis.ConnectionPool] = {}


def get_redis_pool() -> aioredis.ConnectionPool:
    """Get or create a ConnectionPool bound to the current running event loop."""
    loop = asyncio.get_running_loop()
    loop_id = id(loop)
    pool = _redis_pools.get(loop_id)
    if pool is None:
        pool = aioredis.ConnectionPool.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            max_connections=20,
        )
        _redis_pools[loop_id] = pool
    return pool


def get_redis_client() -> aioredis.Redis:
    """Return an async Redis client backed by the active event loop's pool."""
    pool = get_redis_pool()
    return aioredis.Redis(connection_pool=pool)


async def check_redis_health() -> bool:
    """Send PING to Redis server to verify connectivity."""
    try:
        client = get_redis_client()
        pong = await client.ping()
        return pong is True or pong == "PONG"
    except Exception:  # noqa: BLE001
        return False


async def close_redis() -> None:
    """Gracefully close the Redis connection pool(s) during shutdown or test cleanup."""
    try:
        loop_id = id(asyncio.get_running_loop())
        pool = _redis_pools.pop(loop_id, None)
        if pool is not None:
            await pool.disconnect()
    except RuntimeError:
        # No active event loop; clear stale pool references
        _redis_pools.clear()
