from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.dependencies import get_current_user
from app.models.interview import InterviewStatus
from app.models.user import User
from app.schemas.interview import (
    InterviewCreateRequest,
    InterviewReportResponse,
    InterviewSessionDetailResponse,
    InterviewSessionSummaryResponse,
    InterviewSubmitAnswerRequest,
)
from app.services.interview_service import InterviewService

router = APIRouter(prefix="/interviews", tags=["AI Mock Interview & Viva Simulator"])


@router.post(
    "",
    response_model=InterviewSessionDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new AI technical mock interview or viva session",
    dependencies=[Depends(rate_limit("ai"))],
)
async def start_interview(
    payload: InterviewCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InterviewSessionDetailResponse:
    """
    Initiate a technical mock interview session with a tailored interviewer persona
    (FAANG Bar Raiser, Pragmatic Startup, Encouraging Mentor, Academic Viva),
    automatically generating Question #1.
    """
    service = InterviewService(db)
    return await service.start_interview(user_id=current_user.id, payload=payload)


@router.get(
    "",
    response_model=list[InterviewSessionSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List learner's mock interview sessions",
)
async def list_interviews(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: Annotated[InterviewStatus | None, Query(alias="status")] = None,
    topic: Annotated[str | None, Query(description="Filter by topic keyword")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[InterviewSessionSummaryResponse]:
    """Retrieve learner's historical and in-progress mock interviews with optional filtering."""
    service = InterviewService(db)
    return await service.list_interviews(
        user_id=current_user.id,
        status=status_filter,
        topic=topic,
        page=page,
        per_page=per_page,
    )


@router.get(
    "/{interview_id}",
    response_model=InterviewSessionDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get complete interview session details and dialogue history",
)
async def get_interview(
    interview_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InterviewSessionDetailResponse:
    """Retrieve full interview dialogue, questions asked, answers submitted, and round evaluations."""
    service = InterviewService(db)
    return await service.get_interview(user_id=current_user.id, session_id=interview_id)


@router.post(
    "/{interview_id}/turns/current/answer",
    response_model=InterviewSessionDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit candidate response to the active question",
)
async def submit_turn_answer(
    interview_id: str,
    payload: InterviewSubmitAnswerRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InterviewSessionDetailResponse:
    """
    Submit an answer to the current active interview round. Evaluates candidate's answer,
    generates structured feedback and scoring, and either produces the next round's question
    or computes the final holistic scorecard, hiring verdict, and XP rewards.
    """
    service = InterviewService(db)
    return await service.submit_turn_answer(
        user_id=current_user.id,
        session_id=interview_id,
        payload=payload,
    )


@router.post(
    "/{interview_id}/abandon",
    response_model=InterviewSessionDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Abandon an ongoing mock interview session",
)
async def abandon_interview(
    interview_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InterviewSessionDetailResponse:
    """Mark an active interview session as abandoned."""
    service = InterviewService(db)
    return await service.abandon_interview(user_id=current_user.id, session_id=interview_id)


@router.get(
    "/{interview_id}/report",
    response_model=InterviewReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get interview performance report and hiring scorecard",
)
async def get_interview_report(
    interview_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> InterviewReportResponse:
    """Retrieve detailed final scorecard, subscores, hiring verdict, strengths, and study roadmap."""
    service = InterviewService(db)
    return await service.get_interview_report(user_id=current_user.id, session_id=interview_id)
