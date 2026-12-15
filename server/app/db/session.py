"""Transaction-safe async SQLAlchemy engine and session management."""

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings


def create_engine_from_settings(settings: Settings | None = None) -> AsyncEngine:
    """Create a configured AsyncEngine from validated Settings."""
    cfg = settings or get_settings()
    return create_async_engine(
        cfg.database_url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        echo=False,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create an async_sessionmaker bound to the given engine."""
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


@asynccontextmanager
async def session_scope(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional async session scope for workers and scripts."""
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


_default_engine: AsyncEngine | None = None
_default_factory: async_sessionmaker[AsyncSession] | None = None


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Lazily initialize and return the default session factory."""
    global _default_engine, _default_factory
    if _default_factory is None:
        _default_engine = create_engine_from_settings()
        _default_factory = create_session_factory(_default_engine)
    return _default_factory


async def dispose_engine() -> None:
    """Dispose the default async engine cleanly on shutdown."""
    global _default_engine, _default_factory
    if _default_engine is not None:
        await _default_engine.dispose()
        _default_engine = None
        _default_factory = None


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding a transaction-safe AsyncSession."""
    factory = get_session_factory()
    async with session_scope(factory) as session:
        yield session
