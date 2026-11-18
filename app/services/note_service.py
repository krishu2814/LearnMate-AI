from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts.note_prompts import build_note_synthesis_prompt
from app.ai.providers.gemini import GeminiProvider
from app.core.exceptions import NotFoundException
from app.core.logging import logger
from app.models.note import StudyNote
from app.repositories.learning_repo import LearningRepository
from app.repositories.note_repo import NoteRepository
from app.schemas.note import (
    AISynthesizeNoteRequest,
    NoteCreate,
    NoteExportResponse,
    NoteResponse,
    NoteSummaryResponse,
    NoteUpdate,
)
from app.services.gamification_service import GamificationService


class NoteService:
    """Service governing personal and AI-synthesized study notes, cheat sheets, and markdown exports."""

    def __init__(self, db: AsyncSession, ai_provider: GeminiProvider | None = None):
        self.db = db
        self.repo = NoteRepository(db)
        self.learning_repo = LearningRepository(db)
        self.ai_provider = ai_provider or GeminiProvider()
        self.gamification_service = GamificationService(db)

    async def create_note(self, user_id: str, payload: NoteCreate) -> NoteResponse:
        """Create a manual personal study note."""
        if payload.lesson_id:
            lesson = await self.learning_repo.get_lesson_by_id(payload.lesson_id)
            if not lesson:
                raise NotFoundException(f"Lesson '{payload.lesson_id}' not found")
        if payload.course_id:
            course = await self.learning_repo.get_course_by_id(payload.course_id)
            if not course:
                raise NotFoundException(f"Course '{payload.course_id}' not found")

        note = StudyNote(
            user_id=user_id,
            title=payload.title,
            content=payload.content,
            cheat_sheet=payload.cheat_sheet,
            tags=payload.tags,
            lesson_id=payload.lesson_id,
            course_id=payload.course_id,
            is_pinned=payload.is_pinned,
            is_ai_generated=False,
        )

        await self.repo.create_note(note)

        # Gamification: +10 XP for authoring personal study notes
        await self.gamification_service.award_xp(user_id=user_id, amount=10)
        await self.db.commit()
        await self.db.refresh(note)

        logger.info("study_note_created", note_id=note.id, user_id=user_id)
        return NoteResponse.model_validate(note)

    async def synthesize_ai_note(
        self,
        user_id: str,
        payload: AISynthesizeNoteRequest,
    ) -> NoteResponse:
        """Synthesize a publication-grade study note and cheat sheet via Gemini."""
        lesson_title = None
        lesson_content = None
        course_title = None

        if payload.lesson_id:
            lesson = await self.learning_repo.get_lesson_by_id(payload.lesson_id)
            if not lesson:
                raise NotFoundException(f"Lesson '{payload.lesson_id}' not found")
            lesson_title = lesson.title
            lesson_content = lesson.content

        if payload.course_id:
            course = await self.learning_repo.get_course_by_id(payload.course_id)
            if not course:
                raise NotFoundException(f"Course '{payload.course_id}' not found")
            course_title = course.title

        prompt = build_note_synthesis_prompt(
            topic=payload.topic,
            format_type=payload.format_type.value,
            lesson_title=lesson_title,
            lesson_content=lesson_content,
            course_title=course_title,
            custom_instructions=payload.custom_instructions,
        )

        ai_payload = await self.ai_provider.synthesize_note(
            prompt=prompt,
            topic=payload.topic,
            format_type=payload.format_type,
        )

        note = StudyNote(
            user_id=user_id,
            title=ai_payload.title,
            content=ai_payload.content,
            cheat_sheet=ai_payload.cheat_sheet,
            tags=ai_payload.suggested_tags,
            lesson_id=payload.lesson_id,
            course_id=payload.course_id,
            is_pinned=False,
            is_ai_generated=True,
        )

        await self.repo.create_note(note)

        # Gamification: +20 XP for generating AI study guides
        await self.gamification_service.award_xp(user_id=user_id, amount=20)
        await self.db.commit()
        await self.db.refresh(note)

        logger.info(
            "study_note_synthesized",
            note_id=note.id,
            user_id=user_id,
            topic=payload.topic,
            format=payload.format_type.value,
        )
        return NoteResponse.model_validate(note)

    async def get_note(self, user_id: str, note_id: str) -> NoteResponse:
        """Retrieve a specific note with strict ownership isolation."""
        note = await self.repo.get_note_by_id(note_id=note_id, user_id=user_id)
        if not note:
            raise NotFoundException(f"Study note '{note_id}' not found")
        return NoteResponse.model_validate(note)

    async def list_notes(
        self,
        user_id: str,
        skip: int = 0,
        limit: int = 20,
        search: str | None = None,
        tag: str | None = None,
        lesson_id: str | None = None,
        course_id: str | None = None,
        pinned_only: bool = False,
    ) -> list[NoteSummaryResponse]:
        """List learner notes with search, tag, and status filters."""
        notes = await self.repo.list_notes(
            user_id=user_id,
            skip=skip,
            limit=limit,
            search=search,
            tag=tag,
            lesson_id=lesson_id,
            course_id=course_id,
            pinned_only=pinned_only,
        )
        return [NoteSummaryResponse.model_validate(n) for n in notes]

    async def update_note(
        self,
        user_id: str,
        note_id: str,
        payload: NoteUpdate,
    ) -> NoteResponse:
        """Update note details with ownership enforcement."""
        note = await self.repo.get_note_by_id(note_id=note_id, user_id=user_id)
        if not note:
            raise NotFoundException(f"Study note '{note_id}' not found")

        if payload.title is not None:
            note.title = payload.title
        if payload.content is not None:
            note.content = payload.content
        if payload.cheat_sheet is not None:
            note.cheat_sheet = payload.cheat_sheet
        if payload.tags is not None:
            note.tags = payload.tags
        if payload.is_pinned is not None:
            note.is_pinned = payload.is_pinned

        await self.db.commit()
        await self.db.refresh(note)
        return NoteResponse.model_validate(note)

    async def delete_note(self, user_id: str, note_id: str) -> None:
        """Delete note with ownership enforcement."""
        note = await self.repo.get_note_by_id(note_id=note_id, user_id=user_id)
        if not note:
            raise NotFoundException(f"Study note '{note_id}' not found")

        await self.repo.delete_note(note_id=note.id)
        await self.db.commit()
        logger.info("study_note_deleted", note_id=note_id, user_id=user_id)

    async def export_note(self, user_id: str, note_id: str) -> NoteExportResponse:
        """Export note to a single clean, self-contained markdown document."""
        note = await self.repo.get_note_by_id(note_id=note_id, user_id=user_id)
        if not note:
            raise NotFoundException(f"Study note '{note_id}' not found")

        tags_str = ", ".join(f"`{t}`" for t in note.tags) if note.tags else "None"
        md_lines = [
            f"# {note.title}",
            f"> Tags: {tags_str} | Generated by LearnMate AI on {note.created_at.strftime('%Y-%m-%d')}\n",
            note.content,
        ]

        if note.cheat_sheet:
            md_lines.extend(["\n---\n## Quick-Reference Cheat Sheet\n", note.cheat_sheet])

        return NoteExportResponse(
            id=note.id,
            title=note.title,
            markdown_content="\n".join(md_lines),
            exported_at=datetime.now(UTC),
        )
