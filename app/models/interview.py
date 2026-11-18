import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin
from app.models.course import DifficultyLevel

if TYPE_CHECKING:
    from app.models.user import User


class InterviewPersona(enum.StrEnum):
    RIGOROUS_FAANG = "rigorous_faang"
    ENCOURAGING = "encouraging"
    PRAGMATIC_STARTUP = "pragmatic_startup"
    ACADEMIC_VIVA = "academic_viva"


class InterviewStatus(enum.StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class InterviewVerdict(enum.StrEnum):
    STRONG_HIRE = "strong_hire"
    HIRE = "hire"
    LEAN_HIRE = "lean_hire"
    LEAN_NO_HIRE = "lean_no_hire"
    NO_HIRE = "no_hire"


class InterviewSession(Base, UUIDMixin, TimestampMixin):
    """Interactive mock interview and technical viva assessment session."""

    __tablename__ = "interview_sessions"

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    target_role: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    topic: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    difficulty: Mapped[DifficultyLevel] = mapped_column(
        Enum(DifficultyLevel, name="interview_difficulty_enum", native_enum=False),
        default=DifficultyLevel.INTERMEDIATE,
        nullable=False,
    )
    persona: Mapped[InterviewPersona] = mapped_column(
        Enum(InterviewPersona, name="interview_persona_enum", native_enum=False),
        default=InterviewPersona.PRAGMATIC_STARTUP,
        nullable=False,
    )
    status: Mapped[InterviewStatus] = mapped_column(
        Enum(InterviewStatus, name="interview_status_enum", native_enum=False),
        default=InterviewStatus.IN_PROGRESS,
        index=True,
        nullable=False,
    )
    total_questions: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    current_question_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Scored evaluation fields (populated upon completion)
    overall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    technical_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    communication_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    problem_solving_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    verdict: Mapped[InterviewVerdict | None] = mapped_column(
        Enum(InterviewVerdict, name="interview_verdict_enum", native_enum=False),
        nullable=True,
    )
    summary_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    strengths: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    improvements: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    recommended_topics: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="interview_sessions",
    )
    turns: Mapped[list["InterviewTurn"]] = relationship(
        "InterviewTurn",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="InterviewTurn.turn_index",
        lazy="selectin",
    )

    def __init__(
        self,
        user_id: str,
        title: str,
        target_role: str,
        topic: str,
        difficulty: DifficultyLevel = DifficultyLevel.INTERMEDIATE,
        persona: InterviewPersona = InterviewPersona.PRAGMATIC_STARTUP,
        status: InterviewStatus = InterviewStatus.IN_PROGRESS,
        total_questions: int = 3,
        current_question_index: int = 0,
        overall_score: float | None = None,
        technical_score: float | None = None,
        communication_score: float | None = None,
        problem_solving_score: float | None = None,
        verdict: InterviewVerdict | None = None,
        summary_feedback: str | None = None,
        strengths: list[str] | None = None,
        improvements: list[str] | None = None,
        recommended_topics: list[str] | None = None,
        completed_at: datetime | None = None,
        id: str | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.id = id or str(uuid.uuid4())
        self.user_id = user_id
        self.title = title
        self.target_role = target_role
        self.topic = topic
        self.difficulty = difficulty
        self.persona = persona
        self.status = status
        self.total_questions = total_questions
        self.current_question_index = current_question_index
        self.overall_score = overall_score
        self.technical_score = technical_score
        self.communication_score = communication_score
        self.problem_solving_score = problem_solving_score
        self.verdict = verdict
        self.summary_feedback = summary_feedback
        self.strengths = strengths or []
        self.improvements = improvements or []
        self.recommended_topics = recommended_topics or []
        self.completed_at = completed_at

    def __repr__(self) -> str:
        return f"<InterviewSession id={self.id} role='{self.target_role}' status={self.status}>"


class InterviewTurn(Base, UUIDMixin, TimestampMixin):
    """An individual question-and-answer exchange within an interview session."""

    __tablename__ = "interview_turns"

    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("interview_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False)
    interviewer_question: Mapped[str] = mapped_column(Text, nullable=False)
    question_focus: Mapped[str] = mapped_column(String(150), nullable=False)
    user_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    ideal_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_points_covered: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    key_points_missed: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    session: Mapped["InterviewSession"] = relationship(
        "InterviewSession",
        back_populates="turns",
    )

    def __init__(
        self,
        session_id: str,
        turn_index: int,
        interviewer_question: str,
        question_focus: str,
        user_answer: str | None = None,
        feedback: str | None = None,
        score: float | None = None,
        ideal_answer: str | None = None,
        key_points_covered: list[str] | None = None,
        key_points_missed: list[str] | None = None,
        answered_at: datetime | None = None,
        id: str | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.id = id or str(uuid.uuid4())
        self.session_id = session_id
        self.turn_index = turn_index
        self.interviewer_question = interviewer_question
        self.question_focus = question_focus
        self.user_answer = user_answer
        self.feedback = feedback
        self.score = score
        self.ideal_answer = ideal_answer
        self.key_points_covered = key_points_covered or []
        self.key_points_missed = key_points_missed or []
        self.answered_at = answered_at

    def __repr__(self) -> str:
        return f"<InterviewTurn id={self.id} turn={self.turn_index} score={self.score}>"
