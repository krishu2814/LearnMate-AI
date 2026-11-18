import uuid
from typing import TYPE_CHECKING, Optional

from sqlalchemy import JSON, Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.course import Course, Lesson
    from app.models.user import User


class StudyNote(Base, UUIDMixin, TimestampMixin):
    """Personalized study notes, cheat sheets, and active revision summaries."""

    __tablename__ = "study_notes"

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
    content: Mapped[str] = mapped_column(Text, nullable=False)
    cheat_sheet: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="study_notes",
    )
    lesson: Mapped[Optional["Lesson"]] = relationship(
        "Lesson",
        lazy="selectin",
    )
    course: Mapped[Optional["Course"]] = relationship(
        "Course",
        lazy="selectin",
    )

    def __init__(
        self,
        user_id: str,
        title: str,
        content: str,
        lesson_id: str | None = None,
        course_id: str | None = None,
        cheat_sheet: str | None = None,
        tags: list[str] | None = None,
        is_pinned: bool = False,
        is_ai_generated: bool = False,
        id: str | None = None,
        **kwargs,
    ):
        super().__init__(id=id or str(uuid.uuid4()), **kwargs)
        self.user_id = user_id
        self.title = title
        self.content = content
        self.lesson_id = lesson_id
        self.course_id = course_id
        self.cheat_sheet = cheat_sheet
        self.tags = tags or []
        self.is_pinned = is_pinned
        self.is_ai_generated = is_ai_generated

    def __repr__(self) -> str:
        return f"<StudyNote id={self.id} title='{self.title}' pinned={self.is_pinned}>"
