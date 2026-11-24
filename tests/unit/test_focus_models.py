import pytest

from app.ai.providers.gemini import GeminiProvider
from app.models.focus import (
    FocusDistractionLog,
    FocusSession,
    FocusSessionStatus,
    FocusSessionType,
)
from app.schemas.focus import (
    AIFocusDebriefPayload,
    FocusSessionCompleteRequest,
    FocusSessionCreate,
)


def test_focus_session_and_distraction_models_init():
    session = FocusSession(
        user_id="user-123",
        title="Deep Work: Memory Profiling",
        topic="Python Performance",
        session_type=FocusSessionType.DEEP_WORK,
        target_duration_minutes=50,
    )
    assert session.user_id == "user-123"
    assert session.title == "Deep Work: Memory Profiling"
    assert session.topic == "Python Performance"
    assert session.session_type == FocusSessionType.DEEP_WORK
    assert session.status == FocusSessionStatus.ACTIVE
    assert session.target_duration_minutes == 50
    assert session.actual_duration_minutes == 0
    assert session.distraction_count == 0
    assert session.focus_rating is None

    distraction = FocusDistractionLog(
        session_id=session.id,
        description="Browser tab notification",
    )
    assert distraction.session_id == session.id
    assert distraction.description == "Browser tab notification"


def test_focus_schemas_validation():
    req = FocusSessionCreate(
        title="Pomodoro Sprint 1",
        topic="FastAPI Dependencies",
        session_type=FocusSessionType.POMODORO,
        target_duration_minutes=25,
    )
    assert req.title == "Pomodoro Sprint 1"
    assert req.target_duration_minutes == 25

    complete_req = FocusSessionCompleteRequest(
        actual_duration_minutes=25,
        focus_rating=4,
        user_notes="Understood yielded context managers cleanly.",
    )
    assert complete_req.focus_rating == 4
    assert complete_req.actual_duration_minutes == 25

    debrief_payload = AIFocusDebriefPayload(
        accomplishments_summary="Covered dependency yield lifecycles and cleanup.",
        efficiency_score=92.0,
        cognitive_load="Moderate",
        retention_advice="Test with a mock override dependency.",
        recommended_next_action="Write an integration test.",
    )
    assert debrief_payload.efficiency_score == 92.0
    assert debrief_payload.cognitive_load == "Moderate"


@pytest.mark.asyncio
async def test_gemini_provider_mock_focus_debrief():
    provider = GeminiProvider(api_key=None)

    debrief = await provider.synthesize_focus_debrief(
        prompt="Test debrief prompt",
        topic="Asyncio Pipelines",
        focus_rating=5,
        actual_duration_minutes=50,
        distraction_count=1,
        user_notes="Built an async worker with a bounded asyncio.Queue.",
    )

    assert debrief.efficiency_score >= 85.0
    assert debrief.cognitive_load in ["High", "Moderate"]
    assert "Asyncio Pipelines" in debrief.accomplishments_summary
    assert "bounded asyncio.Queue" in debrief.accomplishments_summary
    assert len(debrief.retention_advice) > 10
    assert len(debrief.recommended_next_action) > 10
