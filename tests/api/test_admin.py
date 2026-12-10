import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache_get_json
from app.models.user import User


def random_email() -> str:
    return f"admin_test_{uuid.uuid4().hex[:8]}@example.com"


async def create_user_headers(
    client: AsyncClient,
    db_session: AsyncSession | None = None,
    *,
    is_superuser: bool = False,
) -> dict[str, str]:
    email = random_email()
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Admin Author" if is_superuser else "Regular Student",
            "skill_level": "advanced",
            "daily_study_minutes": 60,
        },
    )
    user_id = reg_resp.json()["id"]

    if is_superuser and db_session is not None:
        await db_session.execute(update(User).where(User.id == user_id).values(is_superuser=True))
        await db_session.commit()

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_admin_routes_require_superuser(client: AsyncClient):
    # Unauthenticated -> 401
    assert (await client.get("/api/v1/admin/stats")).status_code == 401

    # Regular authenticated learner -> 403
    learner_headers = await create_user_headers(client, is_superuser=False)
    stats_resp = await client.get("/api/v1/admin/stats", headers=learner_headers)
    assert stats_resp.status_code == 403
    assert stats_resp.json()["error"]["code"] == "FORBIDDEN"

    create_resp = await client.post(
        "/api/v1/admin/courses",
        headers=learner_headers,
        json={
            "title": "Unauthorized Course",
            "description": "Should fail with 403 forbidden.",
            "subject_tag": "Security",
        },
    )
    assert create_resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_course_module_lesson_authoring_and_cache_invalidation(
    client: AsyncClient,
    db_session: AsyncSession,
):
    admin_headers = await create_user_headers(client, db_session, is_superuser=True)

    # 1. Platform stats
    stats_resp = await client.get("/api/v1/admin/stats", headers=admin_headers)
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_users"] >= 1
    assert stats["total_courses"] >= 1

    # Warm catalog cache
    await client.get("/api/v1/courses")
    assert await cache_get_json("cache:courses:all:all") is not None

    # 2. Admin creates a published course -> invalidates catalog cache
    unique_tag = f"tag-{uuid.uuid4().hex[:6]}"
    c_resp = await client.post(
        "/api/v1/admin/courses",
        headers=admin_headers,
        json={
            "title": f"System Design {unique_tag}",
            "description": "Authoring test for end-to-end curriculum creation.",
            "subject_tag": unique_tag,
            "difficulty": "advanced",
            "is_published": True,
        },
    )
    assert c_resp.status_code == 201
    course_data = c_resp.json()
    course_id = course_data["id"]
    assert await cache_get_json("cache:courses:all:all") is None

    # Public courses filter finds newly created course
    pub_resp = await client.get(f"/api/v1/courses?subject_tag={unique_tag}")
    assert pub_resp.status_code == 200
    assert len(pub_resp.json()) == 1

    # 3. Add Module & Lesson
    m_resp = await client.post(
        f"/api/v1/admin/courses/{course_id}/modules",
        headers=admin_headers,
        json={"title": "Module 1: Consensus", "position": 1, "summary": "Raft & Paxos"},
    )
    assert m_resp.status_code == 201
    module_id = m_resp.json()["id"]

    l_resp = await client.post(
        f"/api/v1/admin/modules/{module_id}/lessons",
        headers=admin_headers,
        json={
            "title": "Leader Election in Raft",
            "content": "Raft achieves consensus via randomized election timeouts and heartbeats.",
            "estimated_minutes": 25,
            "position": 1,
        },
    )
    assert l_resp.status_code == 201
    lesson_id = l_resp.json()["id"]

    # 4. Update Lesson, Module, and Course (unpublish)
    patch_lesson = await client.patch(
        f"/api/v1/admin/lessons/{lesson_id}",
        headers=admin_headers,
        json={"estimated_minutes": 30},
    )
    assert patch_lesson.status_code == 200
    assert patch_lesson.json()["estimated_minutes"] == 30

    patch_course = await client.patch(
        f"/api/v1/admin/courses/{course_id}",
        headers=admin_headers,
        json={"is_published": False},
    )
    assert patch_course.status_code == 200
    assert patch_course.json()["is_published"] is False

    # Unpublished course still visible in admin listing
    admin_courses = (await client.get("/api/v1/admin/courses", headers=admin_headers)).json()
    assert any(c["id"] == course_id and c["is_published"] is False for c in admin_courses)

    # 5. Cleanup Course (cascades modules and lessons)
    del_resp = await client.delete(f"/api/v1/admin/courses/{course_id}", headers=admin_headers)
    assert del_resp.status_code == 204


@pytest.mark.asyncio
async def test_admin_quiz_and_badge_authoring(
    client: AsyncClient,
    db_session: AsyncSession,
):
    admin_headers = await create_user_headers(client, db_session, is_superuser=True)

    # 1. Create official quiz with initial question
    q_resp = await client.post(
        "/api/v1/admin/quizzes",
        headers=admin_headers,
        json={
            "title": "Redis Persistence Quiz",
            "topic": "Redis",
            "difficulty": "intermediate",
            "questions": [
                {
                    "question": "Which Redis persistence mode logs every write command?",
                    "question_type": "mcq",
                    "options": ["AOF", "RDB", "Memcached"],
                    "correct_answer": "AOF",
                    "explanation": "Append-Only File records every write operation received by the server.",
                    "position": 1,
                }
            ],
        },
    )
    assert q_resp.status_code == 201
    quiz_data = q_resp.json()
    quiz_id = quiz_data["id"]
    assert quiz_data["question_count"] == 1

    # Append 2nd question
    add_q_resp = await client.post(
        f"/api/v1/admin/quizzes/{quiz_id}/questions",
        headers=admin_headers,
        json={
            "question": "RDB snapshots block the Redis main thread forever during fork.",
            "question_type": "true_false",
            "options": ["True", "False"],
            "correct_answer": "False",
            "position": 2,
        },
    )
    assert add_q_resp.status_code == 201
    assert add_q_resp.json()["correct_answer"] == "False"

    assert (
        await client.delete(f"/api/v1/admin/quizzes/{quiz_id}", headers=admin_headers)
    ).status_code == 204

    # 2. Badge registration & conflict check
    badge_slug = f"custom_badge_{uuid.uuid4().hex[:6]}"
    b_resp = await client.post(
        "/api/v1/admin/badges",
        headers=admin_headers,
        json={
            "id": badge_slug,
            "name": "Architecture Pioneer",
            "description": "Completed systems engineering milestones.",
            "icon": "shield",
            "xp_reward": 100,
            "criteria_type": "custom",
            "criteria_threshold": 1,
        },
    )
    assert b_resp.status_code == 201
    assert b_resp.json()["id"] == badge_slug

    # Duplicate slug -> 409 Conflict
    dup_badge = await client.post(
        "/api/v1/admin/badges",
        headers=admin_headers,
        json={
            "id": badge_slug,
            "name": "Duplicate",
            "description": "Duplicate slug should fail.",
        },
    )
    assert dup_badge.status_code == 409

    # Cleanup badge
    assert (
        await client.delete(f"/api/v1/admin/badges/{badge_slug}", headers=admin_headers)
    ).status_code == 204
