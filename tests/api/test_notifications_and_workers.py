import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_token
from app.models.auth import RefreshToken
from app.models.gamification import GamificationProfile
from app.models.quiz import Quiz, QuizQuestion
from app.models.srs import ReviewItem
from app.models.user import User


def random_email() -> str:
    return f"notif_user_{uuid.uuid4().hex[:8]}@example.com"


async def create_user_and_login(
    client: AsyncClient,
    db_session: AsyncSession | None = None,
    *,
    is_superuser: bool = False,
) -> tuple[str, dict[str, str]]:
    email = random_email()
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Notification Tester",
            "skill_level": "intermediate",
            "daily_study_minutes": 45,
        },
    )
    user_id = reg.json()["id"]

    if is_superuser and db_session is not None:
        await db_session.execute(update(User).where(User.id == user_id).values(is_superuser=True))
        await db_session.commit()

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    return user_id, {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.asyncio
async def test_check_reminders_dispatches_srs_and_streak_with_dedup(
    client: AsyncClient,
    db_session: AsyncSession,
):
    user_id, headers = await create_user_and_login(client, db_session)

    # Seed a due ReviewItem (next_review_at in the past) for this user
    q_stmt = select(QuizQuestion).limit(1)
    question = (await db_session.execute(q_stmt)).scalar_one_or_none()
    if question is None:
        quiz = Quiz(title="Temp", topic="Python")
        db_session.add(quiz)
        await db_session.flush()
        question = QuizQuestion(quiz_id=quiz.id, question="Q?", correct_answer="A")
        db_session.add(question)
        await db_session.flush()

    due_item = ReviewItem(
        user_id=user_id,
        question_id=question.id,
        next_review_at=datetime.now(UTC) - timedelta(hours=2),
        topic_tag="Concurrency",
    )
    db_session.add(due_item)

    # Seed an at-risk streak (last_active_date == yesterday, current_streak == 5)
    yesterday = datetime.now(UTC).date() - timedelta(days=1)
    profile = GamificationProfile(
        user_id=user_id,
        total_xp=200,
        current_level=2,
        current_streak=5,
        longest_streak=5,
        last_active_date=yesterday,
    )
    db_session.add(profile)
    await db_session.commit()

    # First check creates both SRS reminder & Streak Risk alert
    check1 = await client.post("/api/v1/notifications/check-reminders", headers=headers)
    assert check1.status_code == 200
    c1_data = check1.json()
    assert c1_data["srs_reminders_created"] == 1
    assert c1_data["streak_alerts_created"] == 1

    # Immediate repeat call deduplicates unread notifications -> 0 created
    check2 = await client.post("/api/v1/notifications/check-reminders", headers=headers)
    assert check2.status_code == 200
    c2_data = check2.json()
    assert c2_data["srs_reminders_created"] == 0
    assert c2_data["streak_alerts_created"] == 0

    # List notifications and inspect unread counter & contents
    list_resp = await client.get("/api/v1/notifications", headers=headers)
    assert list_resp.status_code == 200
    inbox = list_resp.json()
    assert inbox["total"] == 2
    assert inbox["unread_count"] == 2

    types_found = {item["notification_type"] for item in inbox["items"]}
    assert types_found == {"srs_reminder", "streak_risk"}


@pytest.mark.asyncio
async def test_notification_inbox_read_delete_and_isolation(
    client: AsyncClient,
    db_session: AsyncSession,
):
    uid_a, headers_a = await create_user_and_login(client, db_session)
    _, headers_b = await create_user_and_login(client, db_session)

    # Seed streak alert for User A
    yesterday = datetime.now(UTC).date() - timedelta(days=1)
    db_session.add(
        GamificationProfile(
            user_id=uid_a,
            current_streak=3,
            longest_streak=3,
            last_active_date=yesterday,
        )
    )
    await db_session.commit()

    await client.post("/api/v1/notifications/check-reminders", headers=headers_a)
    inbox = (await client.get("/api/v1/notifications?unread_only=true", headers=headers_a)).json()
    assert inbox["unread_count"] == 1
    notif_id = inbox["items"][0]["id"]

    # User B cannot read or delete User A's notification (404)
    assert (
        await client.post(f"/api/v1/notifications/{notif_id}/read", headers=headers_b)
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/notifications/{notif_id}", headers=headers_b)
    ).status_code == 404

    # User A marks single notification read
    read_resp = await client.post(f"/api/v1/notifications/{notif_id}/read", headers=headers_a)
    assert read_resp.status_code == 200
    assert read_resp.json()["is_read"] is True
    assert read_resp.json()["read_at"] is not None

    # Unread filter now returns empty
    unread_inbox = (
        await client.get("/api/v1/notifications?unread_only=true", headers=headers_a)
    ).json()
    assert unread_inbox["unread_count"] == 0
    assert unread_inbox["total"] == 0

    # Delete notification
    del_resp = await client.delete(f"/api/v1/notifications/{notif_id}", headers=headers_a)
    assert del_resp.status_code == 204
    assert (await client.get("/api/v1/notifications", headers=headers_a)).json()["total"] == 0


@pytest.mark.asyncio
async def test_mark_all_read_and_admin_maintenance_worker(
    client: AsyncClient,
    db_session: AsyncSession,
):
    admin_id, admin_headers = await create_user_and_login(client, db_session, is_superuser=True)
    user_id, user_headers = await create_user_and_login(client, db_session, is_superuser=False)

    # Seed expired refresh token + due SRS item + at-risk streak for user_id
    expired_token = RefreshToken(
        user_id=user_id,
        token_hash=hash_token(f"expired_{uuid.uuid4().hex}"),
        expires_at=datetime.now(UTC) - timedelta(days=1),
    )
    db_session.add(expired_token)
    db_session.add(
        GamificationProfile(
            user_id=user_id,
            current_streak=4,
            longest_streak=4,
            last_active_date=datetime.now(UTC).date() - timedelta(days=1),
        )
    )
    await db_session.commit()
    expired_id = expired_token.id

    # Non-superuser cannot run maintenance worker -> 403
    assert (
        await client.post("/api/v1/admin/workers/run-maintenance", headers=user_headers)
    ).status_code == 403

    # Superuser runs platform-wide maintenance worker -> prunes expired token + dispatches alerts
    worker_resp = await client.post(
        "/api/v1/admin/workers/run-maintenance",
        headers=admin_headers,
    )
    assert worker_resp.status_code == 200
    worker_data = worker_resp.json()
    assert worker_data["expired_tokens_pruned"] >= 1
    assert worker_data["streak_alerts_sent"] >= 1

    # Verify expired token row was deleted
    db_session.expire_all()
    check_tok = (
        await db_session.execute(select(RefreshToken).where(RefreshToken.id == expired_id))
    ).scalar_one_or_none()
    assert check_tok is None

    # Mark all read for user
    mark_all_resp = await client.post("/api/v1/notifications/read-all", headers=user_headers)
    assert mark_all_resp.status_code == 200
    assert mark_all_resp.json()["marked_count"] >= 1


@pytest.mark.asyncio
async def test_unauthenticated_notifications_rejected(client: AsyncClient):
    assert (await client.get("/api/v1/notifications")).status_code == 401
    assert (await client.post("/api/v1/notifications/check-reminders")).status_code == 401
