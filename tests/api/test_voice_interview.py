import asyncio
import uuid

import pytest
from httpx import AsyncClient
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app
from app.services.voice_interview_service import VoiceSessionCoordinator


def random_email() -> str:
    return f"voice_{uuid.uuid4().hex[:8]}@example.com"


async def get_auth_headers(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Voice Tester",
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
async def test_voice_webrtc_token_and_metrics_endpoints(client: AsyncClient):
    headers_a = await get_auth_headers(client, random_email())
    headers_b = await get_auth_headers(client, random_email())

    iv_resp = await client.post(
        "/api/v1/interviews",
        headers=headers_a,
        json={
            "target_role": "AI Engineer",
            "topic": "WebRTC Streaming & Latency",
            "difficulty": "intermediate",
            "persona": "pragmatic_startup",
            "total_questions": 2,
        },
    )
    assert iv_resp.status_code == 201
    interview_id = iv_resp.json()["id"]

    tok_resp = await client.post(
        f"/api/v1/interviews/{interview_id}/voice/webrtc-token",
        headers=headers_a,
    )
    assert tok_resp.status_code == 200
    tok = tok_resp.json()
    assert tok["session_id"] == interview_id
    assert tok["mode"] in {"gemini_live_webrtc", "websocket_duplex"}
    assert tok["ws_path"].endswith(f"/interviews/{interview_id}/voice/stream")

    # Other user isolated with 404
    other_resp = await client.post(
        f"/api/v1/interviews/{interview_id}/voice/webrtc-token",
        headers=headers_b,
    )
    assert other_resp.status_code == 404

    metrics_resp = await client.get(
        f"/api/v1/interviews/{interview_id}/voice/metrics",
        headers=headers_a,
    )
    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()
    assert metrics["total_turns"] == 0
    assert metrics["barge_in_count"] == 0


@pytest.mark.asyncio
async def test_voice_coordinator_streaming_and_barge_in_cancellation():
    events: list[dict[str, object]] = []
    session_id = f"unit-voice-{uuid.uuid4().hex[:8]}"

    async def capture(ev: dict[str, object]) -> None:
        events.append(ev)

    coord = VoiceSessionCoordinator(session_id=session_id, user_id="user-1", emit=capture)
    await coord.initialize()
    assert events[0]["type"] == "session.ready"

    # Turn 1 completes and records per-hop latency
    await coord.handle_event(
        {
            "type": "transcript.final",
            "text": "We decouple STT, LLM streaming, and chunked TTS over WebRTC.",
            "vad_eot_ms": 32.0,
            "stt_final_ms": 95.0,
        }
    )
    for _ in range(40):
        if any(e.get("type") == "turn.completed" for e in events):
            break
        await asyncio.sleep(0.02)

    completed = [e for e in events if e.get("type") == "turn.completed"]
    assert len(completed) == 1
    latency = completed[0]["latency"]
    assert isinstance(latency, dict)
    assert latency["mouth_to_ear_ms"] > 0

    # Start Turn 2 and immediately send barge_in mid-stream
    await coord.handle_event(
        {
            "type": "transcript.final",
            "text": "Backpressure prevents queue overflow.",
            "vad_eot_ms": 30.0,
            "stt_final_ms": 90.0,
        }
    )
    await asyncio.sleep(0.01)
    await coord.handle_event({"type": "barge_in", "reason": "candidate_interrupted"})

    interrupted = [e for e in events if e.get("type") == "output.interrupted"]
    assert len(interrupted) == 1
    assert interrupted[0]["barge_in_count"] == 1
    assert coord.state.value == "user_speaking"
    # Completed Turn 1 must keep interrupted_by_barge_in=False while Turn 2 is flagged
    assert len(coord._turns) == 2
    assert coord._turns[0].interrupted_by_barge_in is False
    assert coord._turns[1].interrupted_by_barge_in is True

    # Non-numeric client latency hints must fall back without crashing
    await coord.handle_event(
        {
            "type": "transcript.final",
            "text": "Fallback check",
            "vad_eot_ms": "not-a-number",
            "stt_final_ms": "bad",
        }
    )
    await asyncio.sleep(0.05)
    await coord.close()


def test_voice_websocket_rejects_missing_token():
    with TestClient(app) as sync_client:
        with pytest.raises(WebSocketDisconnect):
            with sync_client.websocket_connect("/api/v1/interviews/missing-id/voice/stream"):
                pass
