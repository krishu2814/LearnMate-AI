from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.course import Course, Lesson, Module
from app.models.discussion import DiscussionThread
from app.models.focus import FocusSession, FocusSessionStatus
from app.models.gamification import Badge
from app.models.quiz import Quiz, QuizQuestion
from app.models.user import User


class AdminRepository:
    """Repository handling privileged catalog authoring and system telemetry queries."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # --- Courses ---

    async def list_all_courses(self) -> Sequence[Course]:
        stmt = select(Course).order_by(Course.created_at.desc())
        return (await self.db.execute(stmt)).scalars().all()

    async def get_course_by_id(self, course_id: str) -> Course | None:
        stmt = (
            select(Course)
            .where(Course.id == course_id)
            .options(selectinload(Course.modules).selectinload(Module.lessons))
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_course(self, course: Course) -> Course:
        self.db.add(course)
        await self.db.flush()
        return course

    async def delete_course(self, course_id: str) -> None:
        await self.db.execute(delete(Course).where(Course.id == course_id))
        await self.db.flush()

    # --- Modules ---

    async def get_module_by_id(self, module_id: str) -> Module | None:
        stmt = select(Module).where(Module.id == module_id).options(selectinload(Module.lessons))
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_module(self, module: Module) -> Module:
        self.db.add(module)
        await self.db.flush()
        return module

    async def delete_module(self, module_id: str) -> None:
        await self.db.execute(delete(Module).where(Module.id == module_id))
        await self.db.flush()

    # --- Lessons ---

    async def get_lesson_by_id(self, lesson_id: str) -> Lesson | None:
        stmt = select(Lesson).where(Lesson.id == lesson_id)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_lesson(self, lesson: Lesson) -> Lesson:
        self.db.add(lesson)
        await self.db.flush()
        return lesson

    async def delete_lesson(self, lesson_id: str) -> None:
        await self.db.execute(delete(Lesson).where(Lesson.id == lesson_id))
        await self.db.flush()

    # --- Quizzes ---

    async def get_quiz_by_id(self, quiz_id: str) -> Quiz | None:
        stmt = select(Quiz).where(Quiz.id == quiz_id).options(selectinload(Quiz.questions))
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_quiz(self, quiz: Quiz) -> Quiz:
        self.db.add(quiz)
        await self.db.flush()
        return quiz

    async def add_question(self, question: QuizQuestion) -> QuizQuestion:
        self.db.add(question)
        await self.db.flush()
        return question

    async def delete_quiz(self, quiz_id: str) -> None:
        await self.db.execute(delete(Quiz).where(Quiz.id == quiz_id))
        await self.db.flush()

    # --- Badges ---

    async def get_badge_by_id(self, badge_id: str) -> Badge | None:
        stmt = select(Badge).where(Badge.id == badge_id)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_badge(self, badge: Badge) -> Badge:
        self.db.add(badge)
        await self.db.flush()
        return badge

    async def delete_badge(self, badge_id: str) -> None:
        await self.db.execute(delete(Badge).where(Badge.id == badge_id))
        await self.db.flush()

    # --- Platform Telemetry ---

    async def get_platform_stats(self) -> dict[str, int]:
        total_users = int((await self.db.execute(select(func.count(User.id)))).scalar_one())
        active_users = int(
            (
                await self.db.execute(select(func.count(User.id)).where(User.is_active.is_(True)))
            ).scalar_one()
        )
        total_courses = int((await self.db.execute(select(func.count(Course.id)))).scalar_one())
        published_courses = int(
            (
                await self.db.execute(
                    select(func.count(Course.id)).where(Course.is_published.is_(True))
                )
            ).scalar_one()
        )
        total_lessons = int((await self.db.execute(select(func.count(Lesson.id)))).scalar_one())
        total_quizzes = int((await self.db.execute(select(func.count(Quiz.id)))).scalar_one())
        total_badges = int((await self.db.execute(select(func.count(Badge.id)))).scalar_one())
        total_threads = int(
            (await self.db.execute(select(func.count(DiscussionThread.id)))).scalar_one()
        )
        total_focus_minutes = int(
            (
                await self.db.execute(
                    select(func.coalesce(func.sum(FocusSession.actual_duration_minutes), 0)).where(
                        FocusSession.status == FocusSessionStatus.COMPLETED
                    )
                )
            ).scalar_one()
        )

        return {
            "total_users": total_users,
            "active_users": active_users,
            "total_courses": total_courses,
            "published_courses": published_courses,
            "total_lessons": total_lessons,
            "total_quizzes": total_quizzes,
            "total_badges": total_badges,
            "total_discussion_threads": total_threads,
            "total_focus_minutes_logged": total_focus_minutes,
        }
