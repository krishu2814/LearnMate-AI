import pytest

from app.ai.providers.gemini import GeminiProvider
from app.models.discussion import DiscussionReply, DiscussionThread, ThreadStatus
from app.schemas.discussion import (
    AIDiscussionReplyPayload,
    DiscussionReplyCreate,
    DiscussionThreadCreate,
)


def test_discussion_models_init():
    thread = DiscussionThread(
        user_id="user-1",
        title="How does Python asyncio.gather handle exceptions?",
        body="When one task raises ValueError, what happens to sibling coroutines?",
        topic="Asyncio",
        tags=["python", "concurrency"],
    )
    assert thread.user_id == "user-1"
    assert thread.status == ThreadStatus.OPEN
    assert thread.upvotes_count == 0
    assert thread.reply_count == 0
    assert thread.accepted_reply_id is None

    reply = DiscussionReply(
        thread_id=thread.id,
        user_id=None,
        body="By default return_exceptions=False raises the first exception immediately.",
        code_snippet="await asyncio.gather(*tasks, return_exceptions=True)",
        is_ai_generated=True,
    )
    assert reply.thread_id == thread.id
    assert reply.is_ai_generated is True
    assert reply.is_accepted is False


def test_discussion_schemas_validation():
    req = DiscussionThreadCreate(
        title="FastAPI dependency caching per request",
        body="Is Depends() invoked once per request or per sub-dependency?",
        topic="FastAPI",
        tags=["fastapi", "di"],
        request_ai_first_responder=True,
    )
    assert req.request_ai_first_responder is True
    assert len(req.tags) == 2

    reply_req = DiscussionReplyCreate(
        body="Set use_cache=True (default) to cache within the same request scope.",
        code_snippet="Depends(get_db, use_cache=True)",
    )
    assert reply_req.code_snippet is not None

    ai_payload = AIDiscussionReplyPayload(
        body="FastAPI caches sub-dependency results per request by default.",
        code_snippet=None,
    )
    assert "caches" in ai_payload.body


@pytest.mark.asyncio
async def test_gemini_provider_mock_discussion_reply():
    provider = GeminiProvider(api_key=None)
    reply = await provider.generate_discussion_first_response(
        prompt="test",
        title="SQLAlchemy MissingGreenlet on commit",
        topic="SQLAlchemy 2.0",
    )
    assert "SQLAlchemy 2.0" in reply.body
    assert reply.code_snippet is not None
    assert "refresh" in reply.code_snippet
