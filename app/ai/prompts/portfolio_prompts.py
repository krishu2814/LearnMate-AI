"""Prompt builders for AI Resume & STAR Project Showcase Generator."""

from app.models.portfolio import ShowcaseType
from app.schemas.portfolio import PortfolioEvidenceSummary


def build_portfolio_synthesis_prompt(
    target_role: str,
    showcase_type: ShowcaseType,
    evidence: PortfolioEvidenceSummary,
    focus_topic: str | None = None,
    custom_context: str | None = None,
) -> str:
    """Build prompt instructing Gemini to convert platform learning evidence into ATS STAR showcases."""
    topics_str = (
        ", ".join(evidence.top_topics) if evidence.top_topics else "Backend Engineering & Python"
    )
    focus_str = f"\n- Specific Focus Area: {focus_topic}" if focus_topic else ""
    extra_str = f"\n- Candidate Additional Context: {custom_context}" if custom_context else ""

    prompt = (
        "You are an Executive Engineering Career Coach and Technical Recruiter.\n"
        "Transform the candidate's verified LearnMate AI telemetry and engineering milestones into "
        "high-impact, ATS-optimized resume content and a structured STAR methodology project showcase.\n\n"
        f"### Target Role: {target_role}\n"
        f"### Showcase Format: {showcase_type.value}"
        f"{focus_str}{extra_str}\n\n"
        "### Verified Platform Proof-of-Work Evidence:\n"
        f"- Completed Curriculum Lessons: {evidence.completed_lessons_count}\n"
        f"- Assessments Completed: {evidence.quizzes_attempted_count} (Average Score: {evidence.average_quiz_score}%)\n"
        f"- Passed Code Playground Reviews: {evidence.code_submissions_passed}\n"
        f"- Completed AI Technical Mock Interviews: {evidence.mock_interviews_completed}\n"
        f"- Logged Deep Work Minutes: {evidence.deep_work_minutes} minutes\n"
        f"- Core Topics Mastered: {topics_str}\n\n"
        "### Synthesis Guidelines:\n"
        "1. Never fabricate fake companies; frame accomplishments faithfully around their verified engineering labs, "
        "code challenges, architectural mastery, and measurable telemetry.\n"
        "2. 'title': Crisp project/showcase title tailored for a portfolio or GitHub README.\n"
        "3. 'headline': Compelling 1-line LinkedIn/Resume headline targeting the desired role.\n"
        "4. 'summary': 2-3 sentence executive summary highlighting technical rigor and proof-of-work.\n"
        "5. 'star_situation', 'star_task', 'star_action', 'star_result': Authoritative breakdown following the STAR method.\n"
        "6. 'resume_bullets': 3-5 strong action-verb bullets (e.g., 'Architected...', 'Optimized...', 'Achieved...') "
        "incorporating quantified metrics from the telemetry.\n"
        "7. 'verified_skills': 4-8 concrete technical keywords relevant to ATS scanners."
    )
    return prompt
