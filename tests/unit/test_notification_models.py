from datetime import UTC, datetime

import pytest

from app.core.config import settings
from app.models.notification import Notification, NotificationType
from app.schemas.notification import NotificationResponse, WorkerDigestRunResponse
from app.workers.scheduler import BackgroundScheduler


def test_notification_model_init():
    notif = Notification(
        user_id="user-1",
        title="Spaced Repetition Review Due",
        message="You have 3 concepts due for review.",
        notification_type=NotificationType.SRS_REMINDER,
        action_url="/api/v1/srs/queue",
        metadata_json={"due_count": 3},
    )
    assert notif.user_id == "user-1"
    assert notif.notification_type == NotificationType.SRS_REMINDER
    assert notif.is_read is False
    assert notif.read_at is None
    assert notif.metadata_json["due_count"] == 3


def test_notification_schemas():
    now = datetime.now(UTC)
    resp = NotificationResponse(
        id="n-1",
        user_id="user-1",
        title="Streak Risk",
        message="Keep your streak!",
        notification_type=NotificationType.STREAK_RISK,
        action_url="/api/v1/gamification/sync",
        metadata_json={"current_streak": 4},
        is_read=False,
        created_at=now,
    )
    assert resp.is_read is False

    digest = WorkerDigestRunResponse(
        srs_reminders_sent=2,
        streak_alerts_sent=1,
        expired_tokens_pruned=5,
        ran_at=now,
    )
    assert digest.expired_tokens_pruned == 5


@pytest.mark.asyncio
async def test_background_scheduler_start_and_stop():
    prev_enabled = settings.BACKGROUND_WORKER_ENABLED
    settings.BACKGROUND_WORKER_ENABLED = True
    try:
        scheduler = BackgroundScheduler(interval_seconds=60)
        scheduler.start()
        assert scheduler._task is not None
        assert not scheduler._task.done()
        await scheduler.stop()
        assert scheduler._task is None
    finally:
        settings.BACKGROUND_WORKER_ENABLED = prev_enabled
