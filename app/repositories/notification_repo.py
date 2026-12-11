from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification, NotificationType


class NotificationRepository:
    """Repository managing database persistence for learner alerts and unread counters."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, notification: Notification) -> Notification:
        """Persist a single notification."""
        self.db.add(notification)
        await self.db.flush()
        return notification

    async def get_by_id(
        self,
        notification_id: str,
        user_id: str | None = None,
    ) -> Notification | None:
        """Fetch notification by primary ID (optionally scoped to user_id)."""
        stmt = select(Notification).where(Notification.id == notification_id)
        if user_id:
            stmt = stmt.where(Notification.user_id == user_id)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def has_recent_unread(
        self,
        user_id: str,
        notification_type: NotificationType,
        since: datetime,
    ) -> bool:
        """Prevent duplicate unread notifications of the same type within a recent window."""
        stmt = select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.notification_type == notification_type,
            Notification.is_read.is_(False),
            Notification.created_at >= since,
        )
        return int((await self.db.execute(stmt)).scalar_one()) > 0

    async def list_by_user(
        self,
        user_id: str,
        unread_only: bool = False,
        notification_type: NotificationType | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[Sequence[Notification], int, int]:
        """List notifications with total matching count and global unread count."""
        base_stmt = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            base_stmt = base_stmt.where(Notification.is_read.is_(False))
        if notification_type:
            base_stmt = base_stmt.where(Notification.notification_type == notification_type)

        total = int(
            (
                await self.db.execute(select(func.count()).select_from(base_stmt.subquery()))
            ).scalar_one()
        )
        unread_count = int(
            (
                await self.db.execute(
                    select(func.count(Notification.id)).where(
                        Notification.user_id == user_id,
                        Notification.is_read.is_(False),
                    )
                )
            ).scalar_one()
        )

        paged_stmt = base_stmt.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
        items = (await self.db.execute(paged_stmt)).scalars().all()
        return items, total, unread_count

    async def mark_all_as_read(self, user_id: str) -> int:
        """Mark all unread notifications for user as read, returning updated row count."""
        now = datetime.now(UTC)
        stmt = (
            update(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
            .values(is_read=True, read_at=now)
        )
        result = await self.db.execute(stmt)
        await self.db.flush()
        return int(getattr(result, "rowcount", 0) or 0)

    async def delete_notification(self, notification_id: str) -> None:
        """Permanently delete a notification."""
        await self.db.execute(delete(Notification).where(Notification.id == notification_id))
        await self.db.flush()
