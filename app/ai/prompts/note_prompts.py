def build_note_synthesis_prompt(
    topic: str,
    format_type: str = "cheat_sheet",
    lesson_title: str | None = None,
    lesson_content: str | None = None,
    course_title: str | None = None,
    custom_instructions: str | None = None,
) -> str:
    """Construct prompt for synthesizing publication-grade study notes and cheat sheets with Gemini."""
    prompt = (
        "You are LearnMate AI's Distinguished Principal Educational Architect and Technical Author.\n\n"
        f"Goal: Synthesize an authoritative, high-yield study companion document for: '{topic}'.\n"
        f"- Target Format: {format_type.upper()}\n"
    )

    if course_title:
        prompt += f"- Parent Course: {course_title}\n"

    if lesson_title and lesson_content:
        prompt += (
            f"\n--- Grounded Curriculum Context ---\n"
            f"Lesson Title: {lesson_title}\n"
            f"Lesson Content Source:\n{lesson_content}\n"
            f"-----------------------------------\n"
            "Instructions: Strictly anchor the explanations, examples, code blocks, and diagrams "
            "to the concepts taught in this lesson while expanding on edge cases and best practices.\n"
        )
    else:
        prompt += (
            f"\nInstructions: Cover core foundational principles, real-world patterns, "
            f"concurrency/memory implications, and production best practices for {topic}.\n"
        )

    if custom_instructions:
        prompt += f"\nCustom Directives: {custom_instructions}\n"

    format_guidelines = {
        "cheat_sheet": (
            "Format Directives for CHEAT_SHEET:\n"
            "1. Deliver an ultra-dense, skimmable quick reference with Markdown comparison tables.\n"
            "2. Include exact method signatures, status codes, CLI commands, or algorithmic complexities.\n"
            "3. Highlight 'Common Pitfalls' and 'Do vs Don't' sections.\n"
        ),
        "comprehensive_guide": (
            "Format Directives for COMPREHENSIVE_GUIDE:\n"
            "1. Deep architectural dive with clear section headings (H2, H3).\n"
            "2. Detailed code snippets demonstrating realistic production usage with type hints.\n"
            "3. Memory, network, or performance trade-off analysis.\n"
        ),
        "quick_summary": (
            "Format Directives for QUICK_SUMMARY:\n"
            "1. Clear 3-5 sentence executive overview explaining the core mental model.\n"
            "2. 5-7 bullet points of must-remember facts.\n"
            "3. Visual ASCII or mermaid diagram concept map if applicable.\n"
        ),
        "interview_prep": (
            "Format Directives for INTERVIEW_PREP:\n"
            "1. 3-5 high-frequency technical interview questions with model answers.\n"
            "2. Algorithmic Big-O time and space trade-offs.\n"
            "3. System design or scaling considerations.\n"
        ),
    }

    prompt += "\n" + format_guidelines.get(format_type, format_guidelines["cheat_sheet"])
    prompt += (
        "\nOutput Directives:\n"
        "- Return a strictly validated JSON payload conforming to AISynthesizedNotePayload.\n"
        "- 'content': Full markdown document with clean headers, bullet points, and code blocks.\n"
        "- 'cheat_sheet': A concise markdown table or bulleted summary for quick revision.\n"
        "- 'key_takeaways': 3 to 5 clear, memorable summary bullet points.\n"
        "- 'suggested_tags': 3 to 6 lowercase technical categorization tags (e.g. ['python', 'asyncio', 'cheat-sheet']).\n"
    )

    return prompt
