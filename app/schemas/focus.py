from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.models.focus import FocusSessionStatus, FocusSessionType

# --- AI Structured Debrief Payload ---


class AIFocusDebriefPayload(BaseModel):
    """Structured AI debrief analysis generated at focus session completion."""

    accomplishments_summary: Annotated[
        str,
        Field(
            description="Synthesized summary of concepts understood and milestones reached during this session"
        ),
    ]
    efficiency_score: Annotated[
        float,
        Field(
            ge=0.0, le=100.0, description="Calibrated deep work efficiency score from 0.0 to 100.0"
        ),
    ]
    cognitive_load: Annotated[
        str,
        Field(description="Estimated cognitive intensity: Low, Moderate, High, or Very High"),
    ]
    retention_advice: Annotated[
        str,
        Field(
            description="Actionable cognitive science advice to maximize long-term memory consolidation"
        ),
    ]
    recommended_next_action: Annotated[
        str,
        Field(
            description="Recommended concrete follow-up step, e.g. review flashcards or take a restorative rest"
        ),
    ]


# --- API Request Schemas ---


class FocusSessionCreate(BaseModel):
    """Payload to initiate a new timed focus / Pomodoro session."""

    title: Annotated[
        str,
        Field(
            min_length=2,
            max_length=200,
            examples=["Deep Work: Asyncio Event Loops & Threading"],
            description="Clear objective for this deep work block",
        ),
    ]
    topic: Annotated[
        str,
        Field(
            min_length=2,
            max_length=100,
            examples=["Python Concurrency"],
            description="Subject area or skill practiced",
        ),
    ]
    session_type: Annotated[
        FocusSessionType,
        Field(
            default=FocusSessionType.POMODORO,
            description="Focus block interval preset: pomodoro (25m), deep_work (50m), quick_sprint (15m), custom",
        ),
    ]
    target_duration_minutes: Annotated[
        int,
        Field(
            default=25,
            ge=1,
            le=180,
            description="Target focus time in minutes",
        ),
    ]
    lesson_id: Annotated[
        str | None,
        Field(
            default=None,
            description="Optional catalog lesson to anchor this focus session to",
        ),
    ]
    course_id: Annotated[
        str | None,
        Field(
            default=None,
            description="Optional catalog course to anchor this focus session to",
        ),
    ]


class FocusDistractionCreate(BaseModel):
    """Payload to record an interruption or distraction during focus."""

    description: Annotated[
        str,
        Field(
            min_length=2,
            max_length=255,
            examples=["Checked Slack messages", "Phone call from coworker"],
            description="What caused the interruption",
        ),
    ]


class FocusSessionCompleteRequest(BaseModel):
    """Payload submitted when wrapping up a focus session."""

    actual_duration_minutes: Annotated[
        int | None,
        Field(
            default=None,
            ge=1,
            le=300,
            description="Actual minutes studied (defaults to elapsed minutes if omitted)",
        ),
    ]
    focus_rating: Annotated[
        int,
        Field(
            ge=1,
            le=5,
            description="Subjective self-rating of focus quality from 1 (very distracted) to 5 (flawless flow)",
        ),
    ]
    user_notes: Annotated[
        str | None,
        Field(
            default=None,
            max_length=5000,
            description="Key notes, breakthroughs, or blockers encountered during the session",
        ),
    ]


# --- API Response Schemas ---


class FocusDistractionResponse(BaseModel):
    """Log entry for an interruption during a session."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    description: str
    logged_at: datetime


class FocusSessionSummaryResponse(BaseModel):
    """Compact summary of a focus session for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    topic: str
    session_type: FocusSessionType
    status: FocusSessionStatus
    target_duration_minutes: int
    actual_duration_minutes: int
    distraction_count: int
    focus_rating: int | None = None
    ai_efficiency_score: float | None = None
    started_at: datetime
    completed_at: datetime | None = None


class FocusSessionResponse(BaseModel):
    """Detailed representation of a focus session including AI debrief and distraction logs."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    lesson_id: str | None = None
    course_id: str | None = None
    title: str
    topic: str
    session_type: FocusSessionType
    status: FocusSessionStatus
    target_duration_minutes: int
    actual_duration_minutes: int
    distraction_count: int
    focus_rating: int | None = None
    user_notes: str | None = None
    ai_accomplishments_summary: str | None = None
    ai_efficiency_score: float | None = None
    ai_cognitive_load: str | None = None
    ai_retention_advice: str | None = None
    ai_recommended_next_action: str | None = None
    started_at: datetime
    paused_at: datetime | None = None
    resumed_at: datetime | None = None
    completed_at: datetime | None = None
    distractions: list[FocusDistractionResponse] = Field(default_factory=list)


class FocusAnalyticsResponse(BaseModel):
    """Aggregated productivity metrics across all user focus sessions."""

    total_focus_minutes: int
    total_sessions_completed: int
    total_distractions: int
    average_focus_rating: float
    average_efficiency_score: float
    pomodoro_count: int
    deep_work_count: int
    current_active_session_id: str | None = None
