import enum
import uuid
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.course import Course, Lesson
    from app.models.user import User


class ThreadStatus(enum.StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    CLOSED = "closed"


class DiscussionThread(Base, UUIDMixin, TimestampMixin):
    """Community Q&A thread optionally anchored to a course or lesson with AI first-responder support."""

    __tablename__ = "discussion_threads"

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
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    topic: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[ThreadStatus] = mapped_column(
        Enum(ThreadStatus, name="discussion_thread_status_enum", native_enum=False),
        default=ThreadStatus.OPEN,
        index=True,
        nullable=False,
    )
    accepted_reply_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    upvotes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reply_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    author: Mapped["User"] = relationship(
        "User",
        back_populates="discussion_threads",
        lazy="selectin",
    )
    lesson: Mapped[Optional["Lesson"]] = relationship(
        "Lesson",
        lazy="selectin",
    )
    course: Mapped[Optional["Course"]] = relationship(
        "Course",
        lazy="selectin",
    )
    replies: Mapped[list["DiscussionReply"]] = relationship(
        "DiscussionReply",
        back_populates="thread",
        cascade="all, delete-orphan",
        order_by="DiscussionReply.created_at.asc()",
        lazy="selectin",
    )
    votes: Mapped[list["ThreadVote"]] = relationship(
        "ThreadVote",
        back_populates="thread",
        cascade="all, delete-orphan",
    )

    def __init__(
        self,
        user_id: str,
        title: str,
        body: str,
        topic: str,
        tags: list[str] | None = None,
        status: ThreadStatus = ThreadStatus.OPEN,
        lesson_id: str | None = None,
        course_id: str | None = None,
        accepted_reply_id: str | None = None,
        upvotes_count: int = 0,
        reply_count: int = 0,
        id: str | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.id = id or str(uuid.uuid4())
        self.user_id = user_id
        self.title = title
        self.body = body
        self.topic = topic
        self.tags = tags or []
        self.status = status
        self.lesson_id = lesson_id
        self.course_id = course_id
        self.accepted_reply_id = accepted_reply_id
        self.upvotes_count = upvotes_count
        self.reply_count = reply_count

    def __repr__(self) -> str:
        return f"<DiscussionThread id={self.id} title='{self.title}' status={self.status}>"


class DiscussionReply(Base, UUIDMixin, TimestampMixin):
    """Peer or AI Teaching Assistant response within a Q&A thread."""

    __tablename__ = "discussion_replies"

    thread_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("discussion_threads.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_accepted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    upvotes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    thread: Mapped["DiscussionThread"] = relationship(
        "DiscussionThread",
        back_populates="replies",
    )
    author: Mapped[Optional["User"]] = relationship(
        "User",
        back_populates="discussion_replies",
        lazy="selectin",
    )
    votes: Mapped[list["ReplyVote"]] = relationship(
        "ReplyVote",
        back_populates="reply",
        cascade="all, delete-orphan",
    )

    def __init__(
        self,
        thread_id: str,
        body: str,
        user_id: str | None = None,
        code_snippet: str | None = None,
        is_ai_generated: bool = False,
        is_accepted: bool = False,
        upvotes_count: int = 0,
        id: str | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.id = id or str(uuid.uuid4())
        self.thread_id = thread_id
        self.user_id = user_id
        self.body = body
        self.code_snippet = code_snippet
        self.is_ai_generated = is_ai_generated
        self.is_accepted = is_accepted
        self.upvotes_count = upvotes_count

    def __repr__(self) -> str:
        return (
            f"<DiscussionReply id={self.id} thread_id={self.thread_id} ai={self.is_ai_generated}>"
        )


class ThreadVote(Base, UUIDMixin, TimestampMixin):
    """Idempotent user upvote record on a discussion thread."""

    __tablename__ = "discussion_thread_votes"
    __table_args__ = (Index("ix_thread_vote_user_thread", "user_id", "thread_id", unique=True),)

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    thread_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("discussion_threads.id", ondelete="CASCADE"),
        nullable=False,
    )

    thread: Mapped["DiscussionThread"] = relationship("DiscussionThread", back_populates="votes")

    def __init__(
        self,
        user_id: str,
        thread_id: str,
        id: str | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.id = id or str(uuid.uuid4())
        self.user_id = user_id
        self.thread_id = thread_id


class ReplyVote(Base, UUIDMixin, TimestampMixin):
    """Idempotent user upvote record on a discussion reply."""

    __tablename__ = "discussion_reply_votes"
    __table_args__ = (Index("ix_reply_vote_user_reply", "user_id", "reply_id", unique=True),)

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    reply_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("discussion_replies.id", ondelete="CASCADE"),
        nullable=False,
    )

    reply: Mapped["DiscussionReply"] = relationship("DiscussionReply", back_populates="votes")

    def __init__(
        self,
        user_id: str,
        reply_id: str,
        id: str | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.id = id or str(uuid.uuid4())
        self.user_id = user_id
        self.reply_id = reply_id
