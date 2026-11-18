import pytest

from app.ai.providers.gemini import GeminiProvider
from app.models.course import DifficultyLevel
from app.models.interview import (
    InterviewPersona,
    InterviewSession,
    InterviewStatus,
    InterviewTurn,
)
from app.schemas.interview import (
    InterviewCreateRequest,
    InterviewQuestionPayload,
    InterviewSummaryPayload,
    InterviewTurnEvaluationPayload,
)


def test_interview_session_and_turn_model_init():
    session = InterviewSession(
        user_id="user-123",
        title="Python Senior Engineer Mock Interview",
        target_role="Senior Python Engineer",
        topic="Asyncio & System Architecture",
        difficulty=DifficultyLevel.ADVANCED,
        persona=InterviewPersona.RIGOROUS_FAANG,
        total_questions=3,
    )
    assert session.user_id == "user-123"
    assert session.target_role == "Senior Python Engineer"
    assert session.difficulty == DifficultyLevel.ADVANCED
    assert session.persona == InterviewPersona.RIGOROUS_FAANG
    assert session.status == InterviewStatus.IN_PROGRESS
    assert session.current_question_index == 0
    assert session.overall_score is None

    turn = InterviewTurn(
        session_id=session.id,
        turn_index=0,
        interviewer_question="How does Python's asyncio event loop handle I/O multiplexing?",
        question_focus="Event Loop I/O Multiplexing",
    )
    assert turn.session_id == session.id
    assert turn.turn_index == 0
    assert turn.score is None
    assert turn.user_answer is None


def test_interview_schemas_validation():
    create_req = InterviewCreateRequest(
        target_role="Full-Stack Engineer",
        topic="FastAPI & React Integration",
        difficulty=DifficultyLevel.INTERMEDIATE,
        persona=InterviewPersona.PRAGMATIC_STARTUP,
        total_questions=4,
    )
    assert create_req.target_role == "Full-Stack Engineer"
    assert create_req.total_questions == 4

    q_payload = InterviewQuestionPayload(
        question="What is the difference between coroutines and tasks?",
        question_focus="Coroutines vs Tasks",
        context_hint="Think about scheduling",
    )
    assert q_payload.question_focus == "Coroutines vs Tasks"

    turn_eval = InterviewTurnEvaluationPayload(
        score=92.5,
        feedback="Clear distinction and correct explanation of event loop scheduling.",
        ideal_answer="Coroutines are stateful callables; tasks wrap coroutines into Scheduled Futures.",
        key_points_covered=["Task schedules coroutine onto loop", "Future state management"],
        key_points_missed=[],
    )
    assert turn_eval.score == 92.5
    assert len(turn_eval.key_points_covered) == 2

    summary = InterviewSummaryPayload(
        overall_score=88.0,
        technical_score=90.0,
        communication_score=86.0,
        problem_solving_score=88.0,
        verdict="strong_hire",
        summary_feedback="Excellent performance across all rounds.",
        strengths=["Clear systems thinking", "Strong knowledge of Python internals"],
        improvements=["Could mention profiling tools like py-spy"],
        recommended_topics=["Advanced Python Profiling"],
    )
    assert summary.verdict == "strong_hire"
    assert summary.overall_score == 88.0


@pytest.mark.asyncio
async def test_gemini_provider_mock_interview_methods():
    provider = GeminiProvider(api_key=None)

    # 1. Question generation
    q1 = await provider.generate_interview_question(
        prompt="test prompt",
        target_role="Backend Architect",
        topic="Distributed Caching",
        question_index=0,
    )
    assert "Backend Architect" in q1.question or "Distributed Caching" in q1.question
    assert q1.question_focus != ""

    q2 = await provider.generate_interview_question(
        prompt="test prompt",
        target_role="Backend Architect",
        topic="Distributed Caching",
        question_index=1,
    )
    assert q2.question_focus != ""

    # 2. Turn evaluation
    eval_good = await provider.evaluate_interview_turn(
        prompt="test prompt",
        question="How do you handle cache stampedes?",
        user_answer="We can use distributed locks with redis or probabilistic early expiration to prevent stampedes.",
    )
    assert eval_good.score >= 80.0
    assert len(eval_good.key_points_covered) >= 1
    assert eval_good.ideal_answer != ""

    eval_brief = await provider.evaluate_interview_turn(
        prompt="test prompt",
        question="How do you handle cache stampedes?",
        user_answer="use lock",
    )
    assert eval_brief.score < eval_good.score

    # 3. Summary synthesis
    summary = await provider.synthesize_interview_summary(
        prompt="test prompt",
        target_role="Backend Architect",
        topic="Distributed Caching",
        turn_scores=[88.0, 92.0],
    )
    assert summary.overall_score == 90.0
    assert summary.verdict in ["strong_hire", "hire"]
    assert len(summary.strengths) >= 2
    assert len(summary.recommended_topics) >= 1
