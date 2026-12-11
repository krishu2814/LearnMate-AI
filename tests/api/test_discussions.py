import uuid

import pytest
from httpx import AsyncClient


def random_email() -> str:
    return f"forum_user_{uuid.uuid4().hex[:8]}@example.com"


async def get_auth_headers(
    client: AsyncClient, email: str, full_name: str = "Forum Learner"
) -> dict:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": full_name,
            "skill_level": "intermediate",
            "daily_study_minutes": 45,
        },
    )
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_create_thread_with_ai_first_responder(client: AsyncClient):
    headers = await get_auth_headers(client, random_email(), full_name="Alice Asker")

    resp = await client.post(
        "/api/v1/discussions/threads",
        headers=headers,
        json={
            "title": "Why does SQLAlchemy throw MissingGreenlet after commit?",
            "body": "After awaiting db.commit(), accessing updated_at raises MissingGreenlet.",
            "topic": "SQLAlchemy",
            "tags": ["sqlalchemy", "async", "FastAPI"],
            "request_ai_first_responder": True,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Why does SQLAlchemy throw MissingGreenlet after commit?"
    assert data["status"] == "open"
    assert data["tags"] == ["sqlalchemy", "async", "fastapi"]
    assert data["reply_count"] == 1
    assert len(data["replies"]) == 1

    ai_reply = data["replies"][0]
    assert ai_reply["is_ai_generated"] is True
    assert ai_reply["author_name"] == "LearnMate AI TA"
    assert ai_reply["user_id"] is None
    assert "SQLAlchemy" in ai_reply["body"]

    # Author received +10 XP
    profile = (await client.get("/api/v1/gamification/profile", headers=headers)).json()
    assert profile["total_xp"] >= 10


@pytest.mark.asyncio
async def test_peer_reply_accept_and_xp_reward(client: AsyncClient):
    author_headers = await get_auth_headers(client, random_email(), full_name="Thread Owner")
    helper_headers = await get_auth_headers(client, random_email(), full_name="Bob Helper")

    # Author creates thread without AI first responder
    create_resp = await client.post(
        "/api/v1/discussions/threads",
        headers=author_headers,
        json={
            "title": "Best connection pool size for async MySQL?",
            "body": "How should pool_size and max_overflow be configured in production?",
            "topic": "Databases",
            "tags": ["mysql", "pooling"],
            "request_ai_first_responder": False,
        },
    )
    assert create_resp.status_code == 201
    thread_id = create_resp.json()["id"]
    assert create_resp.json()["reply_count"] == 0

    # Peer posts answer (+15 XP)
    reply_resp = await client.post(
        f"/api/v1/discussions/threads/{thread_id}/replies",
        headers=helper_headers,
        json={
            "body": "Set pool_size proportional to worker concurrency, e.g., 10 with max_overflow=20.",
            "code_snippet": "create_async_engine(url, pool_size=10, max_overflow=20, pool_pre_ping=True)",
        },
    )
    assert reply_resp.status_code == 201
    reply_data = reply_resp.json()
    reply_id = reply_data["id"]
    assert reply_data["is_ai_generated"] is False
    assert reply_data["author_name"] == "Bob Helper"

    # Non-author cannot accept reply (403)
    forbidden_accept = await client.post(
        f"/api/v1/discussions/threads/{thread_id}/replies/{reply_id}/accept",
        headers=helper_headers,
    )
    assert forbidden_accept.status_code == 403

    # Thread author accepts reply -> resolves thread + awards +25 XP bonus to helper (total >= 40)
    accept_resp = await client.post(
        f"/api/v1/discussions/threads/{thread_id}/replies/{reply_id}/accept",
        headers=author_headers,
    )
    assert accept_resp.status_code == 200
    resolved = accept_resp.json()
    assert resolved["status"] == "resolved"
    assert resolved["accepted_reply_id"] == reply_id
    assert resolved["replies"][0]["is_accepted"] is True

    helper_profile = (
        await client.get("/api/v1/gamification/profile", headers=helper_headers)
    ).json()
    assert helper_profile["total_xp"] >= 40


@pytest.mark.asyncio
async def test_upvotes_toggle_and_search_filtering(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())

    unique_kw = uuid.uuid4().hex[:6]
    create_resp = await client.post(
        "/api/v1/discussions/threads",
        headers=headers,
        json={
            "title": f"Redis Sentinel Failover {unique_kw}",
            "body": "How do async Redis clients handle master election failover events?",
            "topic": "Redis",
            "tags": ["redis", unique_kw],
            "request_ai_first_responder": True,
        },
    )
    thread_data = create_resp.json()
    thread_id = thread_data["id"]
    reply_id = thread_data["replies"][0]["id"]

    # Upvote thread -> count 1, voted True
    v1 = (
        await client.post(f"/api/v1/discussions/threads/{thread_id}/upvote", headers=headers)
    ).json()
    assert v1["voted"] is True
    assert v1["upvotes_count"] == 1

    # Toggle upvote off -> count 0, voted False
    v2 = (
        await client.post(f"/api/v1/discussions/threads/{thread_id}/upvote", headers=headers)
    ).json()
    assert v2["voted"] is False
    assert v2["upvotes_count"] == 0

    # Upvote reply -> count 1
    rv = (
        await client.post(f"/api/v1/discussions/replies/{reply_id}/upvote", headers=headers)
    ).json()
    assert rv["voted"] is True
    assert rv["upvotes_count"] == 1

    # Search & tag filter
    search_resp = await client.get(f"/api/v1/discussions/threads?search={unique_kw}")
    assert search_resp.status_code == 200
    assert len(search_resp.json()) == 1

    tag_resp = await client.get(f"/api/v1/discussions/threads?tag={unique_kw}")
    assert tag_resp.status_code == 200
    assert len(tag_resp.json()) == 1


@pytest.mark.asyncio
async def test_thread_author_update_delete_and_permissions(client: AsyncClient):
    owner = await get_auth_headers(client, random_email())
    other = await get_auth_headers(client, random_email())

    thread_id = (
        await client.post(
            "/api/v1/discussions/threads",
            headers=owner,
            json={
                "title": "Initial Title For Editing",
                "body": "Original question details explaining the bug.",
                "topic": "Testing",
                "request_ai_first_responder": False,
            },
        )
    ).json()["id"]

    # Other user cannot update or delete (403)
    assert (
        await client.patch(
            f"/api/v1/discussions/threads/{thread_id}",
            headers=other,
            json={"title": "Hijacked Title"},
        )
    ).status_code == 403
    assert (
        await client.delete(f"/api/v1/discussions/threads/{thread_id}", headers=other)
    ).status_code == 403

    # Owner updates and closes
    patch_resp = await client.patch(
        f"/api/v1/discussions/threads/{thread_id}",
        headers=owner,
        json={"title": "Updated Question Title", "status": "closed"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["title"] == "Updated Question Title"
    assert patch_resp.json()["status"] == "closed"

    # Posting reply to closed thread fails with 400
    closed_reply = await client.post(
        f"/api/v1/discussions/threads/{thread_id}/replies",
        headers=other,
        json={"body": "Late reply"},
    )
    assert closed_reply.status_code == 400

    # Owner deletes thread
    del_resp = await client.delete(f"/api/v1/discussions/threads/{thread_id}", headers=owner)
    assert del_resp.status_code == 204
    assert (await client.get(f"/api/v1/discussions/threads/{thread_id}")).status_code == 404


@pytest.mark.asyncio
async def test_discussion_nonexistent_course_returns_404(client: AsyncClient):
    headers = await get_auth_headers(client, random_email())
    fake_id = str(uuid.uuid4())

    resp = await client.post(
        "/api/v1/discussions/threads",
        headers=headers,
        json={
            "title": "Invalid Course Reference",
            "body": "Ensuring missing course_id yields 404 instead of DB error.",
            "topic": "Validation",
            "course_id": fake_id,
        },
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_unauthenticated_discussion_mutations_rejected(client: AsyncClient):
    resp = await client.post(
        "/api/v1/discussions/threads",
        json={"title": "Auth Check", "body": "Testing authentication gate.", "topic": "Security"},
    )
    assert resp.status_code == 401
