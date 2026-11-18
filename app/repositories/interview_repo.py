from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.interview import InterviewSession, InterviewStatus, InterviewTurn


class InterviewRepository:
    """Repository handling database operations for mock interviews and individual turns."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_session(self, session: InterviewSession) -> InterviewSession:
        """Persist a new interview session."""
        self.db.add(session)
        await self.db.flush()
        return session

    async def get_session_by_id(
        self,
        session_id: str,
        user_id: str | None = None,
    ) -> InterviewSession | None:
        """Retrieve interview session with all child turns loaded."""
        stmt = (
            select(InterviewSession)
            .where(InterviewSession.id == session_id)
            .options(selectinload(InterviewSession.turns))
        )
        if user_id:
            stmt = stmt.where(InterviewSession.user_id == user_id)

        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_sessions_by_user(
        self,
        user_id: str,
        status: InterviewStatus | None = None,
        topic: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[Sequence[InterviewSession], int]:
        """List user's interview sessions with optional filters and total count."""
        base_stmt = select(InterviewSession).where(InterviewSession.user_id == user_id)

        if status:
            base_stmt = base_stmt.where(InterviewSession.status == status)
        if topic:
            base_stmt = base_stmt.where(InterviewSession.topic.ilike(f"%{topic}%"))

        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total_result = await self.db.execute(count_stmt)
        total = total_result.scalar_one()

        paged_stmt = (
            base_stmt.order_by(InterviewSession.created_at.desc())
            .offset(skip)
            .limit(limit)
            .options(selectinload(InterviewSession.turns))
        )
        items_result = await self.db.execute(paged_stmt)
        return items_result.scalars().all(), total

    async def create_turn(self, turn: InterviewTurn) -> InterviewTurn:
        """Persist a new interview turn."""
        self.db.add(turn)
        await self.db.flush()
        return turn

    async def get_turn_by_session_and_index(
        self,
        session_id: str,
        turn_index: int,
    ) -> InterviewTurn | None:
        """Fetch a specific turn by its parent session and turn index."""
        stmt = select(InterviewTurn).where(
            InterviewTurn.session_id == session_id,
            InterviewTurn.turn_index == turn_index,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_session(self, session_id: str) -> None:
        """Permanently delete an interview session and cascade its turns."""
        await self.db.execute(delete(InterviewSession).where(InterviewSession.id == session_id))
        await self.db.flush()
