import enum
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NoteFormatType(enum.StrEnum):
    """Format styles supported for AI study notes synthesis."""

    CHEAT_SHEET = "cheat_sheet"
    COMPREHENSIVE_GUIDE = "comprehensive_guide"
    QUICK_SUMMARY = "quick_summary"
    INTERVIEW_PREP = "interview_prep"


# =============================================================================
# Gemini AI Structured Output Payload
# =============================================================================


class AISynthesizedNotePayload(BaseModel):
    """Structured payload returned by Gemini LLM for note synthesis."""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(..., description="Clear, engaging study guide title")
    content: str = Field(..., description="Markdown-formatted deep dive or structured guide")
    cheat_sheet: str = Field(..., description="Dense quick-reference markdown table or cheat sheet")
    key_takeaways: list[str] = Field(..., min_length=1, description="Top takeaways to memorize")
    suggested_tags: list[str] = Field(default=[], description="Category or topic tags")


# =============================================================================
# Client Request & Response Schemas
# =============================================================================


class AISynthesizeNoteRequest(BaseModel):
    """Request payload to synthesize a study note / cheat sheet with AI."""

    model_config = ConfigDict(extra="forbid")

    topic: str = Field(..., min_length=2, max_length=150, description="Subject or technical topic")
    format_type: NoteFormatType = Field(
        default=NoteFormatType.CHEAT_SHEET,
        description="Target note format archetype",
    )
    lesson_id: str | None = Field(
        default=None, description="Optional curriculum lesson to ground notes"
    )
    course_id: str | None = Field(
        default=None, description="Optional parent course to ground notes"
    )
    custom_instructions: str | None = Field(
        default=None,
        max_length=1000,
        description="Optional custom focal points",
    )


class NoteCreate(BaseModel):
    """Payload for manual note creation."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=200, description="Note title")
    content: str = Field(..., min_length=5, description="Full markdown content")
    cheat_sheet: str | None = Field(
        default=None, description="Optional cheat sheet table / bullets"
    )
    tags: list[str] = Field(default=[], description="Categorization tags")
    lesson_id: str | None = Field(default=None, description="Associated lesson ID")
    course_id: str | None = Field(default=None, description="Associated course ID")
    is_pinned: bool = Field(default=False, description="Pin note to top of list")


class NoteUpdate(BaseModel):
    """Payload to modify an existing study note."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=200)
    content: str | None = Field(default=None, min_length=5)
    cheat_sheet: str | None = None
    tags: list[str] | None = None
    is_pinned: bool | None = None


class NoteResponse(BaseModel):
    """Detailed response for a single study note."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    lesson_id: str | None
    course_id: str | None
    title: str
    content: str
    cheat_sheet: str | None
    tags: list[str]
    is_pinned: bool
    is_ai_generated: bool
    created_at: datetime
    updated_at: datetime


class NoteSummaryResponse(BaseModel):
    """Lightweight study note summary for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    lesson_id: str | None
    course_id: str | None
    title: str
    tags: list[str]
    is_pinned: bool
    is_ai_generated: bool
    created_at: datetime
    updated_at: datetime


class NoteExportResponse(BaseModel):
    """Exportable raw markdown document format."""

    id: str
    title: str
    markdown_content: str
    exported_at: datetime
