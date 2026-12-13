from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.dependencies import get_current_user
from app.models.portfolio import ShowcaseType
from app.models.user import User
from app.schemas.portfolio import (
    PortfolioEvidenceSummary,
    PortfolioExportResponse,
    PortfolioGenerateRequest,
    PortfolioItemResponse,
    PortfolioSummaryResponse,
    PortfolioUpdateRequest,
)
from app.services.portfolio_service import PortfolioService

router = APIRouter(prefix="/portfolio", tags=["AI Resume & STAR Project Showcase Generator"])


@router.get(
    "/evidence",
    response_model=PortfolioEvidenceSummary,
    status_code=status.HTTP_200_OK,
    summary="Preview verified proof-of-work telemetry",
)
async def get_evidence_preview(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PortfolioEvidenceSummary:
    """Inspect real platform learning achievements ready for resume & STAR synthesis."""
    service = PortfolioService(db)
    return await service.get_evidence_preview(user_id=current_user.id)


@router.post(
    "/generate",
    response_model=PortfolioItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate ATS resume bullets and STAR project showcase via Gemini",
    dependencies=[Depends(rate_limit("ai"))],
)
async def generate_showcase(
    payload: PortfolioGenerateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PortfolioItemResponse:
    """
    Aggregate completed lessons, quiz mastery, passed code reviews, mock interviews,
    and deep work hours into quantified ATS resume bullets and STAR showcases (+20 XP).
    """
    service = PortfolioService(db)
    return await service.generate_showcase(user_id=current_user.id, payload=payload)


@router.get(
    "",
    response_model=list[PortfolioSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List learner's portfolio showcases",
)
async def list_portfolio_items(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    showcase_type: Annotated[
        ShowcaseType | None, Query(description="Filter by format preset")
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[PortfolioSummaryResponse]:
    """List saved resume profiles, STAR projects, and skill matrices."""
    service = PortfolioService(db)
    return await service.list_items(
        user_id=current_user.id,
        showcase_type=showcase_type,
        page=page,
        per_page=per_page,
    )


@router.get(
    "/{item_id}",
    response_model=PortfolioItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full portfolio showcase details",
)
async def get_portfolio_item(
    item_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PortfolioItemResponse:
    """Retrieve complete STAR narrative, ATS bullets, and proof-of-work snapshot."""
    service = PortfolioService(db)
    return await service.get_item(user_id=current_user.id, item_id=item_id)


@router.patch(
    "/{item_id}",
    response_model=PortfolioItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Update portfolio showcase content or visibility",
)
async def update_portfolio_item(
    item_id: str,
    payload: PortfolioUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PortfolioItemResponse:
    """Edit title, headline, summary, resume bullets, or toggle `is_public`."""
    service = PortfolioService(db)
    return await service.update_item(
        user_id=current_user.id,
        item_id=item_id,
        payload=payload,
    )


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete portfolio showcase",
)
async def delete_portfolio_item(
    item_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Permanently delete a portfolio item."""
    service = PortfolioService(db)
    await service.delete_item(user_id=current_user.id, item_id=item_id)


@router.get(
    "/{item_id}/export",
    response_model=PortfolioExportResponse,
    status_code=status.HTTP_200_OK,
    summary="Export portfolio showcase as clean Markdown",
)
async def export_portfolio_markdown(
    item_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PortfolioExportResponse:
    """Export ATS resume bullets and STAR showcase formatted cleanly in Markdown."""
    service = PortfolioService(db)
    return await service.export_markdown(user_id=current_user.id, item_id=item_id)
