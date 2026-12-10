from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.models.course import DifficultyLevel
from app.models.quiz import QuestionType

# --- Course, Module & Lesson Authoring ---


class AdminCourseCreate(BaseModel):
    """Payload to create a new catalog course."""

    title: Annotated[str, Field(min_length=3, max_length=200)]
    description: Annotated[str, Field(min_length=10, max_length=5000)]
    subject_tag: Annotated[str, Field(min_length=2, max_length=100)]
    difficulty: DifficultyLevel = DifficultyLevel.BEGINNER
    is_published: bool = True


class AdminCourseUpdate(BaseModel):
    """Payload to edit or publish/unpublish a catalog course."""

    title: Annotated[str | None, Field(default=None, min_length=3, max_length=200)]
    description: Annotated[str | None, Field(default=None, min_length=10, max_length=5000)]
    subject_tag: Annotated[str | None, Field(default=None, min_length=2, max_length=100)]
    difficulty: DifficultyLevel | None = None
    is_published: bool | None = None


class AdminModuleCreate(BaseModel):
    """Payload to add a curriculum module to an existing course."""

    title: Annotated[str, Field(min_length=2, max_length=200)]
    position: Annotated[int, Field(default=1, ge=1)]
    summary: Annotated[str | None, Field(default=None, max_length=2000)]


class AdminModuleUpdate(BaseModel):
    """Payload to update a curriculum module."""

    title: Annotated[str | None, Field(default=None, min_length=2, max_length=200)]
    position: Annotated[int | None, Field(default=None, ge=1)]
    summary: Annotated[str | None, Field(default=None, max_length=2000)]


class AdminLessonCreate(BaseModel):
    """Payload to add a lesson within a course module."""

    title: Annotated[str, Field(min_length=2, max_length=200)]
    content: Annotated[str, Field(min_length=10, max_length=50000)]
    estimated_minutes: Annotated[int, Field(default=15, ge=1, le=600)]
    position: Annotated[int, Field(default=1, ge=1)]


class AdminLessonUpdate(BaseModel):
    """Payload to edit a lesson's content, title, duration, or position."""

    title: Annotated[str | None, Field(default=None, min_length=2, max_length=200)]
    content: Annotated[str | None, Field(default=None, min_length=10, max_length=50000)]
    estimated_minutes: Annotated[int | None, Field(default=None, ge=1, le=600)]
    position: Annotated[int | None, Field(default=None, ge=1)]


# --- Quiz & Question Authoring ---


class AdminQuizQuestionCreate(BaseModel):
    """Single assessment question definition."""

    question: Annotated[str, Field(min_length=5, max_length=2000)]
    question_type: QuestionType = QuestionType.MCQ
    options: Annotated[list[str] | None, Field(default=None)]
    correct_answer: Annotated[str, Field(min_length=1, max_length=1000)]
    explanation: Annotated[str | None, Field(default=None, max_length=2000)]
    topic_tag: Annotated[str | None, Field(default=None, max_length=100)]
    position: Annotated[int, Field(default=1, ge=1)]


class AdminQuizCreate(BaseModel):
    """Payload to author a catalog assessment quiz with initial questions."""

    title: Annotated[str, Field(min_length=3, max_length=200)]
    topic: Annotated[str, Field(min_length=2, max_length=100)]
    difficulty: DifficultyLevel = DifficultyLevel.INTERMEDIATE
    lesson_id: Annotated[str | None, Field(default=None)]
    questions: Annotated[list[AdminQuizQuestionCreate], Field(default_factory=list)]


# --- Badge Authoring & Platform Analytics ---


class AdminBadgeCreate(BaseModel):
    """Payload to register a new gamification achievement badge."""

    id: Annotated[str, Field(min_length=2, max_length=50, pattern=r"^[a-z0-9_]+$")]
    name: Annotated[str, Field(min_length=2, max_length=100)]
    description: Annotated[str, Field(min_length=5, max_length=255)]
    icon: Annotated[str, Field(min_length=1, max_length=100, default="award")]
    xp_reward: Annotated[int, Field(default=50, ge=0, le=5000)]
    criteria_type: Annotated[str, Field(default="custom", min_length=2, max_length=50)]
    criteria_threshold: Annotated[int, Field(default=1, ge=1)]


class AdminBadgeResponse(BaseModel):
    """Registered badge metadata response."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    icon: str
    xp_reward: int
    criteria_type: str
    criteria_threshold: int
    created_at: datetime


class AdminPlatformStatsResponse(BaseModel):
    """System-wide operational metrics for administrators."""

    total_users: int
    active_users: int
    total_courses: int
    published_courses: int
    total_lessons: int
    total_quizzes: int
    total_badges: int
    total_discussion_threads: int
    total_focus_minutes_logged: int
