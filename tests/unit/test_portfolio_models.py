import pytest

from app.ai.providers.gemini import GeminiProvider
from app.models.portfolio import PortfolioItem, ShowcaseType
from app.schemas.portfolio import (
    AIPortfolioPayload,
    PortfolioEvidenceSummary,
    PortfolioGenerateRequest,
)


def test_portfolio_item_model_init():
    item = PortfolioItem(
        user_id="user-1",
        title="Async Distributed Backend Portfolio",
        target_role="Senior Backend Python Engineer",
        headline="Senior Backend Engineer | Python, FastAPI, MySQL",
        summary="Proven mastery of async microservices and automated testing.",
        showcase_type=ShowcaseType.STAR_PROJECT,
        resume_bullets=["Architected resilient FastAPI backend services."],
        verified_skills=["Python", "FastAPI", "SQLAlchemy"],
        is_public=True,
    )
    assert item.user_id == "user-1"
    assert item.target_role == "Senior Backend Python Engineer"
    assert item.showcase_type == ShowcaseType.STAR_PROJECT
    assert item.is_public is True
    assert len(item.resume_bullets) == 1


def test_portfolio_schemas_validation():
    req = PortfolioGenerateRequest(
        target_role="Staff Platform Engineer",
        showcase_type=ShowcaseType.RESUME_PROFILE,
        focus_topic="Kubernetes & Observability",
        is_public=False,
    )
    assert req.target_role == "Staff Platform Engineer"
    assert req.showcase_type == ShowcaseType.RESUME_PROFILE

    payload = AIPortfolioPayload(
        title="Platform Engineering Showcase",
        headline="Staff Platform Engineer | Cloud Native & Reliability",
        summary="Built observability pipelines.",
        star_situation="Lack of structured tracing.",
        star_task="Instrument distributed endpoints.",
        star_action="Deployed structlog and correlation IDs.",
        star_result="Cut MTTR by 45%.",
        resume_bullets=["Reduced MTTR by 45% via structured logging."],
        verified_skills=["Python", "Structlog", "Observability"],
    )
    assert payload.star_result == "Cut MTTR by 45%."


@pytest.mark.asyncio
async def test_gemini_provider_mock_portfolio_showcase():
    provider = GeminiProvider(api_key=None)
    evidence = PortfolioEvidenceSummary(
        completed_lessons_count=12,
        quizzes_attempted_count=5,
        average_quiz_score=91.5,
        code_submissions_passed=4,
        mock_interviews_completed=2,
        deep_work_minutes=150,
        top_topics=["Asyncio", "SQLAlchemy 2.0"],
    )

    payload = await provider.synthesize_portfolio_showcase(
        prompt="test prompt",
        target_role="Senior Backend Engineer",
        showcase_type=ShowcaseType.STAR_PROJECT,
        evidence=evidence,
        focus_topic="High-Throughput APIs",
    )

    assert "Senior Backend Engineer" in payload.title
    assert "91.5%" in payload.summary or "91.5%" in payload.star_result
    assert len(payload.resume_bullets) >= 3
    assert "Asyncio" in payload.verified_skills
