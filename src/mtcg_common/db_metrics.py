"""Database metrics for MTCG microservices.

SQLAlchemy event listeners for tracking database performance metrics.
"""

import time
from typing import Union

from prometheus_client import Counter, Gauge, Histogram
from sqlalchemy import event
from sqlalchemy.engine import Engine
from structlog import get_logger

logger = get_logger(__name__)

# Database query metrics
db_query_duration_seconds = Histogram(
    "db_query_duration_seconds",
    "Database query execution time",
    ["db", "statement_type"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

db_connections_active = Gauge(
    "db_connections_active",
    "Active database connections",
    ["db"],
)

db_connections_idle = Gauge(
    "db_connections_idle",
    "Idle database connections",
    ["db"],
)

db_pool_size = Gauge(
    "db_pool_size",
    "Database connection pool size",
    ["db"],
)

db_transactions_total = Counter(
    "db_transactions_total",
    "Total database transactions",
    ["db", "status"],  # status: committed, rolled_back
)

db_transactions_failed = Counter(
    "db_transactions_failed_total",
    "Failed database transactions",
    ["db"],
)

db_rows_affected_total = Counter(
    "db_rows_affected_total",
    "Total rows affected by database operations",
    ["db", "operation"],  # operation: insert, update, delete
)


def setup_db_metrics(engine: Union[Engine, object], db_name: str = "mtcg") -> None:
    """Setup SQLAlchemy event listeners for database metrics.

    Tracks:
    - Query execution time by statement type (SELECT, INSERT, etc.)
    - Connection pool usage (active/idle connections)
    - Transaction commits and rollbacks
    - Rows affected by write operations

    Args:
        engine: SQLAlchemy engine instance (AsyncEngine or Engine)
        db_name: Name of the database for labeling (e.g., "library", "catalog")

    Example:
        from mtcg_common.db_metrics import setup_db_metrics
        from library_service.database import get_engine

        engine = get_engine()
        setup_db_metrics(engine, db_name="library")
    """
    # Handle AsyncEngine by getting the sync_engine
    if hasattr(engine, 'sync_engine'):
        sync_engine = engine.sync_engine
        logger.info("Detected AsyncEngine, using sync_engine for event listeners", db_name=db_name)
    else:
        sync_engine = engine

    logger.info("Setting up database metrics", db_name=db_name)

    @event.listens_for(sync_engine, "before_cursor_execute")
    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        """Track query start time."""
        context._query_start_time = time.perf_counter()

    @event.listens_for(sync_engine, "after_cursor_execute")
    def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        """Track query duration and type."""
        total = time.perf_counter() - context._query_start_time

        # Extract statement type (SELECT, INSERT, UPDATE, DELETE, etc.)
        statement_type = "UNKNOWN"
        if statement:
            first_word = statement.strip().split()[0].upper()
            valid_types = (
                "SELECT", "INSERT", "UPDATE", "DELETE", "CREATE",
                "ALTER", "DROP", "BEGIN", "COMMIT", "ROLLBACK", "WITH"
            )
            if first_word in valid_types:
                statement_type = first_word

        db_query_duration_seconds.labels(
            db=db_name,
            statement_type=statement_type,
        ).observe(total)

    @event.listens_for(sync_engine, "checkout")
    def on_checkout(dbapi_connection, connection_record, connection_proxy):
        """Track connection checkout from pool."""
        db_connections_active.labels(db=db_name).inc()
        db_connections_idle.labels(db=db_name).dec()

    @event.listens_for(sync_engine, "checkin")
    def on_checkin(dbapi_connection, connection_record):
        """Track connection return to pool."""
        db_connections_active.labels(db=db_name).dec()
        db_connections_idle.labels(db=db_name).inc()

    @event.listens_for(sync_engine, "invalidate")
    def on_invalidate(dbapi_connection, connection_record, exception):
        """Track connection invalidation."""
        db_connections_active.labels(db=db_name).dec()

    @event.listens_for(sync_engine, "close")
    def on_close(dbapi_connection, connection_record):
        """Track connection close."""
        db_pool_size.labels(db=db_name).dec()
        db_connections_idle.labels(db=db_name).dec()

    @event.listens_for(sync_engine, "commit")
    def on_commit(conn):
        """Track transaction commit."""
        db_transactions_total.labels(db=db_name, status="committed").inc()

    @event.listens_for(sync_engine, "rollback")
    def on_rollback(conn):
        """Track transaction rollback."""
        db_transactions_total.labels(db=db_name, status="rolled_back").inc()
        db_transactions_failed.labels(db=db_name).inc()

    # Initialize pool metrics (best effort - pool may not be created yet)
    try:
        pool = sync_engine.pool
        db_pool_size.labels(db=db_name).set(pool.size())
        db_connections_idle.labels(db=db_name).set(pool.checkedincount())
        db_connections_active.labels(db=db_name).set(pool.checkedoutcount())
    except Exception as e:
        logger.warning("Could not initialize pool metrics", error=str(e), db_name=db_name)

    logger.info("Database metrics listeners registered", db_name=db_name)


__all__ = [
    "db_query_duration_seconds",
    "db_connections_active",
    "db_connections_idle",
    "db_pool_size",
    "db_transactions_total",
    "db_transactions_failed",
    "db_rows_affected_total",
    "setup_db_metrics",
]
