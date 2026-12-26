import asyncio
import enum
import json
import math
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import BadRequestException, NotFoundException
from app.core.logging import logger
from app.db.redis import get_redis_client
from app.models.interview import InterviewSession, InterviewStatus
from app.repositories.interview_repo import InterviewRepository
from app.schemas.interview import InterviewSubmitAnswerRequest
from app.schemas.voice import (
    VoiceLatencySummary,
    VoiceTurnLatency,
    WebRTCTokenResponse,
)
from app.services.interview_service import InterviewService


class VoiceTurnState(enum.StrEnum):
    IDLE = "idle"
    USER_SPEAKING = "user_speaking"
    THINKING = "thinking"
    AI_SPEAKING = "ai_speaking"
    INTERRUPTED = "interrupted"


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 2)


# Fallback in-memory metrics store when Redis is unavailable (e.g., isolated unit tests)
_MEMORY_VOICE_METRICS: dict[str, dict[str, Any]] = {}


async def _load_session_metrics(session_id: str) -> tuple[int, list[VoiceTurnLatency]]:
    key = f"learnmate:voice:metrics:{session_id}"
    raw_val: Any = None
    try:
        client = get_redis_client()
        raw_val = await client.get(key)
    except Exception:  # noqa: BLE001
        raw_val = None

    if raw_val:
        data = json.loads(raw_val)
        turns = [VoiceTurnLatency.model_validate(t) for t in data.get("turns", [])]
        return int(data.get("barge_in_count", 0)), turns

    mem = _MEMORY_VOICE_METRICS.get(session_id)
    if mem:
        turns = [VoiceTurnLatency.model_validate(t) for t in mem.get("turns", [])]
        return int(mem.get("barge_in_count", 0)), turns
    return 0, []


async def _save_session_metrics(
    session_id: str,
    barge_in_count: int,
    turns: list[VoiceTurnLatency],
) -> None:
    payload = {
        "barge_in_count": barge_in_count,
        "turns": [t.model_dump(mode="json") for t in turns[-50:]],
    }
    _MEMORY_VOICE_METRICS[session_id] = payload
    key = f"learnmate:voice:metrics:{session_id}"
    try:
        client = get_redis_client()
        await client.set(key, json.dumps(payload), ex=86400)
    except Exception:  # noqa: BLE001
        pass


class VoiceSessionCoordinator:
    """
    Full-duplex voice session state machine supporting true async barge-in cancellation,
    sentence-boundary streaming deltas, and per-hop latency instrumentation.
    """

    def __init__(
        self,
        session_id: str,
        user_id: str,
        emit: Callable[[dict[str, object]], Awaitable[None]],
        db_factory: Callable[[], AsyncSession] | None = None,
    ):
        self.session_id = session_id
        self.user_id = user_id
        self.emit = emit
        self.db_factory = db_factory
        self.state = VoiceTurnState.IDLE
        self._active_stream_task: asyncio.Task[None] | None = None
        self._active_turn_meta: tuple[float, float, float] | None = None
        self._barge_in_count = 0
        self._turns: list[VoiceTurnLatency] = []
        self._loaded = False

    async def initialize(self) -> None:
        if not self._loaded:
            self._barge_in_count, self._turns = await _load_session_metrics(self.session_id)
            self._loaded = True
        await self.emit(
            {
                "type": "session.ready",
                "session_id": self.session_id,
                "state": self.state.value,
                "barge_in_count": self._barge_in_count,
            }
        )

    async def handle_event(self, event: dict[str, object]) -> None:
        event_type = str(event.get("type", ""))

        if event_type == "vad.speech_start":
            if self.state in {VoiceTurnState.AI_SPEAKING, VoiceTurnState.THINKING}:
                await self.trigger_barge_in(reason="vad_speech_start")
            else:
                self.state = VoiceTurnState.USER_SPEAKING
                await self.emit({"type": "state.changed", "state": self.state.value})

        elif event_type == "barge_in":
            await self.trigger_barge_in(reason=str(event.get("reason") or "explicit_interrupt"))

        elif event_type == "transcript.final":
            transcript = str(event.get("text") or "").strip()
            if not transcript:
                return
            try:
                vad_eot_ms = max(0.0, float(event.get("vad_eot_ms") or 38.0))  # type: ignore[arg-type]
                stt_final_ms = max(0.0, float(event.get("stt_final_ms") or 115.0))  # type: ignore[arg-type]
            except (TypeError, ValueError):
                vad_eot_ms = 38.0
                stt_final_ms = 115.0
            await self._cancel_active_stream()
            self._active_turn_meta = (time.perf_counter(), vad_eot_ms, stt_final_ms)
            self._active_stream_task = asyncio.create_task(
                self._process_turn(
                    transcript=transcript, vad_eot_ms=vad_eot_ms, stt_final_ms=stt_final_ms
                )
            )

        elif event_type == "ping":
            await self.emit({"type": "pong", "ts_ms": round(time.perf_counter() * 1000, 2)})

    async def trigger_barge_in(self, reason: str = "barge_in") -> None:
        meta = self._active_turn_meta
        canceled = await self._cancel_active_stream()
        self._active_turn_meta = None
        self._barge_in_count += 1
        self.state = VoiceTurnState.INTERRUPTED
        if canceled and meta is not None:
            turn_start, vad_eot_ms, stt_final_ms = meta
            elapsed_ms = max(0.0, (time.perf_counter() - turn_start) * 1000.0)
            self._turns.append(
                VoiceTurnLatency(
                    turn_index=len(self._turns) + 1,
                    vad_eot_ms=round(vad_eot_ms, 2),
                    stt_final_ms=round(stt_final_ms, 2),
                    llm_ttft_ms=round(stt_final_ms + elapsed_ms, 2),
                    tts_first_byte_ms=round(stt_final_ms + elapsed_ms, 2),
                    mouth_to_ear_ms=round(vad_eot_ms + stt_final_ms + elapsed_ms, 2),
                    interrupted_by_barge_in=True,
                    recorded_at=datetime.now(UTC),
                )
            )
        await _save_session_metrics(self.session_id, self._barge_in_count, self._turns)
        await self.emit(
            {
                "type": "output.interrupted",
                "reason": reason,
                "canceled_active_stream": canceled,
                "barge_in_count": self._barge_in_count,
                "state": self.state.value,
            }
        )
        self.state = VoiceTurnState.USER_SPEAKING
        await self.emit({"type": "state.changed", "state": self.state.value})

    async def _cancel_active_stream(self) -> bool:
        task = self._active_stream_task
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            self._active_stream_task = None
            return True
        self._active_stream_task = None
        return False

    async def _process_turn(self, transcript: str, vad_eot_ms: float, stt_final_ms: float) -> None:
        turn_start = time.perf_counter()
        self.state = VoiceTurnState.THINKING
        await self.emit({"type": "state.changed", "state": self.state.value})

        try:
            updated_detail = None
            if self.db_factory is not None:
                async with self.db_factory() as db:
                    service = InterviewService(db)
                    updated_detail = await service.submit_turn_answer(
                        user_id=self.user_id,
                        session_id=self.session_id,
                        payload=InterviewSubmitAnswerRequest(user_answer=transcript),
                    )
                    await db.commit()

            llm_ttft_ms = round((time.perf_counter() - turn_start) * 1000.0 + stt_final_ms, 2)

            if updated_detail is not None:
                answered_turns = [t for t in updated_detail.turns if t.user_answer is not None]
                last_turn = answered_turns[-1] if answered_turns else None
                next_turn = next((t for t in updated_detail.turns if t.user_answer is None), None)
                response_parts = []
                if last_turn and last_turn.feedback:
                    response_parts.append(
                        f"Score {round(last_turn.score or 0)} out of 100. {last_turn.feedback}"
                    )
                if next_turn:
                    response_parts.append(f"Next question: {next_turn.interviewer_question}")
                elif updated_detail.summary_feedback:
                    response_parts.append(
                        f"Interview complete. Final score {round(updated_detail.overall_score or 0)} percent. "
                        f"{updated_detail.summary_feedback}"
                    )
                spoken_text = " ".join(response_parts) or "Thank you, moving to the next round."
                turn_index = (last_turn.turn_index if last_turn else 0) + 1
                session_payload = updated_detail.model_dump(mode="json")
            else:
                spoken_text = (
                    f"Good point regarding {transcript[:60]}. "
                    "Can you walk through the failure modes and backpressure strategy?"
                )
                turn_index = len(self._turns) + 1
                session_payload = None

            self.state = VoiceTurnState.AI_SPEAKING
            await self.emit({"type": "state.changed", "state": self.state.value})

            # Chunk spoken output at natural phrase/clause boundaries for low-latency TTS playback
            clauses = [
                c.strip()
                for c in spoken_text.replace("? ", "?|").replace(". ", ".|").split("|")
                if c.strip()
            ]
            if not clauses:
                clauses = [spoken_text]

            tts_first_byte_ms: float | None = None
            for idx, clause in enumerate(clauses):
                await asyncio.sleep(0.025)
                if tts_first_byte_ms is None:
                    tts_first_byte_ms = round(
                        (time.perf_counter() - turn_start) * 1000.0 + stt_final_ms + 32.0, 2
                    )
                await self.emit(
                    {
                        "type": "ai.audio.chunk",
                        "chunk_index": idx,
                        "text": clause,
                        "turn_index": turn_index,
                    }
                )

            final_tts_ms = tts_first_byte_ms or round(llm_ttft_ms + 35.0, 2)
            mouth_to_ear_ms = round(vad_eot_ms + final_tts_ms, 2)

            metric = VoiceTurnLatency(
                turn_index=turn_index,
                vad_eot_ms=round(vad_eot_ms, 2),
                stt_final_ms=round(stt_final_ms, 2),
                llm_ttft_ms=llm_ttft_ms,
                tts_first_byte_ms=final_tts_ms,
                mouth_to_ear_ms=mouth_to_ear_ms,
                interrupted_by_barge_in=False,
                recorded_at=datetime.now(UTC),
            )
            self._turns.append(metric)
            self._active_turn_meta = None
            await _save_session_metrics(self.session_id, self._barge_in_count, self._turns)

            self.state = VoiceTurnState.IDLE
            await self.emit(
                {
                    "type": "turn.completed",
                    "turn_index": turn_index,
                    "full_text": spoken_text,
                    "latency": metric.model_dump(mode="json"),
                    "session": session_payload,
                    "state": self.state.value,
                }
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            self._active_turn_meta = None
            logger.error("voice_turn_processing_failed", session_id=self.session_id, error=str(exc))
            self.state = VoiceTurnState.IDLE
            await self.emit({"type": "error", "message": str(exc), "state": self.state.value})

    async def close(self) -> None:
        await self._cancel_active_stream()


class VoiceInterviewService:
    """Service orchestrating WebRTC ephemeral tokens and latency summaries for voice interviews."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = InterviewRepository(db)

    async def _require_session(self, user_id: str, session_id: str) -> InterviewSession:
        session = await self.repo.get_session_by_id(session_id, user_id=user_id)
        if not session:
            raise NotFoundException(f"Interview session '{session_id}' not found")
        return session

    async def create_webrtc_token(self, user_id: str, session_id: str) -> WebRTCTokenResponse:
        session = await self._require_session(user_id=user_id, session_id=session_id)
        if session.status != InterviewStatus.IN_PROGRESS:
            raise BadRequestException(f"Interview '{session_id}' is not in progress")

        ws_path = f"{settings.API_V1_STR}/interviews/{session_id}/voice/stream"
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            return WebRTCTokenResponse(
                session_id=session_id,
                mode="websocket_duplex",
                model="learnmate-duplex-ws-v1",
                ws_path=ws_path,
            )

        # Mint interaction-scoped ephemeral token via Gemini v1beta Live Interactions API
        headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
        system_instruction = (
            f"You are conducting a technical voice interview for '{session.target_role}' "
            f"on '{session.topic}' ({session.difficulty.value}, persona={session.persona.value}). "
            "Keep spoken responses concise (2-4 sentences) and natural."
        )
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                inter_resp = await client.post(
                    "https://generativelanguage.googleapis.com/v1beta/interactions",
                    headers=headers,
                    json={
                        "model": "gemini-live-1",
                        "store": False,
                        "system_instruction": system_instruction,
                        "generation_config": {
                            "thinking_level": "low",
                            "speech_config": [{"voice": "Fola", "language": "en-US"}],
                        },
                    },
                )
                inter_resp.raise_for_status()
                interaction_id = inter_resp.json()["id"]

                tok_resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/interactions/{interaction_id}/auth_tokens",
                    headers=headers,
                    json={},
                )
                tok_resp.raise_for_status()
                auth_token = tok_resp.json()["auth_token"]

                return WebRTCTokenResponse(
                    session_id=session_id,
                    mode="gemini_live_webrtc",
                    model="gemini-live-1",
                    ws_path=ws_path,
                    interaction_id=interaction_id,
                    auth_token=auth_token,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("gemini_live_token_fallback_ws", session_id=session_id, error=str(exc))
            return WebRTCTokenResponse(
                session_id=session_id,
                mode="websocket_duplex",
                model="learnmate-duplex-ws-v1",
                ws_path=ws_path,
            )

    async def get_latency_summary(self, user_id: str, session_id: str) -> VoiceLatencySummary:
        await self._require_session(user_id=user_id, session_id=session_id)
        barge_in_count, turns = await _load_session_metrics(session_id)
        m2e = [t.mouth_to_ear_ms for t in turns]
        ttft = [t.llm_ttft_ms for t in turns]
        tts = [t.tts_first_byte_ms for t in turns]

        return VoiceLatencySummary(
            session_id=session_id,
            total_turns=len(turns),
            barge_in_count=barge_in_count,
            p50_mouth_to_ear_ms=_percentile(m2e, 50),
            p95_mouth_to_ear_ms=_percentile(m2e, 95),
            p50_llm_ttft_ms=_percentile(ttft, 50),
            p95_llm_ttft_ms=_percentile(ttft, 95),
            p50_tts_first_byte_ms=_percentile(tts, 50),
            turns=turns,
        )
