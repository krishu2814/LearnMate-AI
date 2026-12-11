from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.dependencies import get_current_active_superuser
from app.models.user import User
from app.schemas.admin import (
    AdminBadgeCreate,
    AdminBadgeResponse,
    AdminCourseCreate,
    AdminCourseUpdate,
    AdminLessonCreate,
    AdminLessonUpdate,
    AdminModuleCreate,
    AdminModuleUpdate,
    AdminPlatformStatsResponse,
    AdminQuizCreate,
    AdminQuizQuestionCreate,
)
from app.schemas.course import (
    CourseDetailResponse,
    CourseResponse,
    LessonDetailResponse,
    ModuleResponse,
)
from app.schemas.notification import WorkerDigestRunResponse
from app.schemas.quiz import QuizDetailResponse, QuizQuestionDetailResponse
from app.services.admin_service import AdminService
from app.workers.tasks.maintenance import run_all_maintenance_tasks

router = APIRouter(
    prefix="/admin",
    tags=["Admin & Instructor Content Authoring"],
    dependencies=[Depends(get_current_active_superuser)],
)


@router.get(
    "/stats",
    response_model=AdminPlatformStatsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get system-wide platform statistics",
)
async def get_platform_stats(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminPlatformStatsResponse:
    """Retrieve aggregate user, course, quiz, badge, community, and focus metrics."""
    service = AdminService(db)
    return await service.get_platform_stats()


# --- Course Authoring ---


@router.get(
    "/courses",
    response_model=list[CourseResponse],
    status_code=status.HTTP_200_OK,
    summary="List all courses including unpublished drafts",
)
async def list_all_courses(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[CourseResponse]:
    """Retrieve all courses regardless of published state for editorial review."""
    service = AdminService(db)
    return await service.list_all_courses()


@router.post(
    "/courses",
    response_model=CourseDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new curriculum course",
)
async def create_course(
    payload: AdminCourseCreate,
    admin_user: Annotated[User, Depends(get_current_active_superuser)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseDetailResponse:
    """Create a course and automatically invalidate Redis catalog cache."""
    service = AdminService(db)
    return await service.create_course(admin_user_id=admin_user.id, payload=payload)


@router.patch(
    "/courses/{course_id}",
    response_model=CourseDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Update or publish/unpublish a course",
)
async def update_course(
    course_id: str,
    payload: AdminCourseUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseDetailResponse:
    """Update course metadata or visibility and invalidate catalog cache."""
    service = AdminService(db)
    return await service.update_course(course_id=course_id, payload=payload)


@router.delete(
    "/courses/{course_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a course and cascade its modules/lessons",
)
async def delete_course(
    course_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a course and clear catalog cache entries."""
    service = AdminService(db)
    await service.delete_course(course_id=course_id)


# --- Module Authoring ---


@router.post(
    "/courses/{course_id}/modules",
    response_model=ModuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a module to a course",
)
async def create_module(
    course_id: str,
    payload: AdminModuleCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ModuleResponse:
    """Create a module inside a course and refresh course cache."""
    service = AdminService(db)
    return await service.create_module(course_id=course_id, payload=payload)


@router.patch(
    "/modules/{module_id}",
    response_model=ModuleResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a course module",
)
async def update_module(
    module_id: str,
    payload: AdminModuleUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ModuleResponse:
    """Update module title, ordering position, or summary."""
    service = AdminService(db)
    return await service.update_module(module_id=module_id, payload=payload)


@router.delete(
    "/modules/{module_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a course module",
)
async def delete_module(
    module_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a module and cascade its child lessons."""
    service = AdminService(db)
    await service.delete_module(module_id=module_id)


# --- Lesson Authoring ---


@router.post(
    "/modules/{module_id}/lessons",
    response_model=LessonDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a lesson to a module",
)
async def create_lesson(
    module_id: str,
    payload: AdminLessonCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LessonDetailResponse:
    """Author a new Markdown/text lesson inside a module."""
    service = AdminService(db)
    return await service.create_lesson(module_id=module_id, payload=payload)


@router.patch(
    "/lessons/{lesson_id}",
    response_model=LessonDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Update lesson content or metadata",
)
async def update_lesson(
    lesson_id: str,
    payload: AdminLessonUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LessonDetailResponse:
    """Edit lesson markdown body, title, estimated duration, or position."""
    service = AdminService(db)
    return await service.update_lesson(lesson_id=lesson_id, payload=payload)


@router.delete(
    "/lessons/{lesson_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a lesson",
)
async def delete_lesson(
    lesson_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a lesson and clear parent course cache."""
    service = AdminService(db)
    await service.delete_lesson(lesson_id=lesson_id)


# --- Quiz & Question Authoring ---


@router.post(
    "/quizzes",
    response_model=QuizDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Publish an official catalog assessment quiz",
)
async def create_quiz(
    payload: AdminQuizCreate,
    admin_user: Annotated[User, Depends(get_current_active_superuser)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QuizDetailResponse:
    """Create a catalog quiz along with initial ordered questions."""
    service = AdminService(db)
    return await service.create_quiz(admin_user_id=admin_user.id, payload=payload)


@router.post(
    "/quizzes/{quiz_id}/questions",
    response_model=QuizQuestionDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Append a question to a quiz",
)
async def add_quiz_question(
    quiz_id: str,
    payload: AdminQuizQuestionCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QuizQuestionDetailResponse:
    """Add a question to an existing catalog quiz and increment `question_count`."""
    service = AdminService(db)
    return await service.add_quiz_question(quiz_id=quiz_id, payload=payload)


@router.delete(
    "/quizzes/{quiz_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a quiz",
)
async def delete_quiz(
    quiz_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Permanently delete a quiz and cascade its questions/attempts."""
    service = AdminService(db)
    await service.delete_quiz(quiz_id=quiz_id)


# --- Badge Management ---


@router.post(
    "/badges",
    response_model=AdminBadgeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new achievement badge",
)
async def create_badge(
    payload: AdminBadgeCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminBadgeResponse:
    """Create a custom achievement badge in the gamification catalog."""
    service = AdminService(db)
    return await service.create_badge(payload=payload)


@router.delete(
    "/badges/{badge_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an achievement badge",
)
async def delete_badge(
    badge_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete an achievement badge from the system."""
    service = AdminService(db)
    await service.delete_badge(badge_id=badge_id)


# --- Background Workers ---


@router.post(
    "/workers/run-maintenance",
    response_model=WorkerDigestRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute platform background maintenance & reminder workers",
)
async def run_maintenance_worker(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkerDigestRunResponse:
    """
    Manually execute scheduled background worker jobs:
    prune expired refresh tokens, dispatch due SRS review reminders,
    and alert learners whose daily streaks are at risk.
    """
    return await run_all_maintenance_tasks(db)
