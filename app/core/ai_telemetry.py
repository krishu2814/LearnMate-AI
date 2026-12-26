import hashlib
import json
import math
import re
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.db.redis import get_redis_client

_DIM = 128
_SEM_CACHE_KEY = "learnmate:ai:semcache:v1"
_TELEMETRY_KEY = "learnmate:ai:telemetry:v1"
_MEMORY_SEM_CACHE: list[dict[str, Any]] = []
_MEMORY_TELEMETRY: list[dict[str, Any]] = []

# Approximate blended Gemini Flash pricing per 1M tokens for observability estimation
_INPUT_USD_PER_M = 0.075
_OUTPUT_USD_PER_M = 0.30


class AITelemetryEvent(BaseModel):
    feature: str
    model: str
    cache_hit: bool
    ttft_ms: float = Field(..., ge=0.0)
    total_latency_ms: float = Field(..., ge=0.0)
    prompt_tokens: int = Field(..., ge=0)
    completion_tokens: int = Field(..., ge=0)
    estimated_cost_usd: float = Field(..., ge=0.0)
    recorded_at: datetime


class AITelemetrySummary(BaseModel):
    total_requests: int
    cache_hits: int
    cache_hit_rate_pct: float
    p50_ttft_ms: float
    p95_ttft_ms: float
    total_tokens: int
    total_estimated_cost_usd: float
    recent_events: list[AITelemetryEvent] = Field(default_factory=list)


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def estimate_cost_usd(prompt_tokens: int, completion_tokens: int, cache_hit: bool) -> float:
    if cache_hit:
        return 0.0
    cost = (prompt_tokens / 1_000_000.0) * _INPUT_USD_PER_M + (
        completion_tokens / 1_000_000.0
    ) * _OUTPUT_USD_PER_M
    return round(cost, 6)


def _normalize_text(text: str) -> list[str]:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    stopwords = {
        "a",
        "an",
        "the",
        "is",
        "are",
        "how",
        "what",
        "why",
        "does",
        "do",
        "work",
        "works",
        "explain",
        "me",
        "about",
        "in",
        "of",
        "to",
        "for",
    }
    words = [w for w in cleaned.split() if w and w not in stopwords]
    if not words:
        words = cleaned.split()
    tokens: list[str] = []
    for w in words:
        tokens.append(w)
        if len(w) >= 3:
            for i in range(len(w) - 2):
                tokens.append(w[i : i + 3])
    return tokens


def compute_semantic_embedding(text: str) -> list[float]:
    """Compute a normalized 128-dim character-trigram + token hashing embedding."""
    vec = [0.0] * _DIM
    for tok in _normalize_text(text):
        digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest()
        idx = int.from_bytes(digest, "big") % _DIM
        vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [round(v / norm, 5) for v in vec]


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True))


async def lookup_semantic_cache(
    namespace: str,
    query: str,
    threshold: float = 0.86,
) -> dict[str, Any] | None:
    query_vec = compute_semantic_embedding(query)
    entries: list[dict[str, Any]] = []
    try:
        client = get_redis_client()
        raw = await client.get(_SEM_CACHE_KEY)
        if raw:
            entries = json.loads(raw)
    except Exception:  # noqa: BLE001
        entries = list(_MEMORY_SEM_CACHE)

    best_score = 0.0
    best_payload: dict[str, Any] | None = None
    for entry in entries:
        if entry.get("namespace") != namespace:
            continue
        score = cosine_similarity(query_vec, entry.get("vector", []))
        if score >= threshold and score > best_score:
            best_score = score
            best_payload = entry.get("payload")
    return best_payload


async def clear_semantic_cache() -> None:
    _MEMORY_SEM_CACHE.clear()
    try:
        client = get_redis_client()
        await client.delete(_SEM_CACHE_KEY)
    except Exception:  # noqa: BLE001
        pass


async def store_semantic_cache(namespace: str, query: str, payload: dict[str, Any]) -> None:
    entry = {
        "namespace": namespace,
        "vector": compute_semantic_embedding(query),
        "payload": payload,
        "ts": time.time(),
    }
    _MEMORY_SEM_CACHE.append(entry)
    if len(_MEMORY_SEM_CACHE) > 80:
        del _MEMORY_SEM_CACHE[:-80]

    try:
        client = get_redis_client()
        raw = await client.get(_SEM_CACHE_KEY)
        entries: list[dict[str, Any]] = json.loads(raw) if raw else []
        entries.append(entry)
        entries = entries[-80:]
        await client.set(_SEM_CACHE_KEY, json.dumps(entries), ex=3600)
    except Exception:  # noqa: BLE001
        pass


async def record_ai_event(
    *,
    feature: str,
    model: str,
    cache_hit: bool,
    ttft_ms: float,
    total_latency_ms: float,
    prompt_text: str,
    completion_text: str,
) -> AITelemetryEvent:
    prompt_tokens = estimate_tokens(prompt_text)
    completion_tokens = estimate_tokens(completion_text)
    event = AITelemetryEvent(
        feature=feature,
        model=model,
        cache_hit=cache_hit,
        ttft_ms=round(ttft_ms, 2),
        total_latency_ms=round(total_latency_ms, 2),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        estimated_cost_usd=estimate_cost_usd(prompt_tokens, completion_tokens, cache_hit),
        recorded_at=datetime.now(UTC),
    )
    serialized = event.model_dump(mode="json")
    _MEMORY_TELEMETRY.append(serialized)
    if len(_MEMORY_TELEMETRY) > 200:
        del _MEMORY_TELEMETRY[:-200]

    try:
        client = get_redis_client()
        raw = await client.get(_TELEMETRY_KEY)
        items: list[dict[str, Any]] = json.loads(raw) if raw else []
        items.append(serialized)
        items = items[-200:]
        await client.set(_TELEMETRY_KEY, json.dumps(items), ex=86400)
    except Exception:  # noqa: BLE001
        pass
    return event


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 2)


async def get_ai_telemetry_summary() -> AITelemetrySummary:
    items: list[dict[str, Any]] = []
    try:
        client = get_redis_client()
        raw = await client.get(_TELEMETRY_KEY)
        if raw:
            items = json.loads(raw)
    except Exception:  # noqa: BLE001
        items = []

    if not items:
        items = list(_MEMORY_TELEMETRY)

    events = [AITelemetryEvent.model_validate(item) for item in items]
    total_requests = len(events)
    cache_hits = sum(1 for e in events if e.cache_hit)
    hit_rate = round((cache_hits / total_requests) * 100.0, 2) if total_requests else 0.0
    ttfts = [e.ttft_ms for e in events]
    total_tokens = sum(e.prompt_tokens + e.completion_tokens for e in events)
    total_cost = round(sum(e.estimated_cost_usd for e in events), 6)

    return AITelemetrySummary(
        total_requests=total_requests,
        cache_hits=cache_hits,
        cache_hit_rate_pct=hit_rate,
        p50_ttft_ms=_percentile(ttfts, 50),
        p95_ttft_ms=_percentile(ttfts, 95),
        total_tokens=total_tokens,
        total_estimated_cost_usd=total_cost,
        recent_events=list(reversed(events[-15:])),
    )
