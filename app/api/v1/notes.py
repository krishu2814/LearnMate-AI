from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.note import (
    AISynthesizeNoteRequest,
    NoteCreate,
    NoteExportResponse,
    NoteResponse,
    NoteSummaryResponse,
    NoteUpdate,
)
from app.services.note_service import NoteService

router = APIRouter(prefix="/notes", tags=["AI Study Notes & Revision Synthesizer"])


@router.post(
    "/synthesize",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Synthesize a structured study guide and cheat sheet with AI",
    dependencies=[Depends(rate_limit("ai"))],
)
async def synthesize_note(
    payload: AISynthesizeNoteRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NoteResponse:
    """
    Generate an authoritative, publication-grade study companion, cheat sheet table,
    and key takeaways using Gemini, grounded optionally in a curriculum course or lesson.
    """
    service = NoteService(db)
    return await service.synthesize_ai_note(user_id=current_user.id, payload=payload)


@router.post(
    "",
    response_model=NoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a personal study note",
)
async def create_note(
    payload: NoteCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NoteResponse:
    """
    Author and save a personal markdown study note or cheat sheet.
    """
    service = NoteService(db)
    return await service.create_note(user_id=current_user.id, payload=payload)


@router.get(
    "",
    response_model=list[NoteSummaryResponse],
    status_code=status.HTTP_200_OK,
    summary="List learner study notes with filters and full-text search",
)
async def list_notes(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    skip: int = Query(default=0, ge=0, description="Offset"),
    limit: int = Query(default=20, ge=1, le=100, description="Limit"),
    search: str | None = Query(default=None, description="Keyword search in title and content"),
    tag: str | None = Query(default=None, description="Filter by tag keyword"),
    lesson_id: str | None = Query(default=None, description="Filter by lesson"),
    course_id: str | None = Query(default=None, description="Filter by course"),
    pinned_only: bool = Query(default=False, description="Show only pinned notes"),
) -> list[NoteSummaryResponse]:
    """
    Browse saved study notes. Pinned notes appear first, followed by newest notes.
    """
    service = NoteService(db)
    return await service.list_notes(
        user_id=current_user.id,
        skip=skip,
        limit=limit,
        search=search,
        tag=tag,
        lesson_id=lesson_id,
        course_id=course_id,
        pinned_only=pinned_only,
    )


@router.get(
    "/{note_id}",
    response_model=NoteResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full study note and cheat sheet by ID",
)
async def get_note(
    note_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NoteResponse:
    """
    Retrieve full note content, cheat sheet table, tags, and metadata.
    Enforces row-level ownership.
    """
    service = NoteService(db)
    return await service.get_note(user_id=current_user.id, note_id=note_id)


@router.patch(
    "/{note_id}",
    response_model=NoteResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a study note",
)
async def update_note(
    note_id: str,
    payload: NoteUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NoteResponse:
    """
    Modify title, content, cheat sheet, tags, or pin status.
    """
    service = NoteService(db)
    return await service.update_note(user_id=current_user.id, note_id=note_id, payload=payload)


@router.delete(
    "/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a study note",
)
async def delete_note(
    note_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """
    Permanently delete a study note.
    """
    service = NoteService(db)
    await service.delete_note(user_id=current_user.id, note_id=note_id)


@router.get(
    "/{note_id}/export",
    response_model=NoteExportResponse,
    status_code=status.HTTP_200_OK,
    summary="Export note as a self-contained markdown document",
)
async def export_note(
    note_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NoteExportResponse:
    """
    Generate an assembled Markdown document ready for download, printing, or external note apps.
    """
    service = NoteService(db)
    return await service.export_note(user_id=current_user.id, note_id=note_id)
