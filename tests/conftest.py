from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.redis import close_redis
from app.db.session import engine as app_engine
from app.db.session import get_db
from app.main import app


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Async database session fixture using NullPool for loop-safe direct DB tests."""
    engine = create_async_engine(settings.ASYNC_DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as session:
        yield session

    await close_redis()
    await engine.dispose()


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """
    Test client for FastAPI asynchronous API endpoints.
    Overrides get_db with a loop-safe NullPool async session per HTTP request,
    and disables global rate limiting by default (dedicated tests re-enable it explicitly).
    """
    prev_rate_limit = settings.RATE_LIMIT_ENABLED
    prev_worker = settings.BACKGROUND_WORKER_ENABLED
    settings.RATE_LIMIT_ENABLED = False
    settings.BACKGROUND_WORKER_ENABLED = False

    engine = create_async_engine(settings.ASYNC_DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.pop(get_db, None)
    settings.RATE_LIMIT_ENABLED = prev_rate_limit
    settings.BACKGROUND_WORKER_ENABLED = prev_worker
    await close_redis()
    await app_engine.dispose()
    await engine.dispose()
