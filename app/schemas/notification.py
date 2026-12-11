from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.notification import NotificationType


class NotificationResponse(BaseModel):
    """Single notification alert item returned to the learner."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    message: str
    notification_type: NotificationType
    action_url: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    """Paginated notifications inbox payload with unread badge counter."""

    items: list[NotificationResponse] = Field(default_factory=list)
    total: int
    unread_count: int


class MarkAllReadResponse(BaseModel):
    """Result after marking all user notifications as read."""

    marked_count: int


class CheckRemindersResponse(BaseModel):
    """Result from checking/dispatching SRS & streak reminders for current learner."""

    srs_reminders_created: int
    streak_alerts_created: int


class WorkerDigestRunResponse(BaseModel):
    """Telemetry summary returned by background maintenance worker run."""

    srs_reminders_sent: int
    streak_alerts_sent: int
    expired_tokens_pruned: int
    ran_at: datetime
