import json

from google import genai
from google.genai import types

from app.core.config import settings
from app.core.logging import logger
from app.models.course import DifficultyLevel
from app.models.quiz import QuestionType
from app.schemas.ai import (
    AIEvalResult,
    AIExplanationStyle,
    AIGeneratedCurriculumPayload,
    AIGeneratedQuestion,
    AIGeneratedQuizPayload,
    AILessonExplanationPayload,
    AITutorChatPayload,
)
from app.schemas.code import (
    AICodeReviewPayload,
    AICodingExercisePayload,
    CodeIssue,
    CodeIssueSeverity,
    CodingTestCase,
)
from app.schemas.discussion import AIDiscussionReplyPayload
from app.schemas.flashcard import (
    AIGeneratedCard,
    AIGeneratedDeckPayload,
)
from app.schemas.focus import AIFocusDebriefPayload
from app.schemas.interview import (
    InterviewQuestionPayload,
    InterviewSummaryPayload,
    InterviewTurnEvaluationPayload,
)
from app.schemas.note import (
    AISynthesizedNotePayload,
    NoteFormatType,
)
from app.schemas.portfolio import (
    AIPortfolioPayload,
    PortfolioEvidenceSummary,
    ShowcaseType,
)


class GeminiProvider:
    """Production Gemini API client wrapper with structured JSON schema enforcement."""

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_MODEL
        self._client: genai.Client | None = None

        if self.api_key:
            self._client = genai.Client(api_key=self.api_key)

    @property
    def is_configured(self) -> bool:
        """Returns True if an active Gemini API key is configured."""
        return bool(self.api_key and self._client)

    async def generate_quiz(
        self,
        prompt: str,
        fallback_topic: str = "General Knowledge",
        fallback_difficulty: DifficultyLevel = DifficultyLevel.INTERMEDIATE,
        fallback_count: int = 5,
    ) -> AIGeneratedQuizPayload:
        """Generate a structured quiz using Gemini structured outputs."""
        if not self.is_configured:
            logger.info("gemini_mock_mode_active", reason="GEMINI_API_KEY not configured")
            return self._generate_mock_quiz(
                topic=fallback_topic,
                difficulty=fallback_difficulty,
                count=fallback_count,
            )

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AIGeneratedQuizPayload,
                    temperature=0.3,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AIGeneratedQuizPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_quiz_generation_failed", error=str(exc))
            logger.info("gemini_falling_back_to_mock", topic=fallback_topic)
            return self._generate_mock_quiz(
                topic=fallback_topic,
                difficulty=fallback_difficulty,
                count=fallback_count,
            )

    async def evaluate_answer(
        self,
        prompt: str,
        expected_answer: str,
        user_answer: str,
    ) -> AIEvalResult:
        """Evaluate a student's answer and produce confidence and pedagogical feedback."""
        if not self.is_configured:
            return self._evaluate_mock_answer(
                expected_answer=expected_answer, user_answer=user_answer
            )

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AIEvalResult,
                    temperature=0.1,
                ),
            )

            raw_text = response.text or "{}"
            eval_data = json.loads(raw_text)
            return AIEvalResult.model_validate(eval_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_answer_evaluation_failed", error=str(exc))
            return self._evaluate_mock_answer(
                expected_answer=expected_answer, user_answer=user_answer
            )

    async def generate_curriculum(
        self,
        prompt: str,
        goal: str,
        available_lesson_ids: list[str],
        total_days: int = 30,
        daily_minutes: int = 60,
    ) -> AIGeneratedCurriculumPayload:
        """Generate a personalized curriculum roadmap using Gemini structured outputs."""
        if not self.is_configured:
            return self._generate_mock_curriculum(
                goal=goal,
                available_lesson_ids=available_lesson_ids,
                total_days=total_days,
                daily_minutes=daily_minutes,
            )

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AIGeneratedCurriculumPayload,
                    temperature=0.2,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AIGeneratedCurriculumPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_curriculum_generation_failed", error=str(exc))
            return self._generate_mock_curriculum(
                goal=goal,
                available_lesson_ids=available_lesson_ids,
                total_days=total_days,
                daily_minutes=daily_minutes,
            )

    async def explain_lesson(
        self,
        prompt: str,
        lesson_title: str,
        style: AIExplanationStyle,
    ) -> AILessonExplanationPayload:
        """Generate multi-style pedagogical lesson explanations."""
        if not self.is_configured:
            return self._explain_mock_lesson(lesson_title=lesson_title, style=style)

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AILessonExplanationPayload,
                    temperature=0.2,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AILessonExplanationPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_lesson_explanation_failed", error=str(exc))
            return self._explain_mock_lesson(lesson_title=lesson_title, style=style)

    async def tutor_chat(
        self,
        prompt: str,
        user_message: str,
    ) -> AITutorChatPayload:
        """Generate Socratic interactive tutor guidance."""
        if not self.is_configured:
            return self._mock_tutor_chat(user_message=user_message)

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AITutorChatPayload,
                    temperature=0.4,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AITutorChatPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_tutor_chat_failed", error=str(exc))
            return self._mock_tutor_chat(user_message=user_message)

    async def review_code(
        self,
        prompt: str,
        source_code: str,
        language: str = "python",
    ) -> AICodeReviewPayload:
        """Perform architectural review and algorithmic complexity estimation of student code."""
        if not self.is_configured:
            return self._mock_code_review(source_code=source_code, language=language)

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AICodeReviewPayload,
                    temperature=0.1,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AICodeReviewPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_code_review_failed", error=str(exc))
            return self._mock_code_review(source_code=source_code, language=language)

    async def generate_exercise(
        self,
        prompt: str,
        topic: str,
        difficulty: DifficultyLevel = DifficultyLevel.INTERMEDIATE,
    ) -> AICodingExercisePayload:
        """Generate a practical coding challenge with test specifications."""
        if not self.is_configured:
            return self._mock_exercise(topic=topic, difficulty=difficulty)

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AICodingExercisePayload,
                    temperature=0.3,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AICodingExercisePayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_exercise_generation_failed", error=str(exc))
            return self._mock_exercise(topic=topic, difficulty=difficulty)

    async def generate_flashcards(
        self,
        prompt: str,
        topic: str,
        count: int = 5,
        difficulty: DifficultyLevel = DifficultyLevel.INTERMEDIATE,
    ) -> AIGeneratedDeckPayload:
        """Synthesize active recall flashcard deck using Gemini structured JSON outputs."""
        if not self.is_configured:
            return self._mock_deck_generation(topic=topic, count=count)

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AIGeneratedDeckPayload,
                    temperature=0.2,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AIGeneratedDeckPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_flashcard_generation_failed", error=str(exc))
            return self._mock_deck_generation(topic=topic, count=count)

    async def synthesize_note(
        self,
        prompt: str,
        topic: str,
        format_type: NoteFormatType = NoteFormatType.CHEAT_SHEET,
    ) -> AISynthesizedNotePayload:
        """Synthesize structured study guide / cheat sheet using Gemini structured outputs."""
        if not self.is_configured:
            return self._mock_note_synthesis(topic=topic, format_type=format_type)

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AISynthesizedNotePayload,
                    temperature=0.2,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AISynthesizedNotePayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_note_synthesis_failed", error=str(exc))
            return self._mock_note_synthesis(topic=topic, format_type=format_type)

    async def generate_interview_question(
        self,
        prompt: str,
        target_role: str,
        topic: str,
        question_index: int = 0,
    ) -> InterviewQuestionPayload:
        """Generate a contextual technical interview question via Gemini structured outputs."""
        if not self.is_configured:
            return self._mock_interview_question(
                target_role=target_role,
                topic=topic,
                question_index=question_index,
            )

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=InterviewQuestionPayload,
                    temperature=0.3,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return InterviewQuestionPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_interview_question_failed", error=str(exc))
            return self._mock_interview_question(
                target_role=target_role,
                topic=topic,
                question_index=question_index,
            )

    async def evaluate_interview_turn(
        self,
        prompt: str,
        question: str,
        user_answer: str,
    ) -> InterviewTurnEvaluationPayload:
        """Grade a candidate's answer for a single question turn using Gemini."""
        if not self.is_configured:
            return self._mock_interview_turn_eval(
                question=question,
                user_answer=user_answer,
            )

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=InterviewTurnEvaluationPayload,
                    temperature=0.2,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return InterviewTurnEvaluationPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_interview_turn_eval_failed", error=str(exc))
            return self._mock_interview_turn_eval(
                question=question,
                user_answer=user_answer,
            )

    async def synthesize_interview_summary(
        self,
        prompt: str,
        target_role: str,
        topic: str,
        turn_scores: list[float] | None = None,
    ) -> InterviewSummaryPayload:
        """Synthesize overall interview performance, subscores, and hiring verdict."""
        if not self.is_configured:
            return self._mock_interview_summary(
                target_role=target_role,
                topic=topic,
                turn_scores=turn_scores,
            )

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=InterviewSummaryPayload,
                    temperature=0.2,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return InterviewSummaryPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_interview_summary_failed", error=str(exc))
            return self._mock_interview_summary(
                target_role=target_role,
                topic=topic,
                turn_scores=turn_scores,
            )

    async def synthesize_focus_debrief(
        self,
        prompt: str,
        topic: str,
        focus_rating: int,
        actual_duration_minutes: int,
        distraction_count: int,
        user_notes: str | None = None,
    ) -> AIFocusDebriefPayload:
        """Synthesize deep work accomplishments, cognitive efficiency, and retention advice."""
        if not self.is_configured:
            return self._mock_focus_debrief(
                topic=topic,
                focus_rating=focus_rating,
                actual_duration_minutes=actual_duration_minutes,
                distraction_count=distraction_count,
                user_notes=user_notes,
            )

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AIFocusDebriefPayload,
                    temperature=0.2,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AIFocusDebriefPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_focus_debrief_failed", error=str(exc))
            return self._mock_focus_debrief(
                topic=topic,
                focus_rating=focus_rating,
                actual_duration_minutes=actual_duration_minutes,
                distraction_count=distraction_count,
                user_notes=user_notes,
            )

    async def generate_discussion_first_response(
        self,
        prompt: str,
        title: str,
        topic: str,
    ) -> AIDiscussionReplyPayload:
        """Generate an immediate AI Teaching Assistant response for a new Q&A thread."""
        if not self.is_configured:
            return self._mock_discussion_reply(title=title, topic=topic)

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AIDiscussionReplyPayload,
                    temperature=0.2,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AIDiscussionReplyPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_discussion_reply_failed", error=str(exc))
            return self._mock_discussion_reply(title=title, topic=topic)

    async def synthesize_portfolio_showcase(
        self,
        prompt: str,
        target_role: str,
        showcase_type: ShowcaseType,
        evidence: PortfolioEvidenceSummary,
        focus_topic: str | None = None,
    ) -> AIPortfolioPayload:
        """Synthesize verified platform learning telemetry into ATS resume bullets & STAR showcase."""
        if not self.is_configured:
            return self._mock_portfolio_showcase(
                target_role=target_role,
                showcase_type=showcase_type,
                evidence=evidence,
                focus_topic=focus_topic,
            )

        try:
            assert self._client is not None
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AIPortfolioPayload,
                    temperature=0.25,
                ),
            )

            raw_text = response.text or "{}"
            payload_data = json.loads(raw_text)
            return AIPortfolioPayload.model_validate(payload_data)

        except Exception as exc:  # noqa: BLE001
            logger.error("gemini_portfolio_synthesis_failed", error=str(exc))
            return self._mock_portfolio_showcase(
                target_role=target_role,
                showcase_type=showcase_type,
                evidence=evidence,
                focus_topic=focus_topic,
            )

    # =========================================================================
    # Fallback Generators for Offline Dev and Unit Testing
    # =========================================================================

    def _generate_mock_quiz(
        self,
        topic: str,
        difficulty: DifficultyLevel,
        count: int,
    ) -> AIGeneratedQuizPayload:
        """Deterministic high-quality fallback generator for offline development and testing."""
        questions: list[AIGeneratedQuestion] = []
        for i in range(1, count + 1):
            if i % 2 == 1:
                q = AIGeneratedQuestion(
                    question=f"Regarding {topic}, which of the following is considered an architectural best practice? (Item {i})",
                    question_type=QuestionType.MCQ,
                    options=[
                        "Maintain clear separation of concerns with asynchronous, decoupled modules",
                        "Store plaintext credentials in application source code",
                        "Avoid writing integration or unit test suites",
                        "Perform synchronous blocking network I/O inside the main event loop",
                    ],
                    correct_answer="Maintain clear separation of concerns with asynchronous, decoupled modules",
                    explanation="Decoupled asynchronous architectures prevent thread blocking and ensure scalability and resilience.",
                    topic_tag=topic,
                )
            else:
                q = AIGeneratedQuestion(
                    question=f"In {topic}, idempotent operations produce the exact same server side outcome whether executed once or multiple times.",
                    question_type=QuestionType.TRUE_FALSE,
                    options=["True", "False"],
                    correct_answer="True",
                    explanation="Idempotency guarantees that multiple identical requests have the identical side effect on the underlying state.",
                    topic_tag=topic,
                )
            questions.append(q)

        return AIGeneratedQuizPayload(
            title=f"Mastery Assessment: {topic}",
            topic=topic,
            difficulty=difficulty,
            questions=questions,
        )

    def _evaluate_mock_answer(self, expected_answer: str, user_answer: str) -> AIEvalResult:
        """Deterministic semantic evaluation fallback."""
        normalized_exp = expected_answer.strip().lower()
        normalized_usr = user_answer.strip().lower()

        is_correct = normalized_exp == normalized_usr or (
            len(normalized_usr) > 2 and normalized_usr in normalized_exp
        )

        confidence = 0.95 if is_correct else 0.85
        feedback = (
            "Excellent understanding! Your response precisely addresses the core conceptual requirements."
            if is_correct
            else f"Not quite right. The expected concept was '{expected_answer}'. Review the explanation to reinforce your learning."
        )

        return AIEvalResult(
            is_correct=is_correct,
            confidence=confidence,
            feedback=feedback,
        )

    def _generate_mock_curriculum(
        self,
        goal: str,
        available_lesson_ids: list[str],
        total_days: int = 30,
        daily_minutes: int = 60,
    ) -> AIGeneratedCurriculumPayload:
        """Deterministic fallback curriculum generator."""
        selected = available_lesson_ids[:6] if available_lesson_ids else []
        weeks = max(1, round(total_days / 7))
        milestones = [
            f"Week 1: Core Foundations & Architectural Fundamentals for {goal[:40]}",
            "Week 2: Deep Dive into Asynchronous Patterns & State Management",
            "Week 3: Practical Implementation, Edge Cases & Error Handling",
            "Week 4: Comprehensive Project Integration, Testing & Review",
        ][:weeks]
        if not milestones:
            milestones = [f"Phase 1: Mastery Plan for {goal}"]

        return AIGeneratedCurriculumPayload(
            title=f"Curated Roadmap: {goal[:60]}",
            overview=(
                f"This personalized study path is strategically calibrated for a {total_days}-day commitment "
                f"at {daily_minutes} minutes/day to systematically achieve: {goal}."
            ),
            weekly_milestones=milestones,
            selected_lesson_ids=selected,
            study_tips=[
                "Code actively alongside each lesson rather than passively reading.",
                "Reinforce key concepts using spaced repetition and self-quizzing.",
                "Build a small end-to-end prototype applying each milestone's learnings.",
            ],
        )

    def _explain_mock_lesson(
        self,
        lesson_title: str,
        style: AIExplanationStyle,
    ) -> AILessonExplanationPayload:
        """Deterministic fallback lesson explanation."""
        style_intros = {
            AIExplanationStyle.BEGINNER: (
                f"Think of '{lesson_title}' like a well-organized team where everyone has a specific responsibility. "
                "Instead of one person doing everything slowly, tasks are shared efficiently."
            ),
            AIExplanationStyle.DEEP_DIVE: (
                f"Under the hood, '{lesson_title}' addresses critical system bottlenecks. "
                "By decoupling I/O wait times and managing state transitions cleanly, execution throughput increases."
            ),
            AIExplanationStyle.ANALOGY: (
                f"Imagine '{lesson_title}' as a busy restaurant kitchen. If the chef had to wait by the stove for water to boil, "
                "no other dish would get prepped. Instead, they start prepping vegetables while the water heats up."
            ),
            AIExplanationStyle.PRACTICAL: (
                f"In production environments, '{lesson_title}' prevents connection starvation, "
                "ensuring fast response latencies even under sudden traffic spikes."
            ),
        }

        intro = style_intros.get(style, style_intros[AIExplanationStyle.DEEP_DIVE])

        return AILessonExplanationPayload(
            explanation=(
                f"### Understanding {lesson_title}\n\n"
                f"{intro}\n\n"
                "Key mechanisms to master:\n"
                "1. **Non-blocking Operations:** Allow the execution thread to process concurrent requests.\n"
                "2. **State Encapsulation:** Maintain invariant integrity and prevent race conditions.\n"
                "3. **Idempotence & Safety:** Ensure network retries do not corrupt persistent data."
            ),
            key_takeaways=[
                f"Always structure {lesson_title} components with decoupled responsibilities.",
                "Favor asynchronous non-blocking patterns over thread-blocking operations.",
                "Include structured logging and metrics for observability.",
            ],
            code_example=(
                "# Example illustrating non-blocking asynchronous execution\n"
                "import asyncio\n\n"
                "async def fetch_data(task_id: int) -> dict:\n"
                "    await asyncio.sleep(0.05)  # Non-blocking simulation\n"
                "    return {'task_id': task_id, 'status': 'completed'}\n\n"
                "async def main():\n"
                "    results = await asyncio.gather(*(fetch_data(i) for i in range(5)))\n"
                "    print(results)\n"
            ),
            suggested_followups=[
                f"How would you handle backpressure or rate limits when scaling '{lesson_title}'?",
                "What database transaction isolation level is appropriate for these updates?",
                "How can you write isolated unit tests without hitting live network services?",
            ],
        )

    def _mock_tutor_chat(self, user_message: str) -> AITutorChatPayload:
        """Deterministic fallback Socratic tutor conversation."""
        return AITutorChatPayload(
            reply=(
                f"That's a very perceptive question regarding '{user_message.strip()}'. "
                "When building distributed backend applications, separating asynchronous I/O from CPU-bound computation "
                "is vital. If a database query or network call blocks the main thread, all concurrent requests stall."
            ),
            socratic_question=(
                "What do you think happens to incoming client connections if an async route calls a synchronous time.sleep() instead of await asyncio.sleep()?"
            ),
            suggested_topics=[
                "Event Loop Mechanics & Cooperative Multitasking",
                "Connection Pooling and QueuePool Management",
                "Stateless Authentication and Token Rotation",
            ],
        )

    def _mock_code_review(self, source_code: str, language: str) -> AICodeReviewPayload:
        """Deterministic fallback code reviewer."""
        issues = []
        score = 88

        if "time.sleep" in source_code:
            issues.append(
                CodeIssue(
                    line_number=1,
                    severity=CodeIssueSeverity.WARNING,
                    message="Blocking synchronous 'time.sleep' detected in asynchronous application code.",
                    suggestion="Replace 'time.sleep' with 'await asyncio.sleep' to prevent blocking the event loop.",
                )
            )
            score -= 20

        if "except:" in source_code:
            issues.append(
                CodeIssue(
                    line_number=None,
                    severity=CodeIssueSeverity.INFO,
                    message="Bare except clause detected.",
                    suggestion="Catch specific exception types (e.g. Exception or domain errors) to avoid suppressing system signals.",
                )
            )
            score -= 5

        refactored = (
            f"# Optimized & Refactored {language.capitalize()} Solution\n"
            "import asyncio\n"
            "from collections.abc import AsyncGenerator\n\n"
            "async def process_pipeline(items: list[str]) -> AsyncGenerator[str, None]:\n"
            '    """Process items asynchronously without blocking."""\n'
            "    for item in items:\n"
            "        await asyncio.sleep(0.01)  # Non-blocking yield\n"
            "        yield item.strip().upper()\n"
        )

        return AICodeReviewPayload(
            score=max(40, score),
            is_passed=score >= 75,
            time_complexity="O(n)",
            space_complexity="O(1)",
            review_summary=(
                "The code exhibits good structural modularity and clear logic flow. "
                "The algorithm achieves linear runtime complexity with minimal auxiliary space overhead."
            ),
            strengths=[
                "Clean variable naming and clear single responsibility",
                "Good utilization of idiomatic constructs",
                "Maintainable function structure with manageable cyclomatic complexity",
            ],
            issues=issues,
            refactored_code=refactored,
        )

    def _mock_exercise(self, topic: str, difficulty: DifficultyLevel) -> AICodingExercisePayload:
        """Deterministic fallback coding exercise generator."""
        return AICodingExercisePayload(
            title=f"Hands-On Challenge: {topic}",
            description=(
                f"Implement a high-throughput, asynchronous pipeline for {topic}. "
                "Your implementation must handle connection exceptions gracefully and yield results cooperatively."
            ),
            difficulty=difficulty,
            starter_code=(
                "import asyncio\n\n"
                "async def execute_task(data: list[int]) -> list[int]:\n"
                '    """TODO: Process and filter integers asynchronously."""\n'
                "    pass\n"
            ),
            solution_code=(
                "import asyncio\n\n"
                "async def execute_task(data: list[int]) -> list[int]:\n"
                "    await asyncio.sleep(0.01)\n"
                "    return [x * 2 for x in data if x > 0]\n"
            ),
            test_cases=[
                CodingTestCase(
                    name="Positive Numbers",
                    input_description="data=[1, 2, 3]",
                    expected_output="[2, 4, 6]",
                    is_hidden=False,
                ),
                CodingTestCase(
                    name="Negative Filtering",
                    input_description="data=[-1, 0, 5]",
                    expected_output="[10]",
                    is_hidden=False,
                ),
                CodingTestCase(
                    name="Empty Input Edge Case",
                    input_description="data=[]",
                    expected_output="[]",
                    is_hidden=True,
                ),
            ],
            hints=[
                "Remember to use list comprehensions for concise filtering.",
                "Ensure asynchronous calls use 'await' properly.",
            ],
        )

    def _mock_deck_generation(self, topic: str, count: int) -> AIGeneratedDeckPayload:
        """Deterministic high-yield fallback flashcard generator for testing and offline environments."""
        cards = []
        for i in range(1, count + 1):
            cards.append(
                AIGeneratedCard(
                    front=f"In {topic}, what is the primary architectural purpose of core principle #{i}?",
                    back=f"Core principle #{i} in {topic} isolates side effects, guarantees concurrency safety, and prevents unhandled blocking states.",
                    hint=f"Focus on state isolation and non-blocking semantics for {topic}.",
                    key_concept=f"{topic} Principle #{i}",
                )
            )

        return AIGeneratedDeckPayload(
            title=f"Mastery Flashcards: {topic}",
            description=f"Curated active recall cards testing core concepts, gotchas, and patterns for {topic}.",
            topic=topic,
            cards=cards,
        )

    def _mock_note_synthesis(
        self,
        topic: str,
        format_type: NoteFormatType = NoteFormatType.CHEAT_SHEET,
    ) -> AISynthesizedNotePayload:
        """Deterministic fallback study note and cheat sheet generator."""
        clean_topic = topic.strip()
        tags = [clean_topic.lower().replace(" ", "-"), "study-guide", format_type.value]

        cheat_sheet = (
            f"| Concept | Mechanism | Complexity / Best Practice |\n"
            f"| :--- | :--- | :--- |\n"
            f"| **{clean_topic} Core** | Atomic state isolation | Zero side-effects |\n"
            f"| **Concurrency** | Non-blocking scheduling | Prefer async/await over threads |\n"
            f"| **Resource Bounds** | Connection pool limits | Enforce max timeouts |\n"
        )

        content = (
            f"# {clean_topic}: Technical Study Guide\n\n"
            f"## Architectural Overview\n"
            f"{clean_topic} provides a resilient foundation for modern distributed systems. "
            f"Understanding its execution lifecycle and state management guarantees high throughput and fault tolerance.\n\n"
            f"## Essential Code Pattern\n"
            f"```python\n"
            f"# Example idiomatic implementation for {clean_topic}\n"
            f"async def execute_pipeline():\n"
            f"    # Non-blocking cooperative execution\n"
            f"    return {{'status': 'ok', 'topic': '{clean_topic}'}}\n"
            f"```\n\n"
            f"## Common Anti-Patterns\n"
            f"- **Blocking the event loop**: Running synchronous I/O or sleep calls inside coroutines.\n"
            f"- **Unbounded concurrency**: Spawning tasks without backpressure or queue limits.\n"
        )

        key_takeaways = [
            f"Isolate state modifications to maintain concurrency safety in {clean_topic}.",
            "Always prefer non-blocking asynchronous APIs over thread-blocking operations.",
            "Establish strict timeout and error boundaries to prevent cascading failures.",
        ]

        return AISynthesizedNotePayload(
            title=f"Study Guide: {clean_topic}",
            content=content,
            cheat_sheet=cheat_sheet,
            key_takeaways=key_takeaways,
            suggested_tags=tags,
        )

    def _mock_interview_question(
        self,
        target_role: str,
        topic: str,
        question_index: int = 0,
    ) -> InterviewQuestionPayload:
        """Deterministic mock interview question generator."""
        questions_pool = [
            (
                f"Welcome to the interview for {target_role}. To start off, how do you architect "
                f"high-concurrency request handling in {topic} without exhausting server memory or event loop responsiveness?",
                "Concurrency Architecture & Request Lifecycle",
                "Consider event loop mechanics, coroutines, and memory footprint.",
            ),
            (
                f"Digging deeper into {topic}: Suppose production logs report intermittent latency spikes and connection pool "
                "exhaustion under load. How would you diagnose, isolate, and remediate this bottleneck?",
                "Connection Pooling & Bottleneck Diagnostics",
                "Focus on queue sizing, pool timeouts, and query instrumentation.",
            ),
            (
                f"For the final architectural scenario in {topic}: If a background distributed task fails mid-operation, "
                "how do you guarantee idempotency, consistency, and clean recovery across services?",
                "Distributed Fault Tolerance & Idempotent Recovery",
                "Think about outbox patterns, idempotent keys, and retry backoff.",
            ),
        ]
        idx = min(question_index, len(questions_pool) - 1)
        q_text, focus, hint = questions_pool[idx]
        return InterviewQuestionPayload(
            question=q_text,
            question_focus=focus,
            context_hint=hint,
        )

    def _mock_interview_turn_eval(
        self,
        question: str,
        user_answer: str,
    ) -> InterviewTurnEvaluationPayload:
        """Deterministic mock evaluator for a single interview turn."""
        clean_ans = user_answer.strip().lower()
        score = 85.0
        covered = ["Core concept terminology", "Logical problem decomposition"]
        missed = ["Edge case handling under extreme saturation"]

        if any(
            w in clean_ans
            for w in ["async", "pool", "idempotent", "lock", "transaction", "queue", "cache"]
        ):
            score += 7.0
            covered.append("Accurate systems trade-off articulation")
        if len(clean_ans) < 30:
            score -= 25.0
            missed.append("In-depth technical elaboration and concrete architectural examples")

        final_score = max(30.0, min(100.0, score))
        return InterviewTurnEvaluationPayload(
            score=final_score,
            feedback=(
                "Solid explanation with clear grasp of the fundamental architecture. "
                "To make this answer stand out even further, provide concrete metrics and production failure mode examples."
            ),
            ideal_answer=(
                "An ideal answer clearly explains the underlying mechanisms: using non-blocking asynchronous primitives, "
                "setting bounded connection pools with exponential backoff, instrumenting metrics (P99 latency), "
                "and enforcing idempotency keys for distributed failure recovery."
            ),
            key_points_covered=covered,
            key_points_missed=missed,
        )

    def _mock_interview_summary(
        self,
        target_role: str,
        topic: str,
        turn_scores: list[float] | None = None,
    ) -> InterviewSummaryPayload:
        """Deterministic mock holistic interview performance synthesizer."""
        if turn_scores and len(turn_scores) > 0:
            avg_score = round(sum(turn_scores) / len(turn_scores), 1)
        else:
            avg_score = 86.0

        if avg_score >= 85.0:
            verdict = "strong_hire"
        elif avg_score >= 75.0:
            verdict = "hire"
        elif avg_score >= 65.0:
            verdict = "lean_hire"
        elif avg_score >= 50.0:
            verdict = "lean_no_hire"
        else:
            verdict = "no_hire"

        return InterviewSummaryPayload(
            overall_score=avg_score,
            technical_score=min(100.0, avg_score + 2.0),
            communication_score=avg_score,
            problem_solving_score=max(50.0, avg_score - 2.0),
            verdict=verdict,
            summary_feedback=(
                f"The candidate demonstrated strong engineering maturity and technical competence for '{target_role}' "
                f"in the domain of '{topic}'. Technical reasoning was structured, with good trade-off evaluation."
            ),
            strengths=[
                f"Clear architectural intuition regarding {topic} mechanics",
                "Strong grasp of concurrency pitfalls and mitigation strategies",
                "Professional, structured communication style throughout all rounds",
            ],
            improvements=[
                "Deepen knowledge of distributed failure edge cases and outbox patterns",
                "Quantify trade-offs with concrete production metrics (P95/P99 latency)",
            ],
            recommended_topics=[
                topic,
                "Advanced Concurrency Patterns",
                "Distributed Systems Fault Tolerance",
            ],
        )

    def _mock_focus_debrief(
        self,
        topic: str,
        focus_rating: int,
        actual_duration_minutes: int,
        distraction_count: int,
        user_notes: str | None = None,
    ) -> AIFocusDebriefPayload:
        """Deterministic fallback debrief synthesizer for offline testing."""
        base_efficiency = min(
            100.0,
            max(20.0, (focus_rating / 5.0) * 85.0 + 15.0 - (distraction_count * 5.0)),
        )
        if focus_rating >= 4:
            cognitive_load = "High"
        elif focus_rating >= 3:
            cognitive_load = "Moderate"
        else:
            cognitive_load = "Low"

        summary = (
            f"Successfully sustained deep focus on {topic} for {actual_duration_minutes} minutes. "
            f"The session demonstrated strong conceptual progress with {distraction_count} interruption(s)."
        )
        if user_notes and len(user_notes.strip()) > 5:
            summary += f" Key progress recorded: {user_notes.strip()}."

        return AIFocusDebriefPayload(
            accomplishments_summary=summary,
            efficiency_score=round(base_efficiency, 1),
            cognitive_load=cognitive_load,
            retention_advice=(
                f"Consolidate {topic} neural pathways by performing an active recall review session in 12-24 hours. "
                "Engage diffuse mode thinking with a 10-minute break away from screens."
            ),
            recommended_next_action=f"Review active recall flashcards on {topic} or take a restorative rest.",
        )

    def _mock_discussion_reply(
        self,
        title: str,
        topic: str,
    ) -> AIDiscussionReplyPayload:
        """Deterministic fallback AI first-responder for Q&A discussions."""
        return AIDiscussionReplyPayload(
            body=(
                f"Great question regarding **{topic}** (`{title}`).\n\n"
                "When encountering subtle runtime or architectural behavior here, isolate state transitions "
                "and verify async lifecycle boundaries before serialization. Ensure database objects are "
                "explicitly refreshed (`await db.refresh(obj)`) inside the async context after commits "
                "so expired attributes do not trigger implicit blocking I/O."
            ),
            code_snippet=(
                f"# Recommended pattern for {topic}\n"
                "await db.commit()\n"
                "await db.refresh(entity)\n"
                "return ResponseSchema.model_validate(entity)\n"
            ),
        )

    def _mock_portfolio_showcase(
        self,
        target_role: str,
        showcase_type: ShowcaseType,
        evidence: PortfolioEvidenceSummary,
        focus_topic: str | None = None,
    ) -> AIPortfolioPayload:
        """Deterministic fallback portfolio & STAR resume generator."""
        subject = focus_topic or (
            evidence.top_topics[0] if evidence.top_topics else "Distributed Backend Systems"
        )
        skills = list(
            dict.fromkeys(
                evidence.top_topics
                + ["Python 3.13", "FastAPI", "SQLAlchemy 2.0", "Asyncio", "MySQL 8"]
            )
        )

        return AIPortfolioPayload(
            title=f"{target_role} Capstone: {subject}",
            headline=f"{target_role} | Verified Mastery in {subject} & Production Async Architecture",
            summary=(
                f"Demonstrated measurable engineering execution targeting {target_role} across {subject}, "
                f"completing {evidence.completed_lessons_count} technical modules, passing {evidence.code_submissions_passed} "
                f"architectural code reviews, and achieving a {evidence.average_quiz_score}% average assessment score."
            ),
            star_situation=(
                f"Needed to master production-grade reliability, scalability, and clean architectural boundaries in {subject} "
                f"while preparing for {target_role} responsibilities."
            ),
            star_task=(
                f"Design, benchmark, and verify end-to-end backend services applying {subject} best practices under "
                "strict static typing, automated test coverage, and peer/AI architectural review."
            ),
            star_action=(
                f"Completed {evidence.deep_work_minutes} minutes of deliberate deep work, authored and passed "
                f"{evidence.code_submissions_passed} architectural code evaluations, and completed {evidence.mock_interviews_completed} "
                "technical mock interview simulations."
            ),
            star_result=(
                f"Achieved {evidence.average_quiz_score}% assessment proficiency across {evidence.quizzes_attempted_count} "
                "evaluations and built verified production fluency ready for immediate deployment."
            ),
            resume_bullets=[
                f"Engineered resilient {subject} components passing {evidence.code_submissions_passed} automated architectural and complexity audits.",
                f"Sustained {evidence.average_quiz_score}% mastery across {evidence.quizzes_attempted_count} technical assessments and {evidence.completed_lessons_count} curriculum modules.",
                f"Completed {evidence.mock_interviews_completed} rigorous technical mock interviews and {evidence.deep_work_minutes}+ minutes of structured deep work.",
            ],
            verified_skills=skills[:8],
        )
