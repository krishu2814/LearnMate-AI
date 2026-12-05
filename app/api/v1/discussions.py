from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.dependencies import get_current_user
from app.models.discussion import ThreadStatus
from app.models.user import User
from app.schemas.discussion import (
    DiscussionReplyCreate,
    DiscussionReplyResponse,
    DiscussionThreadCreate,
    DiscussionThreadDetailResponse,
    DiscussionThreadSummaryResponse,
    DiscussionThreadUpdate,
    DiscussionVoteToggleResponse,
)
from app.services.discussion_service import DiscussionService

router = APIRouter(prefix="/discussions", tags=["Community Q&A & Peer Learning Forum"])


@router.post(
    "/threads",
    response_model=DiscussionThreadDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ask a question and trigger optional AI First-Responder",
)
async def create_thread(
    payload: DiscussionThreadCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DiscussionThreadDetailResponse:
    """
    Create a community Q&A thread anchored optionally to a course or lesson.
    When `request_ai_first_responder` is true, Gemini immediately provides an initial explanation.
    """
    service = DiscussionService(db)
    return await service.create_thread(user_id=current_user.id, payload=payload)


@router.get(
    "/threads",
    response_model=list[DiscussionThreadSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List community Q&A threads",
)
async def list_threads(
    db: Annotated[AsyncSession, Depends(get_db)],
    topic: Annotated[str | None, Query(description="Filter by topic keyword")] = None,
    status_filter: Annotated[ThreadStatus | None, Query(alias="status")] = None,
    lesson_id: Annotated[str | None, Query(description="Filter by lesson ID")] = None,
    search: Annotated[str | None, Query(description="Search title, body, or topic")] = None,
    tag: Annotated[str | None, Query(description="Filter by exact tag")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[DiscussionThreadSummaryResponse]:
    """Browse community questions ranked by upvotes and recency."""
    service = DiscussionService(db)
    return await service.list_threads(
        topic=topic,
        status=status_filter,
        lesson_id=lesson_id,
        search=search,
        tag=tag,
        page=page,
        per_page=per_page,
    )


@router.get(
    "/threads/{thread_id}",
    response_model=DiscussionThreadDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full discussion thread and replies",
)
async def get_thread(
    thread_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DiscussionThreadDetailResponse:
    """Retrieve complete question details along with AI and peer replies."""
    service = DiscussionService(db)
    return await service.get_thread(thread_id=thread_id)


@router.patch(
    "/threads/{thread_id}",
    response_model=DiscussionThreadDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a discussion thread",
)
async def update_thread(
    thread_id: str,
    payload: DiscussionThreadUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DiscussionThreadDetailResponse:
    """Update thread title, body, tags, or status (author only)."""
    service = DiscussionService(db)
    return await service.update_thread(
        user_id=current_user.id,
        thread_id=thread_id,
        payload=payload,
    )


@router.delete(
    "/threads/{thread_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a discussion thread",
)
async def delete_thread(
    thread_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Permanently delete a discussion thread (author only)."""
    service = DiscussionService(db)
    await service.delete_thread(user_id=current_user.id, thread_id=thread_id)


@router.post(
    "/threads/{thread_id}/replies",
    response_model=DiscussionReplyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Post a peer answer on a discussion thread",
)
async def add_reply(
    thread_id: str,
    payload: DiscussionReplyCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DiscussionReplyResponse:
    """Contribute a peer explanation or code snippet to help answer a question (+15 XP)."""
    service = DiscussionService(db)
    return await service.add_reply(
        user_id=current_user.id,
        thread_id=thread_id,
        payload=payload,
    )


@router.post(
    "/threads/{thread_id}/replies/{reply_id}/accept",
    response_model=DiscussionThreadDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Accept a reply as the best solution",
)
async def accept_reply(
    thread_id: str,
    reply_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DiscussionThreadDetailResponse:
    """
    Mark a reply as the accepted solution and resolve the thread (thread author only).
    Peer contributors receive a +25 XP solution bonus.
    """
    service = DiscussionService(db)
    return await service.accept_reply(
        user_id=current_user.id,
        thread_id=thread_id,
        reply_id=reply_id,
    )


@router.post(
    "/threads/{thread_id}/upvote",
    response_model=DiscussionVoteToggleResponse,
    status_code=status.HTTP_200_OK,
    summary="Toggle upvote on a discussion thread",
)
async def toggle_thread_upvote(
    thread_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DiscussionVoteToggleResponse:
    """Idempotently upvote or remove an upvote from a thread."""
    service = DiscussionService(db)
    return await service.toggle_thread_upvote(user_id=current_user.id, thread_id=thread_id)


@router.post(
    "/replies/{reply_id}/upvote",
    response_model=DiscussionVoteToggleResponse,
    status_code=status.HTTP_200_OK,
    summary="Toggle upvote on a reply",
)
async def toggle_reply_upvote(
    reply_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DiscussionVoteToggleResponse:
    """Idempotently upvote or remove an upvote from a peer or AI reply."""
    service = DiscussionService(db)
    return await service.toggle_reply_upvote(user_id=current_user.id, reply_id=reply_id)
