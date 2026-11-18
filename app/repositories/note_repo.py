from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.note import StudyNote


class NoteRepository:
    """Repository handling database operations for personal and AI-synthesized study notes."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_note(self, note: StudyNote) -> StudyNote:
        """Persist a new study note."""
        self.db.add(note)
        await self.db.flush()
        return note

    async def get_note_by_id(self, note_id: str, user_id: str) -> StudyNote | None:
        """Fetch a specific note by ID with strict row-level ownership check."""
        query = select(StudyNote).where(
            StudyNote.id == note_id,
            StudyNote.user_id == user_id,
        )
        result = await self.db.execute(query)
        return result.scalars().first()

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
    ) -> list[StudyNote]:
        """
        List notes belonging to learner with optional keyword, tag, or hierarchy filters.
        Always prioritizes pinned notes first, then sorts chronologically.
        """
        query = select(StudyNote).where(StudyNote.user_id == user_id)

        if pinned_only:
            query = query.where(StudyNote.is_pinned.is_(True))
        if lesson_id:
            query = query.where(StudyNote.lesson_id == lesson_id)
        if course_id:
            query = query.where(StudyNote.course_id == course_id)
        if search:
            search_pattern = f"%{search}%"
            query = query.where(
                or_(
                    StudyNote.title.ilike(search_pattern),
                    StudyNote.content.ilike(search_pattern),
                    StudyNote.cheat_sheet.ilike(search_pattern),
                )
            )

        query = (
            query.order_by(StudyNote.is_pinned.desc(), StudyNote.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(query)
        notes = list(result.scalars().all())

        if tag:
            normalized_tag = tag.strip().lower()
            notes = [n for n in notes if any(normalized_tag in str(t).lower() for t in n.tags)]

        return notes

    async def count_notes(
        self,
        user_id: str,
        search: str | None = None,
        lesson_id: str | None = None,
        course_id: str | None = None,
        pinned_only: bool = False,
    ) -> int:
        """Count total matching notes for pagination."""
        query = select(func.count(StudyNote.id)).where(StudyNote.user_id == user_id)

        if pinned_only:
            query = query.where(StudyNote.is_pinned.is_(True))
        if lesson_id:
            query = query.where(StudyNote.lesson_id == lesson_id)
        if course_id:
            query = query.where(StudyNote.course_id == course_id)
        if search:
            search_pattern = f"%{search}%"
            query = query.where(
                or_(
                    StudyNote.title.ilike(search_pattern),
                    StudyNote.content.ilike(search_pattern),
                )
            )

        result = await self.db.execute(query)
        return result.scalar() or 0

    async def delete_note(self, note_id: str) -> None:
        """Permanently delete a note."""
        await self.db.execute(delete(StudyNote).where(StudyNote.id == note_id))
        await self.db.flush()
