"""Prompt builders for AI Focus Debrief & Deep Work session analysis."""

from app.models.focus import FocusSessionType


def build_focus_debrief_prompt(
    title: str,
    topic: str,
    session_type: FocusSessionType,
    target_duration_minutes: int,
    actual_duration_minutes: int,
    distraction_count: int,
    focus_rating: int,
    user_notes: str | None,
    distraction_descriptions: list[str] | None = None,
) -> str:
    """Build prompt instructing Gemini to analyze focus session performance and synthesize debrief."""
    distractions_str = "None reported."
    if distraction_descriptions:
        distractions_str = "\n".join(f"- {d}" for d in distraction_descriptions)

    notes_str = user_notes.strip() if user_notes else "No specific reflection notes recorded."

    prompt = (
        "You are an expert cognitive performance coach and learning scientist.\n"
        "A student has just completed a focused deep work study session on our platform. "
        "Analyze their session metrics and reflection notes to provide an insightful debrief.\n\n"
        "### Session Details:\n"
        f"- Objective/Title: {title}\n"
        f"- Topic: {topic}\n"
        f"- Session Format: {session_type.value} (Target: {target_duration_minutes}m | Actual: {actual_duration_minutes}m)\n"
        f"- Self-Reported Focus Rating: {focus_rating}/5\n"
        f"- Interruptions Logged ({distraction_count}):\n{distractions_str}\n\n"
        f"### Student Session Notes / Accomplishments:\n{notes_str}\n\n"
        "### Instructions:\n"
        "1. 'accomplishments_summary': 2-4 sentences synthesizing what was learned, designed, or solved during this block.\n"
        "2. 'efficiency_score': Calibrate a score between 0.0 and 100.0 based on focus rating, ratio of actual to target duration, and distraction density.\n"
        "3. 'cognitive_load': Classify the mental demand as 'Low', 'Moderate', 'High', or 'Very High'.\n"
        "4. 'retention_advice': Provide 1-2 research-backed tips (e.g. active recall timing, sleep consolidation, diffuse mode break) tailored to this specific topic.\n"
        "5. 'recommended_next_action': One concise, high-value immediate next step (e.g. 'Solve 3 flashcards', 'Take a 10-minute walk', 'Refactor the coroutine pipeline')."
    )
    return prompt
