from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.notification import NotificationType
from app.repositories.notification_repo import NotificationRepository
from app.schemas.notification import (
    CheckRemindersResponse,
    MarkAllReadResponse,
    NotificationListResponse,
    NotificationResponse,
)
from app.workers.tasks.maintenance import (
    dispatch_srs_due_reminders,
    dispatch_streak_risk_alerts,
)


class NotificationService:
    """Business logic for learner notification inbox and on-demand reminder checks."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = NotificationRepository(db)

    async def list_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        notification_type: NotificationType | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> NotificationListResponse:
        skip = (page - 1) * per_page
        items, total, unread_count = await self.repo.list_by_user(
            user_id=user_id,
            unread_only=unread_only,
            notification_type=notification_type,
            skip=skip,
            limit=per_page,
        )
        return NotificationListResponse(
            items=[NotificationResponse.model_validate(item) for item in items],
            total=total,
            unread_count=unread_count,
        )

    async def mark_as_read(
        self,
        user_id: str,
        notification_id: str,
    ) -> NotificationResponse:
        notification = await self.repo.get_by_id(notification_id, user_id=user_id)
        if not notification:
            raise NotFoundException(f"Notification '{notification_id}' not found")

        if not notification.is_read:
            notification.is_read = True
            notification.read_at = datetime.now(UTC)
            await self.db.commit()
            await self.db.refresh(notification)

        return NotificationResponse.model_validate(notification)

    async def mark_all_as_read(self, user_id: str) -> MarkAllReadResponse:
        marked = await self.repo.mark_all_as_read(user_id=user_id)
        await self.db.commit()
        return MarkAllReadResponse(marked_count=marked)

    async def delete_notification(self, user_id: str, notification_id: str) -> None:
        notification = await self.repo.get_by_id(notification_id, user_id=user_id)
        if not notification:
            raise NotFoundException(f"Notification '{notification_id}' not found")

        await self.repo.delete_notification(notification_id)
        await self.db.commit()

    async def check_my_reminders(self, user_id: str) -> CheckRemindersResponse:
        """Evaluate learner's SRS queue and streak status and generate due reminders."""
        srs_count = await dispatch_srs_due_reminders(self.db, target_user_id=user_id)
        streak_count = await dispatch_streak_risk_alerts(self.db, target_user_id=user_id)
        await self.db.commit()
        return CheckRemindersResponse(
            srs_reminders_created=srs_count,
            streak_alerts_created=streak_count,
        )
