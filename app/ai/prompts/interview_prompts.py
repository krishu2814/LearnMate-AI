"""Prompt builders for interactive AI mock interviews and technical viva simulator."""

from app.models.course import DifficultyLevel
from app.models.interview import InterviewPersona

PERSONA_INSTRUCTIONS: dict[InterviewPersona, str] = {
    InterviewPersona.RIGOROUS_FAANG: (
        "You are a Bar Raiser Principal Engineer at a Tier-1 tech company (FAANG/Big Tech). "
        "Your interviewing style is exacting, precise, and focused on large-scale distributed systems, "
        "bottlenecks, algorithmic complexity, concurrency pitfalls, and high-availability trade-offs."
    ),
    InterviewPersona.PRAGMATIC_STARTUP: (
        "You are a Founding Staff Engineer at a hyper-growth tech startup. "
        "Your style is fast-paced, pragmatic, and hands-on. You prioritize shipping velocity, "
        "production resilience, maintainability, database query performance, and practical system design."
    ),
    InterviewPersona.ENCOURAGING: (
        "You are an empathetic, encouraging Staff Engineering Mentor. "
        "Your style is collaborative and supportive. You structure questions clearly and help "
        "the candidate showcase their best reasoning and architectural intuition without undue stress."
    ),
    InterviewPersona.ACADEMIC_VIVA: (
        "You are a distinguished Computer Science Professor conducting an oral viva exam. "
        "Your style is academically rigorous, testing foundational principles, formal guarantees, "
        "theoretical invariants, and deep conceptual clarity."
    ),
}


def build_interview_question_prompt(
    target_role: str,
    topic: str,
    difficulty: DifficultyLevel,
    persona: InterviewPersona,
    question_index: int,
    total_questions: int,
    previous_turns: list[dict[str, str]] | None = None,
) -> str:
    """Build prompt instructing Gemini to pose the next contextual interview question."""
    persona_desc = PERSONA_INSTRUCTIONS.get(
        persona, PERSONA_INSTRUCTIONS[InterviewPersona.PRAGMATIC_STARTUP]
    )

    history_str = ""
    if previous_turns:
        history_str = "\n### Previous Conversation & Questions Asked So Far:\n"
        for idx, t in enumerate(previous_turns, start=1):
            history_str += f"Round {idx}:\n"
            history_str += f"Question: {t.get('question', '')}\n"
            history_str += f"Candidate Answer: {t.get('answer', 'N/A')}\n"

    stage_note = (
        "This is the opening question of the interview. Ask a compelling question setting up core architectural concepts."
        if question_index == 0
        else (
            f"This is question round {question_index + 1} of {total_questions}. "
            "Build logically upon the candidate's previous responses or probe a complementary technical dimension."
        )
    )

    prompt = (
        f"{persona_desc}\n\n"
        f"You are conducting a technical interview for the role of '{target_role}'.\n"
        f"Core Technical Domain: {topic}\n"
        f"Difficulty Level: {difficulty.value.upper()}\n"
        f"Stage: {stage_note}\n\n"
        f"{history_str}\n"
        "### Guidelines:\n"
        "1. Pose ONE single, clear, realistic technical question appropriate for this role and difficulty.\n"
        "2. Do NOT provide the answer or hints in the question itself.\n"
        "3. Provide a concise 'question_focus' summarizing the core concept tested (e.g. 'Connection Pool Starvation', 'Asyncio GIL Mechanics').\n"
        "4. Formulate the question in a conversational, professional interviewer tone."
    )
    return prompt


def build_interview_turn_eval_prompt(
    question: str,
    user_answer: str,
    target_role: str,
    topic: str,
    difficulty: DifficultyLevel,
    persona: InterviewPersona,
) -> str:
    """Build prompt for grading a candidate's answer to a single question."""
    persona_desc = PERSONA_INSTRUCTIONS.get(
        persona, PERSONA_INSTRUCTIONS[InterviewPersona.PRAGMATIC_STARTUP]
    )

    prompt = (
        f"{persona_desc}\n\n"
        f"Evaluate the candidate's response in a technical interview for '{target_role}'.\n"
        f"Topic: {topic} | Difficulty: {difficulty.value}\n\n"
        f"### Interviewer Question:\n{question}\n\n"
        f"### Candidate Response:\n{user_answer}\n\n"
        "### Evaluation Instructions:\n"
        "1. 'score': Assign a fair, calibrated numeric score between 0.0 and 100.0 based on technical accuracy, completeness, depth, and clarity.\n"
        "2. 'feedback': Write constructive, direct feedback explaining what was good and what was lacking.\n"
        "3. 'ideal_answer': Provide a concise, exemplary model answer demonstrating ideal technical depth and terminology.\n"
        "4. 'key_points_covered': List 1 to 4 key technical concepts the candidate correctly identified.\n"
        "5. 'key_points_missed': List 1 to 4 important trade-offs or technical details the candidate overlooked."
    )
    return prompt


def build_interview_summary_eval_prompt(
    target_role: str,
    topic: str,
    difficulty: DifficultyLevel,
    persona: InterviewPersona,
    turns_history: list[dict[str, str | float]],
) -> str:
    """Build prompt for holistic interview scoring and final hiring recommendation."""
    persona_desc = PERSONA_INSTRUCTIONS.get(
        persona, PERSONA_INSTRUCTIONS[InterviewPersona.PRAGMATIC_STARTUP]
    )

    rounds_str = ""
    for idx, t in enumerate(turns_history, start=1):
        rounds_str += (
            f"--- Round {idx} ---\n"
            f"Question: {t.get('question', '')}\n"
            f"Candidate Answer: {t.get('answer', '')}\n"
            f"Round Score: {t.get('score', 0.0)}/100\n"
            f"Round Feedback: {t.get('feedback', '')}\n\n"
        )

    prompt = (
        f"{persona_desc}\n\n"
        f"The technical mock interview for '{target_role}' ({topic}, {difficulty.value}) has ended.\n"
        "Synthesize the candidate's overall performance into an executive scorecard and hiring determination.\n\n"
        f"### Complete Interview Dialogue & Round Scores:\n{rounds_str}\n"
        "### Instructions:\n"
        "1. Compute calibrated subscores (0.0 to 100.0) for:\n"
        "   - 'technical_score': Accuracy of technical concepts, algorithms, and architectures.\n"
        "   - 'communication_score': Clarity of articulation, structured explanations, and professional delivery.\n"
        "   - 'problem_solving_score': Handling edge cases, analyzing trade-offs, and pragmatic engineering decision making.\n"
        "2. 'overall_score': Weighted average reflecting total competence.\n"
        "3. 'verdict': Pick exactly one from: 'strong_hire' (>=85), 'hire' (>=75), 'lean_hire' (>=65), 'lean_no_hire' (>=50), 'no_hire' (<50).\n"
        "4. 'summary_feedback': High-level executive summary of candidate readiness for this role.\n"
        "5. 'strengths': 2 to 5 specific demonstrated engineering strengths.\n"
        "6. 'improvements': 2 to 5 specific actionable gaps to close.\n"
        "7. 'recommended_topics': 2 to 4 study topics in LearnMate for the candidate to review."
    )
    return prompt
