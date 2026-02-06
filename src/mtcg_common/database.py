"""Base database manager for MTCG microservices."""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from mtcg_common.config import BaseServiceSettings


class BaseDatabaseManager:
    """Base database manager with common patterns.

    Provides:
    - Async engine creation with common settings
    - Session factory management
    - Context managers for sessions
    - Connection pooling

    Usage:
        manager = BaseDatabaseManager(settings.database_url)
        async with manager.get_session() as session:
            # Use session
    """

    def __init__(
        self,
        database_url: str,
        echo: bool = False,
        pool_size: int = 5,
        max_overflow: int = 10,
    ) -> None:
        """Initialize database manager.

        Args:
            database_url: Database connection URL (should use postgresql+asyncpg://)
            echo: Log SQL queries
            pool_size: Connection pool size
            max_overflow: Max overflow connections
        """
        self._database_url = database_url
        self._echo = echo
        self._pool_size = pool_size
        self._max_overflow = max_overflow

        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None

    def create_engine(self) -> AsyncEngine:
        """Create async SQLAlchemy engine."""
        return create_async_engine(
            self._database_url,
            echo=self._echo,
            pool_pre_ping=True,
            pool_size=self._pool_size,
            max_overflow=self._max_overflow,
        )

    @property
    def engine(self) -> AsyncEngine:
        """Get or create the database engine."""
        if self._engine is None:
            self._engine = self.create_engine()
        return self._engine

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        """Get or create the session factory."""
        if self._session_factory is None:
            self._session_factory = async_sessionmaker(
                bind=self.engine,
                class_=AsyncSession,
                expire_on_commit=False,
            )
        return self._session_factory

    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get a database session with automatic cleanup.

        Yields:
            AsyncSession: Database session

        Example:
            async with manager.get_session() as session:
                result = await session.execute(query)
        """
        async with self.session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    async def close(self) -> None:
        """Close database connections."""
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None

    async def wait_for_db(self, timeout: float = 30.0, interval: float = 0.5) -> None:
        """Wait for database to be ready.

        Args:
            timeout: Maximum time to wait in seconds
            interval: Time between connection attempts

        Raises:
            TimeoutError: If database doesn't become ready within timeout
        """
        start_time = asyncio.get_event_loop().time()

        while True:
            try:
                async with self.engine.connect() as conn:
                    await conn.execute("SELECT 1")
                return
            except Exception:
                elapsed = asyncio.get_event_loop().time() - start_time
                if elapsed >= timeout:
                    raise TimeoutError(f"Database not ready after {timeout}s")
                await asyncio.sleep(interval)
