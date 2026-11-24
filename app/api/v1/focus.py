from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.dependencies import get_current_user
from app.models.focus import FocusSessionStatus
from app.models.user import User
from app.schemas.focus import (
    FocusAnalyticsResponse,
    FocusDistractionCreate,
    FocusDistractionResponse,
    FocusSessionCompleteRequest,
    FocusSessionCreate,
    FocusSessionResponse,
    FocusSessionSummaryResponse,
)
from app.services.focus_service import FocusService

router = APIRouter(prefix="/focus", tags=["AI Deep Work & Pomodoro Focus Tracker"])


@router.post(
    "/sessions",
    response_model=FocusSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new Pomodoro or deep work focus session",
)
async def start_focus_session(
    payload: FocusSessionCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FocusSessionResponse:
    """
    Initiate a dedicated focus block (e.g. 25m Pomodoro, 50m Deep Work, 15m Sprint).
    Prevents starting multiple overlapping active sessions.
    """
    service = FocusService(db)
    return await service.start_session(user_id=current_user.id, payload=payload)


@router.get(
    "/sessions/active",
    response_model=FocusSessionResponse | None,
    status_code=status.HTTP_200_OK,
    summary="Get current active or paused focus session",
)
async def get_active_session(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FocusSessionResponse | None:
    """Retrieve learner's currently active or paused timer block, or null if none is running."""
    service = FocusService(db)
    return await service.get_active_session(user_id=current_user.id)


@router.get(
    "/sessions",
    response_model=list[FocusSessionSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List learner's focus sessions",
)
async def list_focus_sessions(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: Annotated[FocusSessionStatus | None, Query(alias="status")] = None,
    topic: Annotated[str | None, Query(description="Filter by topic")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[FocusSessionSummaryResponse]:
    """List historical and active focus sessions with optional status and topic filters."""
    service = FocusService(db)
    return await service.list_sessions(
        user_id=current_user.id,
        status=status_filter,
        topic=topic,
        page=page,
        per_page=per_page,
    )


@router.get(
    "/analytics",
    response_model=FocusAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get learner's deep work and focus analytics",
)
async def get_focus_analytics(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FocusAnalyticsResponse:
    """Aggregate total focus minutes, completed sessions, average focus rating, and efficiency score."""
    service = FocusService(db)
    return await service.get_analytics(user_id=current_user.id)


@router.get(
    "/sessions/{session_id}",
    response_model=FocusSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Get focus session details",
)
async def get_focus_session(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FocusSessionResponse:
    """Retrieve complete focus session state, distraction logs, and AI debrief."""
    service = FocusService(db)
    return await service.get_session(user_id=current_user.id, session_id=session_id)


@router.post(
    "/sessions/{session_id}/pause",
    response_model=FocusSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Pause active focus session",
)
async def pause_focus_session(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FocusSessionResponse:
    """Pause an active timer session."""
    service = FocusService(db)
    return await service.pause_session(user_id=current_user.id, session_id=session_id)


@router.post(
    "/sessions/{session_id}/resume",
    response_model=FocusSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Resume paused focus session",
)
async def resume_focus_session(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FocusSessionResponse:
    """Resume a previously paused timer session."""
    service = FocusService(db)
    return await service.resume_session(user_id=current_user.id, session_id=session_id)


@router.post(
    "/sessions/{session_id}/distractions",
    response_model=FocusDistractionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Log an interruption or distraction",
)
async def log_distraction(
    session_id: str,
    payload: FocusDistractionCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FocusDistractionResponse:
    """Record a distraction event during active or paused focus."""
    service = FocusService(db)
    return await service.log_distraction(
        user_id=current_user.id,
        session_id=session_id,
        payload=payload,
    )


@router.post(
    "/sessions/{session_id}/complete",
    response_model=FocusSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Complete session and synthesize AI debrief",
)
async def complete_focus_session(
    session_id: str,
    payload: FocusSessionCompleteRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FocusSessionResponse:
    """
    Complete a focus session. Records self-rating and reflection notes, runs Gemini
    AI debrief to generate accomplishments summary, efficiency score, and retention tips,
    and awards gamification XP.
    """
    service = FocusService(db)
    return await service.complete_session(
        user_id=current_user.id,
        session_id=session_id,
        payload=payload,
    )


@router.post(
    "/sessions/{session_id}/abandon",
    response_model=FocusSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Abandon focus session",
)
async def abandon_focus_session(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FocusSessionResponse:
    """Mark an active or paused focus session as abandoned."""
    service = FocusService(db)
    return await service.abandon_session(user_id=current_user.id, session_id=session_id)
