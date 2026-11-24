from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.focus import (
    FocusDistractionLog,
    FocusSession,
    FocusSessionStatus,
    FocusSessionType,
)


class FocusRepository:
    """Repository managing database persistence and aggregations for focus sessions and distraction logs."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_session(self, session: FocusSession) -> FocusSession:
        """Persist a new focus session."""
        self.db.add(session)
        await self.db.flush()
        return session

    async def get_session_by_id(
        self,
        session_id: str,
        user_id: str | None = None,
    ) -> FocusSession | None:
        """Retrieve a focus session with distraction logs eagerly loaded."""
        stmt = (
            select(FocusSession)
            .where(FocusSession.id == session_id)
            .options(selectinload(FocusSession.distractions))
        )
        if user_id:
            stmt = stmt.where(FocusSession.user_id == user_id)

        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_session_by_user(self, user_id: str) -> FocusSession | None:
        """Find the currently active or paused session for a user, if any exists."""
        stmt = (
            select(FocusSession)
            .where(
                FocusSession.user_id == user_id,
                FocusSession.status.in_([FocusSessionStatus.ACTIVE, FocusSessionStatus.PAUSED]),
            )
            .order_by(FocusSession.started_at.desc())
            .options(selectinload(FocusSession.distractions))
        )
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def list_sessions_by_user(
        self,
        user_id: str,
        status: FocusSessionStatus | None = None,
        topic: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[Sequence[FocusSession], int]:
        """List user's focus sessions with optional filters and total count."""
        base_stmt = select(FocusSession).where(FocusSession.user_id == user_id)

        if status:
            base_stmt = base_stmt.where(FocusSession.status == status)
        if topic:
            base_stmt = base_stmt.where(FocusSession.topic.ilike(f"%{topic}%"))

        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total_res = await self.db.execute(count_stmt)
        total = total_res.scalar_one()

        paged_stmt = (
            base_stmt.order_by(FocusSession.started_at.desc())
            .offset(skip)
            .limit(limit)
            .options(selectinload(FocusSession.distractions))
        )
        items_res = await self.db.execute(paged_stmt)
        return items_res.scalars().all(), total

    async def create_distraction_log(self, log: FocusDistractionLog) -> FocusDistractionLog:
        """Log a distraction interruption within a focus session."""
        self.db.add(log)
        await self.db.flush()
        return log

    async def get_analytics_by_user(self, user_id: str) -> dict[str, Any]:
        """Compute aggregated deep work metrics for the given user."""
        stmt = select(
            func.coalesce(func.sum(FocusSession.actual_duration_minutes), 0).label("total_minutes"),
            func.count(FocusSession.id).label("total_completed"),
            func.coalesce(func.sum(FocusSession.distraction_count), 0).label("total_distractions"),
            func.coalesce(func.avg(FocusSession.focus_rating), 0.0).label("avg_rating"),
            func.coalesce(func.avg(FocusSession.ai_efficiency_score), 0.0).label("avg_efficiency"),
        ).where(
            FocusSession.user_id == user_id,
            FocusSession.status == FocusSessionStatus.COMPLETED,
        )
        result = await self.db.execute(stmt)
        row = result.one()

        # Count session types
        pomodoro_stmt = select(func.count(FocusSession.id)).where(
            FocusSession.user_id == user_id,
            FocusSession.status == FocusSessionStatus.COMPLETED,
            FocusSession.session_type == FocusSessionType.POMODORO,
        )
        pomodoro_count = (await self.db.execute(pomodoro_stmt)).scalar_one()

        deep_work_stmt = select(func.count(FocusSession.id)).where(
            FocusSession.user_id == user_id,
            FocusSession.status == FocusSessionStatus.COMPLETED,
            FocusSession.session_type == FocusSessionType.DEEP_WORK,
        )
        deep_work_count = (await self.db.execute(deep_work_stmt)).scalar_one()

        active_session = await self.get_active_session_by_user(user_id)

        return {
            "total_focus_minutes": int(row.total_minutes),
            "total_sessions_completed": int(row.total_completed),
            "total_distractions": int(row.total_distractions),
            "average_focus_rating": round(float(row.avg_rating), 1),
            "average_efficiency_score": round(float(row.avg_efficiency), 1),
            "pomodoro_count": int(pomodoro_count),
            "deep_work_count": int(deep_work_count),
            "current_active_session_id": active_session.id if active_session else None,
        }

    async def delete_session(self, session_id: str) -> None:
        """Permanently delete a focus session."""
        await self.db.execute(delete(FocusSession).where(FocusSession.id == session_id))
        await self.db.flush()
