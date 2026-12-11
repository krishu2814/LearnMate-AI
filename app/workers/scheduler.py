import asyncio
import contextlib

from app.core.config import settings
from app.core.logging import logger
from app.db.session import AsyncSessionLocal
from app.workers.tasks.maintenance import run_all_maintenance_tasks


class BackgroundScheduler:
    """Lightweight asyncio periodic task runner executing maintenance & digest tasks."""

    def __init__(self, interval_seconds: int | None = None):
        self.interval_seconds = interval_seconds or settings.WORKER_INTERVAL_SECONDS
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    async def _loop(self) -> None:
        logger.info("background_scheduler_started", interval_seconds=self.interval_seconds)
        while not self._stop_event.is_set():
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=self.interval_seconds)
                break  # Stop requested
            except TimeoutError:
                pass

            try:
                async with AsyncSessionLocal() as db:
                    await run_all_maintenance_tasks(db)
            except Exception as exc:  # noqa: BLE001
                logger.error("background_scheduler_tick_failed", error=str(exc))

        logger.info("background_scheduler_stopped")

    def start(self) -> None:
        """Start periodic scheduler if enabled and not already running."""
        if not settings.BACKGROUND_WORKER_ENABLED:
            logger.info("background_scheduler_disabled")
            return
        if self._task is None or self._task.done():
            self._stop_event.clear()
            self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        """Signal graceful shutdown and await active task cancellation."""
        self._stop_event.set()
        if self._task is not None and not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._task = None
