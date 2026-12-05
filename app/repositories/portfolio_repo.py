from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.code_submission import CodeSubmission
from app.models.focus import FocusSession, FocusSessionStatus
from app.models.interview import InterviewSession, InterviewStatus
from app.models.portfolio import PortfolioItem, ShowcaseType
from app.models.progress import LessonProgress, ProgressStatus
from app.models.quiz import Quiz, QuizAttempt
from app.schemas.portfolio import PortfolioEvidenceSummary


class PortfolioRepository:
    """Repository managing persistence and platform proof-of-work aggregation for portfolio showcases."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_item(self, item: PortfolioItem) -> PortfolioItem:
        """Persist a new portfolio item."""
        self.db.add(item)
        await self.db.flush()
        return item

    async def get_item_by_id(self, item_id: str) -> PortfolioItem | None:
        """Fetch portfolio item by primary ID."""
        stmt = select(PortfolioItem).where(PortfolioItem.id == item_id)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_items_by_user(
        self,
        user_id: str,
        showcase_type: ShowcaseType | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[Sequence[PortfolioItem], int]:
        """List user's generated portfolio showcases."""
        base_stmt = select(PortfolioItem).where(PortfolioItem.user_id == user_id)

        if showcase_type:
            base_stmt = base_stmt.where(PortfolioItem.showcase_type == showcase_type)

        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = (await self.db.execute(count_stmt)).scalar_one()

        paged_stmt = base_stmt.order_by(PortfolioItem.created_at.desc()).offset(skip).limit(limit)
        items = (await self.db.execute(paged_stmt)).scalars().all()
        return items, total

    async def delete_item(self, item_id: str) -> None:
        """Permanently delete a portfolio item."""
        await self.db.execute(delete(PortfolioItem).where(PortfolioItem.id == item_id))
        await self.db.flush()

    async def gather_learner_evidence(self, user_id: str) -> PortfolioEvidenceSummary:
        """Aggregate verified proof-of-work telemetry across all LearnMate modules."""
        # 1. Completed lessons
        lessons_stmt = select(func.count(LessonProgress.id)).where(
            LessonProgress.user_id == user_id,
            LessonProgress.status == ProgressStatus.COMPLETED,
        )
        completed_lessons = int((await self.db.execute(lessons_stmt)).scalar_one())

        # 2. Quiz attempts & avg score
        quiz_stmt = select(
            func.count(QuizAttempt.id).label("cnt"),
            func.coalesce(func.avg(QuizAttempt.score), 0.0).label("avg_score"),
        ).where(QuizAttempt.user_id == user_id)
        quiz_row = (await self.db.execute(quiz_stmt)).one()
        quizzes_attempted = int(quiz_row.cnt)
        avg_quiz_score = round(float(quiz_row.avg_score), 1)

        # 3. Passed code submissions
        code_stmt = select(func.count(CodeSubmission.id)).where(
            CodeSubmission.user_id == user_id,
            CodeSubmission.is_passed.is_(True),
        )
        code_passed = int((await self.db.execute(code_stmt)).scalar_one())

        # 4. Completed mock interviews
        interview_stmt = select(func.count(InterviewSession.id)).where(
            InterviewSession.user_id == user_id,
            InterviewSession.status == InterviewStatus.COMPLETED,
        )
        interviews_completed = int((await self.db.execute(interview_stmt)).scalar_one())

        # 5. Deep work focus minutes
        focus_stmt = select(func.coalesce(func.sum(FocusSession.actual_duration_minutes), 0)).where(
            FocusSession.user_id == user_id,
            FocusSession.status == FocusSessionStatus.COMPLETED,
        )
        deep_work_minutes = int((await self.db.execute(focus_stmt)).scalar_one())

        # 6. Collect distinct topics practiced across quizzes, focus sessions, and interviews
        quiz_topics_stmt = (
            select(Quiz.topic)
            .join(QuizAttempt, QuizAttempt.quiz_id == Quiz.id)
            .where(QuizAttempt.user_id == user_id)
            .distinct()
            .limit(5)
        )
        focus_topics_stmt = (
            select(FocusSession.topic).where(FocusSession.user_id == user_id).distinct().limit(5)
        )
        interview_topics_stmt = (
            select(InterviewSession.topic)
            .where(InterviewSession.user_id == user_id)
            .distinct()
            .limit(5)
        )

        topics_set: list[str] = []
        for stmt in (quiz_topics_stmt, focus_topics_stmt, interview_topics_stmt):
            for t in (await self.db.execute(stmt)).scalars().all():
                if t and t not in topics_set:
                    topics_set.append(t)

        return PortfolioEvidenceSummary(
            completed_lessons_count=completed_lessons,
            quizzes_attempted_count=quizzes_attempted,
            average_quiz_score=avg_quiz_score,
            code_submissions_passed=code_passed,
            mock_interviews_completed=interviews_completed,
            deep_work_minutes=deep_work_minutes,
            top_topics=topics_set[:6],
        )
