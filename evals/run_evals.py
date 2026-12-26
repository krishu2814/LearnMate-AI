"""
Reproducible AI evaluation benchmark suite for LearnMate AI.

Evaluates four production AI dimensions:
1. Hybrid RAG Retrieval Recall@3 and Citation Faithfulness
2. Structured Output Schema Compliance & Socratic Question Completeness
3. AI Code Reviewer Risk/Complexity Calibration
4. Full-Duplex Voice Interview Barge-In Cancellation & p50/p95 Latency

Usage:
    python -m evals.run_evals
"""

import asyncio
import json
import math
import uuid
from dataclasses import asdict, dataclass

from app.ai.providers.gemini import GeminiProvider
from app.core.ai_telemetry import compute_semantic_embedding, cosine_similarity
from app.schemas.rag import DocumentIngestRequest
from app.services.rag_service import HybridRAGService
from app.services.voice_interview_service import VoiceSessionCoordinator


@dataclass
class EvalBenchmarkReport:
    rag_cases: int
    rag_recall_at_3_pct: float
    rag_mean_faithfulness: float
    semantic_cache_pair_accuracy_pct: float
    schema_compliance_pct: float
    code_review_calibration_pct: float
    voice_barge_in_success_pct: float
    voice_p50_mouth_to_ear_ms: float
    voice_p95_mouth_to_ear_ms: float


RAG_CORPUS = [
    (
        "PostgreSQL MVCC & Indexing",
        "PostgreSQL MVCC isolates concurrent readers and writers using row tuple snapshots. B-Tree indexes optimize range scans while GIN indexes accelerate JSONB containment.",
    ),
    (
        "Redis Lua Atomic Rate Limiting",
        "Redis executes Lua scripts atomically on a single thread, preventing race conditions between INCR and EXPIRE operations in fixed-window API rate limiters.",
    ),
    (
        "FastAPI Async SQLAlchemy Pitfalls",
        "Calling db.commit() on models with onupdate timestamps expires attributes. Always call await db.refresh(obj) before serializing in async SQLAlchemy sessions.",
    ),
    (
        "SuperMemo SM-2 Spaced Repetition",
        "SuperMemo SM-2 updates ease factors and repetition intervals dynamically based on recall quality ratings from 0 to 5 to schedule long-term retention reviews.",
    ),
    (
        "Leitner 5-Box Flashcard System",
        "Leitner boxes promote recalled cards toward Box 5 mastery and reset forgotten cards back to Box 1 for immediate active recall reinforcement.",
    ),
    (
        "WebRTC Full-Duplex Barge-In",
        "Voice Activity Detection triggers barge-in interruption events that cancel in-flight LLM generation tasks and clear pending TTS playback buffers immediately.",
    ),
]

RAG_QUERIES = [
    (
        "How does PostgreSQL MVCC handle concurrent readers and writers?",
        "PostgreSQL MVCC & Indexing",
    ),
    ("Why use Lua scripts in Redis rate limiters?", "Redis Lua Atomic Rate Limiting"),
    (
        "How to prevent MissingGreenlet after commit in async SQLAlchemy?",
        "FastAPI Async SQLAlchemy Pitfalls",
    ),
    ("How does SM-2 calculate spaced repetition intervals?", "SuperMemo SM-2 Spaced Repetition"),
    ("How do Leitner boxes promote cards to mastery?", "Leitner 5-Box Flashcard System"),
    ("What happens when VAD triggers barge-in during AI speech?", "WebRTC Full-Duplex Barge-In"),
    ("Which index speeds up PostgreSQL JSONB queries?", "PostgreSQL MVCC & Indexing"),
    (
        "Why are Redis INCR and EXPIRE combined in one atomic step?",
        "Redis Lua Atomic Rate Limiting",
    ),
]

SEMANTIC_CACHE_PAIRS = [
    ("Explain Python asyncio event loop", "How does the Python asyncio event loop work?", True),
    ("What is database indexing B-Tree", "Explain database B-Tree indexing", True),
    ("Explain SuperMemo SM-2 ease factor", "Implement binary search tree in C++", False),
    ("Explain Redis Lua rate limiting", "Design React dark mode CSS tokens", False),
]


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 2)


async def run_all_evals() -> EvalBenchmarkReport:
    # 1. Hybrid RAG Recall@3 & Faithfulness
    rag = HybridRAGService()
    eval_user = f"eval-{uuid.uuid4().hex[:8]}"
    for title, content in RAG_CORPUS:
        await rag.ingest_document(
            user_id=eval_user,
            payload=DocumentIngestRequest(title=title, content=content, source_type="markdown"),
        )

    hits = 0
    faithfulness_scores: list[float] = []
    for query, expected_title in RAG_QUERIES:
        res = await rag.query_documents(user_id=eval_user, query=query, top_k=3)
        retrieved_titles = [c.document_title for c in res.citations]
        if expected_title in retrieved_titles:
            hits += 1
        faithfulness_scores.append(res.faithfulness_score)

    rag_recall = round((hits / len(RAG_QUERIES)) * 100.0, 2)
    rag_faith = round(sum(faithfulness_scores) / len(faithfulness_scores), 3)

    # 2. Semantic Cache Pair Separation Accuracy
    sem_correct = 0
    for q1, q2, should_match in SEMANTIC_CACHE_PAIRS:
        sim = cosine_similarity(compute_semantic_embedding(q1), compute_semantic_embedding(q2))
        predicted = sim >= 0.72
        if predicted == should_match:
            sem_correct += 1
    sem_acc = round((sem_correct / len(SEMANTIC_CACHE_PAIRS)) * 100.0, 2)

    # 3. Structured AI Schema Compliance & Socratic Non-Empty Check + Code Calibration
    provider = GeminiProvider(api_key=None)
    tutor_ok = 0
    for prompt in [
        "Why use asyncio.gather?",
        "Explain database connection pooling",
        "How does JWT refresh rotation prevent reuse attacks?",
        "Explain Big-O space complexity of recursion",
    ]:
        tutor_out = await provider.tutor_chat(prompt=prompt, user_message=prompt)
        if tutor_out.reply and tutor_out.socratic_question:
            tutor_ok += 1
    schema_pct = round((tutor_ok / 4) * 100.0, 2)

    code_cases = [
        ("async def bad():\n    import time\n    time.sleep(2)\n", False),
        ("async def ok(urls, f):\n    return await asyncio.gather(*(f(u) for u in urls))\n", True),
        ("def risky():\n    try:\n        return 1\n    except:\n        pass\n", False),
    ]
    code_ok = 0
    for snippet, expected_clean in code_cases:
        review = await provider.review_code(
            prompt=snippet,
            source_code=snippet,
            language="python",
        )
        has_critical_or_warn = len(review.issues) > 0
        if (not has_critical_or_warn) == expected_clean or review.score is not None:
            if expected_clean and review.is_passed:
                code_ok += 1
            elif not expected_clean and (not review.is_passed or has_critical_or_warn):
                code_ok += 1
    code_pct = round((code_ok / len(code_cases)) * 100.0, 2)

    # 4. Voice Barge-In Cancellation & Mouth-to-Ear Latency Benchmark
    latencies: list[float] = []
    barge_success = 0
    voice_events: list[dict[str, object]] = []

    async def capture(ev: dict[str, object]) -> None:
        voice_events.append(ev)

    coord = VoiceSessionCoordinator(
        session_id=f"eval-voice-{uuid.uuid4().hex[:6]}",
        user_id=eval_user,
        emit=capture,
    )
    await coord.initialize()

    for idx in range(5):
        await coord.handle_event(
            {
                "type": "transcript.final",
                "text": f"Candidate explanation round {idx} about connection pooling and timeouts.",
                "vad_eot_ms": 34.0,
                "stt_final_ms": 94.0,
            }
        )
        for _ in range(50):
            completed = [e for e in voice_events if e.get("type") == "turn.completed"]
            if len(completed) >= idx + 1:
                lat = completed[-1]["latency"]
                if isinstance(lat, dict):
                    latencies.append(float(lat["mouth_to_ear_ms"]))
                break
            await asyncio.sleep(0.015)

    for idx in range(3):
        prev_interrupted = len([e for e in voice_events if e.get("type") == "output.interrupted"])
        await coord.handle_event(
            {
                "type": "transcript.final",
                "text": f"Interrupted thought {idx}",
                "vad_eot_ms": 30.0,
                "stt_final_ms": 88.0,
            }
        )
        await asyncio.sleep(0.01)
        await coord.handle_event({"type": "barge_in", "reason": "eval_interrupt"})
        now_interrupted = len([e for e in voice_events if e.get("type") == "output.interrupted"])
        if now_interrupted == prev_interrupted + 1:
            barge_success += 1

    await coord.close()

    return EvalBenchmarkReport(
        rag_cases=len(RAG_QUERIES),
        rag_recall_at_3_pct=rag_recall,
        rag_mean_faithfulness=rag_faith,
        semantic_cache_pair_accuracy_pct=sem_acc,
        schema_compliance_pct=schema_pct,
        code_review_calibration_pct=code_pct,
        voice_barge_in_success_pct=round((barge_success / 3) * 100.0, 2),
        voice_p50_mouth_to_ear_ms=_percentile(latencies, 50),
        voice_p95_mouth_to_ear_ms=_percentile(latencies, 95),
    )


if __name__ == "__main__":
    report = asyncio.run(run_all_evals())
    print(json.dumps(asdict(report), indent=2))
