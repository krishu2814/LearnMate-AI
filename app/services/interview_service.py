from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts.interview_prompts import (
    build_interview_question_prompt,
    build_interview_summary_eval_prompt,
    build_interview_turn_eval_prompt,
)
from app.ai.providers.gemini import GeminiProvider
from app.core.exceptions import BadRequestException, NotFoundException
from app.models.interview import (
    InterviewSession,
    InterviewStatus,
    InterviewTurn,
    InterviewVerdict,
)
from app.repositories.interview_repo import InterviewRepository
from app.schemas.interview import (
    InterviewCreateRequest,
    InterviewReportResponse,
    InterviewSessionDetailResponse,
    InterviewSessionSummaryResponse,
    InterviewSubmitAnswerRequest,
    InterviewTurnResponse,
)


class InterviewService:
    """Business logic for interactive mock interviews, turn-by-turn evaluations, and synthesis."""

    def __init__(self, db: AsyncSession, ai_provider: GeminiProvider | None = None):
        self.db = db
        self.repo = InterviewRepository(db)
        self.ai = ai_provider or GeminiProvider()

    async def start_interview(
        self,
        user_id: str,
        payload: InterviewCreateRequest,
    ) -> InterviewSessionDetailResponse:
        """Start a new mock interview session and formulate the initial question."""
        title = f"{payload.target_role} Mock Interview: {payload.topic}"

        session = InterviewSession(
            user_id=user_id,
            title=title,
            target_role=payload.target_role,
            topic=payload.topic,
            difficulty=payload.difficulty,
            persona=payload.persona,
            status=InterviewStatus.IN_PROGRESS,
            total_questions=payload.total_questions,
            current_question_index=0,
        )
        await self.repo.create_session(session)

        # Generate opening question (Round 0)
        q_prompt = build_interview_question_prompt(
            target_role=payload.target_role,
            topic=payload.topic,
            difficulty=payload.difficulty,
            persona=payload.persona,
            question_index=0,
            total_questions=payload.total_questions,
            previous_turns=None,
        )
        q_payload = await self.ai.generate_interview_question(
            prompt=q_prompt,
            target_role=payload.target_role,
            topic=payload.topic,
            question_index=0,
        )

        first_turn = InterviewTurn(
            session_id=session.id,
            turn_index=0,
            interviewer_question=q_payload.question,
            question_focus=q_payload.question_focus,
        )
        await self.repo.create_turn(first_turn)

        await self.db.commit()
        await self.db.refresh(session)

        return InterviewSessionDetailResponse.model_validate(session)

    async def submit_turn_answer(
        self,
        user_id: str,
        session_id: str,
        payload: InterviewSubmitAnswerRequest,
    ) -> InterviewSessionDetailResponse:
        """Submit an answer to the current active turn, grade it, and advance or finalize session."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Interview session '{session_id}' not found")

        if session.status != InterviewStatus.IN_PROGRESS:
            raise BadRequestException(
                f"Cannot submit answers to an interview in status '{session.status.value}'"
            )

        active_turn = await self.repo.get_turn_by_session_and_index(
            session_id=session.id,
            turn_index=session.current_question_index,
        )
        if not active_turn:
            raise NotFoundException(
                f"Active turn index {session.current_question_index} not found for interview '{session_id}'"
            )

        # Evaluate candidate's response
        eval_prompt = build_interview_turn_eval_prompt(
            question=active_turn.interviewer_question,
            user_answer=payload.user_answer,
            target_role=session.target_role,
            topic=session.topic,
            difficulty=session.difficulty,
            persona=session.persona,
        )
        eval_result = await self.ai.evaluate_interview_turn(
            prompt=eval_prompt,
            question=active_turn.interviewer_question,
            user_answer=payload.user_answer,
        )

        active_turn.user_answer = payload.user_answer
        active_turn.feedback = eval_result.feedback
        active_turn.score = eval_result.score
        active_turn.ideal_answer = eval_result.ideal_answer
        active_turn.key_points_covered = eval_result.key_points_covered
        active_turn.key_points_missed = eval_result.key_points_missed
        active_turn.answered_at = datetime.now(UTC)

        # Determine next step: Advance to next question OR finalize interview
        if session.current_question_index + 1 < session.total_questions:
            next_index = session.current_question_index + 1
            session.current_question_index = next_index

            # Build history for context
            previous_turns = [
                {
                    "question": t.interviewer_question,
                    "answer": t.user_answer or "",
                }
                for t in session.turns
                if t.user_answer is not None
            ]

            next_q_prompt = build_interview_question_prompt(
                target_role=session.target_role,
                topic=session.topic,
                difficulty=session.difficulty,
                persona=session.persona,
                question_index=next_index,
                total_questions=session.total_questions,
                previous_turns=previous_turns,
            )
            next_q_payload = await self.ai.generate_interview_question(
                prompt=next_q_prompt,
                target_role=session.target_role,
                topic=session.topic,
                question_index=next_index,
            )

            next_turn = InterviewTurn(
                session_id=session.id,
                turn_index=next_index,
                interviewer_question=next_q_payload.question,
                question_focus=next_q_payload.question_focus,
            )
            await self.repo.create_turn(next_turn)

        else:
            # Interview rounds completed: Synthesize holistic evaluation
            history_data: list[dict[str, str | float]] = []
            turn_scores: list[float] = []

            for t in sorted(session.turns, key=lambda x: x.turn_index):
                score_val = t.score if t.score is not None else 0.0
                turn_scores.append(score_val)
                history_data.append(
                    {
                        "question": t.interviewer_question,
                        "answer": t.user_answer or "",
                        "score": score_val,
                        "feedback": t.feedback or "",
                    }
                )

            summary_prompt = build_interview_summary_eval_prompt(
                target_role=session.target_role,
                topic=session.topic,
                difficulty=session.difficulty,
                persona=session.persona,
                turns_history=history_data,
            )
            summary_payload = await self.ai.synthesize_interview_summary(
                prompt=summary_prompt,
                target_role=session.target_role,
                topic=session.topic,
                turn_scores=turn_scores,
            )

            # Map verdict string safely to enum
            verdict_val = summary_payload.verdict.strip().lower()
            try:
                verdict_enum = InterviewVerdict(verdict_val)
            except ValueError:
                verdict_enum = (
                    InterviewVerdict.STRONG_HIRE
                    if summary_payload.overall_score >= 85
                    else (
                        InterviewVerdict.HIRE
                        if summary_payload.overall_score >= 75
                        else (
                            InterviewVerdict.LEAN_HIRE
                            if summary_payload.overall_score >= 65
                            else InterviewVerdict.NO_HIRE
                        )
                    )
                )

            session.overall_score = summary_payload.overall_score
            session.technical_score = summary_payload.technical_score
            session.communication_score = summary_payload.communication_score
            session.problem_solving_score = summary_payload.problem_solving_score
            session.verdict = verdict_enum
            session.summary_feedback = summary_payload.summary_feedback
            session.strengths = summary_payload.strengths
            session.improvements = summary_payload.improvements
            session.recommended_topics = summary_payload.recommended_topics
            session.status = InterviewStatus.COMPLETED
            session.completed_at = datetime.now(UTC)

            # Gamification: Award XP for completing an interview (+25 base, +up to 50 performance bonus)
            earned_xp = 25 + int((session.overall_score / 100.0) * 50)
            from app.services.gamification_service import GamificationService

            await GamificationService(self.db).award_xp(user_id=user_id, amount=earned_xp)

        await self.db.commit()
        await self.db.refresh(session)

        return InterviewSessionDetailResponse.model_validate(session)

    async def get_interview(
        self,
        user_id: str,
        session_id: str,
    ) -> InterviewSessionDetailResponse:
        """Fetch interview session with verified row-level ownership."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Interview session '{session_id}' not found")
        return InterviewSessionDetailResponse.model_validate(session)

    async def list_interviews(
        self,
        user_id: str,
        status: InterviewStatus | None = None,
        topic: str | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> list[InterviewSessionSummaryResponse]:
        """List user's mock interview sessions with pagination."""
        skip = (page - 1) * per_page
        sessions, _ = await self.repo.list_sessions_by_user(
            user_id=user_id,
            status=status,
            topic=topic,
            skip=skip,
            limit=per_page,
        )
        return [InterviewSessionSummaryResponse.model_validate(s) for s in sessions]

    async def abandon_interview(
        self,
        user_id: str,
        session_id: str,
    ) -> InterviewSessionDetailResponse:
        """Abandon an ongoing interview session."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Interview session '{session_id}' not found")

        if session.status == InterviewStatus.COMPLETED:
            raise BadRequestException("Cannot abandon an already completed interview")

        session.status = InterviewStatus.ABANDONED
        await self.db.commit()
        await self.db.refresh(session)
        return InterviewSessionDetailResponse.model_validate(session)

    async def get_interview_report(
        self,
        user_id: str,
        session_id: str,
    ) -> InterviewReportResponse:
        """Generate a structured interview evaluation report and scorecard."""
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Interview session '{session_id}' not found")

        turns_response = [
            InterviewTurnResponse.model_validate(t)
            for t in sorted(session.turns, key=lambda x: x.turn_index)
        ]

        return InterviewReportResponse(
            session_id=session.id,
            title=session.title,
            target_role=session.target_role,
            topic=session.topic,
            difficulty=session.difficulty,
            status=session.status,
            overall_score=session.overall_score,
            technical_score=session.technical_score,
            communication_score=session.communication_score,
            problem_solving_score=session.problem_solving_score,
            verdict=session.verdict,
            summary_feedback=session.summary_feedback,
            strengths=session.strengths,
            improvements=session.improvements,
            recommended_topics=session.recommended_topics,
            total_turns=len(session.turns),
            completed_at=session.completed_at,
            turns=turns_response,
        )
