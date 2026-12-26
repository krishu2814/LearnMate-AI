import json
from typing import Annotated

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import AsyncSessionLocal, get_db
from app.dependencies import get_current_user
from app.models.interview import InterviewStatus
from app.models.user import User
from app.repositories.interview_repo import InterviewRepository
from app.schemas.voice import VoiceLatencySummary, WebRTCTokenResponse
from app.services.voice_interview_service import (
    VoiceInterviewService,
    VoiceSessionCoordinator,
)

router = APIRouter(prefix="/interviews", tags=["Streaming Voice AI Interviewer"])


@router.post(
    "/{interview_id}/voice/webrtc-token",
    response_model=WebRTCTokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Issue ephemeral WebRTC or duplex WebSocket bootstrap config for voice interview",
)
async def create_voice_webrtc_token(
    interview_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WebRTCTokenResponse:
    service = VoiceInterviewService(db)
    return await service.create_webrtc_token(user_id=current_user.id, session_id=interview_id)


@router.get(
    "/{interview_id}/voice/metrics",
    response_model=VoiceLatencySummary,
    status_code=status.HTTP_200_OK,
    summary="Get per-hop p50/p95 voice latency breakdown and barge-in counts",
)
async def get_voice_metrics(
    interview_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> VoiceLatencySummary:
    service = VoiceInterviewService(db)
    return await service.get_latency_summary(user_id=current_user.id, session_id=interview_id)


@router.websocket("/{interview_id}/voice/stream")
async def voice_interview_stream(
    websocket: WebSocket,
    interview_id: str,
    token: Annotated[str | None, Query()] = None,
) -> None:
    """
    Full-duplex WebSocket streaming endpoint for technical voice interviews.
    Supports VAD start/end signals, mid-stream barge-in interruption cancellation,
    phrase-level streaming responses, and per-hop latency instrumentation.
    """
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Missing token")
        return

    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
            return
    except Exception:  # noqa: BLE001
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Unauthorized")
        return

    async with AsyncSessionLocal() as db:
        user_res = await db.execute(select(User).where(User.id == user_id))
        user = user_res.scalar_one_or_none()
        if not user or not user.is_active:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Inactive user")
            return
        repo = InterviewRepository(db)
        interview = await repo.get_session_by_id(interview_id, user_id=user.id)
        if not interview or interview.status != InterviewStatus.IN_PROGRESS:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Interview not active or not found",
            )
            return

    await websocket.accept()

    async def emit(msg: dict[str, object]) -> None:
        await websocket.send_json(msg)

    coordinator = VoiceSessionCoordinator(
        session_id=interview_id,
        user_id=user_id,
        emit=emit,
        db_factory=AsyncSessionLocal,
    )
    await coordinator.initialize()

    try:
        while True:
            try:
                event = await websocket.receive_json()
            except json.JSONDecodeError:
                await emit({"type": "error", "message": "Malformed JSON event payload"})
                continue
            if isinstance(event, dict):
                await coordinator.handle_event(event)
    except WebSocketDisconnect:
        pass
    finally:
        await coordinator.close()
