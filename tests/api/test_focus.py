import uuid

import pytest
from httpx import AsyncClient


def random_email() -> str:
    return f"focus_learner_{uuid.uuid4().hex[:8]}@example.com"


async def get_auth_headers(client: AsyncClient, email: str, password: str = "Password123!") -> dict:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Focus Achiever",
            "skill_level": "intermediate",
            "daily_study_minutes": 60,
        },
    )
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_start_focus_session_lifecycle(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    # 1. Start Pomodoro session
    resp = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={
            "title": "Deep Focus: SQLAlchemy 2.0 Async",
            "topic": "Databases & ORM",
            "session_type": "pomodoro",
            "target_duration_minutes": 25,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Deep Focus: SQLAlchemy 2.0 Async"
    assert data["topic"] == "Databases & ORM"
    assert data["session_type"] == "pomodoro"
    assert data["status"] == "active"
    assert data["target_duration_minutes"] == 25
    assert data["distraction_count"] == 0
    session_id = data["id"]

    # 2. Verify active session endpoint
    active_resp = await client.get("/api/v1/focus/sessions/active", headers=headers)
    assert active_resp.status_code == 200
    active_data = active_resp.json()
    assert active_data is not None
    assert active_data["id"] == session_id

    # 3. Starting another session while one is active must fail with 400
    dup_resp = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={
            "title": "Concurrent Session Attempt",
            "topic": "Python",
            "session_type": "quick_sprint",
            "target_duration_minutes": 15,
        },
    )
    assert dup_resp.status_code == 400


@pytest.mark.asyncio
async def test_pause_and_resume_focus_session(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    start_resp = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={
            "title": "Sprint: Redis PubSub",
            "topic": "Caching",
            "session_type": "quick_sprint",
            "target_duration_minutes": 15,
        },
    )
    session_id = start_resp.json()["id"]

    # Pause
    pause_resp = await client.post(f"/api/v1/focus/sessions/{session_id}/pause", headers=headers)
    assert pause_resp.status_code == 200
    paused_data = pause_resp.json()
    assert paused_data["status"] == "paused"
    assert paused_data["paused_at"] is not None

    # Cannot pause already paused session
    dup_pause = await client.post(f"/api/v1/focus/sessions/{session_id}/pause", headers=headers)
    assert dup_pause.status_code == 400

    # Resume
    resume_resp = await client.post(f"/api/v1/focus/sessions/{session_id}/resume", headers=headers)
    assert resume_resp.status_code == 200
    resumed_data = resume_resp.json()
    assert resumed_data["status"] == "active"
    assert resumed_data["resumed_at"] is not None


@pytest.mark.asyncio
async def test_log_distractions(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    start_resp = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={
            "title": "Deep Work: Event Loop",
            "topic": "Concurrency",
            "session_type": "deep_work",
            "target_duration_minutes": 50,
        },
    )
    session_id = start_resp.json()["id"]

    # Log distraction 1
    d1_resp = await client.post(
        f"/api/v1/focus/sessions/{session_id}/distractions",
        headers=headers,
        json={"description": "Doorbell delivery"},
    )
    assert d1_resp.status_code == 201
    assert d1_resp.json()["description"] == "Doorbell delivery"

    # Log distraction 2
    d2_resp = await client.post(
        f"/api/v1/focus/sessions/{session_id}/distractions",
        headers=headers,
        json={"description": "Email ping"},
    )
    assert d2_resp.status_code == 201

    # Fetch session and verify count + log list
    get_resp = await client.get(f"/api/v1/focus/sessions/{session_id}", headers=headers)
    assert get_resp.status_code == 200
    session_data = get_resp.json()
    assert session_data["distraction_count"] == 2
    assert len(session_data["distractions"]) == 2


@pytest.mark.asyncio
async def test_complete_focus_session_and_gamification(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    start_resp = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={
            "title": "Deep Work: Pytest Fixtures",
            "topic": "Testing",
            "session_type": "pomodoro",
            "target_duration_minutes": 25,
        },
    )
    session_id = start_resp.json()["id"]

    # Complete session
    complete_resp = await client.post(
        f"/api/v1/focus/sessions/{session_id}/complete",
        headers=headers,
        json={
            "actual_duration_minutes": 25,
            "focus_rating": 5,
            "user_notes": "Implemented autouse transactional database rollbacks cleanly.",
        },
    )
    assert complete_resp.status_code == 200
    data = complete_resp.json()
    assert data["status"] == "completed"
    assert data["actual_duration_minutes"] == 25
    assert data["focus_rating"] == 5
    assert data["completed_at"] is not None
    assert data["ai_accomplishments_summary"] is not None
    assert (
        "Testing" in data["ai_accomplishments_summary"]
        or "transactional" in data["ai_accomplishments_summary"]
    )
    assert data["ai_efficiency_score"] is not None
    assert data["ai_cognitive_load"] in ["Low", "Moderate", "High", "Very High"]
    assert data["ai_retention_advice"] is not None

    # Gamification XP check: 15 base + (5 * 3) = 30 XP
    gamification_resp = await client.get("/api/v1/gamification/profile", headers=headers)
    assert gamification_resp.status_code == 200
    profile = gamification_resp.json()
    assert profile["total_xp"] >= 30

    # Active session should now be None
    active_resp = await client.get("/api/v1/focus/sessions/active", headers=headers)
    assert active_resp.status_code == 200
    assert active_resp.json() is None


@pytest.mark.asyncio
async def test_abandon_focus_session(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    start_resp = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={
            "title": "Interrupted Study",
            "topic": "System Design",
            "session_type": "pomodoro",
            "target_duration_minutes": 25,
        },
    )
    session_id = start_resp.json()["id"]

    abandon_resp = await client.post(
        f"/api/v1/focus/sessions/{session_id}/abandon", headers=headers
    )
    assert abandon_resp.status_code == 200
    assert abandon_resp.json()["status"] == "abandoned"

    # Cannot log distraction on abandoned session
    fail_d = await client.post(
        f"/api/v1/focus/sessions/{session_id}/distractions",
        headers=headers,
        json={"description": "Late log"},
    )
    assert fail_d.status_code == 400


@pytest.mark.asyncio
async def test_focus_analytics(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    # Complete a session
    s1 = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={
            "title": "Analytics Test 1",
            "topic": "Algorithms",
            "session_type": "pomodoro",
            "target_duration_minutes": 25,
        },
    )
    s1_id = s1.json()["id"]
    await client.post(
        f"/api/v1/focus/sessions/{s1_id}/complete",
        headers=headers,
        json={
            "actual_duration_minutes": 25,
            "focus_rating": 4,
            "user_notes": "Binary search trees",
        },
    )

    # Get analytics
    analytics_resp = await client.get("/api/v1/focus/analytics", headers=headers)
    assert analytics_resp.status_code == 200
    analytics = analytics_resp.json()
    assert analytics["total_focus_minutes"] >= 25
    assert analytics["total_sessions_completed"] >= 1
    assert analytics["pomodoro_count"] >= 1
    assert analytics["average_focus_rating"] >= 4.0


@pytest.mark.asyncio
async def test_focus_row_level_isolation(client: AsyncClient):
    user_a = await get_auth_headers(client, random_email())
    user_b = await get_auth_headers(client, random_email())

    # User A starts session
    resp = await client.post(
        "/api/v1/focus/sessions",
        headers=user_a,
        json={
            "title": "User A Private Study",
            "topic": "Private Topic",
            "session_type": "pomodoro",
            "target_duration_minutes": 25,
        },
    )
    session_id = resp.json()["id"]

    # User B cannot access or modify User A's session
    assert (
        await client.get(f"/api/v1/focus/sessions/{session_id}", headers=user_b)
    ).status_code == 404
    assert (
        await client.post(f"/api/v1/focus/sessions/{session_id}/pause", headers=user_b)
    ).status_code == 404
    assert (
        await client.post(f"/api/v1/focus/sessions/{session_id}/abandon", headers=user_b)
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/focus/sessions/{session_id}/distractions",
            headers=user_b,
            json={"description": "Intrusion"},
        )
    ).status_code == 404


@pytest.mark.asyncio
async def test_focus_nonexistent_references_return_404(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())
    fake_id = str(uuid.uuid4())

    bad_lesson = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={"title": "Invalid Lesson", "topic": "Testing", "lesson_id": fake_id},
    )
    assert bad_lesson.status_code == 404

    bad_course = await client.post(
        "/api/v1/focus/sessions",
        headers=headers,
        json={"title": "Invalid Course", "topic": "Testing", "course_id": fake_id},
    )
    assert bad_course.status_code == 404


@pytest.mark.asyncio
async def test_unauthenticated_focus_rejected(client: AsyncClient):
    resp = await client.get("/api/v1/focus/sessions/active")
    assert resp.status_code == 401

    post_resp = await client.post("/api/v1/focus/sessions", json={"title": "Test", "topic": "Test"})
    assert post_resp.status_code == 401
