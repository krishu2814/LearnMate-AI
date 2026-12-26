import json
import uuid

import pytest
from httpx import AsyncClient

from app.core.ai_telemetry import clear_semantic_cache


def random_email() -> str:
    return f"stream_{uuid.uuid4().hex[:8]}@example.com"


async def get_auth_headers(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Telemetry Tester",
            "skill_level": "intermediate",
            "daily_study_minutes": 60,
        },
    )
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_tutor_sse_stream_semantic_cache_and_telemetry(client: AsyncClient):
    await clear_semantic_cache()
    headers = await get_auth_headers(client, random_email())
    unique_topic = f"asyncio gather backpressure {uuid.uuid4().hex[:6]}"

    # First call: stream over SSE (expected cache miss)
    resp1 = await client.post(
        "/api/v1/ai/tutor/chat/stream",
        headers=headers,
        json={"message": f"Explain {unique_topic}", "history": []},
    )
    assert resp1.status_code == 200
    assert "text/event-stream" in resp1.headers["content-type"]
    body1 = resp1.text
    assert "event: meta" in body1
    assert "event: delta" in body1
    assert "event: done" in body1

    done_line_1 = [line for line in body1.splitlines() if line.startswith("data: ")][-1]
    done_1 = json.loads(done_line_1.removeprefix("data: "))
    assert done_1["cache_hit"] is False
    assert done_1["ttft_ms"] >= 0.0

    # Paraphrased follow-up: should hit semantic cache
    resp2 = await client.post(
        "/api/v1/ai/tutor/chat/stream",
        headers=headers,
        json={"message": f"How does {unique_topic} work?", "history": []},
    )
    assert resp2.status_code == 200
    done_line_2 = [line for line in resp2.text.splitlines() if line.startswith("data: ")][-1]
    done_2 = json.loads(done_line_2.removeprefix("data: "))
    assert done_2["cache_hit"] is True
    assert done_2["estimated_cost_usd"] == 0.0

    # Verify AI telemetry endpoint reflects recorded metrics
    tel = await client.get("/api/v1/ai/telemetry", headers=headers)
    assert tel.status_code == 200
    metrics = tel.json()
    assert metrics["total_requests"] >= 2
    assert metrics["cache_hits"] >= 1
    assert metrics["cache_hit_rate_pct"] > 0
    assert len(metrics["recent_events"]) >= 2
