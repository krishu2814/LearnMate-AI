from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.dependencies import get_current_user
from app.models.notification import NotificationType
from app.models.user import User
from app.schemas.notification import (
    CheckRemindersResponse,
    MarkAllReadResponse,
    NotificationListResponse,
    NotificationResponse,
)
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications & Worker Reminders"])


@router.get(
    "",
    response_model=NotificationListResponse,
    status_code=status.HTTP_200_OK,
    summary="List learner's notifications and unread count",
)
async def list_notifications(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    unread_only: Annotated[bool, Query(description="Only return unread notifications")] = False,
    notification_type: Annotated[
        NotificationType | None,
        Query(description="Filter by notification category"),
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> NotificationListResponse:
    """Retrieve personalized SRS due reminders, streak-at-risk alerts, and system notices."""
    service = NotificationService(db)
    return await service.list_notifications(
        user_id=current_user.id,
        unread_only=unread_only,
        notification_type=notification_type,
        page=page,
        per_page=per_page,
    )


@router.post(
    "/read-all",
    response_model=MarkAllReadResponse,
    status_code=status.HTTP_200_OK,
    summary="Mark all unread notifications as read",
)
async def mark_all_read(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MarkAllReadResponse:
    """Bulk mark every unread alert in the learner's inbox as read."""
    service = NotificationService(db)
    return await service.mark_all_as_read(user_id=current_user.id)


@router.post(
    "/check-reminders",
    response_model=CheckRemindersResponse,
    status_code=status.HTTP_200_OK,
    summary="Scan learner SRS queue and streak for immediate reminders",
)
async def check_my_reminders(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CheckRemindersResponse:
    """Trigger immediate reminder evaluation scoped to the authenticated learner."""
    service = NotificationService(db)
    return await service.check_my_reminders(user_id=current_user.id)


@router.post(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Mark a single notification as read",
)
async def mark_notification_read(
    notification_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NotificationResponse:
    """Mark an alert as read with strict row-level ownership validation."""
    service = NotificationService(db)
    return await service.mark_as_read(user_id=current_user.id, notification_id=notification_id)


@router.delete(
    "/{notification_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a notification",
)
async def delete_notification(
    notification_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Permanently delete a notification from the learner's inbox."""
    service = NotificationService(db)
    await service.delete_notification(user_id=current_user.id, notification_id=notification_id)
