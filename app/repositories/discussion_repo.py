from collections.abc import Sequence

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.discussion import (
    DiscussionReply,
    DiscussionThread,
    ReplyVote,
    ThreadStatus,
    ThreadVote,
)


class DiscussionRepository:
    """Repository handling database persistence, search, and voting for Q&A discussions."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_thread(self, thread: DiscussionThread) -> DiscussionThread:
        """Persist a new discussion thread."""
        self.db.add(thread)
        await self.db.flush()
        return thread

    async def get_thread_by_id(self, thread_id: str) -> DiscussionThread | None:
        """Retrieve a discussion thread with its replies and authors loaded."""
        stmt = (
            select(DiscussionThread)
            .where(DiscussionThread.id == thread_id)
            .options(
                selectinload(DiscussionThread.author),
                selectinload(DiscussionThread.replies).selectinload(DiscussionReply.author),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_threads(
        self,
        topic: str | None = None,
        status: ThreadStatus | None = None,
        lesson_id: str | None = None,
        search: str | None = None,
        tag: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[Sequence[DiscussionThread], int]:
        """List community discussion threads with filtering and pagination."""
        base_stmt = select(DiscussionThread)

        if topic:
            base_stmt = base_stmt.where(DiscussionThread.topic.ilike(f"%{topic}%"))
        if status:
            base_stmt = base_stmt.where(DiscussionThread.status == status)
        if lesson_id:
            base_stmt = base_stmt.where(DiscussionThread.lesson_id == lesson_id)
        if search:
            pattern = f"%{search.strip()}%"
            base_stmt = base_stmt.where(
                or_(
                    DiscussionThread.title.ilike(pattern),
                    DiscussionThread.body.ilike(pattern),
                    DiscussionThread.topic.ilike(pattern),
                )
            )

        # Retrieve matching rows; if filtering by JSON tag in MySQL/SQLite uniformly, filter cleanly
        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = (await self.db.execute(count_stmt)).scalar_one()

        paged_stmt = (
            base_stmt.order_by(
                DiscussionThread.upvotes_count.desc(),
                DiscussionThread.created_at.desc(),
            )
            .offset(skip)
            .limit(limit)
            .options(selectinload(DiscussionThread.author))
        )
        threads = (await self.db.execute(paged_stmt)).scalars().all()

        if tag:
            normalized_tag = tag.strip().lower()
            filtered = [
                t for t in threads if any(normalized_tag == str(tg).lower() for tg in t.tags)
            ]
            return filtered, len(filtered)

        return threads, total

    async def create_reply(self, reply: DiscussionReply) -> DiscussionReply:
        """Persist a new reply to a discussion thread."""
        self.db.add(reply)
        await self.db.flush()
        return reply

    async def get_reply_by_id(
        self,
        reply_id: str,
        thread_id: str | None = None,
    ) -> DiscussionReply | None:
        """Retrieve a specific reply with author loaded."""
        stmt = (
            select(DiscussionReply)
            .where(DiscussionReply.id == reply_id)
            .options(selectinload(DiscussionReply.author))
        )
        if thread_id:
            stmt = stmt.where(DiscussionReply.thread_id == thread_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_thread_vote(self, user_id: str, thread_id: str) -> ThreadVote | None:
        """Check if user has upvoted this thread."""
        stmt = select(ThreadVote).where(
            ThreadVote.user_id == user_id,
            ThreadVote.thread_id == thread_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def add_thread_vote(self, vote: ThreadVote) -> ThreadVote:
        """Persist thread upvote."""
        self.db.add(vote)
        await self.db.flush()
        return vote

    async def remove_thread_vote(self, vote_id: str) -> None:
        """Remove thread upvote."""
        await self.db.execute(delete(ThreadVote).where(ThreadVote.id == vote_id))
        await self.db.flush()

    async def get_reply_vote(self, user_id: str, reply_id: str) -> ReplyVote | None:
        """Check if user has upvoted this reply."""
        stmt = select(ReplyVote).where(
            ReplyVote.user_id == user_id,
            ReplyVote.reply_id == reply_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def add_reply_vote(self, vote: ReplyVote) -> ReplyVote:
        """Persist reply upvote."""
        self.db.add(vote)
        await self.db.flush()
        return vote

    async def remove_reply_vote(self, vote_id: str) -> None:
        """Remove reply upvote."""
        await self.db.execute(delete(ReplyVote).where(ReplyVote.id == vote_id))
        await self.db.flush()

    async def delete_thread(self, thread_id: str) -> None:
        """Permanently delete a thread and cascade replies/votes."""
        await self.db.execute(delete(DiscussionThread).where(DiscussionThread.id == thread_id))
        await self.db.flush()
