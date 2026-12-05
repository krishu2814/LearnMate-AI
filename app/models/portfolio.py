import enum
import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.user import User


class ShowcaseType(enum.StrEnum):
    RESUME_PROFILE = "resume_profile"
    STAR_PROJECT = "star_project"
    SKILL_MATRIX = "skill_matrix"


class PortfolioItem(Base, UUIDMixin, TimestampMixin):
    """AI-synthesized resume bullets and STAR project showcases backed by learner proof-of-work."""

    __tablename__ = "portfolio_items"

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    target_role: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    showcase_type: Mapped[ShowcaseType] = mapped_column(
        Enum(ShowcaseType, name="portfolio_showcase_type_enum", native_enum=False),
        default=ShowcaseType.STAR_PROJECT,
        nullable=False,
    )
    headline: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    # STAR Method Breakdown
    star_situation: Mapped[str | None] = mapped_column(Text, nullable=True)
    star_task: Mapped[str | None] = mapped_column(Text, nullable=True)
    star_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    star_result: Mapped[str | None] = mapped_column(Text, nullable=True)

    resume_bullets: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    verified_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    evidence_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="portfolio_items",
    )

    def __init__(
        self,
        user_id: str,
        title: str,
        target_role: str,
        headline: str,
        summary: str,
        showcase_type: ShowcaseType = ShowcaseType.STAR_PROJECT,
        star_situation: str | None = None,
        star_task: str | None = None,
        star_action: str | None = None,
        star_result: str | None = None,
        resume_bullets: list[str] | None = None,
        verified_skills: list[str] | None = None,
        evidence_snapshot: dict[str, Any] | None = None,
        is_public: bool = False,
        id: str | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.id = id or str(uuid.uuid4())
        self.user_id = user_id
        self.title = title
        self.target_role = target_role
        self.showcase_type = showcase_type
        self.headline = headline
        self.summary = summary
        self.star_situation = star_situation
        self.star_task = star_task
        self.star_action = star_action
        self.star_result = star_result
        self.resume_bullets = resume_bullets or []
        self.verified_skills = verified_skills or []
        self.evidence_snapshot = evidence_snapshot or {}
        self.is_public = is_public

    def __repr__(self) -> str:
        return f"<PortfolioItem id={self.id} role='{self.target_role}' type={self.showcase_type}>"
