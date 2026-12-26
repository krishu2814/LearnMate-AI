from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class VoiceTurnLatency(BaseModel):
    """Per-hop latency telemetry captured for a single voice interview turn."""

    turn_index: int
    vad_eot_ms: float = Field(..., ge=0.0, description="VAD end-of-turn detection latency in ms")
    stt_final_ms: float = Field(
        ..., ge=0.0, description="Speech-to-text finalization latency in ms"
    )
    llm_ttft_ms: float = Field(..., ge=0.0, description="LLM time-to-first-token in ms")
    tts_first_byte_ms: float = Field(
        ..., ge=0.0, description="First spoken chunk emission latency in ms"
    )
    mouth_to_ear_ms: float = Field(
        ..., ge=0.0, description="Total end-to-end mouth-to-ear latency in ms"
    )
    interrupted_by_barge_in: bool = False
    recorded_at: datetime


class VoiceLatencySummary(BaseModel):
    """Aggregated p50/p95 voice latency breakdown and barge-in statistics."""

    session_id: str
    total_turns: int
    barge_in_count: int
    p50_mouth_to_ear_ms: float
    p95_mouth_to_ear_ms: float
    p50_llm_ttft_ms: float
    p95_llm_ttft_ms: float
    p50_tts_first_byte_ms: float
    turns: list[VoiceTurnLatency] = Field(default_factory=list)


class WebRTCTokenResponse(BaseModel):
    """Ephemeral session bootstrap payload for real-time voice interviewing."""

    session_id: str
    mode: Literal["gemini_live_webrtc", "websocket_duplex"]
    model: str
    ws_path: str
    interaction_id: str | None = None
    auth_token: str | None = None
    expires_in_seconds: int = 1800
