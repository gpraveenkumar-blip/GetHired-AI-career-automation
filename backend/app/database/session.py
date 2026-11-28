"""Async SQLAlchemy engine / session management."""
from __future__ import annotations

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.database.base import Base

_engine = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _engine_kwargs() -> dict:
    if settings.DATABASE_URL.startswith("sqlite"):
        kwargs = {"echo": settings.DB_ECHO, "future": True}
        if ":memory:" in settings.DATABASE_URL:
            from sqlalchemy.pool import StaticPool

            kwargs["poolclass"] = StaticPool
            kwargs["connect_args"] = {"check_same_thread": False}
        return kwargs
    return {
        "echo": settings.DB_ECHO,
        "future": True,
        "pool_size": settings.DB_POOL_SIZE,
        "max_overflow": 10,
        "pool_pre_ping": True,
    }


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs())
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(bind=get_engine(), expire_on_commit=False, class_=AsyncSession)
    return _session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Create tables for local/dev use (Alembic owns production migrations)."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose_db() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None


def reset_engine(url: str | None = None) -> None:
    """Test helper: rebind the engine (e.g. to sqlite+aiosqlite)."""
    global _engine, _session_factory
    _engine = None
    _session_factory = None
    if url:
        settings.DATABASE_URL = url
