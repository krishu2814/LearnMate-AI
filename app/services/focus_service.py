from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts.focus_prompts import build_focus_debrief_prompt
from app.ai.providers.gemini import GeminiProvider
from app.core.exceptions import BadRequestException, NotFoundException
from app.models.focus import (
    FocusDistractionLog,
    FocusSession,
    FocusSessionStatus,
)
from app.repositories.focus_repo import FocusRepository
from app.repositories.learning_repo import LearningRepository
from app.schemas.focus import (
    FocusAnalyticsResponse,
    FocusDistractionCreate,
    FocusDistractionResponse,
    FocusSessionCompleteRequest,
    FocusSessionCreate,
    FocusSessionResponse,
    FocusSessionSummaryResponse,
)


class FocusService:
    """Business logic for Pomodoro & deep work sessions, distraction logging, and AI debrief."""

    def __init__(self, db: AsyncSession, ai_provider: GeminiProvider | None = None):
        self.db = db
        self.repo = FocusRepository(db)
        self.learning_repo = LearningRepository(db)
        self.ai = ai_provider or GeminiProvider()

    async def start_session(
        self,
        user_id: str,
        payload: FocusSessionCreate,
    ) -> FocusSessionResponse:
        """Start a new focus session after verifying no existing session is actively running."""
        active = await self.repo.get_active_session_by_user(user_id)
        if active:
            raise BadRequestException(
                f"Active focus session '{active.title}' ({active.status.value}) is already in progress. "
                "Complete or abandon it before starting a new session."
            )

        if payload.lesson_id:
            lesson = await self.learning_repo.get_lesson_by_id(payload.lesson_id)
            if not lesson:
                raise NotFoundException(f"Lesson '{payload.lesson_id}' not found")
        if payload.course_id:
            course = await self.learning_repo.get_course_by_id(payload.course_id)
            if not course:
                raise NotFoundException(f"Course '{payload.course_id}' not found")

        session = FocusSession(
            user_id=user_id,
            title=payload.title,
            topic=payload.topic,
            session_type=payload.session_type,
            status=FocusSessionStatus.ACTIVE,
            target_duration_minutes=payload.target_duration_minutes,
            lesson_id=payload.lesson_id,
            course_id=payload.course_id,
            started_at=datetime.now(UTC),
        )
        await self.repo.create_session(session)
        await self.db.commit()
        await self.db.refresh(session)
        return FocusSessionResponse.model_validate(session)

    async def get_active_session(self, user_id: str) -> FocusSessionResponse | None:
        """Retrieve learner's currently active or paused focus session, if one exists."""
        session = await self.repo.get_active_session_by_user(user_id)
        if not session:
            return None
        return FocusSessionResponse.model_validate(session)

    async def get_session(self, user_id: str, session_id: str) -> FocusSessionResponse:
        """Fetch focus session by ID with row-level ownership validation."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Focus session '{session_id}' not found")
        return FocusSessionResponse.model_validate(session)

    async def pause_session(self, user_id: str, session_id: str) -> FocusSessionResponse:
        """Pause an ongoing active focus session."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Focus session '{session_id}' not found")

        if session.status != FocusSessionStatus.ACTIVE:
            raise BadRequestException(
                f"Cannot pause a focus session in status '{session.status.value}'"
            )

        session.status = FocusSessionStatus.PAUSED
        session.paused_at = datetime.now(UTC)
        await self.db.commit()
        await self.db.refresh(session)
        return FocusSessionResponse.model_validate(session)

    async def resume_session(self, user_id: str, session_id: str) -> FocusSessionResponse:
        """Resume a paused focus session."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Focus session '{session_id}' not found")

        if session.status != FocusSessionStatus.PAUSED:
            raise BadRequestException(
                f"Cannot resume a focus session in status '{session.status.value}'"
            )

        session.status = FocusSessionStatus.ACTIVE
        session.resumed_at = datetime.now(UTC)
        await self.db.commit()
        await self.db.refresh(session)
        return FocusSessionResponse.model_validate(session)

    async def log_distraction(
        self,
        user_id: str,
        session_id: str,
        payload: FocusDistractionCreate,
    ) -> FocusDistractionResponse:
        """Record an interruption during an active or paused focus session."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Focus session '{session_id}' not found")

        if session.status not in (FocusSessionStatus.ACTIVE, FocusSessionStatus.PAUSED):
            raise BadRequestException(
                f"Cannot log distractions for a session in status '{session.status.value}'"
            )

        distraction = FocusDistractionLog(
            session_id=session.id,
            description=payload.description,
            logged_at=datetime.now(UTC),
        )
        await self.repo.create_distraction_log(distraction)

        session.distraction_count += 1
        await self.db.commit()
        await self.db.refresh(distraction)
        return FocusDistractionResponse.model_validate(distraction)

    async def complete_session(
        self,
        user_id: str,
        session_id: str,
        payload: FocusSessionCompleteRequest,
    ) -> FocusSessionResponse:
        """Finalize a focus session, record ratings/notes, generate AI debrief, and award XP."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Focus session '{session_id}' not found")

        if session.status not in (FocusSessionStatus.ACTIVE, FocusSessionStatus.PAUSED):
            raise BadRequestException(
                f"Cannot complete a session that is already '{session.status.value}'"
            )

        now = datetime.now(UTC)
        if payload.actual_duration_minutes is not None:
            actual_duration = payload.actual_duration_minutes
        else:
            started = session.started_at
            if started.tzinfo is None:
                started = started.replace(tzinfo=UTC)
            elapsed_seconds = max(60, int((now - started).total_seconds()))
            actual_duration = max(1, elapsed_seconds // 60)

        session.actual_duration_minutes = actual_duration
        session.focus_rating = payload.focus_rating
        session.user_notes = payload.user_notes
        session.status = FocusSessionStatus.COMPLETED
        session.completed_at = now

        # Generate AI Debrief analysis
        distraction_texts = [d.description for d in session.distractions]
        prompt = build_focus_debrief_prompt(
            title=session.title,
            topic=session.topic,
            session_type=session.session_type,
            target_duration_minutes=session.target_duration_minutes,
            actual_duration_minutes=actual_duration,
            distraction_count=session.distraction_count,
            focus_rating=payload.focus_rating,
            user_notes=payload.user_notes,
            distraction_descriptions=distraction_texts,
        )

        debrief = await self.ai.synthesize_focus_debrief(
            prompt=prompt,
            topic=session.topic,
            focus_rating=payload.focus_rating,
            actual_duration_minutes=actual_duration,
            distraction_count=session.distraction_count,
            user_notes=payload.user_notes,
        )

        session.ai_accomplishments_summary = debrief.accomplishments_summary
        session.ai_efficiency_score = debrief.efficiency_score
        session.ai_cognitive_load = debrief.cognitive_load
        session.ai_retention_advice = debrief.retention_advice
        session.ai_recommended_next_action = debrief.recommended_next_action

        # Gamification: Award XP (+15 base + up to 15 rating bonus)
        earned_xp = 15 + (payload.focus_rating * 3)
        from app.services.gamification_service import GamificationService

        await GamificationService(self.db).award_xp(user_id=user_id, amount=earned_xp)

        await self.db.commit()
        await self.db.refresh(session)
        return FocusSessionResponse.model_validate(session)

    async def abandon_session(self, user_id: str, session_id: str) -> FocusSessionResponse:
        """Abandon an ongoing active or paused focus session."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Focus session '{session_id}' not found")

        if session.status == FocusSessionStatus.COMPLETED:
            raise BadRequestException("Cannot abandon an already completed focus session")

        session.status = FocusSessionStatus.ABANDONED
        await self.db.commit()
        await self.db.refresh(session)
        return FocusSessionResponse.model_validate(session)

    async def list_sessions(
        self,
        user_id: str,
        status: FocusSessionStatus | None = None,
        topic: str | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> list[FocusSessionSummaryResponse]:
        """List learner focus sessions with pagination."""
        skip = (page - 1) * per_page
        sessions, _ = await self.repo.list_sessions_by_user(
            user_id=user_id,
            status=status,
            topic=topic,
            skip=skip,
            limit=per_page,
        )
        return [FocusSessionSummaryResponse.model_validate(s) for s in sessions]

    async def get_analytics(self, user_id: str) -> FocusAnalyticsResponse:
        """Retrieve aggregated productivity metrics for the learner."""
        metrics = await self.repo.get_analytics_by_user(user_id)
        return FocusAnalyticsResponse.model_validate(metrics)
