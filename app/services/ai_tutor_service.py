import asyncio
import json
import time
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts.tutor_prompts import (
    build_lesson_explanation_prompt,
    build_socratic_tutor_prompt,
)
from app.ai.providers.gemini import GeminiProvider
from app.core.ai_telemetry import (
    lookup_semantic_cache,
    record_ai_event,
    store_semantic_cache,
)
from app.core.exceptions import BadRequestException, NotFoundException
from app.repositories.learning_repo import LearningRepository
from app.schemas.ai import (
    AILessonExplainRequest,
    AILessonExplainResponse,
    AITutorChatRequest,
    AITutorChatResponse,
)


class AITutorService:
    """Service providing intelligent Socratic tutoring and lesson conceptual explanations."""

    def __init__(self, db: AsyncSession, ai_provider: GeminiProvider | None = None):
        self.db = db
        self.learning_repo = LearningRepository(db)
        self.ai_provider = ai_provider or GeminiProvider()

    async def explain_lesson(
        self,
        payload: AILessonExplainRequest,
    ) -> AILessonExplainResponse:
        """Generate a structured, style-tailored explanation of a lesson."""
        if not payload.lesson_id:
            raise BadRequestException("lesson_id is required to explain a lesson")

        lesson = await self.learning_repo.get_lesson_by_id(payload.lesson_id)
        if not lesson:
            raise NotFoundException(f"Lesson '{payload.lesson_id}' not found")

        prompt = build_lesson_explanation_prompt(
            lesson_title=lesson.title,
            lesson_content=lesson.content,
            style=payload.style.value,
            focus_question=payload.focus_question,
        )

        result = await self.ai_provider.explain_lesson(
            prompt=prompt,
            lesson_title=lesson.title,
            style=payload.style,
        )

        return AILessonExplainResponse(
            lesson_id=lesson.id,
            lesson_title=lesson.title,
            style=payload.style,
            explanation=result.explanation,
            key_takeaways=result.key_takeaways,
            code_example=result.code_example,
            suggested_followups=result.suggested_followups,
        )

    async def tutor_chat(
        self,
        payload: AITutorChatRequest,
    ) -> AITutorChatResponse:
        """Engage in interactive Socratic tutoring, optionally grounded in lesson content."""
        start = time.perf_counter()
        lesson_title = None
        lesson_content = None

        if payload.lesson_id:
            lesson = await self.learning_repo.get_lesson_by_id(payload.lesson_id)
            if lesson:
                lesson_title = lesson.title
                lesson_content = lesson.content

        cache_ns = f"tutor:{payload.lesson_id or 'global'}"
        if not payload.history:
            cached = await lookup_semantic_cache(cache_ns, payload.message)
            if cached:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                await record_ai_event(
                    feature="tutor_chat",
                    model=self.ai_provider.model,
                    cache_hit=True,
                    ttft_ms=elapsed_ms,
                    total_latency_ms=elapsed_ms,
                    prompt_text=payload.message,
                    completion_text=str(cached.get("reply", "")),
                )
                return AITutorChatResponse.model_validate(cached)

        history_dicts = [msg.model_dump() for msg in payload.history]

        prompt = build_socratic_tutor_prompt(
            message=payload.message,
            lesson_title=lesson_title,
            lesson_content=lesson_content,
            history=history_dicts,
        )

        result = await self.ai_provider.tutor_chat(
            prompt=prompt,
            user_message=payload.message,
        )
        total_ms = (time.perf_counter() - start) * 1000.0
        response_obj = AITutorChatResponse(
            reply=result.reply,
            socratic_question=result.socratic_question,
            suggested_topics=result.suggested_topics,
        )
        if not payload.history:
            await store_semantic_cache(cache_ns, payload.message, response_obj.model_dump())

        await record_ai_event(
            feature="tutor_chat",
            model=self.ai_provider.model,
            cache_hit=False,
            ttft_ms=total_ms,
            total_latency_ms=total_ms,
            prompt_text=prompt,
            completion_text=result.reply,
        )
        return response_obj

    async def stream_tutor_chat(
        self,
        payload: AITutorChatRequest,
    ) -> AsyncGenerator[str, None]:
        """Stream Socratic tutor tokens over SSE with semantic cache and TTFT telemetry."""
        start = time.perf_counter()
        lesson_title = None
        lesson_content = None
        if payload.lesson_id:
            lesson = await self.learning_repo.get_lesson_by_id(payload.lesson_id)
            if lesson:
                lesson_title = lesson.title
                lesson_content = lesson.content

        cache_ns = f"tutor:{payload.lesson_id or 'global'}"
        cached = (
            await lookup_semantic_cache(cache_ns, payload.message) if not payload.history else None
        )
        cache_hit = cached is not None

        if cached:
            reply_text = str(cached.get("reply", ""))
            socratic_q = cached.get("socratic_question")
            topics = list(cached.get("suggested_topics", []))
            prompt_text = payload.message
        else:
            history_dicts = [msg.model_dump() for msg in payload.history]
            prompt_text = build_socratic_tutor_prompt(
                message=payload.message,
                lesson_title=lesson_title,
                lesson_content=lesson_content,
                history=history_dicts,
            )
            result = await self.ai_provider.tutor_chat(
                prompt=prompt_text,
                user_message=payload.message,
            )
            reply_text = result.reply
            socratic_q = result.socratic_question
            topics = result.suggested_topics
            if not payload.history:
                await store_semantic_cache(
                    cache_ns,
                    payload.message,
                    {
                        "reply": reply_text,
                        "socratic_question": socratic_q,
                        "suggested_topics": topics,
                    },
                )

        ttft_ms = round((time.perf_counter() - start) * 1000.0, 2)
        yield f"event: meta\ndata: {json.dumps({'cache_hit': cache_hit, 'ttft_ms': ttft_ms})}\n\n"

        words = reply_text.split(" ")
        for idx, word in enumerate(words):
            token = word if idx == 0 else f" {word}"
            yield f"event: delta\ndata: {json.dumps({'token': token})}\n\n"
            await asyncio.sleep(0.012 if not cache_hit else 0.004)

        total_ms = round((time.perf_counter() - start) * 1000.0, 2)
        event = await record_ai_event(
            feature="tutor_stream",
            model=self.ai_provider.model,
            cache_hit=cache_hit,
            ttft_ms=ttft_ms,
            total_latency_ms=total_ms,
            prompt_text=prompt_text,
            completion_text=reply_text,
        )
        done_payload = {
            "reply": reply_text,
            "socratic_question": socratic_q,
            "suggested_topics": topics,
            "cache_hit": cache_hit,
            "ttft_ms": ttft_ms,
            "total_latency_ms": total_ms,
            "estimated_cost_usd": event.estimated_cost_usd,
        }
        yield f"event: done\ndata: {json.dumps(done_payload)}\n\n"
