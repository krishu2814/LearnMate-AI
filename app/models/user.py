import enum
import uuid
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.auth import RefreshToken
    from app.models.code_submission import CodeSubmission
    from app.models.discussion import DiscussionReply, DiscussionThread
    from app.models.flashcard import FlashcardDeck
    from app.models.focus import FocusSession
    from app.models.gamification import GamificationProfile, UserBadge
    from app.models.interview import InterviewSession
    from app.models.learning_path import LearningPath
    from app.models.note import StudyNote
    from app.models.notification import Notification
    from app.models.portfolio import PortfolioItem
    from app.models.progress import LessonProgress
    from app.models.srs import ReviewItem


class SkillLevel(enum.StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    full_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )
    skill_level: Mapped[SkillLevel] = mapped_column(
        Enum(SkillLevel, name="skill_level_enum", native_enum=False),
        default=SkillLevel.BEGINNER,
        nullable=False,
    )
    daily_study_minutes: Mapped[int] = mapped_column(
        Integer,
        default=60,
        nullable=False,
    )
    timezone: Mapped[str] = mapped_column(
        String(50),
        default="UTC",
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    is_superuser: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    # Relationships
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        "RefreshToken",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    learning_paths: Mapped[list["LearningPath"]] = relationship(
        "LearningPath",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    lesson_progress: Mapped[list["LessonProgress"]] = relationship(
        "LessonProgress",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    review_items: Mapped[list["ReviewItem"]] = relationship(
        "ReviewItem",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    code_submissions: Mapped[list["CodeSubmission"]] = relationship(
        "CodeSubmission",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    gamification_profile: Mapped[Optional["GamificationProfile"]] = relationship(
        "GamificationProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    badges: Mapped[list["UserBadge"]] = relationship(
        "UserBadge",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    flashcard_decks: Mapped[list["FlashcardDeck"]] = relationship(
        "FlashcardDeck",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    study_notes: Mapped[list["StudyNote"]] = relationship(
        "StudyNote",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    interview_sessions: Mapped[list["InterviewSession"]] = relationship(
        "InterviewSession",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    focus_sessions: Mapped[list["FocusSession"]] = relationship(
        "FocusSession",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    discussion_threads: Mapped[list["DiscussionThread"]] = relationship(
        "DiscussionThread",
        back_populates="author",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    discussion_replies: Mapped[list["DiscussionReply"]] = relationship(
        "DiscussionReply",
        back_populates="author",
    )
    portfolio_items: Mapped[list["PortfolioItem"]] = relationship(
        "PortfolioItem",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __init__(
        self,
        email: str,
        password_hash: str,
        full_name: str | None = None,
        skill_level: SkillLevel = SkillLevel.BEGINNER,
        daily_study_minutes: int = 60,
        timezone: str = "UTC",
        is_active: bool = True,
        is_superuser: bool = False,
        id: str | None = None,
        **kwargs,
    ):
        super().__init__(id=id or str(uuid.uuid4()), **kwargs)
        self.email = email
        self.password_hash = password_hash
        self.full_name = full_name
        self.skill_level = skill_level
        self.daily_study_minutes = daily_study_minutes
        self.timezone = timezone
        self.is_active = is_active
        self.is_superuser = is_superuser

    def __repr__(self) -> str:
        return f"<User {self.email} (id={self.id})>"
