from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.auth import RefreshToken
from app.models.gamification import GamificationProfile
from app.models.notification import Notification, NotificationType
from app.models.srs import ReviewItem
from app.repositories.notification_repo import NotificationRepository
from app.schemas.notification import WorkerDigestRunResponse


async def prune_expired_refresh_tokens(db: AsyncSession) -> int:
    """Delete expired refresh tokens and tokens revoked more than 30 days ago."""
    now = datetime.now(UTC)
    revoked_cutoff = now - timedelta(days=30)

    stmt = (
        delete(RefreshToken)
        .where(
            or_(
                RefreshToken.expires_at < now,
                RefreshToken.revoked_at < revoked_cutoff,
            )
        )
        .execution_options(synchronize_session=False)
    )
    result = await db.execute(stmt)
    await db.flush()
    return int(getattr(result, "rowcount", 0) or 0)


async def dispatch_srs_due_reminders(
    db: AsyncSession,
    target_user_id: str | None = None,
) -> int:
    """
    Scan Spaced Repetition items due for review and dispatch deduplicated
    reminder notifications to learners.
    """
    now = datetime.now(UTC)
    dedup_window = now - timedelta(hours=12)

    stmt = (
        select(ReviewItem.user_id, func.count(ReviewItem.id).label("due_count"))
        .where(ReviewItem.next_review_at <= now)
        .group_by(ReviewItem.user_id)
    )
    if target_user_id:
        stmt = stmt.where(ReviewItem.user_id == target_user_id)

    rows = (await db.execute(stmt)).all()
    repo = NotificationRepository(db)
    sent_count = 0

    for row in rows:
        uid = str(row.user_id)
        due_count = int(row.due_count)
        if due_count <= 0:
            continue

        if await repo.has_recent_unread(uid, NotificationType.SRS_REMINDER, dedup_window):
            continue

        plural = "concept" if due_count == 1 else "concepts"
        await repo.create(
            Notification(
                user_id=uid,
                title="Spaced Repetition Review Due",
                message=(
                    f"You have {due_count} {plural} ready for active recall review. "
                    "Complete a quick SRS session to maximize long-term retention."
                ),
                notification_type=NotificationType.SRS_REMINDER,
                action_url="/api/v1/srs/queue",
                metadata_json={"due_count": due_count},
            )
        )
        sent_count += 1

    return sent_count


async def dispatch_streak_risk_alerts(
    db: AsyncSession,
    target_user_id: str | None = None,
) -> int:
    """
    Notify learners who have an active multi-day streak (>= 2 days) that was last
    updated yesterday and has not yet recorded activity today.
    """
    now = datetime.now(UTC)
    today = now.date()
    yesterday = today - timedelta(days=1)
    dedup_window = now - timedelta(hours=18)

    stmt = select(GamificationProfile).where(
        GamificationProfile.current_streak >= 2,
        GamificationProfile.last_active_date == yesterday,
    )
    if target_user_id:
        stmt = stmt.where(GamificationProfile.user_id == target_user_id)

    profiles = (await db.execute(stmt)).scalars().all()
    repo = NotificationRepository(db)
    sent_count = 0

    for prof in profiles:
        if await repo.has_recent_unread(prof.user_id, NotificationType.STREAK_RISK, dedup_window):
            continue

        await repo.create(
            Notification(
                user_id=prof.user_id,
                title=f"Protect Your {prof.current_streak}-Day Study Streak!",
                message=(
                    f"You are on a {prof.current_streak}-day streak! Complete a lesson, quiz, "
                    "flashcard review, or focus session today to keep your momentum alive."
                ),
                notification_type=NotificationType.STREAK_RISK,
                action_url="/api/v1/gamification/sync",
                metadata_json={"current_streak": prof.current_streak},
            )
        )
        sent_count += 1

    return sent_count


async def run_all_maintenance_tasks(db: AsyncSession) -> WorkerDigestRunResponse:
    """Execute full suite of background maintenance & digest reminder jobs."""
    pruned = await prune_expired_refresh_tokens(db)
    srs_sent = await dispatch_srs_due_reminders(db)
    streak_sent = await dispatch_streak_risk_alerts(db)
    await db.commit()

    ran_at = datetime.now(UTC)
    logger.info(
        "worker_maintenance_completed",
        expired_tokens_pruned=pruned,
        srs_reminders_sent=srs_sent,
        streak_alerts_sent=streak_sent,
    )
    return WorkerDigestRunResponse(
        srs_reminders_sent=srs_sent,
        streak_alerts_sent=streak_sent,
        expired_tokens_pruned=pruned,
        ran_at=ran_at,
    )
