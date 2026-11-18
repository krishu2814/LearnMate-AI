import uuid

import pytest

from app.ai.prompts.note_prompts import build_note_synthesis_prompt
from app.ai.providers.gemini import GeminiProvider
from app.models.note import StudyNote
from app.schemas.note import NoteFormatType


def test_study_note_model_defaults_and_repr():
    user_id = str(uuid.uuid4())
    note = StudyNote(
        user_id=user_id,
        title="Async Event Loop Internals",
        content="# Overview\nDetailed guide to async event loops.",
        cheat_sheet="| Call | Function |\n| --- | --- |\n| run | Start loop |",
        tags=["python", "asyncio"],
        is_pinned=True,
        is_ai_generated=True,
    )

    assert note.user_id == user_id
    assert note.title == "Async Event Loop Internals"
    assert note.is_pinned is True
    assert note.is_ai_generated is True
    assert note.tags == ["python", "asyncio"]
    assert note.lesson_id is None
    assert note.course_id is None
    assert "Async Event Loop Internals" in repr(note)
    assert "pinned=True" in repr(note)


def test_build_note_synthesis_prompt():
    prompt = build_note_synthesis_prompt(
        topic="Distributed Consensus",
        format_type="cheat_sheet",
        lesson_title="Raft Algorithm Mechanics",
        lesson_content="Raft uses leader election, log replication, and commit safety.",
        course_title="Distributed Systems",
        custom_instructions="Highlight split-brain mitigations",
    )

    assert "Distributed Consensus" in prompt
    assert "CHEAT_SHEET" in prompt
    assert "Raft Algorithm Mechanics" in prompt
    assert "Distributed Systems" in prompt
    assert "split-brain mitigations" in prompt
    assert "Common Pitfalls" in prompt


@pytest.mark.asyncio
async def test_gemini_provider_mock_note_synthesis():
    provider = GeminiProvider(api_key=None)

    # 1. Cheat Sheet synthesis
    payload_cs = await provider.synthesize_note(
        prompt="dummy_prompt",
        topic="FastAPI Middleware",
        format_type=NoteFormatType.CHEAT_SHEET,
    )
    assert "FastAPI Middleware" in payload_cs.title
    assert len(payload_cs.content) > 0
    assert len(payload_cs.cheat_sheet) > 0
    assert len(payload_cs.key_takeaways) >= 2
    assert "study-guide" in payload_cs.suggested_tags

    # 2. Interview Prep synthesis
    payload_ip = await provider.synthesize_note(
        prompt="dummy_prompt",
        topic="Database Sharding",
        format_type=NoteFormatType.INTERVIEW_PREP,
    )
    assert "Database Sharding" in payload_ip.title
    assert "interview_prep" in payload_ip.suggested_tags
    assert len(payload_ip.key_takeaways) >= 2
