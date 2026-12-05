from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.portfolio import ShowcaseType

# --- AI Provider Structured Payload ---


class AIPortfolioPayload(BaseModel):
    """Structured STAR showcase and ATS resume bullets synthesized by Gemini."""

    title: Annotated[str, Field(description="Punchy project or career showcase title")]
    headline: Annotated[str, Field(description="Compelling one-line resume/LinkedIn headline")]
    summary: Annotated[str, Field(description="Concise executive career or project narrative")]
    star_situation: Annotated[
        str, Field(description="STAR Situation: technical/business context or challenge")
    ]
    star_task: Annotated[
        str, Field(description="STAR Task: specific responsibility or engineering goal")
    ]
    star_action: Annotated[
        str, Field(description="STAR Action: concrete technologies, patterns, and steps taken")
    ]
    star_result: Annotated[
        str, Field(description="STAR Result: quantified impact, metrics, and outcomes")
    ]
    resume_bullets: Annotated[
        list[str],
        Field(description="3-5 ATS-optimized, action-verb-led resume bullet points with metrics"),
    ]
    verified_skills: Annotated[
        list[str],
        Field(description="Verified core technical competencies demonstrated by learning evidence"),
    ]


# --- Evidence & Request / Response Schemas ---


class PortfolioEvidenceSummary(BaseModel):
    """Aggregated proof-of-work telemetry extracted from the learner's platform activity."""

    completed_lessons_count: int = 0
    quizzes_attempted_count: int = 0
    average_quiz_score: float = 0.0
    code_submissions_passed: int = 0
    mock_interviews_completed: int = 0
    deep_work_minutes: int = 0
    top_topics: list[str] = Field(default_factory=list)


class PortfolioGenerateRequest(BaseModel):
    """Request payload to synthesize an AI Resume & STAR Project Showcase."""

    target_role: Annotated[
        str,
        Field(
            min_length=2,
            max_length=100,
            examples=["Senior Backend Python Engineer"],
            description="Target job title for tailoring ATS keywords and STAR framing",
        ),
    ]
    showcase_type: Annotated[
        ShowcaseType,
        Field(
            default=ShowcaseType.STAR_PROJECT,
            description="Format preset: star_project, resume_profile, or skill_matrix",
        ),
    ]
    focus_topic: Annotated[
        str | None,
        Field(
            default=None,
            max_length=100,
            examples=["Asynchronous Distributed Systems"],
            description="Optional specific domain or capstone project focus",
        ),
    ]
    custom_context: Annotated[
        str | None,
        Field(
            default=None,
            max_length=2000,
            description="Optional extra context (e.g. target company, project details, GitHub repo URL)",
        ),
    ]
    is_public: Annotated[
        bool,
        Field(
            default=False,
            description="Whether this showcase is publicly viewable by recruiters/peers",
        ),
    ]


class PortfolioUpdateRequest(BaseModel):
    """Payload to refine or toggle visibility on an existing portfolio item."""

    title: Annotated[str | None, Field(default=None, min_length=2, max_length=200)]
    headline: Annotated[str | None, Field(default=None, min_length=5, max_length=300)]
    summary: Annotated[str | None, Field(default=None, min_length=10, max_length=10000)]
    resume_bullets: Annotated[list[str] | None, Field(default=None)]
    is_public: bool | None = None


class PortfolioItemResponse(BaseModel):
    """Complete portfolio item response with STAR structure and evidence snapshot."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    target_role: str
    showcase_type: ShowcaseType
    headline: str
    summary: str
    star_situation: str | None = None
    star_task: str | None = None
    star_action: str | None = None
    star_result: str | None = None
    resume_bullets: list[str] = Field(default_factory=list)
    verified_skills: list[str] = Field(default_factory=list)
    evidence_snapshot: dict[str, Any] = Field(default_factory=dict)
    is_public: bool
    created_at: datetime
    updated_at: datetime


class PortfolioSummaryResponse(BaseModel):
    """Compact portfolio item summary for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    target_role: str
    showcase_type: ShowcaseType
    headline: str
    is_public: bool
    created_at: datetime


class PortfolioExportResponse(BaseModel):
    """Clean ATS / GitHub README-ready Markdown export."""

    id: str
    title: str
    filename: str
    markdown_content: str
