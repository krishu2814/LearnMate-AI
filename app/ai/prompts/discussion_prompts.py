"""Prompt builders for Community Q&A Forum AI First-Responder."""


def build_discussion_first_responder_prompt(
    title: str,
    body: str,
    topic: str,
    lesson_context: str | None = None,
) -> str:
    """Build prompt instructing Gemini to serve as an immediate, encouraging AI Teaching Assistant."""
    context_str = ""
    if lesson_context:
        context_str = f"\n### Curriculum Lesson Context:\n{lesson_context[:1500]}\n"

    prompt = (
        "You are an expert, welcoming Senior Teaching Assistant on the LearnMate AI learning platform.\n"
        "A student just posted a question on the community forum. Provide an immediate, accurate, "
        "easy-to-follow first-responder explanation while leaving room for peer learners to add insights.\n\n"
        f"### Topic Domain: {topic}\n"
        f"### Question Title: {title}\n"
        f"### Question Details:\n{body}\n"
        f"{context_str}\n"
        "### Guidelines:\n"
        "1. 'body': Directly answer why the issue happens or clarify the concept cleanly in 2-4 concise paragraphs. "
        "Include actionable debugging or study tips.\n"
        "2. 'code_snippet': Provide a clean, runnable code snippet illustrating the solution or concept if applicable "
        "(otherwise null).\n"
        "3. Keep the tone encouraging, crisp, and educational."
    )
    return prompt
