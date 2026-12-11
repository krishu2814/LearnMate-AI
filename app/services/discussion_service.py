from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts.discussion_prompts import build_discussion_first_responder_prompt
from app.ai.providers.gemini import GeminiProvider
from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.models.discussion import (
    DiscussionReply,
    DiscussionThread,
    ReplyVote,
    ThreadStatus,
    ThreadVote,
)
from app.repositories.discussion_repo import DiscussionRepository
from app.repositories.learning_repo import LearningRepository
from app.schemas.discussion import (
    DiscussionReplyCreate,
    DiscussionReplyResponse,
    DiscussionThreadCreate,
    DiscussionThreadDetailResponse,
    DiscussionThreadSummaryResponse,
    DiscussionThreadUpdate,
    DiscussionVoteToggleResponse,
)


class DiscussionService:
    """Business logic for community Q&A forum, AI first-responder, peer answers, and voting."""

    def __init__(self, db: AsyncSession, ai_provider: GeminiProvider | None = None):
        self.db = db
        self.repo = DiscussionRepository(db)
        self.learning_repo = LearningRepository(db)
        self.ai = ai_provider or GeminiProvider()

    @staticmethod
    def _serialize_reply(reply: DiscussionReply) -> DiscussionReplyResponse:
        author_name = (
            "LearnMate AI TA"
            if reply.is_ai_generated
            else (
                reply.author.full_name or reply.author.email
                if reply.author
                else "Anonymous Learner"
            )
        )
        return DiscussionReplyResponse(
            id=reply.id,
            thread_id=reply.thread_id,
            user_id=reply.user_id,
            author_name=author_name,
            body=reply.body,
            code_snippet=reply.code_snippet,
            is_ai_generated=reply.is_ai_generated,
            is_accepted=reply.is_accepted,
            upvotes_count=reply.upvotes_count,
            created_at=reply.created_at,
            updated_at=reply.updated_at,
        )

    def _serialize_thread_summary(
        self, thread: DiscussionThread
    ) -> DiscussionThreadSummaryResponse:
        author_name = (
            thread.author.full_name or thread.author.email if thread.author else "Anonymous Learner"
        )
        return DiscussionThreadSummaryResponse(
            id=thread.id,
            user_id=thread.user_id,
            author_name=author_name,
            lesson_id=thread.lesson_id,
            course_id=thread.course_id,
            title=thread.title,
            topic=thread.topic,
            tags=thread.tags,
            status=thread.status,
            accepted_reply_id=thread.accepted_reply_id,
            upvotes_count=thread.upvotes_count,
            reply_count=thread.reply_count,
            created_at=thread.created_at,
            updated_at=thread.updated_at,
        )

    def _serialize_thread_detail(self, thread: DiscussionThread) -> DiscussionThreadDetailResponse:
        author_name = (
            thread.author.full_name or thread.author.email if thread.author else "Anonymous Learner"
        )
        return DiscussionThreadDetailResponse(
            id=thread.id,
            user_id=thread.user_id,
            author_name=author_name,
            lesson_id=thread.lesson_id,
            course_id=thread.course_id,
            title=thread.title,
            topic=thread.topic,
            tags=thread.tags,
            status=thread.status,
            accepted_reply_id=thread.accepted_reply_id,
            upvotes_count=thread.upvotes_count,
            reply_count=thread.reply_count,
            created_at=thread.created_at,
            updated_at=thread.updated_at,
            body=thread.body,
            replies=[self._serialize_reply(r) for r in thread.replies],
        )

    async def create_thread(
        self,
        user_id: str,
        payload: DiscussionThreadCreate,
    ) -> DiscussionThreadDetailResponse:
        """Create a community Q&A thread and optionally trigger immediate AI first-responder answer."""
        lesson_context: str | None = None
        if payload.lesson_id:
            lesson = await self.learning_repo.get_lesson_by_id(payload.lesson_id)
            if not lesson:
                raise NotFoundException(f"Lesson '{payload.lesson_id}' not found")
            lesson_context = f"Lesson: {lesson.title}\n{lesson.content[:1200]}"
        if payload.course_id:
            course = await self.learning_repo.get_course_by_id(payload.course_id)
            if not course:
                raise NotFoundException(f"Course '{payload.course_id}' not found")

        thread = DiscussionThread(
            user_id=user_id,
            title=payload.title,
            body=payload.body,
            topic=payload.topic,
            tags=[t.strip().lower() for t in payload.tags if t.strip()],
            lesson_id=payload.lesson_id,
            course_id=payload.course_id,
            status=ThreadStatus.OPEN,
        )
        await self.repo.create_thread(thread)

        if payload.request_ai_first_responder:
            prompt = build_discussion_first_responder_prompt(
                title=payload.title,
                body=payload.body,
                topic=payload.topic,
                lesson_context=lesson_context,
            )
            ai_payload = await self.ai.generate_discussion_first_response(
                prompt=prompt,
                title=payload.title,
                topic=payload.topic,
            )
            ai_reply = DiscussionReply(
                thread_id=thread.id,
                user_id=None,
                body=ai_payload.body,
                code_snippet=ai_payload.code_snippet,
                is_ai_generated=True,
                is_accepted=False,
            )
            await self.repo.create_reply(ai_reply)
            thread.reply_count = 1

        # Gamification: +10 XP for asking an engaged question
        from app.services.gamification_service import GamificationService

        await GamificationService(self.db).award_xp(user_id=user_id, amount=10)

        await self.db.commit()
        refreshed = await self.repo.get_thread_by_id(thread.id)
        assert refreshed is not None
        return self._serialize_thread_detail(refreshed)

    async def list_threads(
        self,
        topic: str | None = None,
        status: ThreadStatus | None = None,
        lesson_id: str | None = None,
        search: str | None = None,
        tag: str | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> list[DiscussionThreadSummaryResponse]:
        """List public Q&A threads with optional filtering."""
        skip = (page - 1) * per_page
        threads, _ = await self.repo.list_threads(
            topic=topic,
            status=status,
            lesson_id=lesson_id,
            search=search,
            tag=tag,
            skip=skip,
            limit=per_page,
        )
        return [self._serialize_thread_summary(t) for t in threads]

    async def get_thread(self, thread_id: str) -> DiscussionThreadDetailResponse:
        """Retrieve complete thread details with replies."""
        thread = await self.repo.get_thread_by_id(thread_id)
        if not thread:
            raise NotFoundException(f"Discussion thread '{thread_id}' not found")
        return self._serialize_thread_detail(thread)

    async def update_thread(
        self,
        user_id: str,
        thread_id: str,
        payload: DiscussionThreadUpdate,
    ) -> DiscussionThreadDetailResponse:
        """Update a discussion thread (strictly author-only)."""
        thread = await self.repo.get_thread_by_id(thread_id)
        if not thread:
            raise NotFoundException(f"Discussion thread '{thread_id}' not found")
        if thread.user_id != user_id:
            raise ForbiddenException("Only the thread author can modify this question")

        if payload.title is not None:
            thread.title = payload.title
        if payload.body is not None:
            thread.body = payload.body
        if payload.tags is not None:
            thread.tags = [t.strip().lower() for t in payload.tags if t.strip()]
        if payload.status is not None:
            thread.status = payload.status

        await self.db.commit()
        refreshed = await self.repo.get_thread_by_id(thread_id)
        assert refreshed is not None
        return self._serialize_thread_detail(refreshed)

    async def delete_thread(self, user_id: str, thread_id: str) -> None:
        """Delete a discussion thread (strictly author-only)."""
        thread = await self.repo.get_thread_by_id(thread_id)
        if not thread:
            raise NotFoundException(f"Discussion thread '{thread_id}' not found")
        if thread.user_id != user_id:
            raise ForbiddenException("Only the thread author can delete this question")

        await self.repo.delete_thread(thread_id)
        await self.db.commit()

    async def add_reply(
        self,
        user_id: str,
        thread_id: str,
        payload: DiscussionReplyCreate,
    ) -> DiscussionReplyResponse:
        """Post a peer reply on an open/resolved thread and award helper XP."""
        thread = await self.repo.get_thread_by_id(thread_id)
        if not thread:
            raise NotFoundException(f"Discussion thread '{thread_id}' not found")
        if thread.status == ThreadStatus.CLOSED:
            raise BadRequestException("Cannot post replies to a closed discussion thread")

        reply = DiscussionReply(
            thread_id=thread.id,
            user_id=user_id,
            body=payload.body,
            code_snippet=payload.code_snippet,
            is_ai_generated=False,
        )
        await self.repo.create_reply(reply)
        thread.reply_count += 1

        # Gamification: +15 XP for contributing a peer answer
        from app.services.gamification_service import GamificationService

        await GamificationService(self.db).award_xp(user_id=user_id, amount=15)

        await self.db.commit()
        refreshed_reply = await self.repo.get_reply_by_id(reply.id)
        assert refreshed_reply is not None
        return self._serialize_reply(refreshed_reply)

    async def accept_reply(
        self,
        user_id: str,
        thread_id: str,
        reply_id: str,
    ) -> DiscussionThreadDetailResponse:
        """Mark a reply as the accepted solution (thread author only) and reward peer author."""
        thread = await self.repo.get_thread_by_id(thread_id)
        if not thread:
            raise NotFoundException(f"Discussion thread '{thread_id}' not found")
        if thread.user_id != user_id:
            raise ForbiddenException("Only the thread author can accept a solution")

        target_reply = await self.repo.get_reply_by_id(reply_id, thread_id=thread.id)
        if not target_reply:
            raise NotFoundException(f"Reply '{reply_id}' not found in thread '{thread_id}'")

        # Clear previous accepted flag on any other replies in this thread
        for r in thread.replies:
            r.is_accepted = r.id == target_reply.id

        thread.accepted_reply_id = target_reply.id
        thread.status = ThreadStatus.RESOLVED

        # Reward peer helper with +25 XP bonus (prevent self-farming)
        if target_reply.user_id and target_reply.user_id != user_id:
            from app.services.gamification_service import GamificationService

            await GamificationService(self.db).award_xp(user_id=target_reply.user_id, amount=25)

        await self.db.commit()
        refreshed = await self.repo.get_thread_by_id(thread.id)
        assert refreshed is not None
        return self._serialize_thread_detail(refreshed)

    async def toggle_thread_upvote(
        self,
        user_id: str,
        thread_id: str,
    ) -> DiscussionVoteToggleResponse:
        """Idempotently upvote or remove upvote on a discussion thread."""
        thread = await self.repo.get_thread_by_id(thread_id)
        if not thread:
            raise NotFoundException(f"Discussion thread '{thread_id}' not found")

        existing = await self.repo.get_thread_vote(user_id=user_id, thread_id=thread_id)
        if existing:
            await self.repo.remove_thread_vote(existing.id)
            thread.upvotes_count = max(0, thread.upvotes_count - 1)
            voted = False
        else:
            await self.repo.add_thread_vote(ThreadVote(user_id=user_id, thread_id=thread_id))
            thread.upvotes_count += 1
            voted = True

        await self.db.commit()
        return DiscussionVoteToggleResponse(
            target_id=thread.id,
            target_type="thread",
            upvotes_count=thread.upvotes_count,
            voted=voted,
        )

    async def toggle_reply_upvote(
        self,
        user_id: str,
        reply_id: str,
    ) -> DiscussionVoteToggleResponse:
        """Idempotently upvote or remove upvote on a discussion reply."""
        reply = await self.repo.get_reply_by_id(reply_id)
        if not reply:
            raise NotFoundException(f"Reply '{reply_id}' not found")

        existing = await self.repo.get_reply_vote(user_id=user_id, reply_id=reply_id)
        if existing:
            await self.repo.remove_reply_vote(existing.id)
            reply.upvotes_count = max(0, reply.upvotes_count - 1)
            voted = False
        else:
            await self.repo.add_reply_vote(ReplyVote(user_id=user_id, reply_id=reply_id))
            reply.upvotes_count += 1
            voted = True

        await self.db.commit()
        return DiscussionVoteToggleResponse(
            target_id=reply.id,
            target_type="reply",
            upvotes_count=reply.upvotes_count,
            voted=voted,
        )
