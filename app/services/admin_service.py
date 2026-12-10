from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache_delete, cache_delete_pattern
from app.core.exceptions import ConflictException, NotFoundException
from app.models.course import Course, Lesson, Module
from app.models.gamification import Badge
from app.models.quiz import Quiz, QuizQuestion
from app.repositories.admin_repo import AdminRepository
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
from app.schemas.quiz import QuizDetailResponse, QuizQuestionDetailResponse


class AdminService:
    """Privileged business logic for curriculum authoring, quiz publishing, badges, and stats."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = AdminRepository(db)

    @staticmethod
    async def _invalidate_catalog_cache(course_id: str | None = None) -> None:
        await cache_delete_pattern("cache:courses:*")
        if course_id:
            await cache_delete(f"cache:course:{course_id}")

    # --- Platform Telemetry ---

    async def get_platform_stats(self) -> AdminPlatformStatsResponse:
        stats = await self.repo.get_platform_stats()
        return AdminPlatformStatsResponse.model_validate(stats)

    # --- Courses ---

    async def list_all_courses(self) -> list[CourseResponse]:
        courses = await self.repo.list_all_courses()
        return [CourseResponse.model_validate(c) for c in courses]

    async def create_course(
        self,
        admin_user_id: str,
        payload: AdminCourseCreate,
    ) -> CourseDetailResponse:
        course = Course(
            title=payload.title,
            description=payload.description,
            subject_tag=payload.subject_tag,
            difficulty=payload.difficulty,
            owner_id=admin_user_id,
            is_published=payload.is_published,
        )
        await self.repo.create_course(course)
        await self.db.commit()
        await self._invalidate_catalog_cache(course.id)

        refreshed = await self.repo.get_course_by_id(course.id)
        assert refreshed is not None
        return CourseDetailResponse.model_validate(refreshed)

    async def update_course(
        self,
        course_id: str,
        payload: AdminCourseUpdate,
    ) -> CourseDetailResponse:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise NotFoundException(f"Course '{course_id}' not found")

        if payload.title is not None:
            course.title = payload.title
        if payload.description is not None:
            course.description = payload.description
        if payload.subject_tag is not None:
            course.subject_tag = payload.subject_tag
        if payload.difficulty is not None:
            course.difficulty = payload.difficulty
        if payload.is_published is not None:
            course.is_published = payload.is_published

        await self.db.commit()
        await self._invalidate_catalog_cache(course.id)

        refreshed = await self.repo.get_course_by_id(course.id)
        assert refreshed is not None
        return CourseDetailResponse.model_validate(refreshed)

    async def delete_course(self, course_id: str) -> None:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise NotFoundException(f"Course '{course_id}' not found")

        await self.repo.delete_course(course_id)
        await self.db.commit()
        await self._invalidate_catalog_cache(course_id)

    # --- Modules ---

    async def create_module(
        self,
        course_id: str,
        payload: AdminModuleCreate,
    ) -> ModuleResponse:
        course = await self.repo.get_course_by_id(course_id)
        if not course:
            raise NotFoundException(f"Course '{course_id}' not found")

        module = Module(
            course_id=course.id,
            title=payload.title,
            position=payload.position,
            summary=payload.summary,
        )
        await self.repo.create_module(module)
        await self.db.commit()
        await self._invalidate_catalog_cache(course.id)

        refreshed = await self.repo.get_module_by_id(module.id)
        assert refreshed is not None
        return ModuleResponse.model_validate(refreshed)

    async def update_module(
        self,
        module_id: str,
        payload: AdminModuleUpdate,
    ) -> ModuleResponse:
        module = await self.repo.get_module_by_id(module_id)
        if not module:
            raise NotFoundException(f"Module '{module_id}' not found")

        if payload.title is not None:
            module.title = payload.title
        if payload.position is not None:
            module.position = payload.position
        if payload.summary is not None:
            module.summary = payload.summary

        await self.db.commit()
        await self._invalidate_catalog_cache(module.course_id)

        refreshed = await self.repo.get_module_by_id(module.id)
        assert refreshed is not None
        return ModuleResponse.model_validate(refreshed)

    async def delete_module(self, module_id: str) -> None:
        module = await self.repo.get_module_by_id(module_id)
        if not module:
            raise NotFoundException(f"Module '{module_id}' not found")

        course_id = module.course_id
        await self.repo.delete_module(module_id)
        await self.db.commit()
        await self._invalidate_catalog_cache(course_id)

    # --- Lessons ---

    async def create_lesson(
        self,
        module_id: str,
        payload: AdminLessonCreate,
    ) -> LessonDetailResponse:
        module = await self.repo.get_module_by_id(module_id)
        if not module:
            raise NotFoundException(f"Module '{module_id}' not found")

        lesson = Lesson(
            module_id=module.id,
            title=payload.title,
            content=payload.content,
            estimated_minutes=payload.estimated_minutes,
            position=payload.position,
        )
        await self.repo.create_lesson(lesson)
        await self.db.commit()
        await self.db.refresh(lesson)
        await self._invalidate_catalog_cache(module.course_id)
        return LessonDetailResponse.model_validate(lesson)

    async def update_lesson(
        self,
        lesson_id: str,
        payload: AdminLessonUpdate,
    ) -> LessonDetailResponse:
        lesson = await self.repo.get_lesson_by_id(lesson_id)
        if not lesson:
            raise NotFoundException(f"Lesson '{lesson_id}' not found")

        if payload.title is not None:
            lesson.title = payload.title
        if payload.content is not None:
            lesson.content = payload.content
        if payload.estimated_minutes is not None:
            lesson.estimated_minutes = payload.estimated_minutes
        if payload.position is not None:
            lesson.position = payload.position

        module = await self.repo.get_module_by_id(lesson.module_id)
        course_id = module.course_id if module else None

        await self.db.commit()
        await self.db.refresh(lesson)
        await self._invalidate_catalog_cache(course_id)
        return LessonDetailResponse.model_validate(lesson)

    async def delete_lesson(self, lesson_id: str) -> None:
        lesson = await self.repo.get_lesson_by_id(lesson_id)
        if not lesson:
            raise NotFoundException(f"Lesson '{lesson_id}' not found")

        module = await self.repo.get_module_by_id(lesson.module_id)
        course_id = module.course_id if module else None

        await self.repo.delete_lesson(lesson_id)
        await self.db.commit()
        await self._invalidate_catalog_cache(course_id)

    # --- Quizzes & Questions ---

    async def create_quiz(
        self,
        admin_user_id: str,
        payload: AdminQuizCreate,
    ) -> QuizDetailResponse:
        if payload.lesson_id:
            lesson = await self.repo.get_lesson_by_id(payload.lesson_id)
            if not lesson:
                raise NotFoundException(f"Lesson '{payload.lesson_id}' not found")

        quiz = Quiz(
            title=payload.title,
            topic=payload.topic,
            difficulty=payload.difficulty,
            user_id=admin_user_id,
            lesson_id=payload.lesson_id,
            question_count=len(payload.questions),
        )
        await self.repo.create_quiz(quiz)

        for idx, q_in in enumerate(payload.questions, start=1):
            question = QuizQuestion(
                quiz_id=quiz.id,
                question=q_in.question,
                question_type=q_in.question_type,
                options=q_in.options,
                correct_answer=q_in.correct_answer,
                explanation=q_in.explanation,
                topic_tag=q_in.topic_tag or payload.topic,
                position=q_in.position or idx,
            )
            await self.repo.add_question(question)

        await self.db.commit()
        refreshed = await self.repo.get_quiz_by_id(quiz.id)
        assert refreshed is not None
        return QuizDetailResponse.model_validate(refreshed)

    async def add_quiz_question(
        self,
        quiz_id: str,
        payload: AdminQuizQuestionCreate,
    ) -> QuizQuestionDetailResponse:
        quiz = await self.repo.get_quiz_by_id(quiz_id)
        if not quiz:
            raise NotFoundException(f"Quiz '{quiz_id}' not found")

        question = QuizQuestion(
            quiz_id=quiz.id,
            question=payload.question,
            question_type=payload.question_type,
            options=payload.options,
            correct_answer=payload.correct_answer,
            explanation=payload.explanation,
            topic_tag=payload.topic_tag or quiz.topic,
            position=payload.position,
        )
        await self.repo.add_question(question)
        quiz.question_count += 1

        await self.db.commit()
        await self.db.refresh(question)
        return QuizQuestionDetailResponse.model_validate(question)

    async def delete_quiz(self, quiz_id: str) -> None:
        quiz = await self.repo.get_quiz_by_id(quiz_id)
        if not quiz:
            raise NotFoundException(f"Quiz '{quiz_id}' not found")

        await self.repo.delete_quiz(quiz_id)
        await self.db.commit()

    # --- Badges ---

    async def create_badge(self, payload: AdminBadgeCreate) -> AdminBadgeResponse:
        existing = await self.repo.get_badge_by_id(payload.id)
        if existing:
            raise ConflictException(f"Badge '{payload.id}' already exists")

        badge = Badge(
            id=payload.id,
            name=payload.name,
            description=payload.description,
            icon=payload.icon,
            xp_reward=payload.xp_reward,
            criteria_type=payload.criteria_type,
            criteria_threshold=payload.criteria_threshold,
        )
        await self.repo.create_badge(badge)
        await self.db.commit()
        await self.db.refresh(badge)
        return AdminBadgeResponse.model_validate(badge)

    async def delete_badge(self, badge_id: str) -> None:
        existing = await self.repo.get_badge_by_id(badge_id)
        if not existing:
            raise NotFoundException(f"Badge '{badge_id}' not found")

        await self.repo.delete_badge(badge_id)
        await self.db.commit()
