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
        pool_size: int | None = None,
        max_overflow: int | None = None,
        wait_timeout: float | None = None,
        wait_interval: float | None = None,
    ) -> None:
        """Initialize database manager.

        Args:
            database_url: Database connection URL (should use postgresql+asyncpg://)
            echo: Log SQL queries
            pool_size: Connection pool size (default from settings)
            max_overflow: Max overflow connections (default from settings)
            wait_timeout: Timeout for wait_for_db (default from settings)
            wait_interval: Interval for wait_for_db (default from settings)
        """
        from mtcg_common.config import get_base_settings

        base_settings = get_base_settings()

        self._database_url = database_url
        self._echo = echo
        self._pool_size = pool_size if pool_size is not None else base_settings.db_pool_size
        self._max_overflow = max_overflow if max_overflow is not None else base_settings.db_max_overflow
        self._wait_timeout = wait_timeout if wait_timeout is not None else base_settings.db_wait_timeout
        self._wait_interval = wait_interval if wait_interval is not None else base_settings.db_wait_interval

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

    async def wait_for_db(self, timeout: float | None = None, interval: float | None = None) -> None:
        """Wait for database to be ready.

        Args:
            timeout: Maximum time to wait in seconds (default from settings)
            interval: Time between connection attempts (default from settings)

        Raises:
            TimeoutError: If database doesn't become ready within timeout
        """
        timeout = timeout if timeout is not None else self._wait_timeout
        interval = interval if interval is not None else self._wait_interval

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
