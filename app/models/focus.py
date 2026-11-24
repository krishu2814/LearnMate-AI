import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.course import Course, Lesson
    from app.models.user import User


class FocusSessionStatus(enum.StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class FocusSessionType(enum.StrEnum):
    POMODORO = "pomodoro"
    DEEP_WORK = "deep_work"
    QUICK_SPRINT = "quick_sprint"
    CUSTOM = "custom"


class FocusSession(Base, UUIDMixin, TimestampMixin):
    """Timed deep work and Pomodoro focus session with reflection and AI efficiency analysis."""

    __tablename__ = "focus_sessions"

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    lesson_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("lessons.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    course_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("courses.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    topic: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    session_type: Mapped[FocusSessionType] = mapped_column(
        Enum(FocusSessionType, name="focus_session_type_enum", native_enum=False),
        default=FocusSessionType.POMODORO,
        nullable=False,
    )
    status: Mapped[FocusSessionStatus] = mapped_column(
        Enum(FocusSessionStatus, name="focus_session_status_enum", native_enum=False),
        default=FocusSessionStatus.ACTIVE,
        index=True,
        nullable=False,
    )
    target_duration_minutes: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    actual_duration_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    distraction_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    focus_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1 to 5
    user_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # AI Debrief Analysis Fields (synthesized upon completion)
    ai_accomplishments_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_efficiency_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0.0 to 100.0
    ai_cognitive_load: Mapped[str | None] = mapped_column(String(50), nullable=True)
    ai_retention_advice: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_recommended_next_action: Mapped[str | None] = mapped_column(String(200), nullable=True)

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="focus_sessions",
    )
    lesson: Mapped[Optional["Lesson"]] = relationship(
        "Lesson",
        lazy="selectin",
    )
    course: Mapped[Optional["Course"]] = relationship(
        "Course",
        lazy="selectin",
    )
    distractions: Mapped[list["FocusDistractionLog"]] = relationship(
        "FocusDistractionLog",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="FocusDistractionLog.logged_at",
        lazy="selectin",
    )

    def __init__(
        self,
        user_id: str,
        title: str,
        topic: str,
        session_type: FocusSessionType = FocusSessionType.POMODORO,
        status: FocusSessionStatus = FocusSessionStatus.ACTIVE,
        target_duration_minutes: int = 25,
        actual_duration_minutes: int = 0,
        distraction_count: int = 0,
        focus_rating: int | None = None,
        user_notes: str | None = None,
        lesson_id: str | None = None,
        course_id: str | None = None,
        ai_accomplishments_summary: str | None = None,
        ai_efficiency_score: float | None = None,
        ai_cognitive_load: str | None = None,
        ai_retention_advice: str | None = None,
        ai_recommended_next_action: str | None = None,
        started_at: datetime | None = None,
        paused_at: datetime | None = None,
        resumed_at: datetime | None = None,
        completed_at: datetime | None = None,
        id: str | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.id = id or str(uuid.uuid4())
        self.user_id = user_id
        self.title = title
        self.topic = topic
        self.session_type = session_type
        self.status = status
        self.target_duration_minutes = target_duration_minutes
        self.actual_duration_minutes = actual_duration_minutes
        self.distraction_count = distraction_count
        self.focus_rating = focus_rating
        self.user_notes = user_notes
        self.lesson_id = lesson_id
        self.course_id = course_id
        self.ai_accomplishments_summary = ai_accomplishments_summary
        self.ai_efficiency_score = ai_efficiency_score
        self.ai_cognitive_load = ai_cognitive_load
        self.ai_retention_advice = ai_retention_advice
        self.ai_recommended_next_action = ai_recommended_next_action
        if started_at:
            self.started_at = started_at
        self.paused_at = paused_at
        self.resumed_at = resumed_at
        self.completed_at = completed_at

    def __repr__(self) -> str:
        return f"<FocusSession id={self.id} title='{self.title}' status={self.status}>"


class FocusDistractionLog(Base, UUIDMixin):
    """Log entry for an interruption or distraction during a focus session."""

    __tablename__ = "focus_distraction_logs"

    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("focus_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    logged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    session: Mapped["FocusSession"] = relationship(
        "FocusSession",
        back_populates="distractions",
    )

    def __init__(
        self,
        session_id: str,
        description: str,
        logged_at: datetime | None = None,
        id: str | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.id = id or str(uuid.uuid4())
        self.session_id = session_id
        self.description = description
        if logged_at:
            self.logged_at = logged_at

    def __repr__(self) -> str:
        return f"<FocusDistractionLog id={self.id} session_id={self.session_id} desc='{self.description}'>"
