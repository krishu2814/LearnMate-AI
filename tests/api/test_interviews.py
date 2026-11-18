import uuid

import pytest
from httpx import AsyncClient


def random_email() -> str:
    return f"candidate_{uuid.uuid4().hex[:8]}@example.com"


async def get_auth_headers(client: AsyncClient, email: str, password: str = "Password123!") -> dict:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Interview Candidate",
            "skill_level": "advanced",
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
async def test_start_interview_lifecycle(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    resp = await client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "target_role": "Lead Backend Engineer",
            "topic": "Python Asyncio & Distributed Locks",
            "difficulty": "advanced",
            "persona": "rigorous_faang",
            "total_questions": 2,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["target_role"] == "Lead Backend Engineer"
    assert data["topic"] == "Python Asyncio & Distributed Locks"
    assert data["difficulty"] == "advanced"
    assert data["persona"] == "rigorous_faang"
    assert data["status"] == "in_progress"
    assert data["total_questions"] == 2
    assert data["current_question_index"] == 0
    assert len(data["turns"]) == 1

    first_turn = data["turns"][0]
    assert first_turn["turn_index"] == 0
    assert first_turn["interviewer_question"] != ""
    assert first_turn["question_focus"] != ""
    assert first_turn["user_answer"] is None
    assert first_turn["score"] is None


@pytest.mark.asyncio
async def test_submit_answers_and_complete_interview(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    # 1. Start interview
    start_resp = await client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "target_role": "Distributed Systems Engineer",
            "topic": "Database Sharding & Replication",
            "difficulty": "intermediate",
            "persona": "pragmatic_startup",
            "total_questions": 2,
        },
    )
    assert start_resp.status_code == 201
    session_id = start_resp.json()["id"]

    # 2. Answer question 0
    turn0_resp = await client.post(
        f"/api/v1/interviews/{session_id}/turns/current/answer",
        headers=headers,
        json={
            "user_answer": (
                "We use consistent hashing to distribute keys across shards, "
                "with asynchronous read-replicas and distributed locks to prevent split-brain issues."
            ),
        },
    )
    assert turn0_resp.status_code == 200
    t0_data = turn0_resp.json()
    assert t0_data["status"] == "in_progress"
    assert t0_data["current_question_index"] == 1
    assert len(t0_data["turns"]) == 2

    # Check that turn 0 was evaluated
    turn0 = next(t for t in t0_data["turns"] if t["turn_index"] == 0)
    assert turn0["score"] is not None
    assert turn0["score"] >= 70.0
    assert turn0["feedback"] is not None
    assert len(turn0["key_points_covered"]) >= 1

    # Check that turn 1 question was generated
    turn1 = next(t for t in t0_data["turns"] if t["turn_index"] == 1)
    assert turn1["interviewer_question"] != ""
    assert turn1["user_answer"] is None

    # 3. Answer question 1 (final round)
    turn1_resp = await client.post(
        f"/api/v1/interviews/{session_id}/turns/current/answer",
        headers=headers,
        json={
            "user_answer": (
                "To handle failover gracefully, we employ consensus via Raft/Paxos "
                "and maintain an idempotent transactional outbox for event publishing."
            ),
        },
    )
    assert turn1_resp.status_code == 200
    completed_data = turn1_resp.json()
    assert completed_data["status"] == "completed"
    assert completed_data["overall_score"] is not None
    assert completed_data["overall_score"] >= 80.0
    assert completed_data["verdict"] in ["strong_hire", "hire", "lean_hire"]
    assert completed_data["summary_feedback"] is not None
    assert len(completed_data["strengths"]) >= 2
    assert completed_data["completed_at"] is not None

    # Verify gamification profile received XP (+25 base + performance XP)
    gamification_resp = await client.get("/api/v1/gamification/profile", headers=headers)
    assert gamification_resp.status_code == 200
    profile = gamification_resp.json()
    assert profile["total_xp"] >= 25


@pytest.mark.asyncio
async def test_get_interview_report(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    # Start and quickly answer a 1-question interview
    start_resp = await client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "target_role": "FastAPI Specialist",
            "topic": "Dependency Injection & Middleware",
            "difficulty": "intermediate",
            "persona": "encouraging",
            "total_questions": 1,
        },
    )
    session_id = start_resp.json()["id"]

    await client.post(
        f"/api/v1/interviews/{session_id}/turns/current/answer",
        headers=headers,
        json={
            "user_answer": "FastAPI uses Depends() to yield database sessions with clean context manager tear-down.",
        },
    )

    # Fetch report
    report_resp = await client.get(f"/api/v1/interviews/{session_id}/report", headers=headers)
    assert report_resp.status_code == 200
    report = report_resp.json()
    assert report["session_id"] == session_id
    assert report["status"] == "completed"
    assert report["overall_score"] is not None
    assert report["verdict"] is not None
    assert len(report["turns"]) == 1
    assert len(report["strengths"]) >= 1


@pytest.mark.asyncio
async def test_list_interviews_and_filters(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    # Create two interviews with different topics
    await client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "target_role": "Security Engineer",
            "topic": "OAuth2 and Cryptographic Hashing",
            "difficulty": "advanced",
            "persona": "rigorous_faang",
            "total_questions": 3,
        },
    )
    await client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "target_role": "Frontend Architect",
            "topic": "React Server Components",
            "difficulty": "beginner",
            "persona": "encouraging",
            "total_questions": 2,
        },
    )

    # List all
    all_resp = await client.get("/api/v1/interviews", headers=headers)
    assert all_resp.status_code == 200
    all_items = all_resp.json()
    assert len(all_items) >= 2

    # Filter by topic
    crypto_resp = await client.get("/api/v1/interviews?topic=OAuth2", headers=headers)
    assert crypto_resp.status_code == 200
    crypto_items = crypto_resp.json()
    assert len(crypto_items) == 1
    assert "OAuth2" in crypto_items[0]["topic"]


@pytest.mark.asyncio
async def test_abandon_interview(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    start_resp = await client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "target_role": "DevOps Engineer",
            "topic": "Kubernetes Ingress & TLS Termination",
            "difficulty": "intermediate",
            "persona": "academic_viva",
            "total_questions": 3,
        },
    )
    session_id = start_resp.json()["id"]

    # Abandon session
    abandon_resp = await client.post(f"/api/v1/interviews/{session_id}/abandon", headers=headers)
    assert abandon_resp.status_code == 200
    assert abandon_resp.json()["status"] == "abandoned"

    # Subsequent answers must be rejected
    fail_answer = await client.post(
        f"/api/v1/interviews/{session_id}/turns/current/answer",
        headers=headers,
        json={"user_answer": "Should fail on abandoned session"},
    )
    assert fail_answer.status_code == 400


@pytest.mark.asyncio
async def test_interview_row_level_isolation(client: AsyncClient):
    user_a_headers = await get_auth_headers(client, random_email())
    user_b_headers = await get_auth_headers(client, random_email())

    # User A creates interview
    resp = await client.post(
        "/api/v1/interviews",
        headers=user_a_headers,
        json={
            "target_role": "Private Role",
            "topic": "Proprietary Architecture",
            "difficulty": "advanced",
            "persona": "rigorous_faang",
            "total_questions": 2,
        },
    )
    session_id = resp.json()["id"]

    # User B cannot access User A's session
    b_get = await client.get(f"/api/v1/interviews/{session_id}", headers=user_b_headers)
    assert b_get.status_code == 404

    # User B cannot submit answers to User A's session
    b_answer = await client.post(
        f"/api/v1/interviews/{session_id}/turns/current/answer",
        headers=user_b_headers,
        json={"user_answer": "Malicious intrusion attempt"},
    )
    assert b_answer.status_code == 404

    # User B cannot abandon User A's session
    b_abandon = await client.post(
        f"/api/v1/interviews/{session_id}/abandon", headers=user_b_headers
    )
    assert b_abandon.status_code == 404


@pytest.mark.asyncio
async def test_unauthenticated_requests_rejected(client: AsyncClient):
    resp = await client.get("/api/v1/interviews")
    assert resp.status_code == 401

    post_resp = await client.post(
        "/api/v1/interviews", json={"target_role": "Engineer", "topic": "Python"}
    )
    assert post_resp.status_code == 401
