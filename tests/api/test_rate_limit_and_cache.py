import uuid

import pytest
from httpx import AsyncClient

from app.core.cache import cache_delete, cache_delete_pattern, cache_get_json, cache_set_json
from app.core.config import settings
from app.db.redis import get_redis_client


@pytest.mark.asyncio
async def test_health_ready_connects_mysql_and_redis(client: AsyncClient):
    resp = await client.get("/health/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"] == "connected"
    assert body["checks"]["redis"] == "connected"


@pytest.mark.asyncio
async def test_redis_cache_helpers_roundtrip():
    prefix = f"test:cache:{uuid.uuid4().hex[:8]}"
    k1 = f"{prefix}:item1"
    k2 = f"{prefix}:item2"

    payload = {"title": "Asyncio Deep Dive", "xp": 150}
    await cache_set_json(k1, payload, ttl_seconds=30)
    await cache_set_json(k2, {"title": "Item 2"}, ttl_seconds=30)

    loaded = await cache_get_json(k1)
    assert loaded == payload

    await cache_delete(k1)
    assert await cache_get_json(k1) is None

    deleted_count = await cache_delete_pattern(f"{prefix}:*")
    assert deleted_count >= 1
    assert await cache_get_json(k2) is None


@pytest.mark.asyncio
async def test_courses_and_leaderboard_caching_and_invalidation(client: AsyncClient):
    # Ensure courses cache populates
    await cache_delete_pattern("cache:courses:*")
    resp1 = await client.get("/api/v1/courses")
    assert resp1.status_code == 200
    courses = resp1.json()
    assert len(courses) >= 1

    cached_courses = await cache_get_json("cache:courses:all:all")
    assert cached_courses is not None
    assert len(cached_courses) == len(courses)

    course_id = courses[0]["id"]
    await cache_delete(f"cache:course:{course_id}")
    detail_resp = await client.get(f"/api/v1/courses/{course_id}")
    assert detail_resp.status_code == 200
    assert await cache_get_json(f"cache:course:{course_id}") is not None

    # Register user, inspect leaderboard cache, earn XP, and verify cache invalidation
    email = f"cache_gamer_{uuid.uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Cache Gamer",
            "skill_level": "beginner",
            "daily_study_minutes": 30,
        },
    )
    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "Password123!"},
        )
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    lb_resp = await client.get("/api/v1/gamification/leaderboard?limit=10", headers=headers)
    assert lb_resp.status_code == 200
    assert await cache_get_json("cache:leaderboard:top:10") is not None

    # Create a note (+10 XP) which calls GamificationService.award_xp -> invalidates leaderboard cache
    note_resp = await client.post(
        "/api/v1/notes",
        headers=headers,
        json={
            "title": "Cache Invalidation Check",
            "content": "Awards XP and clears leaderboard cache",
        },
    )
    assert note_resp.status_code == 201
    assert await cache_get_json("cache:leaderboard:top:10") is None


@pytest.mark.asyncio
async def test_auth_rate_limiting_enforces_429_and_headers(client: AsyncClient):
    fake_ip = f"203.0.113.{uuid.uuid4().int % 200 + 1}"
    redis_key = f"rl:auth:{fake_ip}"

    prev_enabled = settings.RATE_LIMIT_ENABLED
    prev_limit = settings.RATE_LIMIT_AUTH_PER_MINUTE
    settings.RATE_LIMIT_ENABLED = True
    settings.RATE_LIMIT_AUTH_PER_MINUTE = 3

    try:
        redis = get_redis_client()
        await redis.delete(redis_key)

        # First 3 requests allowed (fail auth with 401 due to bogus user, NOT 429)
        for i in range(3):
            resp = await client.post(
                "/api/v1/auth/login",
                headers={"X-Forwarded-For": fake_ip},
                json={"email": "nonexistent@example.com", "password": "WrongPassword1!"},
            )
            assert resp.status_code == 401
            assert resp.headers.get("X-RateLimit-Limit") == "3"
            assert resp.headers.get("X-RateLimit-Remaining") == str(2 - i)
            assert resp.headers.get("X-RateLimit-Reset") is not None

        # 4th request exceeds limit -> 429 with Retry-After header
        blocked = await client.post(
            "/api/v1/auth/login",
            headers={"X-Forwarded-For": fake_ip},
            json={"email": "nonexistent@example.com", "password": "WrongPassword1!"},
        )
        assert blocked.status_code == 429
        err_body = blocked.json()
        assert err_body["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert blocked.headers.get("Retry-After") is not None
    finally:
        settings.RATE_LIMIT_ENABLED = prev_enabled
        settings.RATE_LIMIT_AUTH_PER_MINUTE = prev_limit
        await get_redis_client().delete(redis_key)


@pytest.mark.asyncio
async def test_ai_route_rate_limiting_enforces_429(client: AsyncClient):
    email = f"rl_ai_{uuid.uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Rate Limited AI Learner",
            "skill_level": "intermediate",
            "daily_study_minutes": 45,
        },
    )
    token = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "Password123!"},
        )
    ).json()["access_token"]

    fake_ip = f"198.51.100.{uuid.uuid4().int % 200 + 1}"
    redis_key = f"rl:ai:{fake_ip}"

    prev_enabled = settings.RATE_LIMIT_ENABLED
    prev_limit = settings.RATE_LIMIT_AI_PER_MINUTE
    settings.RATE_LIMIT_ENABLED = True
    settings.RATE_LIMIT_AI_PER_MINUTE = 2

    try:
        await get_redis_client().delete(redis_key)

        headers = {"Authorization": f"Bearer {token}", "X-Forwarded-For": fake_ip}
        for _ in range(2):
            ok_resp = await client.post(
                "/api/v1/ai/tutor/chat",
                headers=headers,
                json={"message": "Explain asyncio event loops cleanly."},
            )
            assert ok_resp.status_code == 200
            assert ok_resp.headers.get("X-RateLimit-Limit") == "2"

        blocked = await client.post(
            "/api/v1/ai/tutor/chat",
            headers=headers,
            json={"message": "This request should trigger rate limit."},
        )
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    finally:
        settings.RATE_LIMIT_ENABLED = prev_enabled
        settings.RATE_LIMIT_AI_PER_MINUTE = prev_limit
        await get_redis_client().delete(redis_key)
