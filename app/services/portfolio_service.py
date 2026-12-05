from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts.portfolio_prompts import build_portfolio_synthesis_prompt
from app.ai.providers.gemini import GeminiProvider
from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.portfolio import PortfolioItem, ShowcaseType
from app.repositories.portfolio_repo import PortfolioRepository
from app.schemas.portfolio import (
    PortfolioEvidenceSummary,
    PortfolioExportResponse,
    PortfolioGenerateRequest,
    PortfolioItemResponse,
    PortfolioSummaryResponse,
    PortfolioUpdateRequest,
)


class PortfolioService:
    """Business logic for AI Resume & STAR Project Showcase synthesis."""

    def __init__(self, db: AsyncSession, ai_provider: GeminiProvider | None = None):
        self.db = db
        self.repo = PortfolioRepository(db)
        self.ai = ai_provider or GeminiProvider()

    async def get_evidence_preview(self, user_id: str) -> PortfolioEvidenceSummary:
        """Preview live platform proof-of-work metrics available for portfolio synthesis."""
        return await self.repo.gather_learner_evidence(user_id)

    async def generate_showcase(
        self,
        user_id: str,
        payload: PortfolioGenerateRequest,
    ) -> PortfolioItemResponse:
        """Gather real learning telemetry, synthesize ATS STAR showcase via Gemini, and persist."""
        evidence = await self.repo.gather_learner_evidence(user_id)
        prompt = build_portfolio_synthesis_prompt(
            target_role=payload.target_role,
            showcase_type=payload.showcase_type,
            evidence=evidence,
            focus_topic=payload.focus_topic,
            custom_context=payload.custom_context,
        )

        ai_payload = await self.ai.synthesize_portfolio_showcase(
            prompt=prompt,
            target_role=payload.target_role,
            showcase_type=payload.showcase_type,
            evidence=evidence,
            focus_topic=payload.focus_topic,
        )

        item = PortfolioItem(
            user_id=user_id,
            title=ai_payload.title,
            target_role=payload.target_role,
            showcase_type=payload.showcase_type,
            headline=ai_payload.headline,
            summary=ai_payload.summary,
            star_situation=ai_payload.star_situation,
            star_task=ai_payload.star_task,
            star_action=ai_payload.star_action,
            star_result=ai_payload.star_result,
            resume_bullets=ai_payload.resume_bullets,
            verified_skills=ai_payload.verified_skills,
            evidence_snapshot=evidence.model_dump(),
            is_public=payload.is_public,
        )
        await self.repo.create_item(item)

        # Gamification: +20 XP for synthesizing a career showcase
        from app.services.gamification_service import GamificationService

        await GamificationService(self.db).award_xp(user_id=user_id, amount=20)

        await self.db.commit()
        await self.db.refresh(item)
        return PortfolioItemResponse.model_validate(item)

    async def list_items(
        self,
        user_id: str,
        showcase_type: ShowcaseType | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> list[PortfolioSummaryResponse]:
        """List authenticated learner's portfolio showcases."""
        skip = (page - 1) * per_page
        items, _ = await self.repo.list_items_by_user(
            user_id=user_id,
            showcase_type=showcase_type,
            skip=skip,
            limit=per_page,
        )
        return [PortfolioSummaryResponse.model_validate(i) for i in items]

    async def get_item(self, user_id: str, item_id: str) -> PortfolioItemResponse:
        """Retrieve a portfolio item (accessible to owner or anyone if `is_public=True`)."""
        item = await self.repo.get_item_by_id(item_id)
        if not item:
            raise NotFoundException(f"Portfolio showcase '{item_id}' not found")
        if item.user_id != user_id and not item.is_public:
            raise NotFoundException(f"Portfolio showcase '{item_id}' not found")
        return PortfolioItemResponse.model_validate(item)

    async def update_item(
        self,
        user_id: str,
        item_id: str,
        payload: PortfolioUpdateRequest,
    ) -> PortfolioItemResponse:
        """Refine showcase prose, bullets, or visibility (strictly owner-only)."""
        item = await self.repo.get_item_by_id(item_id)
        if not item:
            raise NotFoundException(f"Portfolio showcase '{item_id}' not found")
        if item.user_id != user_id:
            raise ForbiddenException("Only the owner can edit this portfolio showcase")

        if payload.title is not None:
            item.title = payload.title
        if payload.headline is not None:
            item.headline = payload.headline
        if payload.summary is not None:
            item.summary = payload.summary
        if payload.resume_bullets is not None:
            item.resume_bullets = payload.resume_bullets
        if payload.is_public is not None:
            item.is_public = payload.is_public

        await self.db.commit()
        await self.db.refresh(item)
        return PortfolioItemResponse.model_validate(item)

    async def delete_item(self, user_id: str, item_id: str) -> None:
        """Delete a portfolio showcase (strictly owner-only)."""
        item = await self.repo.get_item_by_id(item_id)
        if not item:
            raise NotFoundException(f"Portfolio showcase '{item_id}' not found")
        if item.user_id != user_id:
            raise ForbiddenException("Only the owner can delete this portfolio showcase")

        await self.repo.delete_item(item_id)
        await self.db.commit()

    async def export_markdown(self, user_id: str, item_id: str) -> PortfolioExportResponse:
        """Format portfolio showcase into self-contained ATS / GitHub-ready Markdown."""
        item = await self.repo.get_item_by_id(item_id)
        if not item:
            raise NotFoundException(f"Portfolio showcase '{item_id}' not found")
        if item.user_id != user_id and not item.is_public:
            raise NotFoundException(f"Portfolio showcase '{item_id}' not found")

        skills_line = ", ".join(item.verified_skills) if item.verified_skills else "Python, FastAPI"
        bullets_md = "\n".join(f"- {b}" for b in item.resume_bullets)

        md_parts = [
            f"# {item.title}",
            f"**{item.headline}**",
            f"> Target Role: {item.target_role} | Verified Skills: {skills_line}",
            "",
            "## Executive Summary",
            item.summary,
            "",
            "## Resume Highlights",
            bullets_md,
            "",
            "## STAR Architecture Breakdown",
            f"- **Situation:** {item.star_situation or 'N/A'}",
            f"- **Task:** {item.star_task or 'N/A'}",
            f"- **Action:** {item.star_action or 'N/A'}",
            f"- **Result:** {item.star_result or 'N/A'}",
        ]

        safe_slug = "".join(
            c if c.isalnum() or c in "-_" else "_" for c in item.title.lower()
        ).strip("_")
        filename = f"{safe_slug[:50] or 'portfolio_showcase'}.md"

        return PortfolioExportResponse(
            id=item.id,
            title=item.title,
            filename=filename,
            markdown_content="\n".join(md_parts),
        )
